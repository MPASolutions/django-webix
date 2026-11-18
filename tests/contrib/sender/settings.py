import django
from django_webix.contrib.sender.send_methods.skebby.enums import SkebbyMessageType

DEBUG = True
USE_TZ = True

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = "=================================================="

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.sites",
    "django_webix",
    "tests.app_name",
    "django_webix.contrib.sender",
]

ROOT_URLCONF = "tests.urls"

SITE_ID = 1

if django.VERSION >= (1, 10):
    MIDDLEWARE = (
        "django.middleware.security.SecurityMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
    )
else:
    MIDDLEWARE_CLASSES = (
        "django.middleware.security.SecurityMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.auth.middleware.SessionAuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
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

# Django-Webix

WEBIX_VERSION = "7.0.3"
WEBIX_LICENSE = "PRO"
WEBIX_CONTAINER_ID = "content_right"

# Django-Webix-Sender

WEBIX_SENDER = {
    "send_methods": [
        {
            "method": "email",
            "verbose_name": "Send email",
            "function": "django_webix.contrib.sender.send_methods.email.send",
            "show_in_list": True,
            "show_in_chat": False,
            "config": {"from_email": "info@mpasol.it"},
        },
        {
            "method": "skebby",
            "verbose_name": "Send sms",
            "function": "django_webix.contrib.sender.send_methods.skebby.send",
            "show_in_list": True,
            "show_in_chat": False,
            "config": {
                "region": "IT",
                "method": SkebbyMessageType.GP,
                "username": "username",
                "password": "password",
                "sender_string": "Sender",
            },
        },
        {
            "method": "storage",
            "verbose_name": "Store online",
            "function": "django_webix.contrib.sender.send_methods.storage.send",
            "show_in_list": True,
            "show_in_chat": False,
        },
    ],
    "initial_send_methods": [
        {
            "method": "storage",
            "function": "django_webix.contrib.sender.send_methods.storage.send",
        },
    ],
    "attachments": {
        "model": "dwsender.MessageAttachment",
        "upload_folder": "sender/",
        "save_function": "django_webix.contrib.sender.models.save_attachments",
    },
    "typology_model": {
        # 'enabled': True,
        "required": False
    },
    "recipients": [
        {"model": "dwsender.Customer", "datatable_fields": ["user", "name", "sms", "email"]},
        {
            "model": "dwsender.ExternalSubject",
            "datatable_fields": ["user", "name", "sms", "email"],
            "collapsed": True,
        },
    ],
    "groups_can_send": ["Admin"],
    "extra": {"session": []},
    "invoices_period": "bimestrial",
}
