"""Lance les trajets de référence (routing/reference/trajets.json) sur une version et signale les écarts.

    python manage.py check_reference_trips [--jeu N] [--strict]

Vérifications communes à tous les trajets : aucun woro-woro communal (CA17), aucune montée de moins de 3 min suivie
d'un autre véhicule (CA16), au moins un itinéraire trouvé.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from routing import engine, loader
from transport.models import DatasetVersion, Stop

REFERENCE = Path(__file__).resolve().parents[2] / "reference" / "trajets.json"


def clock(value):
    h, m = value.split(":")
    return int(h) * 3600 + int(m) * 60


def place(version, spec):
    if "position" in spec:
        return tuple(spec["position"]), spec.get("nom", str(spec["position"]))
    stop = Stop.objects.filter(version=version, nom=spec["arret"]).order_by("pk").first()
    if stop is None:
        raise CommandError(f"arrêt introuvable dans la version {version.numero} : « {spec['arret']} »")
    return (stop.position.y, stop.position.x), spec["arret"]


def in_range(value, bounds):
    lo, hi = bounds
    return (lo is None or value >= lo) and (hi is None or value <= hi)


def check(itinerary, expected):
    """Liste des écarts entre l'itinéraire et ce qui est attendu."""
    gaps = []
    steps = itinerary["etapes"]
    vehicles = [s["vehicule"] for s in steps if s["type"] == "vehicule"]
    if "vehicules" in expected and vehicles != expected["vehicules"]:
        gaps.append(f"véhicules {vehicles}, attendu {expected['vehicules']}")
    if "avec_course" in expected and itinerary["avec_course"] != expected["avec_course"]:
        gaps.append(f"course finale : {itinerary['avec_course']}, attendu {expected['avec_course']}")
    if "attente_fourchette_min" in expected:
        waits = [s for s in steps if s["type"] == "attente"]
        got = waits[0]["fourchette_min"] if waits else "aucune attente"
        if got != expected["attente_fourchette_min"]:
            gaps.append(f"fourchette d'attente {got}, attendu {expected['attente_fourchette_min']}")
    minutes = itinerary["duree_s"] / 60
    if "duree_totale_min" in expected and not in_range(minutes, expected["duree_totale_min"]):
        gaps.append(f"durée {minutes:.0f} min, attendu {expected['duree_totale_min']}")
    if "course_min" in expected:
        courses = [s for s in steps if s["type"] == "course"]
        if not courses or not in_range(courses[0]["duree_s"] / 60, expected["course_min"]):
            got = f"{courses[0]['duree_s'] / 60:.0f} min" if courses else "aucune"
            gaps.append(f"course {got}, attendu {expected['course_min']}")
    if "woro_communal" in vehicles:
        gaps.append("woro-woro communal utilisé (CA17)")
    if engine.has_hop(steps):
        gaps.append("montée de moins de 3 min suivie d'un autre véhicule (CA16)")
    return gaps


class Command(BaseCommand):
    help = "Vérifie le moteur d'itinéraire sur les trajets de référence."

    def add_arguments(self, parser):
        parser.add_argument("--jeu", type=int, help="numéro de version (défaut : publiée, sinon la plus récente)")
        parser.add_argument("--strict", action="store_true", help="code de sortie 1 s'il y a un écart")

    def handle(self, *args, **options):
        version = None
        if options["jeu"]:
            version = DatasetVersion.objects.filter(numero=options["jeu"]).first()
            if version is None:
                raise CommandError(f"version {options['version']} inconnue")
        version, net = loader.network(version)
        if net is None:
            raise CommandError("aucune version importée")
        trips = json.loads(REFERENCE.read_text(encoding="utf-8"))["trajets"]
        self.stdout.write(f"Version {version.numero}, {len(trips)} trajet(s) de référence\n")

        failures = 0
        for trip in trips:
            origin, origin_name = place(version, trip["de"])
            destination, destination_name = place(version, trip["vers"])
            results = net.route(origin, destination, clock(trip["heure"]))
            title = f"{trip['id']} ({trip['ca']}) {origin_name} → {destination_name} à {trip['heure']}"
            if not results:
                failures += 1
                self.stdout.write(self.style.ERROR(f"ÉCART {title}\n    aucun itinéraire"))
                continue
            best = results[0]
            summary = (f"{best['depart']} → {best['arrivee']}, {best['duree_s'] // 60} min, "
                       f"{best['correspondances']} correspondance(s)" + (", course finale" if best["avec_course"] else ""))
            gaps = check(best, trip["attendu"])
            if gaps:
                failures += 1
                self.stdout.write(self.style.WARNING(f"ÉCART {title}\n    {summary}"))
                for gap in gaps:
                    self.stdout.write(f"    - {gap}")
            else:
                self.stdout.write(self.style.SUCCESS(f"OK    {title}") + f"\n    {summary}")

        self.stdout.write(f"\n{len(trips) - failures}/{len(trips)} conforme(s)")
        if failures and options["strict"]:
            raise SystemExit(1)
