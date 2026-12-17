"""Construit les données de lieux tirées d'OpenStreetMap (F2, cahier §8.2) :

- transport/data/zones.geojson : contours simplifiés des communes et des quartiers ;
- transport/data/pois.json : points d'intérêt nommés (écoles, marchés, gares, lieux de culte, hôpitaux, quartiers…),
  avec leur commune et leurs autres noms.

Les fichiers produits sont versionnés dans le dépôt : le serveur n'interroge jamais OSM. Pour les mettre à jour :

    python manage.py lieux_osm --telecharger            # interroge l'API Overpass
    python manage.py lieux_osm --zones Z.json --pois P.json   # à partir de réponses Overpass déjà téléchargées

Données © les contributeurs d'OpenStreetMap, sous licence ODbL (citée sur la page À propos).
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from shapely.geometry import LineString, Point, mapping, shape
from shapely.ops import polygonize, unary_union
from shapely.prepared import prep

DATA = Path(__file__).resolve().parents[2] / "data"
OVERPASS = "https://overpass-api.de/api/interpreter"
BBOX = "(5.15,-4.25,5.60,-3.65)"  # Abidjan, Bingerville, Anyama, Songon et Grand-Bassam
ATTRIBUTION = "© les contributeurs d'OpenStreetMap, ODbL"

# Relations OSM des communes : les 10 communes d'Abidjan (niveau 8), Bingerville, Anyama, Songon, Grand-Bassam.
COMMUNES = [3308305, 3308306, 3308780, 3363950, 3377741, 3377820, 3377835, 3377873, 3377881, 3377895,
            19619220, 19619226, 19619214, 19449285]
RENAME = {"Le Plateau": "Plateau", "Commune de Grand-Bassam": "Grand-Bassam"}

ZONES_QUERY = (f"[out:json][timeout:120];(rel(id:{','.join(map(str, COMMUNES))});"
               f'rel["boundary"="administrative"]["admin_level"~"^(9|10)$"]{BBOX};);out geom;')

# Catégories retenues : clé OSM -> {valeur: (libellé, poids de notoriété de 0 à 1)}.
CATEGORIES = {
    "aeroway": {"aerodrome": ("Aéroport", 1.0)},
    "place": {"suburb": ("Quartier", 0.9), "quarter": ("Quartier", 0.8), "neighbourhood": ("Quartier", 0.7),
              "village": ("Village", 0.7), "hamlet": ("Lieu-dit", 0.5), "locality": ("Lieu-dit", 0.5)},
    "amenity": {"bus_station": ("Gare", 0.9), "ferry_terminal": ("Embarcadère", 0.8), "marketplace": ("Marché", 0.8),
                "university": ("Université", 0.8), "hospital": ("Hôpital", 0.8), "townhall": ("Mairie", 0.8),
                "college": ("École supérieure", 0.6), "school": ("École", 0.4), "clinic": ("Centre de santé", 0.5),
                "place_of_worship": ("Lieu de culte", 0.4), "police": ("Police", 0.5), "cinema": ("Cinéma", 0.6),
                "theatre": ("Salle de spectacle", 0.7), "arts_centre": ("Centre culturel", 0.6),
                "fuel": ("Station-service", 0.4), "bank": ("Banque", 0.3), "post_office": ("Poste", 0.5),
                "courthouse": ("Tribunal", 0.6), "library": ("Bibliothèque", 0.5),
                # Élargi en déc. 2026 : les gens donnent un maquis, une pharmacie ou une boîte de nuit comme repère.
                "taxi": ("Station de taxi", 0.6), "pharmacy": ("Pharmacie", 0.35), "restaurant": ("Restaurant", 0.3),
                "fast_food": ("Restauration rapide", 0.25), "cafe": ("Café", 0.25), "bar": ("Bar", 0.25),
                "nightclub": ("Boîte de nuit", 0.35), "events_venue": ("Salle des fêtes", 0.4),
                "community_centre": ("Centre communautaire", 0.4), "embassy": ("Ambassade", 0.5)},
    "shop": {"mall": ("Centre commercial", 0.8), "supermarket": ("Supermarché", 0.5),
             "department_store": ("Grand magasin", 0.5), "bakery": ("Boulangerie", 0.25)},
    "leisure": {"stadium": ("Stade", 0.8), "sports_centre": ("Complexe sportif", 0.5), "park": ("Parc", 0.5),
                "resort": ("Complexe hôtelier", 0.5), "beach_resort": ("Plage aménagée", 0.5),
                "water_park": ("Parc aquatique", 0.6), "marina": ("Port de plaisance", 0.5),
                "golf_course": ("Golf", 0.5)},
    "tourism": {"hotel": ("Hôtel", 0.4), "museum": ("Musée", 0.7), "attraction": ("Site", 0.6),
                "guest_house": ("Résidence", 0.3), "hostel": ("Auberge", 0.3), "motel": ("Motel", 0.3),
                "apartment": ("Résidence", 0.25), "zoo": ("Zoo", 0.7), "theme_park": ("Parc de loisirs", 0.7)},
    "natural": {"beach": ("Plage", 0.6)},
    "junction": {"roundabout": ("Rond-point", 0.6)},
    "office": {"government": ("Administration", 0.4)},
}
RELIGION = {"christian": "Église", "muslim": "Mosquée"}
OTHER_NAMES = ("short_name", "alt_name", "official_name", "old_name", "loc_name", "name:fr")


def pois_query():
    parts = []
    for key, values in CATEGORIES.items():
        kind = "node" if key == "place" else "nwr"
        parts.append(f'{kind}["name"]["{key}"~"^({"|".join(values)})$"]{BBOX};')
    return f"[out:json][timeout:180];({''.join(parts)});out center tags;"


def overpass(query):
    body = urllib.parse.urlencode({"data": query}).encode()
    for attempt in range(5):
        req = urllib.request.Request(OVERPASS, data=body, headers={"User-Agent": "babi-transit-data"})
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.load(r)
        except (OSError, ValueError) as e:  # serveur saturé : on réessaie en attendant de plus en plus
            if attempt == 4:
                raise CommandError(f"Overpass ne répond pas : {e}")
            time.sleep(15 * 2 ** attempt)


def build_zones(raw):
    features = []
    for e in raw["elements"]:
        t = e.get("tags", {})
        lines = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e.get("members", [])
                 if m["type"] == "way" and m.get("role") in ("outer", "") and len(m.get("geometry", [])) > 1]
        poly = unary_union(list(polygonize(unary_union(lines)))) if lines else None
        if poly is None or poly.is_empty or "name" not in t:
            continue
        commune = e["id"] in COMMUNES
        name = RENAME.get(t["name"], t["name"])
        if not commune:
            name = name.removeprefix("Quartier ").strip()
        geom = mapping(poly.simplify(0.0003, preserve_topology=True))
        features.append({"type": "Feature", "geometry": _round(geom),
                         "properties": {"nom": name, "type": "commune" if commune else "quartier",
                                        "niveau": int(t.get("admin_level", 8)), "osm": e["id"]}})
    features.sort(key=lambda f: (f["properties"]["type"], f["properties"]["nom"]))
    return {"type": "FeatureCollection", "attribution": ATTRIBUTION, "features": features}


def _round(geom):
    def rnd(c):
        return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 5), round(c[1], 5)]
    return {"type": geom["type"], "coordinates": rnd(geom["coordinates"])}


def build_pois(raw, zones):
    communes = [(f["properties"]["nom"], prep(shape(f["geometry"]))) for f in zones["features"]
                if f["properties"]["type"] == "commune"]
    quartiers = [(f["properties"]["nom"], prep(shape(f["geometry"]))) for f in zones["features"]
                 if f["properties"]["type"] == "quartier"]

    def where(lat, lon, polys):
        pt = Point(lon, lat)
        return next((name for name, poly in polys if poly.contains(pt)), None)

    pois, seen = [], {}
    for e in raw["elements"]:
        t = e.get("tags", {})
        lat, lon = (e["lat"], e["lon"]) if "lat" in e else (e["center"]["lat"], e["center"]["lon"])
        label = weight = None
        for key, values in CATEGORIES.items():
            if t.get(key) in values:
                label, weight = values[t[key]]
                break
        if label is None:
            continue
        if label == "Lieu de culte":
            label = RELIGION.get(t.get("religion"), label)
        name = t["name"].strip()
        # Même nom à moins de 200 m : le même lieu, saisi deux fois (nœud et bâtiment, par exemple).
        if any(abs(lat - y) < 0.0018 and abs(lon - x) < 0.0018 for y, x in seen.get(name.lower(), ())):
            continue
        seen.setdefault(name.lower(), []).append((lat, lon))
        alias = sorted({t[k].strip() for k in OTHER_NAMES if t.get(k) and t[k].strip() != name})
        pois.append({"id": f"{e['type'][0]}{e['id']}", "nom": name, "alias": alias, "categorie": label,
                     "poids": weight, "lat": round(lat, 6), "lon": round(lon, 6),
                     "commune": where(lat, lon, communes), "quartier": where(lat, lon, quartiers)})
    pois.sort(key=lambda p: p["id"])
    return {"attribution": ATTRIBUTION, "lieux": pois}


class Command(BaseCommand):
    help = "Construit transport/data/zones.geojson et pois.json à partir d'OpenStreetMap."

    def add_arguments(self, parser):
        parser.add_argument("--telecharger", action="store_true", help="Interroger l'API Overpass")
        parser.add_argument("--zones", help="Réponse Overpass déjà téléchargée pour les communes et quartiers")
        parser.add_argument("--pois", help="Réponse Overpass déjà téléchargée pour les points d'intérêt")

    def handle(self, *args, **opts):
        if opts["telecharger"]:
            raw_zones, raw_pois = overpass(ZONES_QUERY), overpass(pois_query())
        elif opts["zones"] and opts["pois"]:
            raw_zones = json.loads(Path(opts["zones"]).read_text(encoding="utf-8"))
            raw_pois = json.loads(Path(opts["pois"]).read_text(encoding="utf-8"))
        else:
            raise CommandError("--telecharger, ou --zones et --pois")
        zones = build_zones(raw_zones)
        pois = build_pois(raw_pois, zones)
        DATA.mkdir(exist_ok=True)
        (DATA / "zones.geojson").write_text(json.dumps(zones, ensure_ascii=False, separators=(",", ":")),
                                            encoding="utf-8")
        (DATA / "pois.json").write_text(json.dumps(pois, ensure_ascii=False, separators=(",", ":")),
                                        encoding="utf-8")
        n_communes = sum(f["properties"]["type"] == "commune" for f in zones["features"])
        self.stdout.write(f"{n_communes} communes, {len(zones['features']) - n_communes} quartiers, "
                          f"{len(pois['lieux'])} points d'intérêt")
