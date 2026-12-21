"""Règles des temps signalés (hypothèses de conception, à valider sur le terrain).

- bornes : une attente de 0 à 240 min ; une durée de 1 à 360 min, montée dans les 12 dernières heures ;
- limites (comme RG05) : un signalement par ligne, arrêt et heure ; 30 signalements par jour, attentes et durées
  confondues ;
- suppression pendant 1 h (comme RG13) ;
- affichage (comme RG03) : dès un signalement, « non confirmé » ; « confirmé » à partir de 3 contributeurs
  différents sur les 60 derniers jours.
Pas de signalement aberrant à modérer en V1 : les bornes suffisent, l'administrateur peut rejeter dans l'admin.
"""
from collections import defaultdict
from datetime import timedelta
from statistics import median

from django.utils import timezone

from prix.calcul import quantile
from routing.engine import SLOTS, Calibration

from .models import DurationReport, JourType, Statut, WaitReport

ATTENTE_MAX_MIN = 240
DUREE_MIN_S, DUREE_MAX_S = 60, 360 * 60
MONTEE_MAX_PASSE = timedelta(hours=12)
HORLOGE_TOLERANCE = timedelta(minutes=5)  # horloge du téléphone
UN_PAR_ARRET = timedelta(hours=1)
MAX_PAR_JOUR = 30
DELAI_SUPPRESSION = timedelta(hours=1)
FENETRE = timedelta(days=60)
CONFIRMATION_CONTRIBUTEURS = 3

TRANCHES = [f"{a:02d}-{b:02d}" for a, b in SLOTS]


def tranche_de(quand):
    """Tranche horaire (RG06) d'un instant, à l'heure d'Abidjan, par exemple « 06-12 »."""
    heure = timezone.localtime(quand).hour
    for (debut, fin), nom in zip(SLOTS, TRANCHES):
        if debut <= heure < fin:
            return nom
    return TRANCHES[-1]  # 00-04


def jour_type_de(quand):
    """« semaine » (lundi à vendredi) ou « weekend » (samedi, dimanche), à l'heure d'Abidjan."""
    return JourType.WEEKEND if timezone.localtime(quand).weekday() >= 5 else JourType.SEMAINE


def _du_jour(rows, jour_type):
    """Restreint à un type de jour. Les signalements d'avant cette distinction (jour_type vide) comptent dans les deux.
    jour_type vide ou inconnu : pas de restriction."""
    if jour_type not in (JourType.SEMAINE, JourType.WEEKEND):
        return rows
    return rows.filter(jour_type__in=[jour_type, ""])


def resume(valeurs):
    """Résumé de [(contributeur, valeur), ...] : statut, médiane, quartiles, nombres de signalements et de
    contributeurs. Un signalement sans compte (supprimé) compte comme un contributeur à lui seul."""
    if not valeurs:
        return {"statut": "inconnu", "mediane": None, "p25": None, "p75": None,
                "nb_signalements": 0, "nb_contributeurs": 0}
    triees = sorted(v for _, v in valeurs)
    nb = len({u if u is not None else f"r{i}" for i, (u, _) in enumerate(valeurs)})
    return {"statut": "confirme" if nb >= CONFIRMATION_CONTRIBUTEURS else "non_confirme",
            "mediane": round(median(triees), 1), "p25": round(quantile(triees, 0.25), 1),
            "p75": round(quantile(triees, 0.75), 1), "nb_signalements": len(valeurs), "nb_contributeurs": nb}


def _par_tranche(couples):
    """couples : [(tranche, contributeur, valeur)] -> les 7 tranches, chacune résumée (« inconnu » si vide)."""
    groupes = {t: [] for t in TRANCHES}
    for tranche, user, valeur in couples:
        groupes[tranche].append((user, valeur))
    return [{"tranche": t, **resume(groupes[t])} for t in TRANCHES]


def attentes_par_tranche(ligne_gtfs_id, direction, maintenant=None, jour_type=""):
    """Attente (minutes) par tranche horaire pour une ligne et un sens, sur 60 jours (`jour_type` : semaine ou weekend)."""
    maintenant = maintenant or timezone.now()
    rows = WaitReport.objects.filter(ligne_gtfs_id=ligne_gtfs_id, direction=direction, statut=Statut.VALIDE,
                                     signale_le__gte=maintenant - FENETRE)
    rows = _du_jour(rows, jour_type)
    return _par_tranche([(r.tranche, r.user_id, r.attente_min) for r in rows])


def durees_par_tranche(ligne_gtfs_id, direction, depuis="", vers="", maintenant=None, jour_type=""):
    """Durée par tranche horaire (en minutes pour un tronçon précis, sinon facteur appliqué au temps du GTFS).
    Le facteur (durée réelle / durée du GTFS) est celui que lit le moteur d'itinéraire (DURATION_TABLE)."""
    maintenant = maintenant or timezone.now()
    rows = DurationReport.objects.filter(ligne_gtfs_id=ligne_gtfs_id, direction=direction, statut=Statut.VALIDE,
                                         monte_le__gte=maintenant - FENETRE)
    rows = _du_jour(rows, jour_type)
    if depuis and vers:
        rows = rows.filter(depuis_gtfs_stop_id=depuis, vers_gtfs_stop_id=vers)
        return _par_tranche([(r.tranche, r.user_id, r.duree_s / 60) for r in rows])
    return _par_tranche([(r.tranche, r.user_id, r.duree_s / r.duree_gtfs_s) for r in rows if r.duree_gtfs_s])


def calibrage(version, maintenant=None, jour_type=""):
    """Ce que lit le moteur d'itinéraire : par ligne et par sens de `version`, les tranches **confirmées**
    (3 contributeurs sur 60 jours) avec leurs quartiles. Une tranche non confirmée garde le témoignage.
    Les durées sont des facteurs sur le temps du GTFS ; les attentes, des minutes.
    `jour_type` (semaine ou weekend) ne garde que les signalements de ce type de jour, plus ceux d'avant la
    distinction ; vide : tous. Le week-end, les tables du témoignage (qui décrivent la semaine) ne sont pas lues."""
    from transport.models import Route
    maintenant = maintenant or timezone.now()
    depuis = maintenant - FENETRE
    attentes, durees = defaultdict(list), defaultdict(list)
    for g, d, t, u, v in _du_jour(WaitReport.objects.filter(statut=Statut.VALIDE, signale_le__gte=depuis),
                                  jour_type).values_list(
            "ligne_gtfs_id", "direction", "tranche", "user_id", "attente_min"):
        attentes[(g, d, t)].append((u, v))
    for g, d, t, u, s, gtfs in _du_jour(DurationReport.objects.filter(
            statut=Statut.VALIDE, monte_le__gte=depuis, duree_gtfs_s__gt=0), jour_type).values_list(
            "ligne_gtfs_id", "direction", "tranche", "user_id", "duree_s", "duree_gtfs_s"):
        durees[(g, d, t)].append((u, s / gtfs))
    sans_temoignage = jour_type == JourType.WEEKEND  # le témoignage décrit la semaine (Melvin, 20/12/2026)
    if not attentes and not durees:
        return Calibration(sans_temoignage=sans_temoignage)
    lignes = {g: pk for pk, g in Route.objects.filter(
        version=version, gtfs_id__in={k[0] for k in [*attentes, *durees]}).values_list("pk", "gtfs_id")}

    def table(groupes):
        out = {}
        for (g, d, t), valeurs in groupes.items():
            r = resume(valeurs)
            if r["statut"] == "confirme" and g in lignes:
                out.setdefault((lignes[g], d), {})[TRANCHES.index(t)] = (r["p25"], r["mediane"], r["p75"])
        return out
    return Calibration(waits=table(attentes), factors=table(durees), sans_temoignage=sans_temoignage)


def refus_limites(user, modele, filtre, champ_date, maintenant):
    """Message de refus (limites par arrêt et par jour), ou None. `filtre` désigne l'arrêt ou le tronçon."""
    a_moi = modele.objects.filter(user=user).exclude(statut=Statut.SUPPRIME)
    if a_moi.filter(**filtre, **{f"{champ_date}__gt": maintenant - UN_PAR_ARRET}).exists():
        return "Tu as déjà signalé ce temps il y a moins d'une heure."
    hier = maintenant - timedelta(days=1)
    total = sum(m.objects.filter(user=user, **{f"{c}__gt": hier}).exclude(statut=Statut.SUPPRIME).count()
                for m, c in ((WaitReport, "signale_le"), (DurationReport, "cree_le")))
    if total >= MAX_PAR_JOUR:
        return f"Tu as atteint la limite de {MAX_PAR_JOUR} signalements en 24 heures. Merci pour ton aide !"
    return None


def supprimable_jusqu_a(rapport):
    return (getattr(rapport, "signale_le", None) or rapport.cree_le) + DELAI_SUPPRESSION
