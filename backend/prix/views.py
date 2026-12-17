"""API des prix (cahier §7.4) : lire le prix d'un tronçon, signaler, supprimer son signalement, ses signalements.

Le client désigne le tronçon avec les identifiants qu'il a reçus de l'API (ligne `ligne_id`, arrêts `id`, de
n'importe quelle version) ; le serveur les traduit en identifiants GTFS stables.
"""
from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from transport.models import Agency, Route, StopTime

from . import calcul
from .calcul import S, Troncon
from .models import FareReport

MESSAGES = {
    S.VALIDE: "Merci ! Ton prix est enregistré.",
    S.A_VERIFIER: "Reçu, en vérification : ce prix est très loin de ceux déjà signalés.",
}


class Refus(Exception):
    def __init__(self, erreurs, code=status.HTTP_400_BAD_REQUEST):
        self.erreurs, self.code = erreurs, code


def _entier(data, cle):
    try:
        return int(data.get(cle))
    except (TypeError, ValueError):
        raise Refus({cle: "attendu : un identifiant"})


COURSES = {"woro_bassam": "Woro-woro de Bassam", "woro_woro_intercommunal": "Taxi compteur"}


def _lieu(data, cle):
    valeur = " ".join(str(data.get(cle) or "").split())
    if not valeur:
        raise Refus({cle: "attendu : le nom du lieu"})
    return valeur[:300]


def resoudre_course(data):
    """(Troncon, véhicule, libellé) d'une course : `depuis_lieu`, `vers_lieu` et `vehicule`."""
    vehicule = data.get("vehicule")
    if vehicule not in COURSES:
        raise Refus({"vehicule": "attendu : " + " ou ".join(COURSES)})
    depuis, vers = _lieu(data, "depuis_lieu"), _lieu(data, "vers_lieu")
    return (Troncon("", depuis_lieu=depuis.casefold(), vers_lieu=vers.casefold()), vehicule,
            f"{COURSES[vehicule]} · {depuis} → {vers}")


def resoudre(data):
    """(Troncon, ligne, libellé) à partir de `ligne`, `depuis`, `vers` (identifiants de l'API)."""
    try:
        ligne = Route.objects.select_related("agence", "version").get(pk=_entier(data, "ligne"))
    except Route.DoesNotExist:
        raise Refus({"ligne": "ligne inconnue"}, status.HTTP_404_NOT_FOUND)
    vehicule = ligne.agence.type
    if vehicule == Agency.Type.VOITURE_6:
        return Troncon(ligne.gtfs_id), ligne, ligne.nom  # un prix par ligne (F4)
    depuis, vers = _entier(data, "depuis"), _entier(data, "vers")
    seq = {}
    for p in StopTime.objects.filter(trajet__ligne=ligne, arret_id__in=[depuis, vers]).select_related("arret"):
        seq.setdefault(p.trajet_id, {})[p.arret_id] = p
    for passages in seq.values():
        if depuis in passages and vers in passages and passages[depuis].sequence < passages[vers].sequence:
            a, b = passages[depuis].arret, passages[vers].arret
            return Troncon(ligne.gtfs_id, a.gtfs_stop_id, b.gtfs_stop_id), ligne, f"{ligne.nom} · {a.nom} → {b.nom}"
    raise Refus({"vers": "ces deux arrêts ne se suivent pas dans ce sens sur cette ligne"})


def _heure_paiement(valeur, maintenant):
    if valeur in (None, ""):
        return maintenant
    paye = parse_datetime(str(valeur))
    if paye is None or timezone.is_naive(paye):
        raise Refus({"paye_le": "attendu : date et heure ISO 8601 avec fuseau"})
    if not maintenant - calcul.PAIEMENT_MAX_PASSE <= paye <= maintenant + calcul.PAIEMENT_MAX_FUTUR:
        raise Refus({"paye_le": "l'heure du paiement doit être dans les 2 dernières heures"})
    return paye


def _montant(valeur, vehicule=""):
    try:
        montant = int(valeur)
    except (TypeError, ValueError):
        raise Refus({"montant_fcfa": "attendu : un montant en FCFA"})
    if not calcul.MIN_FCFA <= montant <= calcul.MAX_FCFA:  # RG02
        raise Refus({"montant_fcfa": f"le prix doit être entre {calcul.MIN_FCFA} et {calcul.MAX_FCFA} FCFA"})
    if not calcul.est_rond(montant, vehicule):  # les prix sont des montants ronds
        raise Refus({"montant_fcfa": "les prix sont des montants ronds : 100, 200, 500, 1 100 FCFA…"})
    return montant


def _public(r):
    return {"id": r.pk, "libelle": r.libelle, "montant_fcfa": r.montant_fcfa, "paye_le": r.paye_le,
            "cree_le": r.cree_le, "statut": r.statut, "supprimable_jusqu_a": calcul.supprimable_jusqu_a(r)}


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedOrReadOnly])
def fares(request):
    """GET ?ligne=&depuis=&vers= : prix du tronçon. POST : signaler un prix (contributeur, F7).
    Une course (woro-woro) se désigne par `vehicule`, `depuis_lieu` et `vers_lieu` à la place de la ligne."""
    data = request.query_params if request.method == "GET" else request.data
    try:
        if data.get("vehicule"):
            troncon, vehicule, libelle = resoudre_course(data)
            ligne, version = None, None
        else:
            troncon, ligne, libelle = resoudre(data)
            vehicule, version = ligne.agence.type, ligne.version.numero
        if request.method == "GET":
            return Response({"libelle": libelle, **calcul.estimation(troncon, vehicule=vehicule)})
        maintenant = timezone.now()
        montant = _montant(data.get("montant_fcfa"), vehicule)
        paye = _heure_paiement(data.get("paye_le"), maintenant)
        refus = calcul.refus_limites(request.user, troncon, maintenant)  # RG05
        if refus:
            raise Refus({"detail": refus}, status.HTTP_429_TOO_MANY_REQUESTS)
    except Refus as e:
        return Response(e.erreurs, status=e.code)

    ref = calcul.reference(troncon, maintenant)
    r = FareReport.objects.create(
        user=request.user, ligne_gtfs_id=troncon.ligne, depuis_gtfs_stop_id=troncon.depuis,
        vers_gtfs_stop_id=troncon.vers, depuis_lieu=troncon.depuis_lieu, vers_lieu=troncon.vers_lieu,
        type_vehicule=vehicule, version_numero=version or 0,
        libelle=libelle[:500], montant_fcfa=montant, paye_le=paye, cree_le=maintenant, reference_fcfa=ref,
        statut=S.A_VERIFIER if calcul.est_aberrant(montant, ref) else S.VALIDE)  # RG04
    return Response({**_public(r), "message": MESSAGES[r.statut],
                     "prix": calcul.estimation(troncon, vehicule=vehicule)},
                    status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def fare_detail(request, pk):
    """Supprimer son signalement, pendant 1 h ; ensuite il est gelé (RG13)."""
    try:
        r = FareReport.objects.get(pk=pk, user=request.user)
    except FareReport.DoesNotExist:
        return Response({"detail": "Signalement introuvable."}, status=status.HTTP_404_NOT_FOUND)
    if r.statut == S.SUPPRIME:
        return Response(status=status.HTTP_204_NO_CONTENT)
    if timezone.now() > calcul.supprimable_jusqu_a(r):
        return Response({"detail": "Ce signalement a plus d'une heure : il ne peut plus être supprimé."},
                        status=status.HTTP_403_FORBIDDEN)
    r.statut = S.SUPPRIME
    r.save(update_fields=["statut"])
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_fares(request):
    """Ses signalements des 30 derniers jours (les supprimés exclus)."""
    rows = (FareReport.objects.filter(user=request.user, cree_le__gte=timezone.now() - timedelta(days=30))
            .exclude(statut=S.SUPPRIME).order_by("-cree_le")[:100])
    return Response({"signalements": [_public(r) for r in rows]})
