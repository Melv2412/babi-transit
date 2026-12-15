"""API des signalements de correction (cahier F8, §7.4).

POST /api/corrections/               signaler (contributeur) ; GET reste le journal des corrections d'une version
GET  /api/corrections/open/          signalements en attente d'une ligne (`ligne`) ou d'un lieu (`lieu`), public
POST /api/corrections/{id}/confirm/  confirmer celui d'un autre contributeur, en un clic
GET  /api/corrections/mine/          ses signalements des 90 derniers jours

Le client désigne la cible avec les identifiants de l'API (`ligne` = id de ligne, `lieu` = slug d'arrêt) ;
le serveur les traduit en identifiants GTFS stables.
"""
from datetime import timedelta

from django.contrib.gis.geos import Point
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from transport import api as transport_api
from transport.models import Agency, DatasetVersion, Route, Stop

from .models import Confirmation, CorrectionReport

T = CorrectionReport.Type
S = CorrectionReport.Statut

PAR_JOUR = 20  # anti-spam (Hypothèse, comme RG05)
PRIORITE = 3  # RG07 : 3 contributeurs différents (l'auteur et 2 confirmations) → tête de la file
# Grand Abidjan, Grand-Bassam et Bingerville compris : un point hors de ce cadre est une erreur de saisie.
CADRE = ((5.10, 5.65), (-4.35, -3.60))
TEXTE_MAX = 300

CIBLE_LIGNE = {T.ARRET_MANQUANT, T.LIGNE_INEXISTANTE, T.LIGNE_MODIFIEE}
CIBLE_LIEU = {T.ARRET_DEPLACE, T.NOM_ARRET}
VEHICULES = {Agency.Type.GBAKA, Agency.Type.VOITURE_6, Agency.Type.WORO_COMMUNAL}


class Refus(Exception):
    def __init__(self, erreurs, code=status.HTTP_400_BAD_REQUEST):
        self.erreurs, self.code = erreurs, code


def _texte(data, cle, requis=True, maxi=TEXTE_MAX):
    valeur = str(data.get(cle) or "").strip()
    if requis and not valeur:
        raise Refus({cle: "à remplir"})
    if len(valeur) > maxi:
        raise Refus({cle: f"{maxi} caractères au plus"})
    return valeur


def _position(data):
    p = data.get("position")
    try:
        lat, lon = float(p["lat"]), float(p["lon"])
    except (TypeError, KeyError, ValueError):
        raise Refus({"position": "touche la carte pour placer le point"})
    (lat_min, lat_max), (lon_min, lon_max) = CADRE
    if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
        raise Refus({"position": "ce point est hors de la zone d'Abidjan"})
    return Point(lon, lat, srid=4326)


def _ligne(data):
    try:
        return Route.objects.select_related("version").get(pk=int(data.get("ligne")))
    except (TypeError, ValueError):
        raise Refus({"ligne": "attendu : un identifiant"})
    except Route.DoesNotExist:
        raise Refus({"ligne": "ligne inconnue"}, status.HTTP_404_NOT_FOUND)


def _lieu(request, slug):
    v = transport_api.resolve_version(request)
    arrets = list(Stop.objects.filter(version=v, slug=str(slug or "")).order_by("gtfs_stop_id"))
    if not arrets:
        raise Refus({"lieu": "arrêt inconnu"}, status.HTTP_404_NOT_FOUND)
    return v, arrets


def _construire(request, data):
    """Un CorrectionReport non enregistré, validé selon son type."""
    try:
        type_ = T(data.get("type"))
    except ValueError:
        raise Refus({"type": "type de correction inconnu"})
    r = CorrectionReport(user=request.user, type=type_)
    description = _texte(data, "description", requis=type_ == T.LIGNE_MODIFIEE, maxi=1000)
    payload = {"description": description} if description else {}

    if type_ in CIBLE_LIGNE:
        ligne = _ligne(data)
        r.ligne_gtfs_id, r.version_numero, r.libelle = ligne.gtfs_id, ligne.version.numero, ligne.nom[:TEXTE_MAX]
        if type_ == T.ARRET_MANQUANT:
            r.position = _position(data)
            payload["nom"] = _texte(data, "nom", maxi=100)
    elif type_ in CIBLE_LIEU:
        version, arrets = _lieu(request, data.get("lieu"))
        r.arrets_gtfs_ids = [a.gtfs_stop_id for a in arrets]
        r.version_numero, r.libelle = version.numero, arrets[0].nom[:TEXTE_MAX]
        if type_ == T.ARRET_DEPLACE:
            r.position = _position(data)
        else:
            payload["alias"] = _texte(data, "alias", maxi=100)
    else:  # nouvelle ligne
        vehicule = data.get("vehicule")
        if vehicule not in VEHICULES:
            raise Refus({"vehicule": "choisis le type de véhicule"})
        depart, arrivee = _texte(data, "depart", maxi=100), _texte(data, "arrivee", maxi=100)
        payload.update(vehicule=vehicule, depart=depart, arrivee=arrivee)
        arrets = _texte(data, "arrets", requis=False, maxi=1000)
        if arrets:
            payload["arrets"] = arrets
        r.version_numero = transport_api.resolve_version(request).numero
        r.libelle = f"{depart} → {arrivee}"[:TEXTE_MAX]
    r.payload = payload
    return r


def _doublon(r):
    """Le même contributeur a déjà un signalement en attente du même type sur la même cible."""
    qs = CorrectionReport.objects.filter(user=r.user, type=r.type, statut=S.EN_ATTENTE)
    if r.type in CIBLE_LIGNE:
        qs = qs.filter(ligne_gtfs_id=r.ligne_gtfs_id)
    elif r.type in CIBLE_LIEU:
        qs = qs.filter(arrets_gtfs_ids__overlap=r.arrets_gtfs_ids)
    else:
        qs = qs.filter(libelle=r.libelle)
    if r.type == T.ARRET_MANQUANT:
        qs = qs.filter(payload__nom__iexact=r.payload["nom"])
    if r.type == T.NOM_ARRET:
        qs = qs.filter(payload__alias__iexact=r.payload["alias"])
    return qs.exists()


def resume(r):
    """Une phrase pour les autres contributeurs."""
    p = r.payload
    return {
        T.ARRET_MANQUANT: f"Arrêt manquant : {p.get('nom', '')}",
        T.ARRET_DEPLACE: "L'arrêt est mal placé sur la carte",
        T.NOM_ARRET: f"Aussi appelé « {p.get('alias', '')} »",
        T.LIGNE_INEXISTANTE: "Cette ligne n'existe plus",
        T.LIGNE_MODIFIEE: "Le trajet de cette ligne a changé",
        T.NOUVELLE_LIGNE: f"Nouvelle ligne : {r.libelle}",
    }[r.type]


def _public(r):
    out = {"id": r.pk, "type": r.type, "libelle": r.libelle, "resume": resume(r),
           "description": r.payload.get("description", ""), "nb_confirmations": r.nb_confirmations,
           "cree_le": r.cree_le, "statut": r.statut,
           # Corrigée quand la version qui l'intègre, ou une suivante, est publiée (F11).
           "corrigee": bool(r.appliquee_dans) and DatasetVersion.objects.filter(
               publiee=True, numero__gte=r.appliquee_dans).exists()}
    if r.position:
        out["position"] = {"lat": r.position.y, "lon": r.position.x}
    return out


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedOrReadOnly])
def corrections(request):
    """GET : journal des corrections d'une version (transport). POST : signaler une correction (F8)."""
    if request.method == "GET":
        return transport_api.corrections(request._request)
    maintenant = timezone.now()
    try:
        r = _construire(request, request.data)
        if CorrectionReport.objects.filter(user=request.user, cree_le__gte=maintenant - timedelta(days=1)).count() >= PAR_JOUR:
            raise Refus({"detail": f"Tu as déjà fait {PAR_JOUR} signalements aujourd'hui. Merci, reviens demain !"},
                        status.HTTP_429_TOO_MANY_REQUESTS)
        if _doublon(r):
            raise Refus({"detail": "Tu as déjà signalé ça : c'est en attente de vérification."},
                        status.HTTP_409_CONFLICT)
    except Refus as e:
        return Response(e.erreurs, status=e.code)
    r.cree_le = maintenant
    r.save()
    return Response({**_public(r), "message": "Merci ! Ta correction sera vérifiée avant d'être appliquée."},
                    status=status.HTTP_201_CREATED)


@api_view(["GET"])
def open_corrections(request):
    """Les signalements en attente d'une ligne (`?ligne=id`), d'un lieu (`?lieu=slug`), ou à défaut les
    nouvelles lignes proposées ; sans leurs auteurs."""
    qs = CorrectionReport.objects.filter(statut=S.EN_ATTENTE)
    try:
        if request.query_params.get("ligne"):
            qs = qs.filter(ligne_gtfs_id=_ligne(request.query_params).gtfs_id)
        elif request.query_params.get("lieu"):
            _, arrets = _lieu(request, request.query_params["lieu"])
            qs = qs.filter(arrets_gtfs_ids__overlap=[a.gtfs_stop_id for a in arrets])
        else:
            qs = qs.filter(type=T.NOUVELLE_LIGNE)
    except Refus as e:
        return Response(e.erreurs, status=e.code)
    return Response({"signalements": [_public(r) for r in qs.order_by("-nb_confirmations", "-cree_le")[:50]]})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def confirm(request, pk):
    """Confirmer le signalement d'un autre contributeur (F8) ; à 2 confirmations, il passe en tête (RG07)."""
    try:
        r = CorrectionReport.objects.get(pk=pk)
    except CorrectionReport.DoesNotExist:
        return Response({"detail": "Signalement introuvable."}, status=status.HTTP_404_NOT_FOUND)
    if r.statut != S.EN_ATTENTE:
        return Response({"detail": "Ce signalement a déjà été traité."}, status=status.HTTP_409_CONFLICT)
    if r.user_id == request.user.pk:
        return Response({"detail": "C'est ton propre signalement."}, status=status.HTTP_400_BAD_REQUEST)
    try:
        with transaction.atomic():
            Confirmation.objects.create(report=r, user=request.user)
            CorrectionReport.objects.filter(pk=r.pk).update(nb_confirmations=F("nb_confirmations") + 1)
    except IntegrityError:
        pass  # déjà confirmé : même réponse, sans compter deux fois
    r.refresh_from_db()
    return Response({**_public(r), "message": "Merci, c'est confirmé."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_corrections(request):
    """Ses signalements de correction des 90 derniers jours, avec leur statut."""
    rows = (CorrectionReport.objects.filter(user=request.user, cree_le__gte=timezone.now() - timedelta(days=90))
            .order_by("-cree_le")[:100])
    return Response({"signalements": [_public(r) for r in rows]})
