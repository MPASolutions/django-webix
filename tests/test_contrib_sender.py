"""Tests for django_webix.contrib.sender models with minimal WEBIX_SENDER config."""

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from model_bakery import baker


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()


def test_sender_app_loaded():
    from django.apps import apps

    assert apps.is_installed("django_webix.contrib.sender")


@pytest.mark.django_db
def test_message_attachment_create():
    from django_webix.contrib.sender.models import MessageAttachment

    att = MessageAttachment.objects.create(
        file=SimpleUploadedFile("doc.pdf", b"%PDF-1.4 test"),
    )
    assert att.pk is not None
    assert att.file.name.endswith("doc.pdf")
    assert att.uuid is not None


@pytest.mark.django_db
def test_message_attachment_str():
    from django_webix.contrib.sender.models import MessageAttachment

    att = MessageAttachment.objects.create(
        file=SimpleUploadedFile("named.txt", b"hello"),
    )
    assert "named.txt" in str(att)


@pytest.mark.django_db
def test_get_user_scoped_filter_superuser():
    from django.db.models import Q

    from django_webix.contrib.sender.models import get_user_scoped_filter

    superuser = User.objects.create_superuser("admin", "a@b.it", "x")
    q = get_user_scoped_filter(superuser)
    assert q == Q()


@pytest.mark.django_db
def test_get_user_scoped_filter_anonymous():
    from django.contrib.auth.models import AnonymousUser
    from django.db.models import Q

    from django_webix.contrib.sender.models import get_user_scoped_filter

    q = get_user_scoped_filter(AnonymousUser())
    assert q == Q(pk__isnull=True)


@pytest.mark.django_db
def test_get_user_scoped_filter_regular_user():
    from django.db.models import Q

    from django_webix.contrib.sender.models import get_user_scoped_filter

    user = User.objects.create_user("regular", "r@b.it", "x")
    q = get_user_scoped_filter(user, user_field="user")
    assert q == Q(user=user)
