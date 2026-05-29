"""Tests for bulk operations on Book queryset.

Riusa fixture `admin_user`/`admin_client` dal conftest.py globale.
La fixture `author` locale e' intenzionalmente distinta da conftest.author
("Bulk Author" vs "Italo Calvino") per separare i dataset di test bulk.
"""

import pytest
from django.urls import reverse
from model_bakery import baker

from tests.app_name.models import Book


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Bulk Author")


@pytest.fixture
def books_10(db, author):
    return baker.make(
        "app_name.Book",
        author=author,
        isbn=baker.seq("bulk-"),
        _quantity=10,
        _fill_optional=False,
    )


@pytest.mark.django_db
def test_bulk_update_all(books_10):
    Book.objects.update(is_reading=True)
    assert Book.objects.filter(is_reading=True).count() == 10


@pytest.mark.django_db
def test_bulk_update_subset(books_10):
    half_pks = [b.pk for b in books_10[:5]]
    Book.objects.filter(pk__in=half_pks).update(published_year=2020)
    assert Book.objects.filter(published_year=2020).count() == 5


@pytest.mark.django_db
def test_bulk_delete(books_10):
    Book.objects.filter(pk__in=[b.pk for b in books_10[:3]]).delete()
    assert Book.objects.count() == 7


@pytest.mark.django_db
def test_bulk_create(author):
    Book.objects.bulk_create(
        [Book(title=f"Bulk {i}", author=author, isbn=f"bc-{i}") for i in range(5)]
    )
    assert Book.objects.filter(title__startswith="Bulk").count() == 5


@pytest.mark.django_db
def test_django_admin_bulk_delete_action(admin_client, books_10):
    pks = [b.pk for b in books_10[:4]]
    response = admin_client.post(
        reverse("admin:app_name_book_changelist"),
        {
            "action": "delete_selected",
            "_selected_action": [str(pk) for pk in pks],
            "post": "yes",  # confirm
        },
    )
    assert response.status_code in (200, 302)
    assert Book.objects.count() == 6
