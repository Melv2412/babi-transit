"""Signalements de correction (cahier F8, §7.3 CorrectionReport et Confirmation).

Un signalement ne modifie jamais le réseau : l'administrateur le valide ou le rejette (RG08, F11).
La cible est désignée par des identifiants GTFS, stables d'une version du réseau à l'autre :
la ligne, ou les arrêts d'un lieu (un par sens).
"""
from django.conf import settings
from django.contrib.gis.db import models
from django.contrib.postgres.fields import ArrayField
from django.utils import timezone


class CorrectionReport(models.Model):
    class Type(models.TextChoices):
        ARRET_MANQUANT = "arret_manquant", "Arrêt manquant"
        ARRET_DEPLACE = "arret_deplace", "Arrêt mal placé"
        NOM_ARRET = "nom_arret", "Autre nom pour un arrêt"
        LIGNE_INEXISTANTE = "ligne_inexistante", "Ligne qui n'existe plus"
        LIGNE_MODIFIEE = "ligne_modifiee", "Ligne modifiée"
        NOUVELLE_LIGNE = "nouvelle_ligne", "Nouvelle ligne"

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de modération"
        VALIDE = "valide", "Validé"
        FUSIONNE = "fusionne", "Fusionné avec un autre signalement"
        REJETE = "rejete", "Rejeté"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                             related_name="corrections_signalees")
    type = models.CharField(max_length=20, choices=Type.choices)
    ligne_gtfs_id = models.CharField(max_length=100, blank=True)
    arrets_gtfs_ids = ArrayField(models.CharField(max_length=100), default=list, blank=True,
                                 help_text="Les arrêts du lieu visé (un par sens).")
    version_numero = models.PositiveIntegerField(help_text="Version du réseau affichée au contributeur.")
    libelle = models.CharField(max_length=300, help_text="La cible telle qu'affichée au contributeur.")
    position = models.PointField(null=True, blank=True, help_text="Jointe volontairement (RG10).")
    payload = models.JSONField(default=dict, blank=True,
                               help_text="nom, alias, description, véhicule, départ, arrivée, arrêts selon le type.")
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    nb_confirmations = models.PositiveIntegerField(default=0)
    cree_le = models.DateTimeField(default=timezone.now)
    decide_le = models.DateTimeField(null=True, blank=True)
    note_admin = models.TextField(blank=True, help_text="Raison de la décision.")
    appliquee_dans = models.PositiveIntegerField(null=True, blank=True,
                                                 help_text="Numéro de la version du réseau qui l'intègre (F11).")
    fusionne_avec = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name="doublons", help_text="Le signalement gardé (F11).")

    class Meta:
        verbose_name = "signalement de correction"
        verbose_name_plural = "signalements de correction"
        indexes = [models.Index(fields=["statut", "ligne_gtfs_id"]), models.Index(fields=["user", "cree_le"])]

    def __str__(self):
        return f"{self.get_type_display()} · {self.libelle}"


class Confirmation(models.Model):
    report = models.ForeignKey(CorrectionReport, on_delete=models.CASCADE, related_name="confirmations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="confirmations")
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["report", "user"], name="une_confirmation_par_contributeur")]
