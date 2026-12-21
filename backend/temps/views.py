"""API des temps signalés (cahier §7.4) : signaler une attente ou une durée, les lire par tranche horaire, supprimer
son signalement. Le client désigne la ligne et les arrêts avec les identifiants de l'API ; le serveur les traduit
en identifiants GTFS stables."""
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from prix.views import Refus, _entier
from transport.models import Route, Stop, StopTime

from . import calcul
from .models import DurationReport, Statut, WaitReport


def _ligne(data):
    try:
        return Route.objects.select_related("agence", "version").get(pk=_entier(data, "ligne"))
    except Route.DoesNotExist:
        raise Refus({"ligne": "ligne inconnue"}, status.HTTP_404_NOT_FOUND)


def _arret(pk, cle):
    try:
        return Stop.objects.get(pk=pk)
    except Stop.DoesNotExist:
        raise Refus({cle: "arrêt inconnu"}, status.HTTP_404_NOT_FOUND)


def _direction(data, ligne):
    """Le sens choisi : la destination d'un des trajets de la ligne."""
    direction = str(data.get("direction") or "").strip()
    if not ligne.trajets.filter(direction=direction).exists():
        raise Refus({"direction": "sens inconnu pour cette ligne"})
    return direction


def _heure(valeur, cle):
    quand = parse_datetime(str(valeur)) if valeur not in (None, "") else None
    if quand is None or timezone.is_naive(quand):
        raise Refus({cle: "attendu : date et heure ISO 8601 avec fuseau"})
    return quand


def _lire(requete, lecteur):
    try:
        return lecteur(requete)
    except Refus as e:
        return Response(e.erreurs, status=e.code)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedOrReadOnly])
def waits(request):
    """GET ?ligne=&direction=[&jour=semaine|weekend] : attente par tranche horaire. POST : signaler une attente (contributeur)."""
    data = request.query_params if request.method == "GET" else request.data
    try:
        ligne = _ligne(data)
        direction = _direction(data, ligne)
        if request.method == "GET":
            return Response({"ligne": ligne.nom, "direction": direction,
                             "tranches": calcul.attentes_par_tranche(
                                 ligne.gtfs_id, direction, jour_type=data.get("jour", ""))})
        arret = _arret(_entier(data, "arret"), "arret")
        if not StopTime.objects.filter(trajet__ligne=ligne, trajet__direction=direction, arret=arret).exists():
            raise Refus({"arret": "cet arrêt n'est pas sur cette ligne, dans ce sens"})
        try:
            attente = int(data.get("attente_min"))
        except (TypeError, ValueError):
            raise Refus({"attente_min": "attendu : un nombre de minutes"})
        if not 0 <= attente <= calcul.ATTENTE_MAX_MIN:
            raise Refus({"attente_min": f"l'attente doit être entre 0 et {calcul.ATTENTE_MAX_MIN} minutes"})
        maintenant = timezone.now()
        refus = calcul.refus_limites(
            request.user, WaitReport, {"ligne_gtfs_id": ligne.gtfs_id, "arret_gtfs_stop_id": arret.gtfs_stop_id},
            "signale_le", maintenant)
        if refus:
            raise Refus({"detail": refus}, status.HTTP_429_TOO_MANY_REQUESTS)
    except Refus as e:
        return Response(e.erreurs, status=e.code)

    r = WaitReport.objects.create(
        user=request.user, ligne_gtfs_id=ligne.gtfs_id, arret_gtfs_stop_id=arret.gtfs_stop_id, direction=direction,
        version_numero=ligne.version.numero, libelle=f"{ligne.nom} · {arret.nom} → {direction}"[:500],
        attente_min=attente, tranche=calcul.tranche_de(maintenant), jour_type=calcul.jour_type_de(maintenant),
        signale_le=maintenant)
    return Response({"id": r.pk, "libelle": r.libelle, "attente_min": r.attente_min, "tranche": r.tranche,
                     "message": "Merci ! Ton temps d'attente est enregistré.",
                     "supprimable_jusqu_a": calcul.supprimable_jusqu_a(r),
                     "tranches": calcul.attentes_par_tranche(ligne.gtfs_id, direction)},
                    status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedOrReadOnly])
def durations(request):
    """GET ?ligne=&direction=[&depuis=&vers=][&jour=semaine|weekend] : durée par tranche horaire. POST : signaler une durée de trajet."""
    data = request.query_params if request.method == "GET" else request.data
    try:
        ligne = _ligne(data)
        direction = _direction(data, ligne)
        depuis = _arret(_entier(data, "depuis"), "depuis") if data.get("depuis") else None
        vers = _arret(_entier(data, "vers"), "vers") if data.get("vers") else None
        if request.method == "GET":
            return Response({"ligne": ligne.nom, "direction": direction,
                             "unite": "minutes" if depuis and vers else "facteur",
                             "tranches": calcul.durees_par_tranche(
                                 ligne.gtfs_id, direction, depuis.gtfs_stop_id if depuis else "",
                                 vers.gtfs_stop_id if vers else "", jour_type=data.get("jour", ""))})
        if not (depuis and vers):
            raise Refus({"depuis": "attendu : l'arrêt de montée", "vers": "attendu : l'arrêt de descente"})
        monte, arrive = _heure(data.get("monte_le"), "monte_le"), _heure(data.get("arrive_le"), "arrive_le")
        maintenant = timezone.now()
        if not maintenant - calcul.MONTEE_MAX_PASSE <= monte <= maintenant + calcul.HORLOGE_TOLERANCE:
            raise Refus({"monte_le": "l'heure de montée doit être dans les 12 dernières heures"})
        if arrive > maintenant + calcul.HORLOGE_TOLERANCE:
            raise Refus({"arrive_le": "l'heure d'arrivée ne peut pas être dans le futur"})
        duree = int((arrive - monte).total_seconds())
        if not calcul.DUREE_MIN_S <= duree <= calcul.DUREE_MAX_S:
            raise Refus({"arrive_le": "la durée doit être entre 1 minute et 6 heures"})
        passages = {}
        for p in StopTime.objects.filter(trajet__ligne=ligne, trajet__direction=direction,
                                         arret_id__in=[depuis.pk, vers.pk]):
            passages.setdefault(p.trajet_id, {})[p.arret_id] = p
        duree_gtfs = next((p[vers.pk].temps_depuis_depart_s - p[depuis.pk].temps_depuis_depart_s
                           for p in passages.values()
                           if depuis.pk in p and vers.pk in p and p[depuis.pk].sequence < p[vers.pk].sequence), None)
        if duree_gtfs is None:
            raise Refus({"vers": "ces deux arrêts ne se suivent pas dans ce sens sur cette ligne"})
        refus = calcul.refus_limites(
            request.user, DurationReport, {"ligne_gtfs_id": ligne.gtfs_id, "depuis_gtfs_stop_id": depuis.gtfs_stop_id,
                                           "vers_gtfs_stop_id": vers.gtfs_stop_id}, "cree_le", maintenant)
        if refus:
            raise Refus({"detail": refus}, status.HTTP_429_TOO_MANY_REQUESTS)
    except Refus as e:
        return Response(e.erreurs, status=e.code)

    r = DurationReport.objects.create(
        user=request.user, ligne_gtfs_id=ligne.gtfs_id, depuis_gtfs_stop_id=depuis.gtfs_stop_id,
        vers_gtfs_stop_id=vers.gtfs_stop_id, direction=direction, version_numero=ligne.version.numero,
        libelle=f"{ligne.nom} · {depuis.nom} → {vers.nom}"[:500], monte_le=monte, arrive_le=arrive,
        duree_s=duree, duree_gtfs_s=max(duree_gtfs, 0), tranche=calcul.tranche_de(monte), jour_type=calcul.jour_type_de(monte),
        cree_le=maintenant)
    return Response({"id": r.pk, "libelle": r.libelle, "duree_min": round(duree / 60, 1), "tranche": r.tranche,
                     "message": "Merci ! Ta durée de trajet est enregistrée.",
                     "supprimable_jusqu_a": calcul.supprimable_jusqu_a(r)}, status=status.HTTP_201_CREATED)


def _supprimer(request, modele, pk):
    """Supprimer son signalement, pendant 1 h ; ensuite il est gelé."""
    try:
        r = modele.objects.get(pk=pk, user=request.user)
    except modele.DoesNotExist:
        return Response({"detail": "Signalement introuvable."}, status=status.HTTP_404_NOT_FOUND)
    if r.statut == Statut.SUPPRIME:
        return Response(status=status.HTTP_204_NO_CONTENT)
    if timezone.now() > calcul.supprimable_jusqu_a(r):
        return Response({"detail": "Ce signalement a plus d'une heure : il ne peut plus être supprimé."},
                        status=status.HTTP_403_FORBIDDEN)
    r.statut = Statut.SUPPRIME
    r.save(update_fields=["statut"])
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def wait_detail(request, pk):
    return _supprimer(request, WaitReport, pk)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def duration_detail(request, pk):
    return _supprimer(request, DurationReport, pk)
