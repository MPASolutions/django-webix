import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = True
USE_TZ = True

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = "=================================================="

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# SQLite by default for local development and CI without external services.
# DATABASE_URL/DATABASE_ENGINE in the environment switch to a postgres pipeline.
if os.environ.get("DATABASE_ENGINE") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DATABASE_NAME", "djangowebix"),
            "USER": os.environ.get("DATABASE_USER", "postgres"),
            "HOST": os.environ.get("DATABASE_HOST", "localhost"),
            "PORT": os.environ.get("DATABASE_PORT", "5432"),
            "TEST": {"NAME": os.environ.get("DATABASE_TEST_NAME", "djangowebix_test")},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

if os.environ.get("GDAL_LIBRARY_PATH"):
    GDAL_LIBRARY_PATH = os.environ["GDAL_LIBRARY_PATH"]
if os.environ.get("GEOS_LIBRARY_PATH"):
    GEOS_LIBRARY_PATH = os.environ["GEOS_LIBRARY_PATH"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.sites",
    "django.contrib.humanize",  # required by the sender templates (docs/contrib/sender/usage.rst)
    "sorl.thumbnail",
    "django_webix",
    "django_webix.contrib.admin",
    "django_webix.contrib.auth",
    "django_webix.contrib.sender",
    "django_webix.contrib.extra_fields",
    "django_webix.contrib.validator",
    "django_webix.contrib.commands_manager",
    "django_webix.contrib.filter",
    "django_webix.contrib.tutorial",
    "feincms",  # to remove in future
    # 'hijack', # 2.3.0
    "django_dal",
    "django_filtersmerger",
    "django_user_agents",  # the module of django-webix that replaces django-user-agents
    "tests.app_name",
]

ROOT_URLCONF = "tests.urls"

SITE_ID = 1

MIDDLEWARE = (
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # 'hijack.middleware.HijackUserMiddleware',
    "django_dal.middleware.ContextParamsMiddleware",
)


TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
            ],
        },
    },
]

CONTEXT_PARAMS = "tests.app_name.context_params.TestContextParams"


FILTER_MERGER_CLASSES = [
    #    'django_webix_filter.filters.defaults.DjangoAdvancedOTFWebixFilter',  # advance otf filter
    #    'django_webix_filter.filters.defaults.DjangoAdvancedWebixFilter',  # advanced filter
    "django_webix.filters.defaults.DjangoBaseLockedWebixFilter",  # ids selected from the webgis
    "django_webix.filters.defaults.DjangoBaseWebixFilter",  # webix lists
    #    'django_webix_leaflet.filters.defaults.SpatialFilter',  # spatial filter (rectangular/polygonal)
    #    'django_webix_leaflet.filters.defaults.LocationInfo',  # featureinfo
]
WEBIX_LICENSE = "PRO"  # FREE
WEBIX_VERSION = "9.4.0"
WEBIX_CONTAINER_ID = "content_right"
WEBIX_FONTAWESOME_CSS_URL = "fontawesome/css/all.min.css"
WEBIX_FONTAWESOME_VERSION = "5.12.0"

# Locale
LANGUAGE_CODE = "it-it"
TIME_ZONE = "Europe/Rome"
USE_I18N = True

# In-memory email backend for the tests (no network)
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEFAULT_FROM_EMAIL = "noreply@test.local"

# Minimal static/media for the FileField/ImageField tests
STATIC_URL = "static/"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Minimal password validators
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

# django-webix commands_manager (must be a list, not None, or it fails)
COMMANDS_MANAGER_ENABLED = ["clearsessions"]
DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY = "tests.celery_placeholder"

# django-webix filter
# Note: apps.py only checks that 'models' exists, but utils/config.py calls .items()
# so it must be a dict (filter models) keyed by "app_label.Model".
DJANGO_WEBIX_FILTER = {
    "models": {},
}

# django-webix sender (minimal config, or the import fails)
WEBIX_SENDER = {
    "attachments": {
        "upload_folder": "sender_attachments/",
        "model": "dwsender.MessageAttachment",
    },
    "send_methods": [
        {
            "method": "email",
            "verbose_name": "Email",
            "show_in_list": True,
            "show_in_chat": False,
            "show_in_sendmethods": True,
            "config": {"from_email": "noreply@test.local"},
        },
    ],
    "initial_send_methods": [],
    "typology_model": None,
    "recipients": [
        {
            "model": "auth.User",
            "datatable_fields": ["username", "email"],
        },
    ],
    "read_required": "django_webix.contrib.sender.utils.get_messages_read_required",
}
