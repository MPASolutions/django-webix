"""Tests for WebixTabularInlineFormSet (Chapter) and WebixStackedInlineFormSet (Review)."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from tests.app_name.models import Book, Chapter, Review


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_superuser(username="admin", password="x", email="a@b.it")
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_create_with_inlines_get(auth_client):
    response = auth_client.get(reverse("app_name:book.create_inlines"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_update_with_inlines_get(auth_client, book):
    response = auth_client.get(
        reverse("app_name:book.update_inlines", kwargs={"pk": book.pk})
    )
    assert response.status_code == 200


@pytest.mark.django_db
def test_chapter_unique_together(book):
    Chapter.objects.create(book=book, number=1, title="One")
    with pytest.raises(Exception):
        Chapter.objects.create(book=book, number=1, title="Duplicate")


@pytest.mark.django_db
def test_book_chapters_relation(book, chapters):
    assert book.chapters.count() == 3
    assert list(book.chapters.values_list("number", flat=True)) == sorted(
        book.chapters.values_list("number", flat=True)
    )


@pytest.mark.django_db
def test_book_reviews_relation(book, review):
    assert book.reviews.count() == 1
    assert book.reviews.first().rating == 5
