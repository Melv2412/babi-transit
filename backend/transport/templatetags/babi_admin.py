"""Chiffres de l'accueil de l'admin (templates/admin/index.html)."""
from datetime import timedelta

from django import template
from django.utils import timezone

from comptes.models import Contributeur
from corrections.models import CorrectionReport
from corrections.views import PRIORITE
from prix.models import FareReport
from transport.models import DatasetVersion, Route, SearchLog, Stop

register = template.Library()


@register.simple_tag
def babi_tableau():
    maintenant = timezone.now()
    publiee = DatasetVersion.objects.filter(publiee=True).order_by("-numero").first()
    # Un brouillon n'a d'intérêt que s'il est plus récent que la version en ligne.
    brouillons = DatasetVersion.objects.filter(publiee=False).order_by("-numero")
    if publiee:
        brouillons = brouillons.filter(numero__gt=publiee.numero)
    en_attente = CorrectionReport.objects.filter(statut=CorrectionReport.Statut.EN_ATTENTE)
    lignes = Route.objects.filter(version=publiee) if publiee else Route.objects.none()
    return {
        "signalements": en_attente.count(),
        # RG07 : l'auteur et deux confirmations, ce signalement passe en tête de file.
        "prioritaires": en_attente.filter(nb_confirmations__gte=PRIORITE - 1).count(),
        "prix_a_verifier": FareReport.objects.filter(statut=FareReport.Statut.A_VERIFIER).count(),
        "brouillon": brouillons.first(),
        "publiee": publiee,
        "lignes": lignes.filter(statut=Route.Statut.OK).count(),
        "lignes_a_verifier": lignes.filter(statut=Route.Statut.A_VERIFIER).count(),
        "arrets": Stop.objects.filter(version=publiee).count() if publiee else 0,
        "recherches_7j": SearchLog.objects.filter(le__gte=maintenant - timedelta(days=7)).count(),
        "recherches_total": SearchLog.objects.count(),
        "prix_30j": FareReport.objects.filter(cree_le__gte=maintenant - timedelta(days=30)).count(),
        "prix_total": FareReport.objects.count(),
        "contributeurs": Contributeur.objects.count(),
        "contributeurs_30j": Contributeur.objects.filter(cree_le__gte=maintenant - timedelta(days=30)).count(),
        "dernieres_recherches": list(SearchLog.objects.order_by("-le")[:6]),
    }
