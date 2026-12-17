"""Modèle de données (cahier des charges §7.3), limité au réseau : versions, arrêts, lignes, trajets, passages.

Chaque version du jeu de données est complète et immuable une fois publiée : une correction crée une nouvelle
version (F11). Le GTFS 2023 d'origine n'est jamais modifié ; les écarts sont dans `Correction`.
"""
from django.contrib.gis.db import models
from django.contrib.postgres.fields import ArrayField


class DatasetVersion(models.Model):
    numero = models.PositiveIntegerField(unique=True)
    libelle = models.CharField(max_length=200)
    source = models.TextField(help_text="Origine des données et licence (attribution obligatoire).")
    sha256_source = models.CharField(max_length=64, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    publiee = models.BooleanField(default=False)
    rapport = models.JSONField(default=dict, help_text="Rapport de qualité de l'import.")
    copie_de = models.PositiveIntegerField(
        null=True, blank=True, help_text="Brouillon de modération : numéro de la version copiée (F11).")

    class Meta:
        verbose_name = "version du réseau"
        verbose_name_plural = "versions du réseau"

    def __str__(self):
        return f"v{self.numero} — {self.libelle}"


class Agency(models.Model):
    class Type(models.TextChoices):
        GBAKA = "gbaka", "Gbaka"
        WORO_COMMUNAL = "woro_communal", "Woro-woro communal (course, pas une ligne)"
        VOITURE_6 = "voiture_6_places", "Voiture 6 places"
        AUTRE = "autre", "Autre"

    version = models.ForeignKey(DatasetVersion, on_delete=models.CASCADE, related_name="agences")
    gtfs_id = models.CharField(max_length=100)
    nom = models.CharField(max_length=200)
    type = models.CharField(max_length=20, choices=Type.choices)

    class Meta:
        unique_together = [("version", "gtfs_id")]
        verbose_name = "type de transport"
        verbose_name_plural = "types de transport"

    def __str__(self):
        return self.nom


class Stop(models.Model):
    version = models.ForeignKey(DatasetVersion, on_delete=models.CASCADE, related_name="arrets")
    gtfs_stop_id = models.CharField(max_length=100)
    nom = models.CharField(max_length=300)
    # Slug du lieu (transport.slugs) : partagé par les arrêts de même nom proches (un par sens).
    slug = models.SlugField(max_length=300, blank=True)
    position = models.PointField(srid=4326)
    commune = models.CharField(max_length=100, blank=True)
    alias = ArrayField(models.CharField(max_length=100), default=list, blank=True,
                       help_text="Autres noms usuels, signalés par les usagers (F8).")

    class Meta:
        unique_together = [("version", "gtfs_stop_id")]
        verbose_name = "arrêt"
        verbose_name_plural = "arrêts"
        indexes = [models.Index(fields=["version", "slug"])]


class Route(models.Model):
    class Statut(models.TextChoices):
        OK = "ok", "Utilisable"
        A_VERIFIER = "a_verifier", "À vérifier (exclue du calcul d'itinéraire)"

    version = models.ForeignKey(DatasetVersion, on_delete=models.CASCADE, related_name="lignes")
    gtfs_id = models.CharField(max_length=100)
    agence = models.ForeignKey(Agency, on_delete=models.CASCADE)
    nom = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300, blank=True)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.OK)

    class Meta:
        unique_together = [("version", "gtfs_id")]
        indexes = [models.Index(fields=["version", "slug"])]
        verbose_name = "ligne"
        verbose_name_plural = "lignes"


class Trip(models.Model):
    ligne = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="trajets")
    gtfs_id = models.CharField(max_length=100)
    direction = models.CharField(max_length=200, blank=True, help_text="Destination affichée (trip_headsign).")
    shape = models.LineStringField(srid=4326, null=True, blank=True)
    intervalle_estime_s = models.PositiveIntegerField(
        null=True, blank=True, help_text="Indicatif, du GTFS ; non utilisé pour l'attente (H18).")

    class Meta:
        unique_together = [("ligne", "gtfs_id")]
        verbose_name = "trajet"
        verbose_name_plural = "trajets"


class StopTime(models.Model):
    trajet = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="passages")
    arret = models.ForeignKey(Stop, on_delete=models.CASCADE)
    sequence = models.PositiveIntegerField()
    temps_depuis_depart_s = models.IntegerField()

    class Meta:
        ordering = ["trajet", "sequence"]
        unique_together = [("trajet", "sequence")]
        verbose_name = "passage"
        verbose_name_plural = "passages"


class Correction(models.Model):
    """Journal des écarts entre le GTFS d'origine et la version publiée (obligation de la licence)."""
    version = models.ForeignKey(DatasetVersion, on_delete=models.CASCADE, related_name="corrections")
    type = models.CharField(max_length=40)
    description = models.TextField()
    source = models.TextField()
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "écart au GTFS"
        verbose_name_plural = "journal des écarts au GTFS"


class Repere(models.Model):
    """Lieu connu ajouté à la main dans l'admin (hôtel, maquis, boutique, carrefour…), absent d'OpenStreetMap.

    La recherche le propose comme un point d'intérêt : seule sa position compte, le calcul d'itinéraire trouve les
    arrêts proches. Il ne dépend pas d'une version du réseau : un repère reste vrai quand les lignes changent.
    """
    nom = models.CharField(max_length=150)
    alias = ArrayField(models.CharField(max_length=100), default=list, blank=True,
                       help_text="Autres noms usuels, séparés par des virgules (ex. « Mak et Mirmont, Mak »).")
    categorie = models.CharField("catégorie", max_length=60, default="Repère",
                                 help_text="Affichée sous le nom : Hôtel, Restaurant, Plage, Boutique, Carrefour…")
    position = models.PointField(srid=4326, help_text="Clique sur la carte à l'endroit du lieu.")
    commune = models.CharField(max_length=100, blank=True,
                               help_text="Laisse vide : elle est déduite de la position.")
    actif = models.BooleanField(default=True, help_text="Décoche pour retirer le repère de la recherche.")
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        ordering = ["nom"]
        verbose_name = "repère"
        verbose_name_plural = "repères"

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        if not self.commune and self.position:
            from .lieux import zone_of
            self.commune = zone_of(self.position.y, self.position.x) or ""
        super().save(*args, **kwargs)


class SearchLog(models.Model):
    """Journal de recherche (F2) : une saisie, les lieux proposés et celui choisi. Sert à mesurer la recherche sur de
    vraies requêtes (`manage.py evaluer_lieux --journal`). Ni compte, ni position, ni adresse IP."""

    class Methode(models.TextChoices):
        SAISIE = "saisie", "Suggestions pendant la saisie"
        REGEX = "regex", "Phrase découpée par expressions régulières"
        IA = "ia", "Phrase découpée par le modèle de langage"
        AUCUNE = "aucune", "Phrase non découpée"

    requete = models.CharField(max_length=200)
    methode = models.CharField(max_length=10, choices=Methode.choices, default=Methode.SAISIE)
    propositions = models.JSONField(default=list)
    choix = models.JSONField(null=True, blank=True)
    le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-le"]
        verbose_name = "recherche"
        verbose_name_plural = "journal des recherches"

    def __str__(self):
        return self.requete
