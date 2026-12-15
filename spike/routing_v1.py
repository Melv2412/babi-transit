"""Spike du moteur d'itinéraire (cahier des charges, F3 et §8.1). Sans dépendance.

Usage :
    python routing.py <dossier GTFS> --de "Nom d'arrêt" --a "Nom d'arrêt" [--heure 08:00]
Algorithme : RAPTOR (un tour par montée), lignes à fréquence, attente = intervalle / 2.
"""
import argparse, collections, csv, math, os, sys, time, unicodedata

WALK_M_PER_S = 4.5 / 3.6
ACCESS_M = 800          # marche max au départ et à l'arrivée (F3)
TRANSFER_M = 400        # marche max entre deux lignes (F3)
MAX_TRANSFERS = 3       # (F3)
TRANSFER_PENALTY_S = 300  # (§8.1) sert à comparer les solutions, pas compté dans la durée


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
        routes = {r["route_id"]: r["route_long_name"] for r in load("routes.txt")}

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

        # Arcs de marche : grille pour éviter de comparer tous les arrêts deux à deux.
        cell = lambda p: (int(p[0] / 0.004), int(p[1] / 0.004))  # ~440 m
        grid = collections.defaultdict(list)
        for s, p in self.pos.items():
            grid[cell(p)].append(s)
        self.cell, self.grid = cell, grid
        self.walks = {s: self.near(p, TRANSFER_M) for s, p in self.pos.items()}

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
        """Heure de départ estimée à l'arrêt `index` pour un usager prêt à `ready`, ou None."""
        for start, end, headway in pattern["windows"]:
            offset = pattern["dep"][index]
            if start + offset <= ready < end + offset:
                return ready + headway // 2
        return None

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
        found = []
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
                    found.append((penalized, arrival - depart, k - 1,
                                  self.legs(ready, rides, k, stop, egress[stop])))
            if not marked:
                break
        return [(duration, transfers, legs) for _, duration, transfers, legs in sorted(found)[:3]]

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


def describe(results):
    lines = []
    for n, (duration, transfers, legs) in enumerate(results, 1):
        lines.append(f"Option {n} : {round(duration / 60)} min (estimée), {transfers} correspondance(s)")
        for kind, what, secs in legs:
            lines.append(f"   {kind:8s} {round(secs / 60):3d} min  {what}")
    return "\n".join(lines) or "Aucun itinéraire trouvé."


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("gtfs")
    ap.add_argument("--de", required=True)
    ap.add_argument("--a", required=True)
    ap.add_argument("--heure", default="08:00")
    args = ap.parse_args()
    t0 = time.perf_counter()
    net = Network(args.gtfs)
    t1 = time.perf_counter()
    try:
        results = net.route(net.place(args.de), net.place(args.a), seconds(args.heure + ":00"))
    except ValueError as error:
        sys.exit(str(error))
    t2 = time.perf_counter()
    print(describe(results))
    print(f"(chargement {t1 - t0:.2f} s, calcul {(t2 - t1) * 1000:.0f} ms)")


if __name__ == "__main__":
    main()
