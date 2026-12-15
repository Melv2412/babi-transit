"""Limitation de débit des routes de comptes, par visiteur.

Sur Vercel, Django ne voit que l'adresse des serveurs Next (le BFF), commune à tous les visiteurs.
Le BFF transmet donc l'adresse du visiteur dans X-BT-Client-IP, accompagnée du secret partagé
BFF_SECRET ; sans ce secret, l'en-tête est ignoré (sinon n'importe qui choisirait son adresse).
"""
import hmac

from django.conf import settings
from rest_framework.throttling import ScopedRateThrottle


class ComptesThrottle(ScopedRateThrottle):
    def get_ident(self, request):
        secret = settings.BFF_SECRET
        client = request.META.get("HTTP_X_BT_CLIENT_IP", "").strip()
        sent = request.META.get("HTTP_X_BT_BFF", "")
        if secret and client and hmac.compare_digest(sent.encode(), secret.encode()):
            return f"bff:{client[:64]}"
        return super().get_ident(request)
