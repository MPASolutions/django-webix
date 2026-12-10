"""Apps listed in INSTALLED_APPS through a derived AppConfig path.

Django documents ``"myproject.apps.MyAdminConfig"`` to change ``default_site``: checks on the literal module path in
``settings.INSTALLED_APPS`` miss it, checks on the app registry do not.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django_webix.contrib.sender import tasks as sender_tasks
from django_webix.contrib.sender.send_methods.email import send_utils as email_send_utils
from django_webix.contrib.sender.send_methods.skebby import send_utils as skebby_send_utils, tasks as skebby_tasks
from django_webix.contrib.sender.send_methods.storage import send_utils as storage_send_utils

STARTUP_SCRIPT = """
import sys
import types

from django.conf import settings

import tests.settings as base

values = {name: getattr(base, name) for name in dir(base) if name.isupper()}
values["INSTALLED_APPS"] = [
    "derived_apps.DerivedAdminConfig" if app == "django_webix.contrib.admin" else app for app in base.INSTALLED_APPS
]
values["DATABASES"] = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
settings.configure(**values)

from django_webix.contrib.admin.apps import AdminConfig


class DerivedAdminConfig(AdminConfig):
    default_site = "django_webix.contrib.admin.sites.AdminWebixSite"


module = types.ModuleType("derived_apps")
module.DerivedAdminConfig = DerivedAdminConfig
sys.modules["derived_apps"] = module

import django

django.setup()

from django_webix.contrib.admin.forms import WebixAdminMenuForm

print(WebixAdminMenuForm.__name__)
"""


def test_startup_with_derived_admin_appconfig():
    """Django starts and the menu form of the admin exists with the admin listed by a derived AppConfig"""
    result = subprocess.run(
        [sys.executable, "-c", STARTUP_SCRIPT],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parent.parent,
        env={name: value for name, value in os.environ.items() if name != "DJANGO_SETTINGS_MODULE"},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("WebixAdminMenuForm")


@pytest.fixture
def derived_sender_path(monkeypatch):
    """The settings list the sender through a derived AppConfig; the registry still holds the app."""
    installed_apps = [
        "myproject.apps.MySenderConfig" if app == "django_webix.contrib.sender" else app
        for app in settings.INSTALLED_APPS
    ]
    monkeypatch.setattr(settings, "INSTALLED_APPS", installed_apps)


@pytest.mark.django_db
def test_send_scheduled_message_with_derived_appconfig(derived_sender_path):
    """The scheduled send runs: a missing message is reported, not refused as sender not installed"""
    assert sender_tasks.send_scheduled_message(0) == {"status": "missing"}


@pytest.mark.django_db
def test_skebby_check_state_with_derived_appconfig(derived_sender_path):
    """The state check of an order runs"""
    assert skebby_tasks.check_state("missing-order") == {"status": "Invalid order id"}


@pytest.mark.django_db
def test_skebby_check_state_history_with_derived_appconfig(derived_sender_path):
    """The state check of the history runs"""
    assert isinstance(skebby_tasks.check_state_history(), dict)


@pytest.mark.parametrize("send_utils", [email_send_utils, skebby_send_utils, storage_send_utils])
def test_send_with_derived_appconfig(derived_sender_path, send_utils):
    """Every send method reaches the check of its arguments"""
    with pytest.raises(Exception, match="`recipients` must be a dict"):
        send_utils.send(None, "subject", "body", None)
