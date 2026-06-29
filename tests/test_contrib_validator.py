"""Tests for django_webix.contrib.validator models and utils."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()


@pytest.mark.django_db
def test_import_file_create():
    from django_webix.contrib.validator.models import ImportFile

    f = ImportFile.objects.create(
        allegato=SimpleUploadedFile("rows.csv", b"a,b,c\n1,2,3\n"),
    )
    assert f.id is not None  # UUIDField
    assert f.allegato.name.endswith("rows.csv")


@pytest.mark.django_db
def test_import_file_uuid_primary_key():
    """Primary key is a UUID, not auto-increment integer."""
    import uuid

    from django_webix.contrib.validator.models import ImportFile

    f = ImportFile.objects.create()
    assert isinstance(f.id, uuid.UUID)


@pytest.mark.django_db
def test_import_file_blank_attachment():
    from django_webix.contrib.validator.models import ImportFile

    f = ImportFile.objects.create()
    assert not f.allegato  # blank=True, null=True


def test_validator_utils_imports():
    """Smoke: validator.utils module imports without error."""
    from django_webix.contrib.validator import utils

    assert utils is not None
