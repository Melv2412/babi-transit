"""Extrait le jeu de test du corridor Grand-Bassam <-> Treichville.

Usage : python build_corridor.py <dossier GTFS extrait> <dossier de sortie>
Les lignes retenues sont copiées entières, sans modifier leurs données.
"""
import collections, csv, math, os, sys

AXIS_ROUTE = "15444869"                 # gbaka Treichville <-> Grand-Bassam
EXTRA_ROUTES = ["15413303", "15413390"]  # woro-woro locaux de Grand-Bassam
NEAR_M = 150      # un arrêt à moins de 150 m du tracé est "sur l'axe" (Hypothèse)
MIN_SPAN_KM = 2   # longueur d'axe minimale couverte par une ligne (Hypothèse)
TRANSFER_M = 400  # marche maximale entre deux lignes (cahier des charges, F3)

sys.stdout.reconfigure(encoding="utf-8")
src, out = sys.argv[1], sys.argv[2]


def load(name):
    with open(os.path.join(src, name), encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def xy(lat, lon):
    return (float(lon) * 111320 * math.cos(math.radians(5.3)), float(lat) * 110574)


files = ["agency.txt", "routes.txt", "trips.txt", "stops.txt", "stop_times.txt", "shapes.txt",
         "frequencies.txt", "calendar.txt", "fare_attributes.txt", "fare_rules.txt", "feed_info.txt"]
data = {n: load(n) for n in files}
rows = {n: data[n][1] for n in files}
stops = {s["stop_id"]: s for s in rows["stops.txt"]}
pos = {i: xy(s["stop_lat"], s["stop_lon"]) for i, s in stops.items()}

shapes = collections.defaultdict(list)
for p in rows["shapes.txt"]:
    shapes[p["shape_id"]].append((int(p["shape_pt_sequence"]), xy(p["shape_pt_lat"], p["shape_pt_lon"])))
axes = [[pt for _, pt in sorted(shapes[t["shape_id"]])] for t in rows["trips.txt"] if t["route_id"] == AXIS_ROUTE]


def project(p, line):
    """Distance au tracé et position le long du tracé, en mètres."""
    best, chain, acc = math.inf, 0, 0
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        u = 0 if length == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length ** 2))
        d = math.hypot(p[0] - ax - u * dx, p[1] - ay - u * dy)
        if d < best:
            best, chain = d, acc + u * length
        acc += length
    return best, chain


trip_route = {t["trip_id"]: t["route_id"] for t in rows["trips.txt"]}
route_stops = collections.defaultdict(set)
for x in rows["stop_times.txt"]:
    route_stops[trip_route[x["trip_id"]]].add(x["stop_id"])

keep = set(EXTRA_ROUTES)
for rid, ids in route_stops.items():
    chains = [project(pos[i], axes[0])[1] for i in ids if min(project(pos[i], a)[0] for a in axes) <= NEAR_M]
    if chains and (max(chains) - min(chains)) / 1000 >= MIN_SPAN_KM:
        keep.add(rid)

trips = [t for t in rows["trips.txt"] if t["route_id"] in keep]
trip_ids = {t["trip_id"] for t in trips}
stop_times = [x for x in rows["stop_times.txt"] if x["trip_id"] in trip_ids]
stop_ids = {x["stop_id"] for x in stop_times}
shape_ids = {t["shape_id"] for t in trips}
routes = [r for r in rows["routes.txt"] if r["route_id"] in keep]
agencies = {r["agency_id"] for r in routes}

selected = dict(rows)
selected.update({
    "agency.txt": [a for a in rows["agency.txt"] if a["agency_id"] in agencies],
    "routes.txt": routes,
    "trips.txt": trips,
    "stops.txt": [s for s in rows["stops.txt"] if s["stop_id"] in stop_ids],
    "stop_times.txt": stop_times,
    "shapes.txt": [p for p in rows["shapes.txt"] if p["shape_id"] in shape_ids],
    "frequencies.txt": [f for f in rows["frequencies.txt"] if f["trip_id"] in trip_ids],
})
os.makedirs(out, exist_ok=True)
for name in files:
    with open(os.path.join(out, name), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[name][0])
        w.writeheader()
        w.writerows(selected[name])
    print(f"{name}: {len(selected[name])}")

# Contrôle : quelles lignes sont reliées à la ligne d'axe, correspondances comprises ?
kept_stops = {rid: route_stops[rid] for rid in keep}
reached, queue = {AXIS_ROUTE}, [AXIS_ROUTE]
while queue:
    a = queue.pop()
    for b in keep - reached:
        if any(math.dist(pos[i], pos[j]) <= TRANSFER_M for i in kept_stops[a] for j in kept_stops[b]):
            reached.add(b)
            queue.append(b)
names = {r["route_id"]: r["route_long_name"] for r in routes}
print(f"lignes: {len(keep)}, reliées à l'axe: {len(reached)}")
for rid in keep - reached:
    print("  non reliée:", names[rid])
for rid in EXTRA_ROUTES:
    d = min(math.dist(pos[i], pos[j]) for i in route_stops[rid] for j in route_stops[AXIS_ROUTE])
    print(f"  {names[rid]} : {d:.0f} m jusqu'au plus proche arrêt de l'axe")
