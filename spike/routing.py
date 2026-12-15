"""Spike du moteur d'itinéraire (cahier des charges, F3 et §8.1). Sans dépendance.

Usage :
    python routing.py <dossier GTFS> --de "Nom d'arrêt" --a "Nom d'arrêt" [--heure 08:00]
Algorithme : RAPTOR (un tour par montée). L'intervalle du GTFS est ignoré : l'attente vient d'une table
par tranche horaire et par sens (RG06, terrain-corridor.md). Les lignes de woro-woro communal du GTFS
(agences « Woro-woro de … ») sont exclues : un woro communal est une course, pas une ligne.
"""
import argparse, collections, csv, math, os, sys, time, unicodedata

WALK_M_PER_S = 4.5 / 3.6
WORO_RANGE_M = 1500     # distance max d'une course en woro-woro depuis l'arrêt où l'on descend (Hypothèse)
WORO_FIXED_SECS = 180   # trouver et négocier une course (Hypothèse, aucune donnée, H17)
WORO_SPEED_M_S = 20 / 3.6  # vitesse moyenne d'une course en ville, 20 km/h (Hypothèse, H17)


def woro_secs(meters):
    return round(WORO_FIXED_SECS + meters / WORO_SPEED_M_S)
ACCESS_M = 800          # marche max au départ et à l'arrivée (F3)
TRANSFER_M = 400        # marche max entre deux lignes (F3)
MAX_TRANSFERS = 3       # (F3)
TRANSFER_PENALTY_S = 300  # (§8.1) sert à comparer les solutions, pas compté dans la durée


# Attente (min, max) avant d'avoir une place, par tranche horaire (RG06) et par sens.
# Source : un témoignage (corridor Grand-Bassam <-> Treichville), Hypothèse H18. None = pas d'information.
# "vers_abidjan" : le véhicule roule vers l'ouest (Bassam -> Treichville) ; "vers_bassam" : vers l'est.
SLOTS = [(4, 6), (6, 12), (12, 16), (16, 20), (20, 22), (22, 24), (0, 4)]
WAIT_MIN = {
    "vers_abidjan": [(5, 10), (10, 60), (5, 30), (10, 30), (5, 60), (60, 120), (120, 120)],
    "vers_bassam": [(2, 60), (2, 60), None, (60, 120), None, (5, 30), (120, 120)],
}
# (ligne, arrêt) : arrêts que le GTFS n'indique que dans un sens alors que le gbaka fait un seul trajet.
GTFS_FIXES = [("gbaka : Treichville Gare de Bassam ↔ Grand-Bassam", "Les Rosiers")]
WAIT_UNKNOWN_MIN = 15  # sans information : valeur arbitraire, signalée comme telle
UNKNOWN_SLOT = False   # mis à True si une attente par défaut a servi (affiché par describe)


def slot_wait_seconds(hour_seconds, direction):
    """Milieu de la fourchette d'attente de la tranche de l'heure donnée ; (secondes, connu ?)."""
    global UNKNOWN_SLOT
    hour = (hour_seconds // 3600) % 24
    for index, (start, end) in enumerate(SLOTS):
        if start <= hour < end:
            rng = WAIT_MIN[direction][index]
            if rng is None:
                UNKNOWN_SLOT = True
                return WAIT_UNKNOWN_MIN * 60
            return (rng[0] + rng[1]) * 30  # (min+max)/2 en minutes, converti en secondes
    return WAIT_UNKNOWN_MIN * 60


def seconds(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def distance(a, b):
    """Distance à vol d'oiseau en mètres entre deux (lat, lon)."""
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.hypot(x, math.radians(b[0] - a[0]))


def normalize(text):
    text = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).replace("-", " ").split())


class Network:
    def __init__(self, folder):
        def load(name):
            with open(os.path.join(folder, name), encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))

        self.names, self.pos = {}, {}
        for s in load("stops.txt"):
            self.names[s["stop_id"]] = s["stop_name"]
            self.pos[s["stop_id"]] = (float(s["stop_lat"]), float(s["stop_lon"]))
        route_rows = load("routes.txt")
        routes = {r["route_id"]: r["route_long_name"] for r in route_rows}
        # Woro-woro communal : exclus du calcul (course, pas ligne). « Banalisé » = voiture 6 places, conservé.
        excluded = {r["route_id"] for r in route_rows
                    if r["agency_id"].startswith("Woro-woro de ")}

        times = collections.defaultdict(list)
        for x in load("stop_times.txt"):
            times[x["trip_id"]].append((int(x["stop_sequence"]), x["stop_id"],
                                        seconds(x["arrival_time"]), seconds(x["departure_time"])))
        windows = collections.defaultdict(list)
        for f in load("frequencies.txt"):
            windows[f["trip_id"]].append((seconds(f["start_time"]), seconds(f["end_time"]), int(f["headway_secs"])))

        # Un "motif" par trajet : arrêts dans l'ordre, temps d'arrivée et de départ relatifs.
        self.patterns, self.serving = [], collections.defaultdict(set)
        for t in load("trips.txt"):
            if t["route_id"] in excluded:
                continue
            seq = sorted(times[t["trip_id"]])
            origin = seq[0][3]
            index = len(self.patterns)
            self.patterns.append({
                "route": routes[t["route_id"]], "headsign": t["trip_headsign"],
                "stops": [s for _, s, _, _ in seq],
                "arr": [a - origin for _, _, a, _ in seq],
                "dep": [d - origin for _, _, _, d in seq],
                "windows": windows[t["trip_id"]],
            })
            for _, s, _, _ in seq:
                self.serving[s].add(index)

        # Corrections du GTFS, explicites : un arrêt desservi dans un sens et absent de l'autre.
        self.patched = []
        for route, stop_name in GTFS_FIXES:
            self.add_missing_stop(route, stop_name)
        self.serving = collections.defaultdict(set)
        for index, pattern in enumerate(self.patterns):
            for stop in pattern["stops"]:
                self.serving[stop].add(index)

        # Arcs de marche : grille pour éviter de comparer tous les arrêts deux à deux.
        cell = lambda p: (int(p[0] / 0.004), int(p[1] / 0.004))  # ~440 m
        grid = collections.defaultdict(list)
        for s, p in self.pos.items():
            grid[cell(p)].append(s)
        self.cell, self.grid = cell, grid
        self.walks = {s: self.near(p, TRANSFER_M) for s, p in self.pos.items()}

    def add_missing_stop(self, route, stop_name):
        """Recopie `stop_name` dans le sens où le GTFS l'omet, juste après le terminus de départ.
        Durée = celle du sens où l'arrêt existe, entre cet arrêt et le terminus (trajet supposé symétrique)."""
        own = [p for p in self.patterns if p["route"] == route]
        with_stop = [p for p in own if any(self.names[s] == stop_name for s in p["stops"])]
        without = [p for p in own if all(self.names[s] != stop_name for s in p["stops"])]
        for A in with_stop:
            k = next(n for n, s in enumerate(A["stops"]) if self.names[s] == stop_name)
            for B in without:
                if A["stops"][-1] != B["stops"][0]:
                    continue
                offset = min(A["arr"][-1] - A["arr"][k], B["arr"][1])
                B["stops"].insert(1, A["stops"][k])
                B["arr"].insert(1, offset)
                B["dep"].insert(1, offset)
                self.patched.append((route, B["headsign"], stop_name, offset))

    def near(self, point, radius):
        reach = int(radius / 440) + 1
        cx, cy = self.cell(point)
        found = []
        for i in range(cx - reach, cx + reach + 1):
            for j in range(cy - reach, cy + reach + 1):
                for s in self.grid.get((i, j), ()):
                    d = distance(point, self.pos[s])
                    if d <= radius:
                        found.append((s, round(d / WALK_M_PER_S)))
        return found

    def place(self, query):
        """Centre des arrêts portant ce nom. Signale les noms ambigus."""
        q = normalize(query)
        ids = [s for s, n in self.names.items() if normalize(n) == q] \
            or [s for s, n in self.names.items() if q in normalize(n)]
        if not ids:
            raise ValueError(f"lieu introuvable : {query}")
        first = self.pos[ids[0]]
        spread = max(distance(first, self.pos[s]) for s in ids)
        if spread > ACCESS_M:
            found = sorted({self.names[s] for s in ids})[:5]
            raise ValueError(f"lieu ambigu : {query} ({len(ids)} arrêts sur {spread / 1000:.1f} km : {found})")
        return (sum(self.pos[s][0] for s in ids) / len(ids), sum(self.pos[s][1] for s in ids) / len(ids))

    def wait(self, pattern, index, ready):
        """Heure de départ estimée à l'arrêt `index` pour un usager prêt à `ready`.
        Le GTFS (intervalle, fenêtre) n'est pas utilisé : flux continu, attente selon tranche et sens."""
        west = self.pos[pattern["stops"][-1]][1] < self.pos[pattern["stops"][index]][1]
        direction = "vers_abidjan" if west else "vers_bassam"
        return ready + slot_wait_seconds(ready, direction)

    def route(self, origin, destination, depart):
        """Jusqu'à 3 itinéraires non dominés : liste de (durée_s, correspondances, étapes)."""
        egress = dict(self.near(destination, ACCESS_M))
        # Deux suivis distincts : arrivées en véhicule, et heure à laquelle on peut monter (marche comprise).
        best_ride, best_ready = {}, {}
        ready = [{}]                    # ready[k][arrêt] = (heure, origine de cette heure)
        rides = [{}]                    # rides[k][arrêt] = (heure, motif, montée, descente, base)
        for s, walk in self.near(origin, ACCESS_M):
            ready[0][s] = (depart + walk, ("start", walk))
            best_ready[s] = depart + walk
        marked = set(ready[0])
        found, woro_found = [], []
        for k in range(1, MAX_TRANSFERS + 2):
            previous, current, ridden = ready[k - 1], {}, {}
            queue = {}                  # motif -> premier arrêt marqué
            for s in marked:
                for p in self.serving[s]:
                    i = self.patterns[p]["stops"].index(s)
                    queue[p] = min(i, queue.get(p, i))
            for p, first in queue.items():
                pattern = self.patterns[p]
                board = None            # (heure de base du véhicule, index de montée)
                for i in range(first, len(pattern["stops"])):
                    s = pattern["stops"][i]
                    if board is not None:
                        arrival = board[0] + pattern["arr"][i]
                        if arrival < best_ride.get(s, math.inf):
                            best_ride[s] = arrival
                            ridden[s] = (arrival, p, board[1], i, board[0])
                    if s in marked:
                        leaving = self.wait(pattern, i, previous[s][0])
                        if leaving is not None and (board is None or leaving - pattern["dep"][i] < board[0]):
                            board = (leaving - pattern["dep"][i], i)

            # On peut remonter au même arrêt, ou à un arrêt voisin après une marche.
            for s, ride in ridden.items():
                for other, walk in [(s, 0)] + [w for w in self.walks[s] if w[0] != s]:
                    if ride[0] + walk < best_ready.get(other, math.inf):
                        best_ready[other] = ride[0] + walk
                        current[other] = (ride[0] + walk, ("walk" if other != s else "ride", s, walk))
            rides.append(ridden)
            ready.append(current)
            marked = set(current)

            ends = [(ride[0] + egress[s], s) for s, ride in ridden.items() if s in egress]
            if ends:
                arrival, stop = min(ends)
                penalized = arrival + TRANSFER_PENALTY_S * (k - 1)
                if all(penalized < other for other, *_ in found):
                    legs = self.legs(ready, rides, k, stop, egress[stop])
                    found.append((penalized, arrival - depart, k - 1, legs, False))
            # Variante avec course en woro-woro : on descend à un arrêt éloigné de la destination
            # (au-delà de la marche maximale) puis la course remplace la marche finale.
            far = [(ride[0] + woro_secs(distance(self.pos[s], destination)), s) for s, ride in ridden.items()
                   if distance(self.pos[s], destination) <= WORO_RANGE_M]
            if far:
                arrival, stop = min(far)
                legs = self.legs(ready, rides, k, stop, 0)[:-1] + [
                    woro_leg(woro_secs(distance(self.pos[stop], destination)))]
                woro_found.append((arrival - depart, k - 1, legs, True))
            if not marked:
                break

        # Générer des variantes avec woro-woro si marche finale > 400 m
        results = [(duration, transfers, legs, False) for _, duration, transfers, legs, _ in sorted(found)]

        # Une seule variante woro (la plus rapide) ; on la garde seulement si elle apporte quelque chose :
        # elle doit éviter une correspondance, ou être plus rapide que la meilleure option sans woro.
        if woro_found:
            best = min(woro_found, key=lambda r: (r[0], r[1]))
            if not results or best[0] < min(r[0] for r in results) or best[1] < min(r[1] for r in results):
                results.append(best)
        # Filtre : un trajet en véhicule de moins de 3 min suivi d'une correspondance n'a pas de sens
        # (on attendrait un véhicule pour gagner quelques mètres) ; on l'écarte s'il reste autre chose.
        sensible = [r for r in results if not has_hop(r[2])]
        return sorted(sensible or results)[:3]

    def legs(self, ready, rides, k, stop, final_walk):
        legs = [("marcher", "jusqu'à la destination", final_walk)]
        while True:
            _, p, i, j, base = rides[k][stop]
            pattern = self.patterns[p]
            board_stop = pattern["stops"][i]
            legs.append(("ligne", f"{pattern['route']} : {self.names[board_stop]} -> {self.names[stop]}",
                         pattern["arr"][j] - pattern["dep"][i]))
            k -= 1
            at, source = ready[k][board_stop]
            legs.append(("attendre", self.names[board_stop], base + pattern["dep"][i] - at))
            if source[0] == "start":
                legs.append(("marcher", f"jusqu'à {self.names[board_stop]}", source[1]))
                break
            kind, stop, walk = source
            if kind == "walk":
                legs.append(("marcher", f"jusqu'à {self.names[board_stop]} (correspondance)", walk))
        return legs[::-1]


MIN_RIDE_S = 180  # trajet minimal pour qu'une montée en véhicule vaille une attente


def has_hop(legs):
    """Vrai si l'itinéraire contient un trajet de moins de MIN_RIDE_S qui n'est pas le dernier tronçon en véhicule
    suivi d'une marche ou d'une course (seul le gbaka de 1 min d'une correspondance est visé)."""
    rides = [n for n, leg in enumerate(legs) if leg[0] == "ligne"]
    return any(legs[n][2] < MIN_RIDE_S for n in rides[:-1]) or \
        (len(rides) > 1 and legs[rides[-1]][2] < MIN_RIDE_S)


def woro_leg(secs, low=500, high=1000):
    return ("woro-woro", f"woro-woro intercommunal {low}-{high} FCFA (à négocier)", secs)


def describe(results):
    lines = []
    for n, (duration, transfers, legs, has_woro) in enumerate(results, 1):
        note = " (avec woro-woro final)" if has_woro else ""
        lines.append(f"Option {n} : {round(duration / 60)} min (estimée), {transfers} correspondance(s){note}")
        for kind, what, secs in legs:
            lines.append(f"   {kind:8s} {round(secs / 60):3d} min  {what}")
    return "\n".join(lines) or "Aucun itinéraire trouvé."


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("gtfs")
    ap.add_argument("--de", required=True)
    ap.add_argument("--a", help="nom d'arrêt")
    ap.add_argument("--a-coords", help="destination hors arrêts : latitude,longitude (ex. un lieu comme l'ESATIC)")
    ap.add_argument("--heure", default="08:00")
    args = ap.parse_args()
    t0 = time.perf_counter()
    net = Network(args.gtfs)
    t1 = time.perf_counter()
    try:
        if args.a_coords:
            target = tuple(float(x) for x in args.a_coords.split(","))
        elif args.a:
            target = net.place(args.a)
        else:
            sys.exit("donner --a ou --a-coords")
        results = net.route(net.place(args.de), target, seconds(args.heure + ":00"))
    except ValueError as error:
        sys.exit(str(error))
    t2 = time.perf_counter()
    print(describe(results))
    if UNKNOWN_SLOT:
        print(f"(attente sans information pour au moins une tranche : {WAIT_UNKNOWN_MIN} min par défaut)")
    print(f"(chargement {t1 - t0:.2f} s, calcul {(t2 - t1) * 1000:.0f} ms)")


if __name__ == "__main__":
    main()
