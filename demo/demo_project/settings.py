"""Settings of the django-webix demo: a project as a user of the package would write it.

Webix PRO is not part of the repository: DJANGO_WEBIX_DEMO_WEBIX points to the codebase folder of the Webix package
(webix.min.js, webix.min.css, skins/ and fonts/), served as the "webix" static folder of static_meta.html.
Font Awesome comes from DJANGO_WEBIX_DEMO_FONTAWESOME (a folder with css/all.min.css and webfonts/), otherwise from
demo/.vendor/fontawesome, where setup.sh downloads Font Awesome Free: a few icons of the Pro set are then missing.
"""

import os
from pathlib import Path

from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent

# A demo for one machine: never deploy it as it is
SECRET_KEY = "django-webix-demo-not-a-secret"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "testserver"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "sorl.thumbnail",  # loaded by the templates of the admin site
    "django_user_agents",
    "django_dal",
    "django_filtersmerger",
    "django_webix",
    "django_webix.contrib.admin",
    # contrib section of the demo
    "django.contrib.humanize",  # required by the templates of the sender
    "django_webix.contrib.filter",
    "django_webix.contrib.extra_fields",
    "django_webix.contrib.validator",
    "django_webix.contrib.sender",
    "django_webix.contrib.commands_manager",
    "django_webix.contrib.tutorial",
    "django_webix.contrib.auth",
    "demo_project",
    "library",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_user_agents.middleware.UserAgentMiddleware",  # the admin reads request.user_agent
    "django_dal.middleware.ContextParamsMiddleware",
    "django_webix.middleware.WebixAjaxLoginRedirectMiddleware",
]

ROOT_URLCONF = "demo_project.urls"
WSGI_APPLICATION = "demo_project.wsgi.application"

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

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        # demo/screenshots.py takes the pages from a database of its own
        "NAME": os.environ.get("DJANGO_WEBIX_DEMO_DATABASE", BASE_DIR / "db.sqlite3"),
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = []
LOGIN_URL = "dwadmin:login"

LANGUAGE_CODE = "en"
LANGUAGES = [
    ("en", _("English")),
    ("de", _("German")),
    ("it", _("Italian")),
]
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True
# Removed from Django 5.0, still read by the forms of django-webix: without it every form page fails
USE_L10N = True

STATIC_URL = "/static/"
STATICFILES_DIRS = []
if os.environ.get("DJANGO_WEBIX_DEMO_WEBIX"):
    STATICFILES_DIRS.append(("webix", os.environ["DJANGO_WEBIX_DEMO_WEBIX"]))
# Font Awesome Pro from DJANGO_WEBIX_DEMO_FONTAWESOME, otherwise the Free one that setup.sh downloads
FONTAWESOME_DIR = os.environ.get("DJANGO_WEBIX_DEMO_FONTAWESOME") or BASE_DIR / ".vendor" / "fontawesome"
if os.path.isdir(FONTAWESOME_DIR):
    STATICFILES_DIRS.append(("fontawesome", FONTAWESOME_DIR))

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# django-dal: the user and the group of the request, read by the querysets of the admin menu
CONTEXT_PARAMS = "demo_project.context_params.DemoContextParams"

# django-filtersmerger: the filters the lists of the package send to the server
FILTER_MERGER_CLASSES = [
    "django_webix.filters.defaults.DjangoBaseLockedWebixFilter",
    "django_webix.filters.defaults.DjangoBaseWebixFilter",
    # the saved and the temporary filters of django_webix.contrib.filter
    "django_webix.contrib.filter.filters.defaults.DjangoAdvancedWebixFilter",
    "django_webix.contrib.filter.filters.defaults.DjangoAdvancedOTFWebixFilter",
]

# django-webix
WEBIX_LICENSE = "PRO"
WEBIX_VERSION = "11.4.1"
WEBIX_CONTAINER_ID = "content_right"
WEBIX_FONTAWESOME_CSS_URL = "fontawesome/css/all.min.css"
WEBIX_FONTAWESOME_VERSION = "6.4.2"
WEBIX_HISTORY_ENABLE = True

# the settings of the contrib applications, in a module of their own
from demo_project.settings_contrib import *  # noqa: E402, F401, F403
