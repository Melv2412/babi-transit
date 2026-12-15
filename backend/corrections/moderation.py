"""Modération (cahier F11) : reporter les signalements validés dans un brouillon de version, puis le publier.

Le brouillon est une copie complète de la version publiée (identifiants GTFS conservés, donc les prix signalés
restent attachés). L'administrateur y applique les signalements, le vérifie (comparaison avant publication), le
retouche au besoin dans l'admin, puis le publie. Chaque changement est consigné dans le journal des corrections
de la version (RG08).

Appliqués automatiquement : arrêt déplacé, autre nom d'arrêt, arrêt manquant sur une ligne, ligne disparue.
Ligne modifiée et nouvelle ligne demandent une saisie : l'administrateur les reporte à la main.
"""
import re

from django.contrib.gis.geos import Point
from django.db import connection, transaction
from django.db.models import F, Q
from django.utils import timezone

from routing.engine import distance_m
from transport.models import Agency, Correction, DatasetVersion, Route, Stop, StopTime, Trip
from transport.slugs import PLACE_RADIUS_M, ascii_slug

from .models import Confirmation, CorrectionReport

T = CorrectionReport.Type
S = CorrectionReport.Statut

DETOUR_MAX_M = 1000  # un arrêt manquant qui allonge le trajet de plus que ça n'est pas sur cette ligne
AUTOMATIQUES = {T.ARRET_DEPLACE, T.NOM_ARRET, T.ARRET_MANQUANT, T.LIGNE_INEXISTANTE}


class Inapplicable(Exception):
    pass


def _colonnes(model, *exclues):
    return [f.column for f in model._meta.concrete_fields if not f.primary_key and f.column not in exclues]


def copier(old, new):
    """Copie le réseau de `old` dans `new`, en SQL : quelques secondes pour tout Abidjan."""
    def table(m):
        return m._meta.db_table

    with connection.cursor() as c:
        for model in (Agency, Stop, Correction):
            cols = ", ".join(_colonnes(model, "version_id"))
            c.execute(f"INSERT INTO {table(model)} (version_id, {cols}) "
                      f"SELECT %s, {cols} FROM {table(model)} WHERE version_id = %s", [new.pk, old.pk])
        cols = _colonnes(Route, "version_id", "agence_id")
        c.execute(
            f"INSERT INTO {table(Route)} (version_id, agence_id, {', '.join(cols)}) "
            f"SELECT %s, na.id, {', '.join('r.' + x for x in cols)} FROM {table(Route)} r "
            f"JOIN {table(Agency)} oa ON oa.id = r.agence_id "
            f"JOIN {table(Agency)} na ON na.version_id = %s AND na.gtfs_id = oa.gtfs_id "
            f"WHERE r.version_id = %s", [new.pk, new.pk, old.pk])
        cols = _colonnes(Trip, "ligne_id")
        c.execute(
            f"INSERT INTO {table(Trip)} (ligne_id, {', '.join(cols)}) "
            f"SELECT nr.id, {', '.join('t.' + x for x in cols)} FROM {table(Trip)} t "
            f"JOIN {table(Route)} orr ON orr.id = t.ligne_id "
            f"JOIN {table(Route)} nr ON nr.version_id = %s AND nr.gtfs_id = orr.gtfs_id "
            f"WHERE orr.version_id = %s", [new.pk, old.pk])
        cols = _colonnes(StopTime, "trajet_id", "arret_id")
        c.execute(
            f"INSERT INTO {table(StopTime)} (trajet_id, arret_id, {', '.join(cols)}) "
            f"SELECT nt.id, ns.id, {', '.join('p.' + x for x in cols)} FROM {table(StopTime)} p "
            f"JOIN {table(Trip)} ot ON ot.id = p.trajet_id "
            f"JOIN {table(Route)} orr ON orr.id = ot.ligne_id "
            f"JOIN {table(Route)} nr ON nr.version_id = %s AND nr.gtfs_id = orr.gtfs_id "
            f"JOIN {table(Trip)} nt ON nt.ligne_id = nr.id AND nt.gtfs_id = ot.gtfs_id "
            f"JOIN {table(Stop)} os ON os.id = p.arret_id "
            f"JOIN {table(Stop)} ns ON ns.version_id = %s AND ns.gtfs_stop_id = os.gtfs_stop_id "
            f"WHERE orr.version_id = %s", [new.pk, new.pk, old.pk])


def brouillon():
    """(brouillon, remarque) : le brouillon en cours, ou une nouvelle copie de la version publiée."""
    publiee = DatasetVersion.objects.filter(publiee=True).order_by("-numero").first()
    remarque = ""
    if publiee is None:
        # L'app sert déjà la dernière version : on la marque publiée, sinon le brouillon la remplacerait.
        publiee = DatasetVersion.objects.order_by("-numero").first()
        if publiee is None:
            raise Inapplicable("aucune version importée")
        DatasetVersion.objects.filter(pk=publiee.pk).update(publiee=True)
        remarque = f"La version {publiee.numero}, celle que l'app utilisait, est maintenant marquée publiée. "
    derniere = DatasetVersion.objects.order_by("-numero").first()
    if not derniere.publiee and derniere.copie_de == publiee.numero:
        return derniere, remarque
    v = DatasetVersion.objects.create(
        numero=derniere.numero + 1, libelle=f"Corrections des usagers (copie de la v{publiee.numero})",
        source=publiee.source, sha256_source=publiee.sha256_source, copie_de=publiee.numero,
        rapport={"copie_de": publiee.numero})
    copier(publiee, v)
    return v, remarque


def _pos(stop):
    return (stop.position.y, stop.position.x)


def _arrets(r, v):
    arrets = list(Stop.objects.filter(version=v, gtfs_stop_id__in=r.arrets_gtfs_ids))
    if not arrets:
        raise Inapplicable("l'arrêt n'existe plus dans cette version")
    return arrets


def _deplacer(r, v):
    arrets = _arrets(r, v)
    lat = sum(s.position.y for s in arrets) / len(arrets)
    lon = sum(s.position.x for s in arrets) / len(arrets)
    dlat, dlon = r.position.y - lat, r.position.x - lon
    for s in arrets:  # les arrêts des deux sens gardent leur écart
        s.position = Point(s.position.x + dlon, s.position.y + dlat, srid=4326)
        s.save(update_fields=["position"])
    metres = distance_m((lat, lon), (r.position.y, r.position.x))
    return f"« {arrets[0].nom} » déplacé d'environ {round(metres)} m."


def _alias(r, v):
    alias = r.payload["alias"].strip()
    arrets = _arrets(r, v)
    for s in arrets:
        if alias.lower() != s.nom.lower() and alias.lower() not in (a.lower() for a in s.alias):
            s.alias = [*s.alias, alias]
            s.save(update_fields=["alias"])
    return f"« {alias} » ajouté comme autre nom de « {arrets[0].nom} »."


def _slug(v, nom, lat, lon):
    """Le slug du lieu de même nom à moins de PLACE_RADIUS_M, sinon un slug libre (transport.slugs)."""
    base = ascii_slug(nom)
    pris = set()
    for s in Stop.objects.filter(version=v).filter(Q(slug=base) | Q(slug__regex=rf"^{re.escape(base)}-[0-9]+$")):
        pris.add(s.slug)
        if ascii_slug(s.nom) == base and distance_m(_pos(s), (lat, lon)) <= PLACE_RADIUS_M:
            return s.slug
    slug, n = base, 1
    while slug in pris:
        n += 1
        slug = f"{base}-{n}"
    return slug


def _ajouter_arret(r, v):
    """L'arrêt est inséré dans chaque trajet de la ligne, là où il allonge le moins le trajet ; son temps est
    interpolé selon la distance entre ses deux voisins."""
    ligne = Route.objects.filter(version=v, gtfs_id=r.ligne_gtfs_id).first()
    if ligne is None:
        raise Inapplicable("la ligne n'existe plus dans cette version")
    nom, lat, lon = r.payload["nom"].strip(), r.position.y, r.position.x
    ici = (lat, lon)
    places = []
    for trajet in ligne.trajets.all():
        rows = list(trajet.passages.select_related("arret").order_by("sequence"))
        options = []
        for i in range(1, len(rows)):
            a, b = _pos(rows[i - 1].arret), _pos(rows[i].arret)
            d1, d2 = distance_m(a, ici), distance_m(ici, b)
            options.append((d1 + d2 - distance_m(a, b), i, d1, d2))
        if options and min(options)[0] <= DETOUR_MAX_M:
            places.append((trajet, rows, min(options)))
    if not places:
        raise Inapplicable(f"le point est à plus de {DETOUR_MAX_M} m du trajet de la ligne")
    arret = Stop.objects.create(version=v, gtfs_stop_id=f"bt-{r.pk}", nom=nom, slug=_slug(v, nom, lat, lon),
                                position=Point(lon, lat, srid=4326))
    entre = set()
    for trajet, rows, (_, i, d1, d2) in places:
        a, b = rows[i - 1], rows[i]
        temps = round(a.temps_depuis_depart_s + (b.temps_depuis_depart_s - a.temps_depuis_depart_s) * d1 / (d1 + d2))
        # Décalage en deux temps : (trajet, séquence) est unique.
        trajet.passages.filter(sequence__gte=i).update(sequence=F("sequence") + 100000)
        trajet.passages.filter(sequence__gte=100000).update(sequence=F("sequence") - 99999)
        StopTime.objects.create(trajet=trajet, arret=arret, sequence=i, temps_depuis_depart_s=temps)
        entre.add(f"{a.arret.nom} et {b.arret.nom}")
    return f"« {nom} » ajouté à « {ligne.nom} » ({len(places)} trajet(s)), entre {' / '.join(sorted(entre))}."


def _retirer_ligne(r, v):
    ligne = Route.objects.filter(version=v, gtfs_id=r.ligne_gtfs_id).first()
    if ligne is None:
        raise Inapplicable("la ligne est déjà absente de cette version")
    ligne.delete()
    return f"Ligne « {ligne.nom} » retirée : elle n'existe plus."


APPLIQUER = {T.ARRET_DEPLACE: _deplacer, T.NOM_ARRET: _alias, T.ARRET_MANQUANT: _ajouter_arret,
             T.LIGNE_INEXISTANTE: _retirer_ligne}


def source(r, admin):
    contributeurs = 1 + r.nb_confirmations
    return (f"Signalement d'usager n°{r.pk} ({contributeurs} contributeur{'s' if contributeurs > 1 else ''}), "
            f"validé par {admin} le {timezone.localdate():%d/%m/%Y}.")


def _consigner(r, v, admin, description):
    Correction.objects.create(version=v, type=f"signalement_{r.type}", description=description, source=source(r, admin))
    r.statut, r.appliquee_dans = S.VALIDE, v.numero
    r.decide_le = r.decide_le or timezone.now()
    r.save(update_fields=["statut", "appliquee_dans", "decide_le"])


def a_traiter(queryset):
    return queryset.filter(statut__in=[S.EN_ATTENTE, S.VALIDE], appliquee_dans__isnull=True).order_by("cree_le")


def appliquer(reports, admin):
    """Applique les signalements automatiques dans le brouillon. -> (brouillon, remarque, appliqués, refus)"""
    with transaction.atomic():
        v, remarque = brouillon()
        faits, refus = [], []
        for r in reports:
            if r.type not in AUTOMATIQUES:
                refus.append((r, "à reporter à la main dans le brouillon, puis « Noter comme reporté à la main »"))
                continue
            try:
                with transaction.atomic():
                    _consigner(r, v, admin, APPLIQUER[r.type](r, v))
                faits.append(r)
            except Inapplicable as e:
                refus.append((r, str(e)))
    return v, remarque, faits, refus


def noter_a_la_main(reports, admin):
    """Consigne des signalements que l'administrateur a reportés lui-même dans le brouillon."""
    from .views import resume
    with transaction.atomic():
        v, remarque = brouillon()
        for r in reports:
            _consigner(r, v, admin, r.note_admin.strip() or f"{resume(r)} ({r.libelle}).")
    return v, remarque


def fusionner(reports):
    """Garde le plus confirmé (le plus ancien à égalité) ; les autres deviennent ses doublons, et leurs
    auteurs et confirmations comptent pour lui, une fois par contributeur."""
    reports = sorted(reports, key=lambda r: (-r.nb_confirmations, r.cree_le))
    garde, autres = reports[0], reports[1:]
    with transaction.atomic():
        users = {r.user_id for r in autres if r.user_id}
        users |= set(Confirmation.objects.filter(report__in=autres).values_list("user_id", flat=True))
        users.discard(garde.user_id)
        Confirmation.objects.bulk_create([Confirmation(report=garde, user_id=u) for u in users],
                                         ignore_conflicts=True)
        garde.nb_confirmations = garde.confirmations.count()
        garde.save(update_fields=["nb_confirmations"])
        for r in autres:
            r.statut, r.fusionne_avec, r.decide_le = S.FUSIONNE, garde, timezone.now()
            r.save(update_fields=["statut", "fusionne_avec", "decide_le"])
    return garde
