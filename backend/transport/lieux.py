"""Résolution des lieux (F2, cahier §8.2) : d'un texte saisi vers des lieux classés, arrêts du réseau et points
d'intérêt OpenStreetMap (écoles, marchés, gares, quartiers…).

Recherche floue : un index de trigrammes en mémoire choisit quelques centaines de candidats, puis chaque candidat
reçoit le score du §8.2 :

    score = 0,55 texte + 0,20 commune + 0,15 proximité + 0,10 notoriété

- texte : ressemblance entre la saisie et le nom ou un autre nom du lieu (alias signalés, sigles OSM) ;
- commune : 1 si la saisie nomme la commune du lieu (« Sicogi Yopougon ») ;
- proximité : 1 à moins de 500 m de la position connue, 0 à 10 km ;
- notoriété : nombre de lignes pour un arrêt, type de lieu pour un point d'intérêt (un marché avant une banque).

Quand la saisie ne nomme pas de commune, ou que la position est inconnue, le terme manquant est retiré et le score est
ramené sur 1 avec les poids restants. Le premier lieu est choisi d'office (`auto`) si son score atteint 0,75 et dépasse
le deuxième d'au moins 0,15.

Le cahier prévoyait pg_trgm dans PostgreSQL. L'index est en mémoire : 2 700 lieux du réseau et 10 000 points d'intérêt
y tiennent, les points d'intérêt sont un fichier du dépôt (pas d'import dans la base de production) et une recherche
reste sous les 500 ms visés, sans dépendre d'une extension de la base.

Trois sources : les arrêts (base, par version du réseau), les repères saisis dans l'admin (base, modèle Repere, pour
les lieux connus absents d'OSM) et les points d'intérêt OSM (fichier transport/data/pois.json).
"""
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from shapely.geometry import Point, shape
from shapely.prepared import prep

from routing import engine

DATA = Path(__file__).resolve().parent / "data"

AUTO_MIN, AUTO_GAP = 0.75, 0.15
TEXT_MIN = 0.6  # en dessous, le lieu n'est pas proposé
CANDIDATES = 300  # candidats retenus par l'index de trigrammes avant le calcul du score
FUZZY = 60  # parmi eux, ceux qui partagent le plus de trigrammes avec la saisie : seuls à tolérer les fautes
SAME_PLACE_M = 300  # un point d'intérêt du même nom qu'un arrêt à moins de 300 m : on garde l'arrêt

# Abréviations courantes à Abidjan, développées dans les noms comme dans la saisie.
ABBREVIATIONS = {
    "carref": "carrefour", "carf": "carrefour", "carr": "carrefour", "cfour": "carrefour", "rdpt": "rond point",
    "st": "saint", "ste": "sainte", "gd": "grand", "gde": "grande", "bd": "boulevard", "bld": "boulevard",
    "av": "avenue", "pharma": "pharmacie", "pharm": "pharmacie", "univ": "universite", "fac": "universite",
    "gs": "groupe scolaire", "sup": "superieure", "yop": "yopougon", "yopou": "yopougon", "treich": "treichville",
    "adj": "adjame", "koum": "koumassi", "cocod": "cocody", "pb": "port bouet", "bingy": "bingerville",
    "bing": "bingerville", "attiecoube": "attecoube", "plto": "plateau", "fhb": "felix houphouet boigny",
    "deux": "2", "trois": "3", "ii": "2", "iii": "3",
}
# Noms de point d'intérêt trop vagues pour être proposés seuls (« Marché », « Église »).
GENERIC = {"marche", "ecole", "eglise", "mosquee", "gare", "station", "pharmacie", "hotel", "banque", "police",
           "mairie", "clinique", "hopital", "supermarche", "boutique", "maquis", "quartier", "village", "college",
           "lycee", "temple", "chapelle", "stade", "parc", "poste", "centre sante", "groupe scolaire", "epp",
           "eglise catholique", "eglise protestante", "mosquee vendredi", "station service", "terrain", "cimetiere",
           "restaurant", "bar", "cafe", "boulangerie", "plage", "rond point", "residence", "fast food", "snack",
           "maquis restaurant", "bar restaurant", "cave", "kiosque", "night club", "boite de nuit", "auberge"}
CONTEXT_MAX = 0.85  # nom complété par son quartier et sa commune (« Angré 8e tranche ») : jamais un nom exact
REST_FACTOR = 0.9  # saisie privée de la commune qu'elle nomme : un peu moins sûre que la saisie entière
STOP_WORDS = {"le", "la", "les", "l", "de", "du", "des", "d", "a", "au", "aux", "en", "et", "un", "une"}

# Noms de commune reconnus dans une saisie (après normalisation).
COMMUNE_NAMES = {
    "abobo": "Abobo", "adjame": "Adjamé", "anyama": "Anyama", "attecoube": "Attécoubé", "bingerville": "Bingerville",
    "cocody": "Cocody", "koumassi": "Koumassi", "marcory": "Marcory", "plateau": "Plateau",
    "port bouet": "Port-Bouët", "songon": "Songon", "treichville": "Treichville", "yopougon": "Yopougon",
    "grand bassam": "Grand-Bassam",
}


def simplify(text):
    """Minuscules, sans accents ni ponctuation. « N'Dotré » s'écrit aussi « Ndotré » : l'apostrophe après un n
    initial disparaît."""
    text = re.sub(r"\bn[\'\u2019]\s*(?=\w)", "n", unicodedata.normalize("NFKD", (text or "").lower()))
    return " ".join("".join(c if c.isalnum() else " " for c in text if not unicodedata.combining(c)).split())


def normalize(text):
    """Forme de comparaison : `simplify`, abréviations développées, petits mots retirés."""
    words = " ".join(ABBREVIATIONS.get(w, w) for w in simplify(text).split()).split()
    kept = [w for w in words if w not in STOP_WORDS]
    return " ".join(kept or words)


def text_score(query, name, fuzzy=True):
    """Ressemblance de 0 à 1 entre une saisie et un nom, déjà normalisés. Sans `fuzzy`, pas de tolérance aux fautes
    de frappe (la partie la plus lente)."""
    if not query or not name:
        return 0.0
    if name == query:
        return 1.0
    if name.startswith(query):
        return 0.95
    words = name.split()
    if all(any(w.startswith(q) for w in words) for q in query.split()):
        return 0.85
    if query in name:
        return 0.8
    if not fuzzy:
        return 0.0
    # Fautes de frappe : chaque mot saisi doit ressembler à un mot du nom (moyenne des meilleures ressemblances).
    per_word = [max(SequenceMatcher(None, q, w).ratio() for w in words) for q in query.split()]
    return 0.75 * max(SequenceMatcher(None, query, name).ratio(), sum(per_word) / len(per_word))


def trigrams(text):
    grams = set()
    for w in text.split():
        w = f"  {w} "
        grams.update(w[i:i + 3] for i in range(len(w) - 2))
    return grams


def find_commune(query):
    """(commune nommée dans la saisie normalisée, saisie sans ce nom), ou (None, saisie)."""
    padded = f" {query} "
    for key, name in COMMUNE_NAMES.items():
        if f" {key} " in padded:
            rest = " ".join(padded.replace(f" {key} ", " ").split())
            return name, rest
    return None, query


# --- Zones : communes et quartiers ----------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _zones():
    data = json.loads((DATA / "zones.geojson").read_text(encoding="utf-8"))
    zones = {"commune": [], "quartier": []}
    for f in data["features"]:
        zones[f["properties"]["type"]].append((f["properties"]["nom"], prep(shape(f["geometry"]))))
    return zones


def zone_of(lat, lon, kind="commune"):
    pt = Point(lon, lat)
    return next((name for name, poly in _zones()[kind] if poly.contains(pt)), None)


# --- Index ------------------------------------------------------------------------------------------------------

class Index:
    """Lieux et leurs noms normalisés, avec un index de trigrammes vers les lieux."""

    def __init__(self, entries):
        self.entries = entries
        self.grams = defaultdict(list)
        for i, e in enumerate(entries):
            e["formes"] = list(dict.fromkeys(f for f in (normalize(n) for n in [e["nom"], *e["alias"]]) if f))
            e["contexte"] = " ".join(filter(None, [e["formes"][0] if e["formes"] else "",
                                                   normalize(e["quartier"] or ""), normalize(e["commune"] or "")]))
            for g in set().union(*(trigrams(f) for f in e["formes"])) if e["formes"] else ():
                self.grams[g].append(i)

    def candidates(self, query):
        counts = Counter()
        for g in trigrams(query):
            counts.update(self.grams.get(g, ()))
        return [(self.entries[i], rank < FUZZY) for rank, (i, _) in enumerate(counts.most_common(CANDIDATES))]


@lru_cache(maxsize=1)
def poi_index():
    """Points d'intérêt OSM, et les communes elles-mêmes (« aller à Cocody »), placées en un point intérieur."""
    data = json.loads((DATA / "pois.json").read_text(encoding="utf-8"))
    entries = [{"type": "lieu", "id": p["id"], "slug": None, "nom": p["nom"], "alias": p["alias"],
                "categorie": p["categorie"], "commune": p["commune"], "quartier": p["quartier"],
                "lat": p["lat"], "lon": p["lon"], "notoriete": p["poids"], "nb_lignes": None}
               for p in data["lieux"] if normalize(p["nom"]) not in GENERIC | {normalize(p["categorie"])}]
    zones = json.loads((DATA / "zones.geojson").read_text(encoding="utf-8"))
    for f in zones["features"]:
        if f["properties"]["type"] == "commune":
            pt = shape(f["geometry"]).representative_point()
            entries.append({"type": "lieu", "id": f"r{f['properties']['osm']}", "slug": None,
                            "nom": f["properties"]["nom"], "alias": [], "categorie": "Commune",
                            "commune": f["properties"]["nom"], "quartier": None, "lat": round(pt.y, 6),
                            "lon": round(pt.x, 6), "notoriete": 0.6, "nb_lignes": None})
    return Index(entries)


REPERE_CACHE_S = 60  # un repère ajouté dans l'admin apparaît dans la recherche en moins d'une minute
_repere_cache = {}  # "index" -> (instant, index)


def repere_index():
    """Repères ajoutés à la main dans l'admin (modèle Repere), notoriété élevée : ce sont des lieux connus de tous."""
    hit = _repere_cache.get("index")
    if hit and time.monotonic() - hit[0] < REPERE_CACHE_S:
        return hit[1]
    from .models import Repere

    entries = [{"type": "lieu", "id": f"rep{r.pk}", "slug": None, "nom": r.nom, "alias": list(r.alias),
                "categorie": r.categorie or "Repère", "commune": r.commune or zone_of(r.position.y, r.position.x),
                "quartier": zone_of(r.position.y, r.position.x, "quartier"), "lat": round(r.position.y, 6),
                "lon": round(r.position.x, 6), "notoriete": 0.8, "nb_lignes": None}
               for r in Repere.objects.filter(actif=True)]
    index = Index(entries)
    _repere_cache["index"] = (time.monotonic(), index)
    return index


_stop_cache = {}  # (version, date de création) -> (instant, lieux par slug, index)
STOP_CACHE_S = {True: 3600, False: 60}  # version publiée : elle ne change plus guère ; brouillon : modération en cours


def stop_places(version):
    """({slug: lieu}, index) des arrêts d'une version, regroupés par lieu (un arrêt par sens), avec leur commune."""
    key = (version.pk, version.cree_le)
    hit = _stop_cache.get(key)
    if hit and time.monotonic() - hit[0] < STOP_CACHE_S[version.publiee]:
        return hit[1], hit[2]
    from .models import Stop, StopTime

    served = defaultdict(set)
    for arret_id, ligne_id in StopTime.objects.filter(trajet__ligne__version=version).values_list(
            "arret_id", "trajet__ligne_id").distinct():
        served[arret_id].add(ligne_id)
    places = {}
    for s in Stop.objects.filter(version=version).order_by("gtfs_stop_id"):
        p = places.setdefault(s.slug, {"type": "arret", "id": None, "slug": s.slug, "nom": s.nom,
                                       "commune": s.commune or None, "quartier": None, "categorie": "Arrêt",
                                       "arrets": [], "lignes": set(), "alias": []})
        p["arrets"].append(s.pk)
        p["alias"] += [a for a in s.alias if a not in p["alias"]]
        p["lignes"] |= served[s.pk]
        p.setdefault("_pos", []).append((s.position.y, s.position.x))
    for p in places.values():
        pos = p.pop("_pos")
        p["lat"] = sum(y for y, _ in pos) / len(pos)
        p["lon"] = sum(x for _, x in pos) / len(pos)
        p["commune"] = p["commune"] or zone_of(p["lat"], p["lon"])
        p["quartier"] = zone_of(p["lat"], p["lon"], "quartier")
        p["nb_lignes"] = len(p["lignes"])
        p["notoriete"] = min(p["nb_lignes"], 10) / 10
    index = Index(list(places.values()))
    _stop_cache.clear()  # une seule version servie à la fois
    _stop_cache[key] = (time.monotonic(), places, index)
    _hub_cache.clear()
    return places, index


HUB_RADIUS_M = 1000  # point intérieur d'une commune à plus de 1 km de tout arrêt desservi : il est déplacé
_hub_cache = {}  # (version, date de création) -> {commune: lieu d'arrêt}


def commune_hubs(version):
    """{commune: arrêt le plus desservi} pour les communes dont le point intérieur est loin de tout arrêt desservi.

    Grand-Bassam s'étend loin dans la campagne : son point intérieur tombait en brousse à 6 km de la ville, et
    « aller à Grand-Bassam » ne donnait aucun itinéraire. On place alors la commune sur sa gare (l'arrêt aux plus
    nombreuses lignes, le plus proche du point intérieur à égalité). Les communes urbaines, dont le point intérieur
    est entouré d'arrêts, ne bougent pas : leur arrêt le plus desservi est souvent à la frontière d'une voisine.
    """
    key = (version.pk, version.cree_le)
    if key in _hub_cache:
        return _hub_cache[key]
    places, _ = stop_places(version)
    served = [p for p in places.values() if p["nb_lignes"]]
    hubs = {}
    for e in poi_index().entries:
        if e["categorie"] != "Commune":
            continue
        here = (e["lat"], e["lon"])
        if any(engine.distance_m(here, (p["lat"], p["lon"])) <= HUB_RADIUS_M for p in served):
            continue
        inside = [p for p in served if zone_of(p["lat"], p["lon"]) == e["nom"]]
        if inside:
            top = max(p["nb_lignes"] for p in inside)
            hubs[e["nom"]] = min((p for p in inside if p["nb_lignes"] == top),
                                 key=lambda p: engine.distance_m(here, (p["lat"], p["lon"])))
    _hub_cache[key] = hubs
    return hubs


# --- Résolution -------------------------------------------------------------------------------------------------

def proximity(here, place):
    d = engine.distance_m(here, (place["lat"], place["lon"]))
    return 1.0 if d <= 500 else max(0.0, 1 - (d - 500) / 9500)


def resolve(version, text, here=None, limit=5, commune=None):
    """Lieux classés pour une saisie : (liste de lieux avec `score`, choix d'office possible)."""
    query = normalize(text)
    if not query:
        return [], False
    named, rest = find_commune(query)
    named = named or (commune if commune in COMMUNE_NAMES.values() else None)
    weights = 0.55 + 0.10 + (0.20 if named else 0) + (0.15 if here else 0)
    _, stops = stop_places(version)
    hubs = commune_hubs(version)
    scored = {}
    for index in (stops, repere_index(), poi_index()):
        pool = index.candidates(query) + (index.candidates(rest) if rest and rest != query else [])
        for e, fuzzy in pool:
            key = e["slug"] or e["id"]
            if key in scored:
                continue
            if e["categorie"] == "Commune" and e["nom"] in hubs:  # commune placée sur sa gare
                e = {**e, "lat": hubs[e["nom"]]["lat"], "lon": hubs[e["nom"]]["lon"]}
            t = max(text_score(query, f, fuzzy) for f in e["formes"])
            if rest != query and rest:  # saisie sans la commune nommée (« Sicogi » de « Sicogi Yopougon »)
                t = max(t, REST_FACTOR * max(text_score(rest, f, False) for f in e["formes"]))
            if t < CONTEXT_MAX:
                t = max(t, min(CONTEXT_MAX, text_score(query, e["contexte"], False)))
            if t < TEXT_MIN:
                continue
            s = 0.55 * t + 0.10 * e["notoriete"]
            if named:
                s += 0.20 * (e["commune"] == named or simplify(named) in " ".join(e["formes"]))
            if here:
                s += 0.15 * proximity(here, e)
            scored[key] = (s / weights, t, e)
    ranked = sorted(scored.values(), key=lambda f: (-f[0], -f[1], f[2]["nom"]))
    # Un point d'intérêt qui porte le nom d'un arrêt voisin trouvé lui aussi ferait doublon : on garde l'arrêt.
    found_stops = [e for _, _, e in ranked if e["type"] == "arret"]
    kept = []
    # De même, un repère de l'admin repris par OSM sous le même nom n'apparaît qu'une fois.
    def same_place(e, others):
        return any(k["formes"][0] == e["formes"][0]
                   and engine.distance_m((k["lat"], k["lon"]), (e["lat"], e["lon"])) < SAME_PLACE_M for k in others)

    for s, t, e in ranked:
        if e["type"] == "lieu" and same_place(e, found_stops + [k for _, _, k in kept]):
            continue
        kept.append((s, t, e))
        if len(kept) == limit:
            break
    auto = bool(kept) and kept[0][0] >= AUTO_MIN and (len(kept) == 1 or kept[0][0] - kept[1][0] >= AUTO_GAP)
    return [public(e, score=round(s, 2)) for s, _, e in kept], auto


def public(e, **extra):
    return {"type": e["type"], "slug": e["slug"], "id": e["id"], "nom": e["nom"], "commune": e["commune"],
            "quartier": e["quartier"], "categorie": e["categorie"], "lat": e["lat"], "lon": e["lon"],
            "nb_lignes": e["nb_lignes"], **extra}
