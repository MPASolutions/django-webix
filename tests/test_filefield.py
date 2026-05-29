import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from tests.app_name.models import Book


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_superuser(username="admin", password="x", email="a@b.it")
    client.force_login(user)
    return client


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()


@pytest.mark.django_db
def test_book_create_with_file_upload(auth_client, author):
    cover = SimpleUploadedFile(
        name="cover.pdf",
        content=b"%PDF-1.4 fake pdf content",
        content_type="application/pdf",
    )
    response = auth_client.post(
        reverse("app_name:book.create"),
        {
            "title": "Marcovaldo",
            "author": author.pk,
            "isbn": "9788804668312",
            "published_year": 1963,
            "cover": cover,
        },
    )
    assert response.status_code in (200, 302)
    book = Book.objects.get(title="Marcovaldo")
    assert book.cover.name.endswith("cover.pdf")
    assert book.cover.read() == b"%PDF-1.4 fake pdf content"


@pytest.mark.django_db
def test_book_create_without_file(auth_client, author):
    """cover is optional: form should accept missing file."""
    response = auth_client.post(
        reverse("app_name:book.create"),
        {
            "title": "Le cosmicomiche",
            "author": author.pk,
            "isbn": "9788804668329",
            "published_year": 1965,
        },
    )
    assert response.status_code in (200, 302)
    book = Book.objects.get(title="Le cosmicomiche")
    assert not book.cover
