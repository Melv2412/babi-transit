"""Comptes des contributeurs (cahier F1).

On garde le modèle d'utilisateur de Django : l'email (en minuscules) sert d'identifiant de connexion
(`username`). Le profil `Contributeur` porte ce qui est propre à Babi Transit : le pseudonyme public et
l'acceptation de la licence (RG15). Une connexion Google pourra plus tard se brancher sur le même User.
"""
from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Contributeur(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contributeur")
    pseudo = models.CharField(max_length=30, help_text="Public. L'email, lui, n'est jamais affiché.")
    licence_acceptee_le = models.DateTimeField(help_text="RG15 : publication agrégée des signalements sous CC BY-NC 4.0.")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(Lower("pseudo"), name="pseudo_unique_sans_casse")]
        verbose_name = "contributeur"
        verbose_name_plural = "contributeurs"

    def __str__(self):
        return self.pseudo
