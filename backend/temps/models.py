"""Signalements de temps d'attente et de durée de trajet (cahier F8, §7.3 WaitReport et DurationReport).

Comme pour les prix, un signalement vise des identifiants GTFS stables d'une version du réseau à l'autre : la ligne,
l'arrêt, le sens (la destination affichée du trajet). La tranche horaire (RG06) est calculée à l'envoi, à l'heure
d'Abidjan, et enregistrée.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Statut(models.TextChoices):
    VALIDE = "valide", "Valide"
    REJETE = "rejete", "Rejeté par l'administrateur"
    SUPPRIME = "supprime", "Supprimé par son auteur"


class JourType(models.TextChoices):
    SEMAINE = "semaine", "Semaine (lundi à vendredi)"
    WEEKEND = "weekend", "Week-end (samedi et dimanche)"


JOUR_HELP = "Jour du signalement, à l'heure d'Abidjan. Vide : signalement d'avant cette distinction, compté dans les deux."


class WaitReport(models.Model):
    """Minutes attendues à un arrêt avant d'avoir une place dans un véhicule de la ligne, dans un sens donné."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                             related_name="attentes_signalees")
    ligne_gtfs_id = models.CharField(max_length=100)
    arret_gtfs_stop_id = models.CharField(max_length=100)
    direction = models.CharField(max_length=200, blank=True, help_text="Destination affichée (trip_headsign).")
    version_numero = models.PositiveIntegerField(help_text="Version du réseau affichée au contributeur.")
    libelle = models.CharField(max_length=500, help_text="Ligne, arrêt et sens tels qu'affichés au signalement.")
    attente_min = models.PositiveSmallIntegerField()
    tranche = models.CharField(max_length=5, help_text="Tranche horaire (RG06) de l'heure du signalement.")
    jour_type = models.CharField(max_length=7, choices=JourType.choices, blank=True, default="", help_text=JOUR_HELP)
    signale_le = models.DateTimeField(default=timezone.now)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.VALIDE)

    class Meta:
        verbose_name = "signalement d'attente"
        verbose_name_plural = "signalements d'attente"
        indexes = [
            models.Index(fields=["ligne_gtfs_id", "direction", "tranche", "signale_le"]),
            models.Index(fields=["user", "signale_le"]),
        ]

    def __str__(self):
        return f"{self.attente_min} min · {self.libelle}"


class DurationReport(models.Model):
    """Heure de montée et heure d'arrivée entre deux arrêts d'une ligne : la durée réellement mise."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                             related_name="durees_signalees")
    ligne_gtfs_id = models.CharField(max_length=100)
    depuis_gtfs_stop_id = models.CharField(max_length=100)
    vers_gtfs_stop_id = models.CharField(max_length=100)
    direction = models.CharField(max_length=200, blank=True, help_text="Destination affichée (trip_headsign).")
    version_numero = models.PositiveIntegerField(help_text="Version du réseau affichée au contributeur.")
    libelle = models.CharField(max_length=500, help_text="Ligne et tronçon tels qu'affichés au signalement.")
    monte_le = models.DateTimeField()
    arrive_le = models.DateTimeField()
    duree_s = models.PositiveIntegerField()
    duree_gtfs_s = models.PositiveIntegerField(
        help_text="Temps du GTFS sur ce tronçon : sert à calculer le facteur appliqué par le moteur d'itinéraire.")
    tranche = models.CharField(max_length=5, help_text="Tranche horaire (RG06) de l'heure de montée.")
    jour_type = models.CharField(max_length=7, choices=JourType.choices, blank=True, default="", help_text=JOUR_HELP)
    cree_le = models.DateTimeField(default=timezone.now)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.VALIDE)

    class Meta:
        verbose_name = "signalement de durée"
        verbose_name_plural = "signalements de durée"
        indexes = [
            models.Index(fields=["ligne_gtfs_id", "direction", "tranche", "monte_le"]),
            models.Index(fields=["user", "cree_le"]),
        ]

    def __str__(self):
        return f"{self.duree_s // 60} min · {self.libelle}"
