"""Importe un dossier GTFS dans une nouvelle version du jeu de données.

    python manage.py import_gtfs /data/raw/gtfs-2023/extracted --libelle "GTFS 2023 corrigé" \
        --corrections transport/corrections/gtfs-2023.json

Le dossier source n'est jamais modifié. Chaque correction est appliquée en mémoire avant l'écriture et
consignée dans `Correction` (obligation de la licence CC BY-NC : indiquer les modifications).
"""
import collections, csv, hashlib, json, os

from django.contrib.gis.geos import LineString, Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from transport.models import Agency, Correction, DatasetVersion, Route, Stop, StopTime, Trip
from transport.slugs import place_slugs, route_slugs

SOURCE = ("Abidjan Paratransit GTFS 2023 — Ewarren et Digital Transport for Africa, licence CC BY-NC 4.0. "
          "Jeu de données modifié (voir les corrections de cette version).")


def seconds(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def load(folder, name):
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def agency_type(name):
    if name.startswith("Gbaka"):
        return Agency.Type.GBAKA
    if name.startswith("Woro-woro Banalisé"):
        return Agency.Type.VOITURE_6
    if name.startswith(("Woro-woro de ", "Woro-woro d'")):  # d'Abobo, d'Adjamé, d'Anyama, d'Attécoubé
        return Agency.Type.WORO_COMMUNAL
    return Agency.Type.AUTRE


class Command(BaseCommand):
    help = "Importe un GTFS dans une nouvelle version, avec corrections et rapport de qualité."

    def add_arguments(self, parser):
        parser.add_argument("dossier")
        parser.add_argument("--libelle", required=True)
        parser.add_argument("--corrections", help="fichier JSON de corrections explicites")
        parser.add_argument("--zip", help="archive d'origine, pour enregistrer son empreinte SHA-256")

    @transaction.atomic
    def handle(self, dossier, libelle, corrections=None, zip=None, **options):
        if not os.path.isdir(dossier):
            raise CommandError(f"dossier introuvable : {dossier}")
        stops = load(dossier, "stops.txt")
        routes = load(dossier, "routes.txt")
        trips = load(dossier, "trips.txt")
        agencies = load(dossier, "agency.txt")
        if not (stops and routes and trips):
            raise CommandError("stops.txt, routes.txt et trips.txt sont obligatoires")
        names = {s["stop_id"]: s["stop_name"] for s in stops}

        times = collections.defaultdict(list)
        for x in load(dossier, "stop_times.txt"):
            times[x["trip_id"]].append([int(x["stop_sequence"]), x["stop_id"],
                                        seconds(x["arrival_time"]), seconds(x["departure_time"])])
        for t in times.values():
            t.sort()
        headway = {}
        for f in load(dossier, "frequencies.txt"):
            headway.setdefault(f["trip_id"], int(f["headway_secs"]))
        shape_points = collections.defaultdict(list)
        for p in load(dossier, "shapes.txt"):
            shape_points[p["shape_id"]].append((int(p["shape_pt_sequence"]), float(p["shape_pt_lon"]),
                                                float(p["shape_pt_lat"])))
        route_name = {r["route_id"]: r["route_long_name"] for r in routes}
        trips_of = collections.defaultdict(list)
        for t in trips:
            trips_of[route_name[t["route_id"]]].append(t["trip_id"])

        log = []  # (type, description, source)
        for c in json.load(open(corrections, encoding="utf-8")) if corrections else []:
            if c["type"] == "rename_stop":
                ids = [s["stop_id"] for s in stops if s["stop_name"] == c["from"]]
                if not ids:
                    raise CommandError(f"arrêt introuvable pour renommage : {c['from']}")
                for s in stops:
                    if s["stop_id"] in ids:
                        s["stop_name"] = names[s["stop_id"]] = c["to"]
                log.append(("rename_stop", f"« {c['from']} » renommé « {c['to']} » ({len(ids)} arrêt(s)).",
                            c["source"]))
            elif c["type"] == "mirror_stop":
                found = self.mirror_stop(c, trips_of, times, names)
                if not found:
                    raise CommandError(f"correction sans effet : {c['stop']} sur {c['route']}")
                log += found
            elif c["type"] == "add_missing_stop":
                found = self.add_missing_stop(c, trips_of, times, names)
                if not found:
                    raise CommandError(f"correction sans effet : {c['stop']} sur {c['route']}")
                log += found
            else:
                raise CommandError(f"correction inconnue : {c['type']}")

        report = self.quality(routes, trips, times, names, trips_of)
        report["corrections_appliquees"] = len(log)

        numero = (DatasetVersion.objects.order_by("-numero").values_list("numero", flat=True).first() or 0) + 1
        digest = ""
        if zip:
            digest = hashlib.sha256(open(zip, "rb").read()).hexdigest()
        version = DatasetVersion.objects.create(numero=numero, libelle=libelle, source=SOURCE,
                                                sha256_source=digest, rapport=report)
        Correction.objects.bulk_create([Correction(version=version, type=t, description=d, source=s)
                                        for t, d, s in log])

        agency_objs = {}
        for a in agencies:
            agency_objs[a["agency_id"]] = Agency.objects.create(
                version=version, gtfs_id=a["agency_id"], nom=a["agency_name"], type=agency_type(a["agency_name"]))
        place_slug = place_slugs([(s["stop_id"], s["stop_name"], float(s["stop_lon"]), float(s["stop_lat"]))
                                  for s in stops])
        line_slug = route_slugs([(r["route_id"], r["route_long_name"]) for r in routes])
        Stop.objects.bulk_create([
            Stop(version=version, gtfs_stop_id=s["stop_id"], nom=s["stop_name"],
                 slug=place_slug[s["stop_id"]],
                 position=Point(float(s["stop_lon"]), float(s["stop_lat"]), srid=4326))
            for s in stops], batch_size=1000)
        stop_id = {s.gtfs_stop_id: s.pk for s in Stop.objects.filter(version=version)}

        Route.objects.bulk_create([
            Route(version=version, gtfs_id=r["route_id"], agence=agency_objs[r["agency_id"]],
                  nom=r["route_long_name"], slug=line_slug[r["route_id"]],
                  statut=Route.Statut.OK)  # woro-woro communaux compris : ils suivent des lignes (déc. 2026)
            for r in routes])
        route_pk = {r.gtfs_id: r.pk for r in Route.objects.filter(version=version)}

        trip_objs = []
        for t in trips:
            pts = [(lon, lat) for _, lon, lat in sorted(shape_points.get(t["shape_id"], []))]
            trip_objs.append(Trip(ligne_id=route_pk[t["route_id"]], gtfs_id=t["trip_id"],
                                  direction=t["trip_headsign"],
                                  shape=LineString(pts, srid=4326) if len(pts) > 1 else None,
                                  intervalle_estime_s=headway.get(t["trip_id"])))
        Trip.objects.bulk_create(trip_objs, batch_size=500)
        trip_pk = {(t.ligne_id, t.gtfs_id): t.pk for t in Trip.objects.filter(ligne__version=version)}

        passages = []
        for t in trips:
            pk = trip_pk[(route_pk[t["route_id"]], t["trip_id"])]
            seq = times.get(t["trip_id"], [])
            origin = seq[0][2] if seq else 0
            for n, (_, s, arr, _dep) in enumerate(seq):
                passages.append(StopTime(trajet_id=pk, arret_id=stop_id[s], sequence=n,
                                         temps_depuis_depart_s=arr - origin))
        StopTime.objects.bulk_create(passages, batch_size=2000)

        self.stdout.write(self.style.SUCCESS(f"Version {numero} créée : {len(stops)} arrêts, {len(routes)} lignes, "
                                             f"{len(trips)} trajets, {len(passages)} passages, "
                                             f"{len(log)} corrections."))
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))

    def add_missing_stop(self, c, trips_of, times, names):
        """Recopie un arrêt dans les trajets du sens où le GTFS l'omet (même terminus, durée symétrique)."""
        ids = trips_of.get(c["route"], [])
        # "stop_id" sert quand deux arrêts différents portent le même nom (ex. Carrefour Mosquée).
        if "stop_id" in c:
            match = lambda s: s == c["stop_id"]  # noqa: E731
        else:
            match = lambda s: names[s] == c["stop"]  # noqa: E731
        with_stop = [t for t in ids if any(match(s) for _, s, _, _ in times[t])]
        without = [t for t in ids if times.get(t) and not any(match(s) for _, s, _, _ in times[t])]
        done = 0
        for b in without:
            for a in with_stop:
                A, B = times[a], times[b]
                if not A or not B or A[-1][1] != B[0][1]:
                    continue
                k = next(n for n, (_, s, _, _) in enumerate(A) if match(s))
                offset = A[-1][2] - A[k][2]
                if len(B) > 1:
                    offset = min(offset, B[1][2] - B[0][2])
                at = B[0][2] + offset
                B.insert(1, [0, A[k][1], at, at])
                for n, row in enumerate(B):
                    row[0] = n
                done += 1
                break
        if not done:
            return []
        return [("add_missing_stop",
                 f"« {c['stop']} » ajouté à {done} trajet(s) de « {c['route']} » (sens où le GTFS l'omet).",
                 c["source"])]

    def mirror_stop(self, c, trips_of, times, names):
        """Recopie un arrêt du milieu d'un trajet dans le sens inverse, en face (voies aller et retour côte à côte).

        Repères : l'arrêt le plus proche avant et après lui dans son sens, présents une seule fois dans chaque sens.
        Dans l'autre sens ils apparaissent dans l'ordre inverse ; le temps est interpolé entre eux en gardant la
        proportion du trajet d'origine (trajet symétrique, H19).
        """
        ids = [t for t in trips_of.get(c["route"], []) if times.get(t)]
        match = (lambda s: s == c["stop_id"]) if "stop_id" in c else (lambda s: names[s] == c["stop"])
        done = 0
        for a in ids:
            A = times[a]
            ks = [n for n, (_, s, _, _) in enumerate(A) if match(s)]
            if len(ks) != 1:
                continue
            k = ks[0]
            for b in ids:
                B = times[b]
                if b == a or any(match(s) for _, s, _, _ in B):
                    continue
                count_a = collections.Counter(names[s] for _, s, _, _ in A)
                count_b = collections.Counter(names[s] for _, s, _, _ in B)
                anchor = lambda n: count_a[names[A[n][1]]] == 1 and count_b[names[A[n][1]]] == 1  # noqa: E731
                prev = next((n for n in range(k - 1, -1, -1) if anchor(n)), None)
                nxt = next((n for n in range(k + 1, len(A)) if anchor(n)), None)
                if prev is None or nxt is None:
                    continue
                pos = {names[s]: n for n, (_, s, _, _) in enumerate(B)}
                i_n, i_p = pos[names[A[nxt][1]]], pos[names[A[prev][1]]]
                if i_n >= i_p:
                    continue  # les repères ne sont pas en ordre inverse : pas le même chemin
                span_a = A[nxt][2] - A[prev][2]
                f = (A[k][2] - A[prev][2]) / span_a if span_a else 0.5
                at = round(B[i_n][2] + (1 - f) * (B[i_p][2] - B[i_n][2]))
                at_index = next(n for n in range(i_n + 1, i_p + 1) if n == i_p or B[n][2] > at)
                B.insert(at_index, [0, A[k][1], at, at])
                for n, row in enumerate(B):
                    row[0] = n
                done += 1
        if not done:
            return []
        return [("mirror_stop",
                 f"« {c['stop']} » ajouté en face, dans le sens inverse, à {done} trajet(s) de « {c['route']} ».",
                 c["source"])]

    def quality(self, routes, trips, times, names, trips_of):
        """Rapport de qualité : à lire avant de publier la version."""
        zero = sum(1 for t in times.values() for _, _, a, d in t if a == d)
        total = sum(len(t) for t in times.values())
        asym = []
        for name, ids in trips_of.items():
            sets = [frozenset(names[s] for _, s, _, _ in times[t]) for t in ids if times.get(t)]
            union = frozenset().union(*sets) if sets else frozenset()
            missing = max((len(union - s) for s in sets), default=0)
            if len(set(sets)) > 1 and missing:
                asym.append({"ligne": name, "arrets_absents_dans_un_sens": missing})
        kinds = collections.Counter(agency_type(r["agency_id"]) for r in routes)
        return {
            "lignes": len(routes), "trajets": len(trips),
            "passages": total, "passages_sans_temps_d_arret": zero,
            "lignes_par_type": dict(kinds),
            "lignes_avec_arrets_omis_dans_un_sens": sorted(asym, key=lambda a: -a["arrets_absents_dans_un_sens"])[:25],
        }
