"""API publique en lecture du réseau (cahier §7.4) : versions, lignes, arrêts, corrections.

Chaque requête porte sur une version : `?version=N`, sinon la version publiée, sinon la plus récente
(tant qu'aucune n'est publiée, en développement).
"""
from collections import defaultdict

from django.db.models import Count
from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404, HttpResponse
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from comptes.throttling import ComptesThrottle
from prix.affichage import prix_ligne
from routing import engine

from . import lieux, phrase
from .compare import compare
from .corridor import LIGNES_TEMOIGNAGE
from .models import DatasetVersion, Route, SearchLog, Stop, StopTime, Trip


def resolve_version(request):
    numero = request.query_params.get("version")
    if numero:
        try:
            return DatasetVersion.objects.get(numero=int(numero))
        except (ValueError, DatasetVersion.DoesNotExist):
            raise Http404("version inconnue")
    v = (DatasetVersion.objects.filter(publiee=True).order_by("-numero").first()
         or DatasetVersion.objects.order_by("-numero").first())
    if v is None:
        raise Http404("aucune version importée")
    return v


def version_info(v):
    return {"numero": v.numero, "libelle": v.libelle, "publiee": v.publiee,
            "cree_le": v.cree_le, "source": v.source}


@api_view(["GET"])
def versions(request):
    rows = DatasetVersion.objects.annotate(nb_corrections=Count("corrections")).order_by("-numero")
    return Response([{**version_info(v), "nb_corrections": v.nb_corrections, "rapport": v.rapport} for v in rows])


@api_view(["GET"])
def compare_versions(request):
    """`?de=4&vers=5`. Par défaut : de la version publiée (sinon l'avant-dernière) vers la plus récente."""
    def by_numero(key):
        try:
            return DatasetVersion.objects.get(numero=int(request.query_params[key]))
        except (ValueError, DatasetVersion.DoesNotExist):
            raise Http404(f"version inconnue : {request.query_params[key]}")

    new = by_numero("vers") if "vers" in request.query_params else DatasetVersion.objects.order_by("-numero").first()
    if new is None:
        raise Http404("aucune version importée")
    if "de" in request.query_params:
        old = by_numero("de")
    else:
        old = (DatasetVersion.objects.filter(publiee=True).exclude(pk=new.pk).first()
               or DatasetVersion.objects.filter(numero__lt=new.numero).order_by("-numero").first())
    if old is None:
        raise Http404("aucune version à laquelle comparer")
    return Response(compare(old, new))


@api_view(["GET"])
def corrections(request):
    v = resolve_version(request)
    return Response({"version": version_info(v),
                     "corrections": list(v.corrections.order_by("id").values("type", "description", "source"))})


# Tracés de la liste simplifiés à ~5 m et arrondis à ~1 m : 2,6 fois moins lourds,
# sans différence visible à l'échelle de la ville. Le détail d'une ligne garde le tracé exact.
SIMPLIFY_DEG = 0.00005


def _light(shape):
    return [[round(x, 5), round(y, 5)] for x, y in shape.simplify(SIMPLIFY_DEG).coords]


@api_view(["GET"])
def routes(request):
    """Lignes en GeoJSON : un tracé simplifié par sens. Filtre facultatif `?type=gbaka` ;
    `?trace=0` renvoie les lignes sans tracé (geometry null), pour une simple liste."""
    v = resolve_version(request)
    with_shape = request.query_params.get("trace") != "0"
    qs = Route.objects.filter(version=v).select_related("agence")
    if with_shape:
        qs = qs.prefetch_related("trajets")
    if request.query_params.get("type"):
        qs = qs.filter(agence__type=request.query_params["type"])
    features = []
    for r in qs.order_by("nom"):
        lines = [_light(t.shape) for t in r.trajets.all() if t.shape] if with_shape else []
        features.append({
            "type": "Feature", "id": r.pk,
            "geometry": {"type": "MultiLineString", "coordinates": lines} if lines else None,
            "properties": {"id": r.pk, "slug": r.slug, "nom": r.nom, "type": r.agence.type, "agence": r.agence.nom,
                           "statut": r.statut},
        })
    return Response({"type": "FeatureCollection", "version": version_info(v), "features": features})


@api_view(["GET"])
def route_detail(request, pk=None, slug=None):
    """Une ligne (par id, ou par slug dans la version courante) et, pour chaque sens : arrêts dans l'ordre avec le
    temps depuis le départ, tracé, attente et durée par tranche horaire (F5)."""
    try:
        if slug is not None:
            r = Route.objects.select_related("agence", "version").get(version=resolve_version(request), slug=slug)
        else:
            r = Route.objects.select_related("agence", "version").get(pk=pk)
    except Route.DoesNotExist:
        raise Http404("ligne inconnue")
    sens = []
    for t in Trip.objects.filter(ligne=r).order_by("gtfs_id"):
        passages = list(StopTime.objects.filter(trajet=t).select_related("arret").order_by("sequence"))
        info = {
            "direction": t.direction,
            "intervalle_estime_s": t.intervalle_estime_s,
            "trace": t.shape.coords if t.shape else None,
            "arrets": [{"id": p.arret_id, "slug": p.arret.slug, "nom": p.arret.nom,
                        "lon": p.arret.position.x, "lat": p.arret.position.y,
                        "minutes": round(p.temps_depuis_depart_s / 60, 1)} for p in passages],
        }
        if len(passages) > 1 and r.gtfs_id in LIGNES_TEMOIGNAGE:
            first, last = passages[0].arret.position, passages[-1].arret.position
            heading = "ouest" if last.x < first.x else "est"
            info["tranches"] = engine.slot_tables(heading, passages[-1].temps_depuis_depart_s)
        sens.append(info)
    return Response({"id": r.pk, "slug": r.slug, "nom": r.nom, "type": r.agence.type, "agence": r.agence.nom,
                     "statut": r.statut, "version": r.version.numero,
                     "tranches_source": ("Témoignage d'un usager du corridor Grand-Bassam ↔ Treichville, appliqué par "
                                         "sens (vers l'ouest ou vers l'est) ; estimations en attendant les signalements."
                                         if r.gtfs_id in LIGNES_TEMOIGNAGE else
                                         "Pas encore de témoignage sur l'attente et la durée pour cette ligne."),
                     "sens": sens, "prix": prix_ligne(r)})


NEAR_M = 2000


def _point(params):
    try:
        lat, lng = float(params["lat"]), float(params["lng"])
    except (KeyError, TypeError, ValueError):
        return None
    return (lat, lng) if -90 <= lat <= 90 and -180 <= lng <= 180 else None


@api_view(["GET"])
def places_resolve(request):
    """`?q=texte&lat=&lng=&limit=3` : au plus `limit` lieux (3 par défaut, 8 au plus), arrêts du réseau et points
    d'intérêt OpenStreetMap, avec leur score (cahier §8.2, voir transport/lieux.py). `auto` : le premier peut être
    choisi d'office. Sans `q` mais avec `lat,lng` : les arrêts desservis à moins de 2 km, du plus proche au plus loin.
    """
    v = resolve_version(request)
    text = request.query_params.get("q", "")[:200]
    try:
        limit = min(max(int(request.query_params.get("limit", 3)), 1), 8)
    except ValueError:
        limit = 3
    here = _point(request.query_params)
    if not text.strip() and here:
        # « Près de moi » : les arrêts desservis les plus proches, à 2 km au plus.
        places, _ = lieux.stop_places(v)
        near = sorted(((engine.distance_m(here, (p["lat"], p["lon"])), p) for p in places.values() if p["lignes"]),
                      key=lambda f: f[0])
        return Response({"version": v.numero, "requete": "", "auto": False, "lieux": [
            lieux.public(p, distance_m=round(d)) for d, p in near[:limit] if d <= NEAR_M]})
    found, auto = lieux.resolve(v, text, here, limit)
    return Response({"version": v.numero, "requete": text, "auto": auto, "lieux": found})


class RechercheThrottle(ComptesThrottle):
    scope = "recherche"


@api_view(["POST"])
@throttle_classes([RechercheThrottle])
def query_parse(request):
    """POST {q, lat?, lng?} : une phrase (« de Yop Sicogi à l'ESATIC ») découpée en départ et destination, chacun avec
    ses lieux candidats et `auto` (choisi d'office). `methode` : regex, ia ou aucune (la phrase entière est alors
    cherchée comme destination). Le modèle de langage n'est appelé que si les expressions régulières échouent, ou si
    l'un des deux morceaux ne donne aucun lieu.
    """
    v = resolve_version(request)
    text = str(request.data.get("q", ""))[:200].strip()
    if not text:
        return Response({"detail": "q manquant"}, status=400)
    here = _point(request.data)
    split = phrase.split_regex(text)
    methode = "regex" if split else "aucune"
    depart, destination = split or (None, text)

    def side(part, commune=None, near=None):
        if not part:
            return None
        found, auto = lieux.resolve(v, part, near, 5, commune)
        return {"texte": part, "auto": auto, "lieux": found}

    res_a, res_b = side(depart, near=here), side(destination)
    if (not split or (res_a and not res_a["lieux"]) or not res_b["lieux"]) and phrase.llm_enabled():
        llm = phrase.split_llm(text)
        if llm:
            methode = "ia"
            res_a = side(llm["depart"], llm["commune_depart"], here)
            res_b = side(llm["destination"], llm["commune_destination"]) or res_b
    return Response({"version": v.numero, "requete": text, "methode": methode,
                     "depart": res_a, "destination": res_b})


@api_view(["POST"])
@throttle_classes([RechercheThrottle])
def query_log(request):
    """POST {requete, methode?, propositions: [...], choix: {...}|null} : le lieu choisi parmi les propositions
    (journal F2, pour mesurer la recherche sur de vraies requêtes). Ni compte, ni position, ni adresse IP."""
    d = request.data
    requete = str(d.get("requete", "")).strip()[:200]
    props = d.get("propositions") or []
    choix = d.get("choix")
    if not requete or not isinstance(props, list) or not (choix is None or isinstance(choix, dict)):
        return Response({"detail": "requête invalide"}, status=400)

    def keep(p):
        return {k: p[k][:200] for k in ("type", "slug", "id", "nom") if isinstance(p, dict)
                and isinstance(p.get(k), str)}

    methode = d.get("methode") if d.get("methode") in SearchLog.Methode.values else SearchLog.Methode.SAISIE
    entry = SearchLog.objects.create(requete=requete, methode=methode,
                                     propositions=[keep(p) for p in props[:8]],
                                     choix=keep(choix) if choix else None)
    return Response({"id": entry.pk}, status=201)


@api_view(["GET"])
def place_detail(request, slug):
    """Un lieu (ses arrêts, un par sens) et les lignes qui y passent, avec la direction (F5, page d'arrêt)."""
    v = resolve_version(request)
    stops_here = list(Stop.objects.filter(version=v, slug=slug))
    if not stops_here:
        raise Http404("lieu inconnu")
    passages = (StopTime.objects.filter(arret__in=stops_here)
                .select_related("trajet__ligne__agence").order_by("trajet__ligne__nom", "trajet__direction"))
    lignes = {}
    for p in passages:
        r = p.trajet.ligne
        entry = lignes.setdefault(r.pk, {"slug": r.slug, "nom": r.nom, "type": r.agence.type, "statut": r.statut,
                                         "directions": []})
        if p.trajet.direction not in entry["directions"]:
            entry["directions"].append(p.trajet.direction)
    first = stops_here[0]
    lat = sum(s.position.y for s in stops_here) / len(stops_here)
    lon = sum(s.position.x for s in stops_here) / len(stops_here)
    return Response({
        "slug": slug, "nom": first.nom, "commune": first.commune or lieux.zone_of(lat, lon), "version": v.numero,
        "alias": sorted({a for s in stops_here for a in s.alias}),
        "lat": lat, "lon": lon,
        "arrets": [{"id": s.pk, "lat": s.position.y, "lon": s.position.x} for s in stops_here],
        "lignes": list(lignes.values()),
    })


@api_view(["GET"])
def stops(request):
    """Arrêts en GeoJSON, avec le nombre de lignes qui les desservent (0 = arrêt isolé)."""
    v = resolve_version(request)
    served = defaultdict(set)
    for arret_id, ligne_id in StopTime.objects.filter(trajet__ligne__version=v).values_list(
            "arret_id", "trajet__ligne_id"):
        served[arret_id].add(ligne_id)
    features = [{
        "type": "Feature", "id": s.pk,
        "geometry": {"type": "Point", "coordinates": [s.position.x, s.position.y]},
        "properties": {"id": s.pk, "nom": s.nom, "nb_lignes": len(served[s.pk])},
    } for s in Stop.objects.filter(version=v)]
    return Response({"type": "FeatureCollection", "version": version_info(v), "features": features})


@api_view(["GET"])
def stop_detail(request, pk):
    """Un arrêt et les lignes qui le desservent, par sens, avec le temps depuis le départ."""
    try:
        s = Stop.objects.get(pk=pk)
    except Stop.DoesNotExist:
        raise Http404("arrêt inconnu")
    passages = (StopTime.objects.filter(arret=s)
                .select_related("trajet__ligne__agence").order_by("trajet__ligne__nom", "trajet__direction"))
    return Response({
        "id": s.pk, "nom": s.nom, "lon": s.position.x, "lat": s.position.y, "version": s.version.numero,
        "passages": [{"ligne_id": p.trajet.ligne_id, "ligne": p.trajet.ligne.nom,
                      "type": p.trajet.ligne.agence.type, "statut": p.trajet.ligne.statut,
                      "direction": p.trajet.direction,
                      "minutes": round(p.temps_depuis_depart_s / 60, 1)} for p in passages],
    })


@staff_member_required
def export_dataset(request):
    """Jeu de données publié (F13) de la version courante, en un zip ; réservé à l'administration."""
    from routing.loader import current_version
    from . import publication
    version = current_version()
    if version is None:
        raise Http404("aucune version")
    data = publication.archive(publication.fichiers(version))
    response = HttpResponse(data, content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="babi-transit-v{version.numero}.zip"'
    return response
