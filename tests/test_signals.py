"""Tests for testapp.signals.autopopulate_slug."""

import pytest
from model_bakery import baker

from tests.app_name.models import Book


@pytest.mark.django_db
def test_slug_auto_populated_on_create(author):
    book = Book.objects.create(
        title="Il barone rampante",
        author=author,
        isbn="9788804999111",
        published_year=1957,
    )
    assert book.slug == "il-barone-rampante"


@pytest.mark.django_db
def test_slug_explicit_value_preserved(author):
    book = Book.objects.create(
        title="Le citta invisibili",
        author=author,
        isbn="9788804999128",
        slug="custom-slug",
    )
    assert book.slug == "custom-slug"


@pytest.mark.django_db
def test_slug_on_bakery(author):
    book = baker.make("app_name.Book", title="Marcovaldo alle stagioni", author=author)
    assert book.slug == "marcovaldo-alle-stagioni"


@pytest.mark.django_db
def test_slug_empty_when_title_empty(author):
    book = Book.objects.create(title="", author=author, isbn="9788804999135")
    assert book.slug == ""
