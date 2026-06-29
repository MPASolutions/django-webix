import pytest
from django.urls import reverse

from tests.app_name.models import Book


@pytest.mark.django_db
def test_admin_root_smoke(admin_client):
    response = admin_client.get("/admin/")
    assert response.status_code == 200


@pytest.mark.django_db
def test_admin_books_changelist(admin_client, book):
    response = admin_client.get("/admin/app_name/book/")
    assert response.status_code == 200


@pytest.mark.django_db
def test_book_list_view(admin_client, book):
    url = reverse("app_name:book.list")
    response = admin_client.get(url)
    assert response.status_code == 200


@pytest.mark.django_db
def test_book_create_view_get(admin_client):
    url = reverse("app_name:book.create")
    response = admin_client.get(url)
    assert response.status_code == 200


@pytest.mark.django_db
def test_book_update_view_get(admin_client, book):
    url = reverse("app_name:book.update", kwargs={"pk": book.pk})
    response = admin_client.get(url)
    assert response.status_code == 200


@pytest.mark.django_db
def test_book_delete_view_get(admin_client, book):
    url = reverse("app_name:book.delete", kwargs={"pk": book.pk})
    response = admin_client.get(url)
    assert response.status_code == 200


@pytest.mark.django_db
def test_book_create_view_post(admin_client, author):
    url = reverse("app_name:book.create")
    response = admin_client.post(
        url,
        data={
            "title": "Le citta invisibili",
            "author": author.pk,
            "isbn": "9788804668299",
            "published_year": 1972,
        },
    )
    assert response.status_code in (200, 302)
    assert Book.objects.filter(title="Le citta invisibili").exists()
