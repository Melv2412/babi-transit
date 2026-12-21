"""Moteur d'itinéraire (cahier F3 et §8.1) : RAPTOR, un tour par montée dans un véhicule.

Indépendant de la base : `Network` reçoit des arrêts et des « motifs » (un sens d'une ligne, arrêts dans l'ordre
avec le temps depuis le départ). `routing.loader` les construit depuis une version du jeu de données.

Choix hérités du prototype (spike/routing.py), tous des hypothèses du cahier :
- l'intervalle du GTFS est ignoré ; l'attente vient d'une table par tranche horaire et par sens (RG06, H18) ;
- le temps en véhicule du GTFS est multiplié par un facteur par tranche de l'heure de montée et par sens, tiré du
  même témoignage (H14), en attendant les durées signalées (F8) ;
- les tables du témoignage (attente, durée, heures de service) ne valent que pour les lignes du corridor
  (`Pattern.temoignage`) ; ailleurs : pas d'information ;
- la dernière étape peut être une course en woro-woro intercommunal, le taxi compteur (H15, H17) ; le trajet entier en
  taxi compteur est proposé à part (`Network.taxi`).
"""
import collections
import math
from dataclasses import dataclass, field

WALK_M_PER_S = 4.5 / 3.6
ACCESS_M = 800            # marche max au départ et à l'arrivée (F3, H2)
TRANSFER_M = 400          # marche max entre deux lignes (F3, H2)
MAX_TRANSFERS = 3         # (F3)
TRANSFER_PENALTY_S = 300  # sert à comparer les solutions, pas compté dans la durée (§8.1, H3)
MIN_RIDE_S = 180          # un trajet plus court suivi d'une correspondance n'a pas de sens
MAX_RESULTS = 3

WORO_RANGE_M = 1500       # distance max d'une course depuis l'arrêt où l'on descend (H17)
WORO_FIXED_S = 180        # trouver et négocier la course (H17)
WORO_SPEED_M_S = 20 / 3.6  # 20 km/h en ville (H17)

# Prix du taxi compteur (woro-woro intercommunal), négocié selon la distance (H15, H22). Points (km à vol d'oiseau,
# FCFA) tirés des estimations de l'usager (terrain-corridor.md) : Treichville -> Plateau 2 000, -> Cocody 3 000,
# -> Grand-Bassam 6 000 à 8 500. Au-delà du dernier point, même pente ; fourchette de ±20 %, de 500 à 10 000 FCFA.
TAXI_POINTS = [(0, 500), (1, 750), (2.7, 2000), (6, 3000), (15, 4500), (32, 7250)]
TAXI_MARGIN = 0.2
TAXI_MIN_FCFA, TAXI_MAX_FCFA = 500, 10000
TAXI_ROAD = 1.3  # distance par la route / à vol d'oiseau (Hypothèse)
# Yopougon -> Cocody coûte 6 000 à 8 500 pour 9,4 km, deux fois la courbe : baie du Banco, embouteillages. Un seul
# exemple (H22) : prix doublé quand une seule des deux extrémités est dans ce rectangle, qui approche Yopougon.
YOPOUGON = ((5.31, 5.40), (-4.13, -4.045))  # (lat min, lat max), (lon min, lon max)
TAXI_YOPOUGON = 2.0
# Grand-Bassam (commune hors du District d'Abidjan) : pas de taxi compteur, seulement des woro-woro 4 places
# qui restent dans la ville, 100 à 300 FCFA (terrain-corridor.md). Cadre approximatif de la ville (H23).
BASSAM = ((5.15, 5.27), (-3.83, -3.65))
WORO_BASSAM_FCFA = (100, 300)  # bornes : les prix réels sont 100, 200, 250 ou 300 (témoignage, décembre 2026)

# Prix d'une course en woro-woro dans Bassam, d'après les trajets payés par l'usager (Rosiers -> IRMA 250,
# -> City Dia 200, -> Mockeyville 250, -> Quartier France 300, -> Modeste 300, Rosiers -> Rosiers 100, IRMA ->
# Petit marché 200...). La distance seule ne l'explique pas : le prix dépend des quartiers. Quartiers d'OSM
# (nom, groupe, lat, lon) ; un point appartient au quartier le plus proche s'il en est à moins de BASSAM_QUARTIER_M.
BASSAM_QUARTIERS = [
    ("Rosiers 1", "Rosiers", 5.2142, -3.7780), ("Rosiers 2", "Rosiers", 5.2143, -3.7783),
    ("Rosiers 3", "Rosiers", 5.2151, -3.7833), ("Rosiers 4", "Rosiers", 5.2151, -3.7835),
    ("Rosiers 6", "Rosiers", 5.2153, -3.7730), ("Rosier", "Rosiers", 5.2145, -3.7804),
    ("City Dia", "City Dia", 5.2109, -3.7653), ("Mockeyville", "Mockeyville", 5.2165, -3.7614),
    ("Mockeyville extension", "Mockeyville extension", 5.2226, -3.7742),
    ("Azuretti", "Azuretti", 5.2035, -3.7794), ("Vitré Un", "Vitré Un", 5.2420, -3.7714),
    # Vieille ville, après le pont, et Moossou : 300 depuis Rosiers (bordure de Moossou à 250 : 300 par prudence).
    ("Quartier France", "Quartier France", 5.1965, -3.7368), ("Petit Paris", "Petit Paris", 5.2000, -3.7338),
    ("Quartier Phare", "Quartier Phare", 5.2078, -3.7334), ("Moossou", "Moossou", 5.2262, -3.7220),
    ("Ekressinville", "Ekressinville", 5.2242, -3.6855), ("Mondoukou", "Mondoukou", 5.1869, -3.6808),
    # Modeste et les cités autour, côté Abidjan : 300 depuis Rosiers.
    ("Modeste", "Modeste", 5.2227, -3.8258), ("Gbamblé", "Gbamblé", 5.2162, -3.8260),
    ("Cité Italia", "Cité Italia", 5.2224, -3.8196), ("Cité Italia 2", "Cité Italia 2", 5.2238, -3.8260),
    ("Résidences Océanes", "Résidences Océanes", 5.2279, -3.8297),
    ("Résidences Azur", "Résidences Azur", 5.2239, -3.8233), ("Cité Rive 2", "Cité Rive 2", 5.2221, -3.8166),
    ("Cité Mouroufié", "Cité Mouroufié", 5.2264, -3.8161), ("Cité Sidi", "Cité Sidi", 5.2205, -3.8126),
    ("Cité Baobab", "Cité Baobab", 5.2224, -3.8124), ("Villas Palmera", "Villas Palmera", 5.2234, -3.8109),
    ("Cité Venise", "Cité Venise", 5.2445, -3.8275), ("Cité La Paix", "Cité La Paix", 5.2484, -3.8265),
]
BASSAM_QUARTIER_M = 600
BASSAM_LOIN = {"Quartier France", "Petit Paris", "Quartier Phare", "Moossou", "Ekressinville", "Mondoukou",
               "Modeste", "Gbamblé", "Cité Italia", "Cité Italia 2", "Résidences Océanes", "Résidences Azur",
               "Cité Rive 2", "Cité Mouroufié", "Cité Sidi", "Cité Baobab", "Villas Palmera", "Cité Venise",
               "Cité La Paix"}
BASSAM_LOIN_M = 3000    # 300 vers ces quartiers depuis plus loin que ça ; IRMA -> Quartier France (1,8 km) : 250
BASSAM_PROCHE_M = 1500  # au plus : 200 (IRMA -> Petit marché, 1,0 km) ; au-delà, 250 (Rosiers -> IRMA, 4,3 km)
# Paires connues qui contredisent la distance : Rosiers 6 -> Mockeyville fait 1,2 km mais coûte 250.
BASSAM_PAIRES = {frozenset(("Rosiers", "City Dia")): 200, frozenset(("Rosiers", "Mockeyville")): 250}
WALK_ALONE_M = 1500  # à vol d'oiseau : au-delà (≈ 2 km et 26 min par la route), on ne propose plus d'y aller à pied (H24)

# Attente (min, max) en minutes avant d'avoir une place, par tranche horaire (RG06) et par sens.
# Un seul témoignage, sur le corridor Grand-Bassam <-> Treichville (H18). None = pas d'information.
SLOTS = [(4, 6), (6, 12), (12, 16), (16, 20), (20, 22), (22, 24), (0, 4)]
WAIT_TABLE = {
    "ouest": [(5, 10), (10, 60), (5, 30), (10, 30), (5, 60), (60, 120), (120, 120)],  # vers Abidjan
    "est": [(2, 60), (2, 60), None, (60, 120), None, (5, 30), (120, 120)],           # vers Grand-Bassam
}
WAIT_UNKNOWN_MIN = 15     # sans information : valeur arbitraire, signalée comme telle

# Heures de service (début, fin) en heures, par type de véhicule et par sens. Hors de ces heures, le véhicule
# n'est pas proposé. Gbakas du corridor : vers Abidjan, « aucun ou très rares » de 22 h à 4 h ; vers Grand-Bassam,
# jusqu'à minuit (terrain-corridor.md, H21). Type absent : pas d'information, proposé à toute heure.
SERVICE_HOURS = {
    "gbaka": {"ouest": (4.5, 22), "est": (5, 24)},
}


def in_service(vehicule, clock_s, heading):
    hours = SERVICE_HOURS.get(vehicule, {}).get(heading) if heading else None
    if hours is None:
        return True
    hour = (clock_s % 86400) / 3600
    return hours[0] <= hour < hours[1]

# Durée en véhicule : facteur (min, max) appliqué au temps du GTFS, par tranche horaire et par sens. Le facteur
# vaut pour la partie du trajet roulée dans la tranche (ride_s), pas pour tout le trajet selon l'heure de montée.
# Même témoignage (Docs/terrain-corridor.md). Repère : Rosiers -> Grand Feu = 33 min dans le GTFS.
# max None = « au moins ». Tranche absente = pas d'information : temps du GTFS, signalé comme tel.
FREE = (1.0, 1.4)         # route libre : GTFS (33 min) à « environ 45 min sans embouteillage » (≈ 1,36)
DURATION_TABLE = {
    "ouest": [  # vers Abidjan (Bassam -> Treichville)
        (4.5, 5.5, FREE),              # 4 h 30 à 5 h 30 : route libre
        (5.75, 11.5, (3.6, None)),     # départ dès 5 h 45 : au moins 2 h ; 8 h 40 -> 11 h 45 ; bouchons jusqu'à 11 h 30
        (12, 16, FREE),                # route libre
        # 17 h à 19 h : « lente », sans chiffre -> pas d'information
        (20, 22, FREE),
        (22, 24, FREE), (0, 4.5, FREE),  # route libre, véhicules rares
    ],
    "est": [  # vers Grand-Bassam (Treichville -> Bassam)
        (5, 12, FREE),                 # route libre
        (12, 14, (2.7, None)),         # au moins 1 h 30 de trajet
        (14, 16, FREE),                # circulation correcte
        (16, 21, (3.6, None)),         # au moins 2 h de route
        (22, 24, FREE),                # route libre
    ],
}


def distance_m(a, b):
    """Distance à vol d'oiseau en mètres entre deux (lat, lon) ; précise à mieux que 1 % sous 20 km."""
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.hypot(x, math.radians(b[0] - a[0]))


def walk_s(meters):
    return round(meters / WALK_M_PER_S)


def woro_s(meters):
    return round(WORO_FIXED_S + meters / WORO_SPEED_M_S)


def in_yopougon(pos):
    (lat0, lat1), (lon0, lon1) = YOPOUGON
    return lat0 <= pos[0] <= lat1 and lon0 <= pos[1] <= lon1


def in_bassam(pos):
    (lat0, lat1), (lon0, lon1) = BASSAM
    return lat0 <= pos[0] <= lat1 and lon0 <= pos[1] <= lon1


def bassam_group(pos):
    """Groupe du quartier de Bassam le plus proche de `pos`, ou None s'il est à plus de BASSAM_QUARTIER_M."""
    d, group = min((distance_m(pos, (lat, lon)), g) for _, g, lat, lon in BASSAM_QUARTIERS)
    return group if d <= BASSAM_QUARTIER_M else None


def bassam_price(a, b):
    """Prix en FCFA d'une course en woro-woro de `a` à `b` dans Bassam : 100, 200, 250 ou 300."""
    ga, gb = bassam_group(a), bassam_group(b)
    if ga and ga == gb:
        return 100
    if ga and gb and frozenset((ga, gb)) in BASSAM_PAIRES:
        return BASSAM_PAIRES[frozenset((ga, gb))]
    d = distance_m(a, b)
    if (ga in BASSAM_LOIN or gb in BASSAM_LOIN) and d > BASSAM_LOIN_M:
        return 300
    return 200 if d <= BASSAM_PROCHE_M else 250


def course(a, b, meters):
    """Une course de `a` à `b` (lat, lon) sur `meters` par la route : woro-woro dans Bassam, taxi compteur
    ailleurs ; None au départ de Bassam vers l'extérieur (pas de taxi compteur à Bassam)."""
    if in_bassam(a):
        if not in_bassam(b):
            return None
        price = bassam_price(a, b)
        return {"vehicule": "woro_bassam", "distance_m": round(meters), "duree_s": woro_s(meters), "estimee": True,
                "prix_fcfa": [price, price], "prix_a_negocier": False}
    return {"vehicule": "woro_woro_intercommunal", "distance_m": round(meters), "duree_s": woro_s(meters),
            "estimee": True, "prix_fcfa": list(taxi_price(a, b)), "prix_a_negocier": True}


def taxi_price(a, b):
    """Fourchette (min, max) en FCFA d'un taxi compteur de `a` à `b` (lat, lon), arrondie à 100 FCFA."""
    km = distance_m(a, b) / 1000
    (x0, y0), (x1, y1) = next(((p, q) for p, q in zip(TAXI_POINTS, TAXI_POINTS[1:]) if km <= q[0]),
                              TAXI_POINTS[-2:])
    central = y0 + (km - x0) * (y1 - y0) / (x1 - x0)
    if in_yopougon(a) != in_yopougon(b):
        central *= TAXI_YOPOUGON
    low = min(TAXI_MAX_FCFA, max(TAXI_MIN_FCFA, round(central * (1 - TAXI_MARGIN), -2)))
    high = min(TAXI_MAX_FCFA, max(low, round(central * (1 + TAXI_MARGIN), -2)))
    return int(low), int(high)


def wait_range(clock_s, heading):
    """Fourchette d'attente (min, max) en minutes à l'heure donnée, ou None sans information."""
    if heading is None:
        return None
    hour = (clock_s // 3600) % 24
    for index, (start, end) in enumerate(SLOTS):
        if start <= hour < end:
            return WAIT_TABLE[heading][index]
    return None


def wait_s(clock_s, heading):
    rng = wait_range(clock_s, heading)
    return WAIT_UNKNOWN_MIN * 60 if rng is None else (rng[0] + rng[1]) * 30  # milieu, en secondes


class Calibration:
    """Temps signalés par les contributeurs et confirmés (3 contributeurs, 60 jours), lus par le moteur à la place
    de la table du témoignage. `waits[(ligne_id, direction)][tranche]` = (p25, médiane, p75) en minutes ;
    `factors[(ligne_id, direction)][tranche]` = (p25, médiane, p75) sur le temps du GTFS. `tranche` = indice dans SLOTS.
    `sans_temoignage` : on ignore les tables du témoignage (attente, durée, heures de service), qui décrivent les jours
    de semaine ; le week-end, sans signalement confirmé, il reste le temps du GTFS et une attente arbitraire."""

    def __init__(self, waits=None, factors=None, sans_temoignage=False):
        self.waits = waits or {}
        self.factors = factors or {}
        self.sans_temoignage = sans_temoignage

    @staticmethod
    def slot(clock_s):
        hour = (clock_s // 3600) % 24
        return next(i for i, (start, end) in enumerate(SLOTS) if start <= hour < end)

    def wait(self, pattern, clock_s):
        """(p25, médiane, p75) en minutes, ou None si cette tranche n'est pas confirmée pour ce sens."""
        return self.waits.get((pattern.ligne_id, pattern.direction), {}).get(self.slot(clock_s))

    def factor_table(self, pattern):
        """{tranche: (p25, médiane, p75)} des facteurs de durée confirmés pour ce sens, ou None."""
        return self.factors.get((pattern.ligne_id, pattern.direction)) or None


def duration_range(clock_s, heading):
    """Facteur (min, max) sur le temps du GTFS pour une montée à cette heure, ou None sans information."""
    if heading is None:
        return None
    hour = (clock_s % 86400) / 3600
    for start, end, rng in DURATION_TABLE[heading]:
        if start <= hour < end:
            return rng
    return None


def _hhmm(hours):
    return f"{int(hours) % 24:02d}:{round(hours % 1 * 60):02d}"


def slot_tables(heading, gtfs_s):
    """Attente et durée par tranche horaire pour un sens (page de ligne, F5). `gtfs_s` : durée du trajet complet."""
    waits = [{"de": _hhmm(start), "a": _hhmm(end), "fourchette_min": list(rng) if rng else None}
             for (start, end), rng in zip(SLOTS, WAIT_TABLE[heading])]
    durations = [{"de": _hhmm(start), "a": _hhmm(end),
                  "fourchette_min": [round(lo * gtfs_s / 60), None if hi is None else round(hi * gtfs_s / 60)]}
                 for start, end, (lo, hi) in sorted(DURATION_TABLE[heading])]
    return {"attentes": waits, "durees": durations, "duree_gtfs_min": round(gtfs_s / 60)}


def duration_factor(clock_s, heading, signaled=None):
    """Facteur retenu pour le calcul : la médiane des signalements confirmés de la tranche s'il y en a, sinon le
    milieu de la fourchette du témoignage (la borne basse si elle est seule), sinon 1."""
    if signaled:
        found = signaled.get(Calibration.slot(clock_s))
        if found:
            return found[1]
    rng = duration_range(clock_s, heading)
    if rng is None:
        return 1.0
    return rng[0] if rng[1] is None else (rng[0] + rng[1]) / 2


def _next_boundary(clock_s, heading, signaled=None):
    """Heure (en secondes, après `clock_s`) du prochain changement de tranche (DURATION_TABLE, et SLOTS si des
    durées signalées s'appliquent)."""
    day = clock_s // 86400 * 86400
    hours = {h for start, end, _ in DURATION_TABLE[heading] for h in (start, end)} if heading else set()
    if signaled:
        hours |= {h for slot in SLOTS for h in slot}
    bounds = sorted({round(h * 3600) for h in hours} | {86400})
    return next(day + b for b in bounds if day + b > clock_s)


def ride_s(leaving_s, gtfs_s, heading, factor=duration_factor, signaled=None):
    """Durée en véhicule pour `gtfs_s` secondes de GTFS en partant à `leaving_s`. Chaque morceau du trajet prend
    le facteur de l'heure à laquelle on le roule : un gbaka pris à 13 h 30 roule au pas jusqu'à 14 h puis
    normalement. Ainsi partir plus tard n'arrive jamais plus tôt, et descendre puis remonter ne fait rien gagner.
    `factor(heure, sens)` donne le facteur ; il peut rendre None (« au moins ») : la durée est alors None."""
    if (heading is None and not signaled) or gtfs_s <= 0:
        return gtfs_s
    clock, left = leaving_s, float(gtfs_s)
    while True:
        f = factor(clock, heading, signaled)
        if f is None:
            return None
        end = _next_boundary(clock, heading, signaled)
        if left * f <= end - clock:
            return round(clock + left * f - leaving_s)
        left -= (end - clock) / f
        clock = end


def ride_range(leaving_s, gtfs_s, heading, signaled=None):
    """Fourchette (min, max) en secondes du même trajet, max None si une tranche traversée dit « au moins » ;
    None si aucune tranche traversée n'a d'information (temps du GTFS). Une tranche signalée donne ses quartiles."""
    if heading is None and not signaled:
        return None
    duration = ride_s(leaving_s, gtfs_s, heading, signaled=signaled)
    if duration is None:
        end = leaving_s + 86400  # « au moins » : on parcourt jusqu'à la fin de la journée
    else:
        end = leaving_s + duration
    informed, clock = False, leaving_s
    while clock < end:
        informed = (informed or (heading is not None and duration_range(clock, heading) is not None)
                    or bool(signaled and signaled.get(Calibration.slot(clock))))
        clock = _next_boundary(clock, heading, signaled)
    if not informed:
        return None

    def bound(which):
        def pick(clock, heading, signaled=None):
            found = signaled.get(Calibration.slot(clock)) if signaled else None
            if found:
                return found[0] if which == 0 else found[2]
            rng = duration_range(clock, heading) if heading else None
            return 1.0 if rng is None else rng[which]
        return pick
    return (ride_s(leaving_s, gtfs_s, heading, bound(0), signaled),
            ride_s(leaving_s, gtfs_s, heading, bound(1), signaled))


@dataclass
class Stop:
    id: int
    nom: str
    lat: float
    lon: float
    slug: str = ""  # slug du lieu (page /arret/<slug>)

    @property
    def pos(self):
        return (self.lat, self.lon)


@dataclass
class Pattern:
    """Un sens d'une ligne : arrêts dans l'ordre et temps depuis le départ, en secondes."""
    ligne_id: int
    ligne: str
    vehicule: str
    direction: str
    stops: list
    times: list
    index_of: dict = field(default_factory=dict)
    slug: str = ""  # slug de la ligne (page /ligne/<slug>)
    temoignage: bool = True  # ligne couverte par le témoignage du corridor (transport.corridor)

    def __post_init__(self):
        for n, s in enumerate(self.stops):
            self.index_of.setdefault(s, n)


class Network:
    def __init__(self, stops, patterns):
        self.stops = {s.id: s for s in stops}
        self.patterns = patterns
        self.serving = collections.defaultdict(set)
        for p, pattern in enumerate(patterns):
            for s in pattern.stops:
                self.serving[s].add(p)
        # Grille d'environ 440 m pour ne pas comparer tous les arrêts deux à deux.
        self.grid = collections.defaultdict(list)
        for s in self.stops.values():
            self.grid[self._cell(s.pos)].append(s.id)
        self.walks = {s.id: self.near(s.pos, TRANSFER_M) for s in self.stops.values()}

    @staticmethod
    def _cell(pos):
        return (int(pos[0] / 0.004), int(pos[1] / 0.004))

    def near(self, pos, radius):
        """[(arrêt, mètres)] à moins de `radius` mètres de `pos`."""
        reach = int(radius / 440) + 1
        cx, cy = self._cell(pos)
        found = []
        for i in range(cx - reach, cx + reach + 1):
            for j in range(cy - reach, cy + reach + 1):
                for s in self.grid.get((i, j), ()):
                    d = distance_m(pos, self.stops[s].pos)
                    if d <= radius:
                        found.append((s, d))
        return found

    def heading(self, pattern, index):
        """Sens du véhicule à partir de cet arrêt : vers l'ouest (Abidjan) ou vers l'est (Grand-Bassam), None hors
        du corridor. Approximation propre au corridor : on compare la longitude du terminus à celle de l'arrêt."""
        if not pattern.temoignage:
            return None
        here, end = self.stops[pattern.stops[index]], self.stops[pattern.stops[-1]]
        return "ouest" if end.lon < here.lon else "est"

    def route(self, origin, destination, depart_s, calibration=None):
        """Jusqu'à 3 itinéraires de `origin` à `destination` (lat, lon), départ à `depart_s` (secondes depuis minuit)."""
        egress = {s: d for s, d in self.near(destination, ACCESS_M)}
        best_ride, best_ready = {}, {}
        ready = [{}]  # ready[k][arrêt] = (heure où l'on peut monter, origine)
        rides = [{}]  # rides[k][arrêt] = (heure d'arrivée, motif, index montée, index descente, montée)
        for s, d in self.near(origin, ACCESS_M):
            ready[0][s] = (depart_s + walk_s(d), ("depart", d))
            best_ready[s] = ready[0][s][0]
        marked = set(ready[0])
        found, with_woro = [], []

        for k in range(1, MAX_TRANSFERS + 2):
            previous, current, ridden = ready[k - 1], {}, {}
            queue = {}
            for s in marked:
                for p in self.serving[s]:
                    i = self.patterns[p].index_of[s]
                    queue[p] = min(i, queue.get(p, i))
            for p, first in queue.items():
                pattern = self.patterns[p]
                signaled = calibration.factor_table(pattern) if calibration else None
                board = None  # (heure de départ de l'arrêt de montée, index de montée, sens)
                for i in range(first, len(pattern.stops)):
                    s = pattern.stops[i]
                    here = None
                    if board is not None:
                        here = board[0] + ride_s(board[0], pattern.times[i] - pattern.times[board[1]], board[2],
                                                 signaled=signaled)
                        if here < best_ride.get(s, math.inf):
                            best_ride[s] = here
                            ridden[s] = (here, p, board[1], i, board)
                    if s in marked and s in previous:
                        at = previous[s][0]
                        heading = None if calibration and calibration.sans_temoignage else self.heading(pattern, i)
                        signaled_wait = calibration.wait(pattern, at) if calibration else None
                        leaving = at + (round(signaled_wait[1] * 60) if signaled_wait else wait_s(at, heading))
                        if not in_service(pattern.vehicule, leaving, heading):
                            continue
                        if board is None or leaving < here:
                            board = (leaving, i, heading)

            for s, ride in ridden.items():
                for other, d in [(s, 0.0)] + [w for w in self.walks[s] if w[0] != s]:
                    t = ride[0] + walk_s(d)
                    if t < best_ready.get(other, math.inf):
                        best_ready[other] = t
                        current[other] = (t, ("correspondance" if other != s else "meme_arret", s, d))
            rides.append(ridden)
            ready.append(current)
            marked = set(current)

            ends = [(ride[0] + walk_s(egress[s]), s) for s, ride in ridden.items() if s in egress]
            if ends:
                arrival, stop = min(ends)
                penalized = arrival + TRANSFER_PENALTY_S * (k - 1)
                if all(penalized < other[0] for other in found):
                    steps = self._steps(ready, rides, k, stop, calibration)
                    steps.append(self._walk(self.stops[stop], None, egress[stop]))
                    found.append((penalized, arrival - depart_s, k - 1, steps))
            # Variante : finir en woro-woro quand la destination est trop loin à pied de l'arrêt (cahier §8.1).
            far = []
            for s, ride in ridden.items():
                d = distance_m(self.stops[s].pos, destination)
                if ACCESS_M < d <= WORO_RANGE_M and course(self.stops[s].pos, destination, d) is not None:
                    far.append((ride[0] + woro_s(d), s, d))
            if far:
                arrival, stop, d = min(far)
                steps = self._steps(ready, rides, k, stop, calibration) + [self._woro(self.stops[stop], d, destination)]
                with_woro.append((arrival - depart_s, k - 1, steps))
            if not marked:
                break

        results = [(duration, transfers, steps) for _, duration, transfers, steps in sorted(found, key=lambda f: f[0])]
        # Une seule variante en woro-woro, et seulement si elle apporte quelque chose :
        # plus rapide que la meilleure option sans course, ou avec moins de correspondances.
        if with_woro:
            best = min(with_woro, key=lambda r: (r[0], r[1]))
            if not results or best[0] < min(r[0] for r in results) or best[1] < min(r[1] for r in results):
                results.append(best)
        sensible = [r for r in results if not has_hop(r[2])]
        chosen = sorted(sensible or results, key=lambda r: (r[0], r[1]))[:MAX_RESULTS]
        return [self._itinerary(depart_s, duration, transfers, steps) for duration, transfers, steps in chosen]

    def _steps(self, ready, rides, k, stop, calibration=None):
        steps = []
        while True:
            arrival, p, i, j, (leaving, _, _) = rides[k][stop]
            pattern = self.patterns[p]
            board_stop = self.stops[pattern.stops[i]]
            heading = None if calibration and calibration.sans_temoignage else self.heading(pattern, i)
            signaled = calibration.factor_table(pattern) if calibration else None
            rng = ride_range(leaving, pattern.times[j] - pattern.times[i], heading, signaled)
            from_reports = bool(signaled and any(signaled.get(Calibration.slot(c)) for c in
                                                 (leaving, arrival - 1)))
            steps.append({
                "type": "vehicule", "vehicule": pattern.vehicule, "ligne_id": pattern.ligne_id,
                "ligne": pattern.ligne, "ligne_slug": pattern.slug, "direction": pattern.direction,
                "montee": self._stop(board_stop), "descente": self._stop(self.stops[stop]),
                "arrets": [self._stop(self.stops[s]) for s in pattern.stops[i:j + 1]],
                "duree_s": arrival - leaving, "estimee": True,
                # « temoignage » : table par tranche et par sens (DURATION_TABLE), dès qu'une des tranches
                # traversées est renseignée ; « gtfs » : aucune ne l'est, temps du GTFS, fixe à toute heure.
                "duree_source": "signalements" if rng and from_reports else "temoignage" if rng else "gtfs",
                "fourchette_duree_min": [round(rng[0] / 60), None if rng[1] is None else round(rng[1] / 60)]
                if rng else None,
            })
            k -= 1
            at, source = ready[k][board_stop.id]
            signaled_wait = calibration.wait(pattern, at) if calibration else None
            rng = ([round(signaled_wait[0]), round(signaled_wait[2])] if signaled_wait
                   else wait_range(at, heading))
            steps.append({"type": "attente", "arret": self._stop(board_stop), "duree_s": leaving - at,
                          "fourchette_min": list(rng) if rng else None, "estimee": True,
                          "source": "signalements" if signaled_wait else "temoignage" if rng else "inconnu"})
            if source[0] == "depart":
                steps.append(self._walk(None, board_stop, source[1]))
                break
            kind, stop, d = source
            if kind == "correspondance":
                steps.append(self._walk(self.stops[stop], board_stop, d))
        return steps[::-1]

    @staticmethod
    def _stop(s):
        return {"id": s.id, "slug": s.slug, "nom": s.nom, "lat": s.lat, "lon": s.lon}

    def _walk(self, frm, to, meters):
        return {"type": "marche", "de": self._stop(frm) if frm else None, "vers": self._stop(to) if to else None,
                "distance_m": round(meters), "duree_s": walk_s(meters)}

    def _woro(self, frm, meters, destination):
        return {"type": "course", "de": self._stop(frm), "vers": None, **course(frm.pos, destination, meters)}

    @staticmethod
    def taxi(origin, destination):
        """Le trajet entier en course (taxi compteur, ou woro-woro dans Bassam), ou None si c'est tout près
        ou s'il n'y en a pas au départ (H22, H23)."""
        d = distance_m(origin, destination)
        if d <= ACCESS_M:
            return None
        return course(origin, destination, d * TAXI_ROAD)

    @staticmethod
    def walk(origin, destination):
        """Le trajet entier à pied, s'il n'est pas trop long (H24)."""
        d = distance_m(origin, destination)
        if d > WALK_ALONE_M:
            return None
        return {"distance_m": round(d * TAXI_ROAD), "duree_s": walk_s(d * TAXI_ROAD)}

    @staticmethod
    def _itinerary(depart_s, duration, transfers, steps):
        def clock(s):
            return f"{(s // 3600) % 24:02d}:{(s % 3600) // 60:02d}"
        return {
            "duree_s": duration, "depart": clock(depart_s), "arrivee": clock(depart_s + duration),
            "correspondances": transfers, "avec_course": any(s["type"] == "course" for s in steps),
            "attente_sans_information": any(s["type"] == "attente" and s["fourchette_min"] is None for s in steps),
            "duree_trajet_sans_information": any(s.get("duree_source") == "gtfs" for s in steps),
            "etapes": [s for s in steps if not (s["type"] == "marche" and s["distance_m"] == 0)],
        }

    @classmethod
    def direct_course(cls, depart_s, course_option):
        """L'itinéraire « tout le trajet en course » (woro-woro dans Bassam), prix compris, à classer avec les autres."""
        it = cls._itinerary(depart_s, course_option["duree_s"], 0,
                            [{"type": "course", "de": None, "vers": None, **course_option}])
        low, high = course_option["prix_fcfa"]
        it["prix_total_fcfa"] = low if low == high else None
        it["prix_a_partir_de"] = False
        it["prix_indicatif_fcfa"] = None if low == high else [low, high]
        return it

    @staticmethod
    def rank_direct(results, direct):
        """Classe la course de bout en bout parmi les itinéraires, par durée ; écarte ceux qui finissent déjà
        par une course et ne vont pas plus vite (gbaka puis woro-woro quand le woro-woro direct suffit)."""
        kept = [r for r in results if not (r["avec_course"] and r["duree_s"] >= direct["duree_s"])]
        return sorted(kept + [direct], key=lambda r: r["duree_s"])[:MAX_RESULTS]


def has_hop(steps):
    """Vrai si un trajet en véhicule de moins de MIN_RIDE_S est suivi d'un autre véhicule : on attendrait
    une place pour gagner quelques centaines de mètres."""
    rides = [s for s in steps if s["type"] == "vehicule"]
    return any(r["duree_s"] < MIN_RIDE_S for r in rides[:-1]) or (len(rides) > 1 and rides[-1]["duree_s"] < MIN_RIDE_S)
