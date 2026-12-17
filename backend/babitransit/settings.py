"""Réglages : développement local (Docker) par défaut, production quand Vercel exécute le code.

Vercel pose la variable VERCEL=1 au build et à l'exécution ; c'est elle qui fait basculer.
En production, toute la configuration vient des variables d'environnement du projet Vercel
(SECRET_KEY, DATABASE_URL, éventuellement ALLOWED_HOSTS et CSRF_TRUSTED_ORIGINS).
"""
import ctypes.util
import os
import sys
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
ON_VERCEL = bool(os.environ.get("VERCEL"))


def _env_list(name, default=()):
    return [x.strip() for x in os.environ.get(name, "").split(",") if x.strip()] or list(default)


if ON_VERCEL:
    SECRET_KEY = os.environ["SECRET_KEY"]  # absente : le déploiement échoue au lieu de tourner avec une clé connue
    DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
    ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", [".vercel.app"])
    CSRF_TRUSTED_ORIGINS = _env_list("CSRF_TRUSTED_ORIGINS", ["https://*.vercel.app"])
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    # Lien « Voir le site » de l'admin.
    SITE_PUBLIC_URL = os.environ.get("SITE_PUBLIC_URL", "https://babi-transit.vercel.app")
else:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-not-secret-ne-pas-utiliser-en-production")
    DEBUG = True
    ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
    SITE_PUBLIC_URL = "http://localhost:3000"

# GeoDjango a besoin de GDAL et GEOS. En local, Docker les installe (apt). Le runtime Python de Vercel
# ne les a pas : on prend alors les bibliothèques déjà compilées dans les roues pip de pyogrio (GDAL) et
# shapely (GEOS), installées par requirements.txt.
def _wheel_lib(package, prefix):
    for libs in (Path(p) / f"{package}.libs" for p in sys.path):
        if libs.is_dir():
            found = sorted(libs.glob(f"{prefix}-*.so*"))
            if found:
                return str(found[0])
    return None


if not os.environ.get("GDAL_LIBRARY_PATH") and not ctypes.util.find_library("gdal"):
    GDAL_LIBRARY_PATH = _wheel_lib("pyogrio", "libgdal")
if not os.environ.get("GEOS_LIBRARY_PATH") and not ctypes.util.find_library("geos_c"):
    GEOS_LIBRARY_PATH = _wheel_lib("shapely", "libgeos_c")

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "comptes",
    "prix",
    "temps",
    "corrections",
    "transport",
    "routing",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
ROOT_URLCONF = "babitransit.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
    # Avant les gabarits des applis : l'habillage de l'admin (templates/admin/) passe devant celui de Django.
    "DIRS": [BASE_DIR / "templates"],
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "babitransit.wsgi.application"


def _database_from_url(url):
    """postgres://user:mot-de-passe@hôte:port/base?sslmode=require -> réglage Django (moteur PostGIS)."""
    u = urlparse(url)
    return {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": unquote(u.path.lstrip("/")),
        "USER": unquote(u.username or ""),
        "PASSWORD": unquote(u.password or ""),
        "HOST": u.hostname or "",
        "PORT": str(u.port or 5432),
        "OPTIONS": dict(parse_qsl(u.query)),
        # Fonction serverless : pas de connexion gardée entre deux requêtes, le pooler de la base s'en charge.
        "CONN_MAX_AGE": 0,
        # Le pooler (PgBouncer, mode transaction) ne garde pas un curseur serveur d'une requête SQL à l'autre.
        "DISABLE_SERVER_SIDE_CURSORS": True,
    }


if os.environ.get("DATABASE_URL"):
    DATABASES = {"default": _database_from_url(os.environ["DATABASE_URL"])}
else:
    DATABASES = {"default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("DB_NAME", "babitransit"),
        "USER": os.environ.get("DB_USER", "babitransit"),
        "PASSWORD": os.environ.get("DB_PASSWORD", "dev-only-password"),
        "HOST": os.environ.get("DB_HOST", "localhost"),
        "PORT": os.environ.get("DB_PORT", "5432"),
    }}
LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Abidjan"
USE_TZ = True
STATIC_URL = "static/"
# Vercel lance collectstatic au build quand STATIC_ROOT existe, puis sert ces fichiers depuis son CDN (admin).
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# API : lecture publique ; les comptes s'authentifient par jeton JWT (en-tête Authorization: Bearer).
# Pas de session côté API : l'admin Django garde sa propre connexion par cookie.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_THROTTLE_RATES": {"comptes": "20/min", "recherche": "30/min"},
}
# Secret partagé avec le frontend (même valeur dans les deux projets Vercel) : il authentifie
# l'adresse du visiteur que le BFF transmet, pour limiter le débit par visiteur (comptes/throttling.py).
BFF_SECRET = os.environ.get("BFF_SECRET", "")

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}
# Développement local : ports choisis pour ne pas gêner d'autres projets (8000, 5432).
