import re

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import Contributeur

User = get_user_model()
PSEUDO = re.compile(r"^[\w.-]{3,30}$")  # lettres (accents compris), chiffres, _ . -


def normalize_email(email):
    return email.strip().lower()


class InscriptionSerializer(serializers.Serializer):
    pseudo = serializers.CharField(max_length=30)
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    accepte_licence = serializers.BooleanField()

    def validate_pseudo(self, value):
        value = value.strip()
        if not PSEUDO.match(value):
            raise serializers.ValidationError("3 à 30 caractères : lettres, chiffres, point, tiret ou tiret bas.")
        if Contributeur.objects.filter(pseudo__iexact=value).exists():
            raise serializers.ValidationError("Ce pseudo est déjà pris.")
        return value

    def validate_email(self, value):
        value = normalize_email(value)
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Un compte existe déjà avec cet email.")
        return value

    def validate_accepte_licence(self, value):
        if not value:
            raise serializers.ValidationError("Il faut accepter la publication agrégée de tes signalements.")
        return value

    def validate(self, attrs):
        user = User(username=attrs["email"], email=attrs["email"])
        try:
            password_validation.validate_password(attrs["password"], user)
        except DjangoValidationError as e:  # rattachée au champ, pour l'afficher sous le mot de passe
            raise serializers.ValidationError({"password": list(e.messages)})
        return attrs

    @transaction.atomic
    def create(self, data):
        user = User.objects.create_user(username=data["email"], email=data["email"], password=data["password"])
        Contributeur.objects.create(user=user, pseudo=data["pseudo"], licence_acceptee_le=timezone.now())
        return user


class ConnexionSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


def profil(user):
    c = getattr(user, "contributeur", None)
    return {"pseudo": c.pseudo if c else user.get_username(), "email": user.email,
            "inscrit_le": (c.cree_le if c else user.date_joined).isoformat()}
