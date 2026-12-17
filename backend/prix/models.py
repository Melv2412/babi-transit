"""Signalements de prix (cahier F7, §7.3 FareReport).

Un signalement vise un **tronçon** désigné par des identifiants GTFS, stables d'une version du réseau à
l'autre (les clés primaires et les slugs ne le sont pas) : la ligne, l'arrêt de montée et l'arrêt de descente.
Pour une voiture 6 places, le prix est celui de la ligne : montée et descente restent vides. Pour une course
en woro-woro (sans ligne), le tronçon est le couple `depuis_lieu` → `vers_lieu`.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class FareReport(models.Model):
    class Statut(models.TextChoices):
        VALIDE = "valide", "Valide (RG12)"
        A_VERIFIER = "a_verifier", "À vérifier : aberrant (RG04)"
        REJETE = "rejete", "Rejeté par l'administrateur"
        SUPPRIME = "supprime", "Supprimé par son auteur (RG13)"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                             related_name="prix_signales")
    ligne_gtfs_id = models.CharField(max_length=100)
    depuis_gtfs_stop_id = models.CharField(max_length=100, blank=True)
    vers_gtfs_stop_id = models.CharField(max_length=100, blank=True)
    # Course (woro-woro) : pas de ligne ni d'arrêts, le tronçon est le couple lieu de départ → lieu d'arrivée,
    # tels que le contributeur les a vus (nom, sans accents ni majuscules à la comparaison).
    depuis_lieu = models.CharField(max_length=300, blank=True)
    vers_lieu = models.CharField(max_length=300, blank=True)
    type_vehicule = models.CharField(max_length=30)
    version_numero = models.PositiveIntegerField(help_text="Version du réseau affichée au contributeur.")
    libelle = models.CharField(max_length=500, help_text="Ligne et tronçon tels qu'affichés au moment du signalement.")
    montant_fcfa = models.PositiveIntegerField()
    paye_le = models.DateTimeField()
    cree_le = models.DateTimeField(default=timezone.now)
    statut = models.CharField(max_length=12, choices=Statut.choices)
    reference_fcfa = models.PositiveIntegerField(
        null=True, blank=True, help_text="Médiane de référence au moment du signalement (RG04) ; vide s'il n'y en avait pas.")

    class Meta:
        verbose_name = "signalement de prix"
        verbose_name_plural = "signalements de prix"
        indexes = [
            models.Index(fields=["ligne_gtfs_id", "depuis_gtfs_stop_id", "vers_gtfs_stop_id", "paye_le"]),
            models.Index(fields=["user", "cree_le"]),
            models.Index(fields=["depuis_lieu", "vers_lieu", "paye_le"]),
        ]

    def __str__(self):
        return f"{self.montant_fcfa} FCFA · {self.libelle}"
