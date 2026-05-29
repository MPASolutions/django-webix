"""Smoke tests for django_webix.contrib apps loaded in INSTALLED_APPS.

Verify import paths, model registration, and that migrations applied.
contrib.sender is NOT covered: requires WEBIX_SENDER settings dict.
"""

import pytest
from django.apps import apps
from django.db import connection


def test_extra_fields_app_loaded():
    assert apps.is_installed("django_webix.contrib.extra_fields")


def test_validator_app_loaded():
    assert apps.is_installed("django_webix.contrib.validator")


@pytest.mark.django_db
def test_extra_fields_models_registered():
    from django_webix.contrib.extra_fields.models import ModelField

    assert ModelField._meta.app_label == "dwextra_fields"
    assert ModelField.objects.count() == 0


@pytest.mark.django_db
def test_validator_models_registered():
    from django_webix.contrib.validator import models as validator_models

    model_classes = [m for m in apps.get_app_config("dwvalidator").get_models()]
    assert len(model_classes) > 0


@pytest.mark.django_db
def test_extra_fields_tables_exist():
    """Migrations should have created dwextra_fields_* tables."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'dwextra_fields_%'"
        )
        tables = {row[0] for row in cursor.fetchall()}
    assert any("modelfield" in t for t in tables)


@pytest.mark.django_db
def test_validator_tables_exist():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'dwvalidator_%'"
        )
        tables = {row[0] for row in cursor.fetchall()}
    assert len(tables) > 0
