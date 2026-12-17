"""Règles des prix signalés : RG02, RG03, RG04, RG05, RG12, RG13 et l'estimation du §8.3.

Seul le classement à l'arrivée (valide ou à vérifier) est enregistré. Le prix affiché, son statut et la
confirmation d'un prix aberrant se recalculent à chaque lecture à partir des signalements : une
suppression (RG13) ou une décision de l'administrateur s'applique donc tout de suite.
"""
from dataclasses import dataclass
from datetime import timedelta
from statistics import median

from django.utils import timezone

from .models import FareReport

S = FareReport.Statut

MIN_FCFA, MAX_FCFA = 50, 5000  # RG02
FENETRE = timedelta(days=60)  # RG03, RG04, §8.3
CONFIRMATION_CONTRIBUTEURS = 3  # RG03
TOLERANCE_ABERRANT = 0.25  # RG04 : ±25 % de la valeur signalée
CONFIRMATIONS_ABERRANT = 2  # RG04 : deux autres signalements
ABERRANTS_AVANT_ADMIN = 5  # RG04 : au-delà, l'administrateur tranche
UN_PAR_TRONCON = timedelta(hours=1)  # RG05
MAX_PAR_JOUR = 30  # RG05
DELAI_SUPPRESSION = timedelta(hours=1)  # RG13
PAIEMENT_MAX_PASSE = timedelta(hours=2)  # F7 : heure modifiable dans les 2 dernières heures
PAIEMENT_MAX_FUTUR = timedelta(minutes=5)  # tolérance d'horloge du téléphone

COMPTES = (S.VALIDE, S.A_VERIFIER)  # ni supprimés (RG13) ni rejetés

# Les prix sont des montants ronds (terrain) : des centaines pour tous les véhicules ; le woro-woro communal
# (Bassam, ou une course dans une commune) peut aussi coûter 250.
COURSES_COMMUNALES = ("woro_communal", "woro_bassam")


def est_rond(montant, vehicule=""):
    return montant % 100 == 0 or (vehicule in COURSES_COMMUNALES and montant == 250)


def arrondi(montant, vehicule=""):
    """Le prix rond le plus proche (0,5 vers le haut) : 100 FCFA, ou 50 pour un woro-woro communal (250 existe)."""
    pas = 50 if vehicule in COURSES_COMMUNALES else 100
    return int(montant / pas + 0.5) * pas


@dataclass(frozen=True)
class Troncon:
    ligne: str
    depuis: str = ""
    vers: str = ""
    depuis_lieu: str = ""  # course : lieux à la place de la ligne et des arrêts
    vers_lieu: str = ""

    def filtre(self):
        return {"ligne_gtfs_id": self.ligne, "depuis_gtfs_stop_id": self.depuis, "vers_gtfs_stop_id": self.vers,
                "depuis_lieu": self.depuis_lieu, "vers_lieu": self.vers_lieu}


def quantile(valeurs, q):
    """Quantile par interpolation linéaire, sur des valeurs triées."""
    if len(valeurs) == 1:
        return float(valeurs[0])
    pos = (len(valeurs) - 1) * q
    bas = int(pos)
    haut = min(bas + 1, len(valeurs) - 1)
    return valeurs[bas] + (valeurs[haut] - valeurs[bas]) * (pos - bas)


def _contributeurs_valides(user_ids):
    """Parmi ces contributeurs, ceux qui ont au moins un signalement valide (RG04, confirmateurs)."""
    return set(FareReport.objects.filter(user_id__in=user_ids, statut=S.VALIDE)
               .values_list("user_id", flat=True).distinct())


def _cluster_confirme(aberrants):
    """Le prix aberrant le plus récent confirmé selon RG04 : (signalements du groupe, début) ou None."""
    if not aberrants or len(aberrants) > ABERRANTS_AVANT_ADMIN:
        return None
    eligibles = _contributeurs_valides({r.user_id for r in aberrants if r.user_id})
    for initial in sorted(aberrants, key=lambda r: r.paye_le, reverse=True):
        ecart = initial.montant_fcfa * TOLERANCE_ABERRANT
        confirmations = {}
        for r in aberrants:
            if (r.paye_le >= initial.paye_le and r.user_id and r.user_id != initial.user_id
                    and r.user_id in eligibles and abs(r.montant_fcfa - initial.montant_fcfa) <= ecart):
                confirmations.setdefault(r.user_id, r)
        if len(confirmations) >= CONFIRMATIONS_ABERRANT:
            return [initial, *confirmations.values()], initial.paye_le
    return None


def _lignes(troncons, maintenant):
    """Signalements comptés des 60 derniers jours pour ces tronçons, en une requête, groupés par tronçon."""
    from django.db.models import Q
    cond = Q()
    for t in set(troncons):
        cond |= Q(**t.filtre())
    par = {t: [] for t in troncons}
    if not par:
        return par
    for r in (FareReport.objects.filter(cond, statut__in=COMPTES, paye_le__gte=maintenant - FENETRE)
              .order_by("paye_le")):
        t = Troncon(r.ligne_gtfs_id, r.depuis_gtfs_stop_id, r.vers_gtfs_stop_id, r.depuis_lieu, r.vers_lieu)
        if t in par:
            par[t].append(r)
    return par


def _estimer(rows, vehicule):
    valides = [r for r in rows if r.statut == S.VALIDE]
    aberrants = [r for r in rows if r.statut == S.A_VERIFIER]
    cluster = _cluster_confirme(aberrants)
    if cluster:
        groupe, debut = cluster
        retenus = groupe + [r for r in valides if r.paye_le >= debut]
        statut = "confirme"  # exception de RG04
    else:
        retenus = valides
        nb = len({r.user_id or f"r{r.pk}" for r in valides})
        statut = "confirme" if nb >= CONFIRMATION_CONTRIBUTEURS else "non_confirme"
    if not retenus:
        statut = "en_verification" if aberrants else "inconnu"
        return {"statut": statut, "mediane": None, "p25": None, "p75": None, "prix_mis_en_avant": None,
                "nb_signalements": 0, "nb_contributeurs": 0, "dernier_le": None}
    montants = sorted(r.montant_fcfa for r in retenus)
    med, p25 = arrondi(median(montants), vehicule), arrondi(quantile(montants, 0.25), vehicule)
    return {
        "statut": statut,
        "mediane": med,
        "p25": p25,
        "p75": arrondi(quantile(montants, 0.75), vehicule),
        # Course intercommunale : le seuil (25e centile) plutôt que la médiane (§8.3).
        "prix_mis_en_avant": p25 if vehicule == "woro_woro_intercommunal" else med,
        "nb_signalements": len(retenus),
        "nb_contributeurs": len({r.user_id or f"r{r.pk}" for r in retenus}),
        "dernier_le": max(r.paye_le for r in retenus),
    }


def estimation(troncon, maintenant=None, vehicule=""):
    """Prix d'un tronçon (§8.3). Statuts : inconnu, en_verification, non_confirme, confirme."""
    maintenant = maintenant or timezone.now()
    return _estimer(_lignes([troncon], maintenant)[troncon], vehicule)


def estimations(troncons, maintenant=None):
    """Prix de plusieurs tronçons en une requête : {Troncon: estimation}. `troncons` : {Troncon: véhicule}."""
    maintenant = maintenant or timezone.now()
    par = _lignes(list(troncons), maintenant)
    return {t: _estimer(par[t], v) for t, v in troncons.items()}


def troncons_signales(ligne, maintenant=None):
    """Les tronçons d'une ligne qui ont des signalements comptés sur 60 jours, avec leur prix."""
    maintenant = maintenant or timezone.now()
    cles = (FareReport.objects.filter(ligne_gtfs_id=ligne, statut__in=COMPTES, paye_le__gte=maintenant - FENETRE)
            .values_list("depuis_gtfs_stop_id", "vers_gtfs_stop_id").distinct())
    return [Troncon(ligne, a, b) for a, b in cles]


def reference(troncon, maintenant):
    """Médiane qui sert à juger un nouveau signalement (RG04) : celle du tronçon, sinon celle de la ligne
    sur ses autres tronçons, sinon aucune (seules les bornes de RG02 s'appliquent)."""
    med = estimation(troncon, maintenant)["mediane"]
    if med is not None or not troncon.ligne:  # une course n'a pas de ligne dont emprunter les autres tronçons
        return med
    autres = list(FareReport.objects.filter(ligne_gtfs_id=troncon.ligne, statut=S.VALIDE,
                                            paye_le__gte=maintenant - FENETRE)
                  .exclude(**{k: v for k, v in troncon.filtre().items() if k != "ligne_gtfs_id"})
                  .values_list("montant_fcfa", flat=True))
    return round(median(autres)) if autres else None


def est_aberrant(montant, ref):
    return ref is not None and (montant > 2 * ref or montant < ref / 2)


def refus_limites(user, troncon, maintenant):
    """Message de refus selon RG05, ou None. Les signalements supprimés ne comptent pas (RG13)."""
    a_moi = FareReport.objects.filter(user=user).exclude(statut=S.SUPPRIME)
    if a_moi.filter(**troncon.filtre(), cree_le__gt=maintenant - UN_PAR_TRONCON).exists():
        return "Tu as déjà signalé un prix pour ce trajet il y a moins d'une heure."
    if a_moi.filter(cree_le__gt=maintenant - timedelta(days=1)).count() >= MAX_PAR_JOUR:
        return f"Tu as atteint la limite de {MAX_PAR_JOUR} signalements en 24 heures. Merci pour ton aide !"
    return None


def supprimable_jusqu_a(report):
    return report.cree_le + DELAI_SUPPRESSION
