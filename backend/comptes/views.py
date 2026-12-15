"""API des comptes : inscription, connexion, jetons, profil (cahier F1, §7.4).

Jetons JWT : accès court (15 min) et rafraîchissement (30 jours, renouvelé à chaque usage, l'ancien est
révoqué). Le frontend les garde dans des cookies httpOnly ; le navigateur ne les voit jamais.
"""
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import update_last_login
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .throttling import ComptesThrottle
from .serializers import ConnexionSerializer, InscriptionSerializer, normalize_email, profil

User = get_user_model()


def _jetons(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class _Public(APIView):
    authentication_classes = []
    permission_classes = []
    throttle_classes = [ComptesThrottle]
    throttle_scope = "comptes"


@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class Inscription(_Public):
    def post(self, request):
        s = InscriptionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        update_last_login(None, user)
        return Response({"user": profil(user), **_jetons(user)}, status=status.HTTP_201_CREATED)


@method_decorator(sensitive_post_parameters("password"), name="dispatch")
class Connexion(_Public):
    def post(self, request):
        s = ConnexionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = authenticate(request, username=normalize_email(s.validated_data["email"]),
                            password=s.validated_data["password"])
        if user is None:
            return Response({"detail": "Email ou mot de passe incorrect."}, status=status.HTTP_401_UNAUTHORIZED)
        update_last_login(None, user)
        return Response({"user": profil(user), **_jetons(user)})


class Rafraichir(_Public):
    """Échange un jeton de rafraîchissement contre une nouvelle paire ; l'ancien est révoqué."""

    def post(self, request):
        try:
            old = RefreshToken(request.data.get("refresh", ""))
            user = User.objects.get(pk=old["user_id"], is_active=True)
        except (TokenError, KeyError, User.DoesNotExist):
            return Response({"detail": "Session expirée, reconnecte-toi."}, status=status.HTTP_401_UNAUTHORIZED)
        old.blacklist()
        return Response({"user": profil(user), **_jetons(user)})


class Deconnexion(_Public):
    def post(self, request):
        try:
            RefreshToken(request.data.get("refresh", "")).blacklist()
        except TokenError:
            pass  # déjà expiré ou révoqué : la déconnexion réussit quand même
        return Response(status=status.HTTP_204_NO_CONTENT)


class Moi(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(profil(request.user))
