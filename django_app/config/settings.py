"""Settings for Catalyst AppSail. Everything secret or different per environment comes from variables."""
import os
import re
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL = os.getenv("DJANGO_LOCAL") == "1"  # only test/run_local.py sets this
DEBUG = False

# The same value on every instance and after every deploy, or signed cookies stop working.
SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Set SECRET_KEY to at least 50 characters. make_config.py writes one.")

# The host names of the app, with commas in between. Empty until the first deploy has told you the name.
# AppSail calls the app as NAME:443, but browsers leave :443 out of the Origin header. So it goes.
APP_HOSTS = [host.strip().removesuffix(":443") for host in os.getenv("APP_HOSTS", "").split(",") if host.strip()]
for host in APP_HOSTS:
    # No wildcard for the AppSail domain: other people's apps have names there too.
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*(:\d+)?", host):
        raise ImproperlyConfigured(f"APP_HOSTS needs plain host names like my-app.example.com, not {host!r}")
ALLOWED_HOSTS = [host.split(":")[0] for host in APP_HOSTS]

# HTTPS ends before the app, so Django sees http and would refuse the Origin header of a form.
# These two lines make it right without trusting a header like X-Forwarded-Proto.
CSRF_TRUSTED_ORIGINS = [f"{'http' if LOCAL else 'https'}://{host}" for host in APP_HOSTS]
CSRF_COOKIE_SECURE = not LOCAL

# No database: Django's ORM does not work with Data Store. rota/store.py uses the Catalyst SDK.
# That also means no django.contrib.admin, auth or database sessions. See the README for PostgreSQL.
DATABASES = {}
INSTALLED_APPS = ["django.contrib.staticfiles", "rota"]
MIDDLEWARE = [
    "rota.middleware.HealthAndSetup",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# AppSail has no web server for static files. build.py collects them, WhiteNoise serves them.
STATIC_URL = "/static/"
STATIC_ROOT = os.getenv("STATIC_ROOT") or BASE_DIR / "staticfiles"
WHITENOISE_USE_FINDERS = LOCAL
if not LOCAL:
    STORAGES = {
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

DATA_UPLOAD_MAX_MEMORY_SIZE = 32 * 1024
LANGUAGE_CODE = "en"
TIME_ZONE = os.getenv("APP_TIME_ZONE", "UTC")  # decides when a new day starts
USE_TZ = True

# With DEBUG off, Django itself prints no errors, it only sends emails. The Catalyst log shows what is printed.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"line": {"format": "%(levelname)s %(name)s %(message)s"}},
    "handlers": {"stdout": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "line"}},
    "root": {"handlers": ["stdout"], "level": "INFO"},
}

TEAM_CODE = os.getenv("TEAM_CODE", "")
