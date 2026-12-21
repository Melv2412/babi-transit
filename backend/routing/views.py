"""GET /api/itineraries/?from=lat,lon&to=lat,lon&at=HH:MM (cahier §7.4).

`from` et `to` sont des coordonnées : la résolution des lieux par leur nom vient à l'étape 5 (F2).
`at` vaut l'heure actuelle à Abidjan s'il est absent.
`jour` (semaine ou weekend) vaut le jour actuel à Abidjan s'il est absent : il choisit les signalements lus.
"""
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from prix.affichage import prix_itineraires
from temps.calcul import calibrage, jour_type_de
from temps.models import JourType

from .engine import Network
from .loader import network


def parse_point(value):
    lat, lon = (float(x) for x in value.split(","))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError
    return lat, lon


def parse_clock(value):
    h, m = (int(x) for x in value.split(":"))
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError
    return h * 3600 + m * 60


@api_view(["GET"])
def itineraries(request):
    params = request.query_params
    errors = {}
    try:
        origin = parse_point(params.get("from", ""))
    except ValueError:
        errors["from"] = "attendu : latitude,longitude"
    try:
        destination = parse_point(params.get("to", ""))
    except ValueError:
        errors["to"] = "attendu : latitude,longitude"
    try:
        now = timezone.localtime()
        at = parse_clock(params["at"]) if "at" in params else now.hour * 3600 + now.minute * 60
    except ValueError:
        errors["at"] = "attendu : HH:MM"
    jour = params.get("jour") or jour_type_de(timezone.now())
    if jour not in (JourType.SEMAINE, JourType.WEEKEND):
        errors["jour"] = "attendu : semaine ou weekend"
    if errors:
        return Response({"erreurs": errors}, status=400)

    version, net = network()
    if net is None:
        return Response({"erreurs": {"donnees": "aucune version importée"}}, status=503)
    results = net.route(origin, destination, at, calibrage(version, jour_type=jour))
    prix_itineraires(results)
    taxi = net.taxi(origin, destination)
    if taxi and taxi["vehicule"] == "woro_bassam":
        # Dans Bassam, le woro-woro de bout en bout est un itinéraire comme un autre, classé avec eux. Un
        # itinéraire qui finit en woro-woro et arrive plus tard que lui coûte plus et prend plus de temps : écarté.
        direct = Network.direct_course(at, taxi)
        results = Network.rank_direct(results, direct)
        taxi = None
    walk = net.walk(origin, destination)
    if walk:  # à pied plus vite : un véhicule n'apporte rien (H24)
        results = [r for r in results if r["duree_s"] < walk["duree_s"]]
    return Response({
        "version": version.numero,
        "jour_type": jour,
        "avertissement": ("Attentes et durées estimées par tranche horaire et par sens : d'après les signalements "
                          "confirmés (3 contributeurs) quand il y en a (« signalements »), sinon d'après un seul "
                          "témoignage (« temoignage »). Sans information pour la tranche, le temps en véhicule est "
                          "celui du GTFS 2023 (duree_source « gtfs ») : fixe à toute heure, il ignore les embouteillages. "
                          "Le témoignage décrit les jours de semaine : le week-end, sans signalements confirmés, il n'est pas "
                          "utilisé (temps du GTFS et attente de 15 min, valeur arbitraire)."),
        "itineraires": results,
        "taxi": taxi,
        "a_pied": walk,
    })
