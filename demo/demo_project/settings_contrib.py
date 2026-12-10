"""Settings of the contrib applications, imported at the end of settings.py: what each one needs to run in the demo"""

from django.utils.translation import gettext_lazy as _

# The mails stay in the memory of the process: the Outbox page of the demo shows them, nothing leaves the machine
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEFAULT_FROM_EMAIL = "library@demo.invalid"

# django_webix.contrib.filter: the models of the query builder; a relation is offered when both models are here
DJANGO_WEBIX_FILTER = {
    "models": {
        "library.book": {"fields": ["title", "author", "genres", "published", "pages", "price", "available"]},
        "library.author": {"fields": ["name", "birth_year", "country"], "initial": False},
        "library.genre": {"fields": ["name"], "initial": False},
        # library.member stays out: with saved filters on the recipients the sender loads them only by a filter
    },
}

# django_webix.contrib.sender: mails through EMAIL_BACKEND and messages kept online, to the members of the library
WEBIX_SENDER = {
    "send_methods": [
        {
            "method": "email",
            "verbose_name": _("Send email"),
            "show_in_list": True,
            "show_in_chat": False,
            "config": {"from_email": DEFAULT_FROM_EMAIL},
        },
        {
            "method": "storage",
            "verbose_name": _("Store online"),
            "show_in_list": True,
            "show_in_chat": False,
        },
    ],
    "initial_send_methods": [{"method": "email"}],
    "attachments": {
        "model": "dwsender.MessageAttachment",
        "upload_folder": "sender/",
        "save_function": "django_webix.contrib.sender.models.save_attachments",
    },
    "typology_model": {"enabled": False, "required": False},
    "recipients": [
        {"model": "library.Member", "datatable_fields": ["name", "email", "city"]},
    ],
    "read_required": "django_webix.contrib.sender.utils.get_messages_read_required",
}

# django_webix.contrib.commands_manager: the commands offered, run by Celery in the process of the request
COMMANDS_MANAGER_ENABLED = ["library_report"]
DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY = "demo_project.celery"
