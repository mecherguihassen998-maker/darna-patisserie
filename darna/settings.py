"""
Darna Pâtisserie — configuration Django.

Tous les secrets et tout ce qui change entre la machine locale et Render
viennent de variables d'environnement (fichier .env en local, jamais commité).
La liste complète est dans .env.example et docs/VARIABLES_ENV.md.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CSRF_TRUSTED_ORIGINS=(list, []),
    SECURE_SSL=(bool, False),
    DJANGO_VITE_DEV_MODE=(bool, False),
)
environ.Env.read_env(BASE_DIR / ".env")

# --- Sécurité -----------------------------------------------------------------
SECRET_KEY = env("SECRET_KEY")  # obligatoire : pas de valeur par défaut
DEBUG = env("DEBUG")            # False par défaut : il faut l'activer explicitement en local
ALLOWED_HOSTS = env("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

if env("SECURE_SSL"):  # activé en production (Render, HTTPS)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# --- Applications -------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_vite",
    # Contextes métier (voir docs/ARCHITECTURE.md)
    "apps.noyau",
    "apps.comptes",
    "apps.catalogue",
    "apps.livraison",
    "apps.commandes",
    "apps.facturation",
    "apps.paiement",
    "apps.passerelle",
    "apps.atelier",
    "apps.pages",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "darna.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.commandes.contexte.panier",
            ],
        },
    },
]

WSGI_APPLICATION = "darna.wsgi.application"

# --- Base de données ----------------------------------------------------------
# Local : SQLite (aucune installation). Production : PostgreSQL externe persistant
# (Neon), fourni par DATABASE_URL. Le test de concurrence T17 tourne sur PostgreSQL
# quand TEST_POSTGRES_URL est défini.
DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Authentification ---------------------------------------------------------
# Modèle d'utilisateur maison : connexion par e-mail (apps/comptes).
AUTH_USER_MODEL = "comptes.Utilisateur"
CSRF_FAILURE_VIEW = "darna.views.echec_csrf"
LOGIN_URL = "comptes:connexion"
LOGIN_REDIRECT_URL = "comptes:tableau_de_bord"
PASSWORD_RESET_TIMEOUT = 60 * 60 * 2  # le lien « mot de passe oublié » vaut 2 heures
# Nombre de proxys de confiance devant Django (Render : 1). Sert à lire la vraie IP
# du client pour la limitation des essais de connexion.
NOMBRE_PROXYS = env.int("NOMBRE_PROXYS", default=0)
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- E-mails -------------------------------------------------------------------
# En local, les e-mails s'affichent dans la console (aucun envoi réel).
_email = env.email_url("EMAIL_URL", default="consolemail://")
EMAIL_BACKEND = _email["EMAIL_BACKEND"]
EMAIL_HOST, EMAIL_PORT = _email.get("EMAIL_HOST", ""), _email.get("EMAIL_PORT") or 25
EMAIL_HOST_USER, EMAIL_HOST_PASSWORD = _email.get("EMAIL_HOST_USER", ""), _email.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = _email.get("EMAIL_USE_TLS", False)
EMAIL_USE_SSL = _email.get("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = 10  # un serveur SMTP lent ne doit pas bloquer la page (Release It!)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Darna Pâtisserie <bonjour@darna.example>")

# --- Cache (compteurs de limitation des essais) --------------------------------
# Local : mémoire du processus. Production : base de données partagée par tous
# les processus (CACHE_URL=dbcache://darna_cache, puis `manage.py createcachetable`).
CACHES = {"default": env.cache_url("CACHE_URL", default="locmemcache://")}

# --- Langue, fuseau, monnaie ---------------------------------------------------
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Tunis"
USE_I18N = True
USE_TZ = True

# --- Fichiers statiques (Vite + WhiteNoise) -----------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# frontend/dist : CSS et JS construits par Vite ; static/ : photos des coffrets (WebP, voir docs/PHOTOS.md).
STATICFILES_DIRS = [BASE_DIR / "frontend" / "dist", BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
DJANGO_VITE = {
    "default": {
        "dev_mode": env("DJANGO_VITE_DEV_MODE"),
        "dev_server_port": 5173,
        "manifest_path": BASE_DIR / "frontend" / "dist" / "manifest.json",
    }
}

# --- Règles du groupe (docs/REGLES_GROUPE.md) ---------------------------------
# Paramètres métier : modifiables sans toucher au code. Montants en millimes.
DARNA = {
    "CARTE_DELAI_PAIEMENT_MIN": env.int("CARTE_DELAI_PAIEMENT_MIN", default=15),
    "COD_MONTANT_MAX_MILLIMES": env.int("COD_MONTANT_MAX_MILLIMES", default=300_000),
    "COD_APPELS_MAX": env.int("COD_APPELS_MAX", default=3),
    "LIVRAISON_TENTATIVES_MAX": env.int("LIVRAISON_TENTATIVES_MAX", default=2),
    "TIMBRE_FISCAL_MILLIMES": env.int("TIMBRE_FISCAL_MILLIMES", default=1_000),
    "PAIEMENT_TARDIF": "reactiver_sinon_rembourser",
}

# --- Paiement par carte (passerelle simulée, app apps.passerelle) -------------
# La boutique et la passerelle partagent deux secrets, comme avec une vraie banque :
# la clé API (la boutique s'authentifie) et le secret webhook (la passerelle signe ses notifications).
PASSERELLE = {
    "URL": env("PASSERELLE_URL", default="http://127.0.0.1:8000/passerelle"),
    "CLE_API": env("PASSERELLE_CLE_API"),
    "SECRET_WEBHOOK": env("PASSERELLE_SECRET_WEBHOOK"),
    # Adresse publique de la boutique, pour l'URL de notification et l'URL de retour
    "URL_BOUTIQUE": env("URL_BOUTIQUE", default="http://127.0.0.1:8000"),
    "DELAI_CONNEXION": env.float("PASSERELLE_DELAI_CONNEXION", default=2.0),
    "DELAI_LECTURE": env.float("PASSERELLE_DELAI_LECTURE", default=5.0),
    "TOLERANCE_HORODATAGE": 300,  # secondes : une notification plus vieille est refusée
}

# Les tests remplacent le réseau par un client en mémoire (apps/noyau/essais.py)
TEST_RUNNER = "apps.noyau.essais.Lanceur"

# --- Journalisation -----------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{asctime} {levelname} {name} {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "loggers": {
        "darna": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
    },
}
