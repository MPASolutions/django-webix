"""Tests for WebixTabularInlineFormSet (Chapter) and WebixStackedInlineFormSet (Review)."""

import re

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from tests.app_name.models import Book, Chapter, Review
from tests.app_name.views import BookCreateWithInlinesView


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
@pytest.mark.parametrize("template_style", ["standard", "tabs", "monotabs"])
def test_create_with_inlines_validate_shows_invalid(auth_client, monkeypatch, template_style):
    """The client validation shows the tab of the first invalid field, not only its red mark."""
    monkeypatch.setattr("tests.app_name.views.BookCreateWithInlinesView.template_style", template_style)
    response = auth_client.get(reverse("app_name:book.create_inlines"))
    content = response.content.decode()

    assert response.status_code == 200
    assert "function form_validate_show_invalid(form, names)" in content
    assert 'value.attachEvent("onValidationError"' in content
    assert "form_validate_show_invalid(value, invalid);" in content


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


@pytest.mark.django_db
@pytest.mark.parametrize("template_style", ["standard", "tabs", "monotabs"])
def test_create_with_inlines_errors_mark_fields(auth_client, author, monkeypatch, template_style):
    """A save refused by the server marks the fields with errors, inline prefixes included."""
    monkeypatch.setattr(BookCreateWithInlinesView, "template_style", template_style)
    data = {
        "title": "",
        "author": author.pk,
        "chapters-TOTAL_FORMS": "2",
        "chapters-INITIAL_FORMS": "0",
        "chapters-0-number": "1",
        "chapters-0-title": "One",
        "chapters-1-number": "1",
        "chapters-1-title": "Duplicate",
        "reviews-TOTAL_FORMS": "1",
        "reviews-INITIAL_FORMS": "0",
        "reviews-0-reviewer": "Reviewer",
    }
    response = auth_client.post(reverse("app_name:book.create_inlines"), data)
    content = response.content.decode()

    assert response.status_code == 200
    assert '"name":"title"' in content
    assert '"name":"reviews-0-rating"' in content
    # the duplicate chapters error belongs to the formset, not to a field: it has no name to mark
    assert re.search(r'errors\.push\(\{"label":null, "error":"[^"]*"\}\)', content)
    assert "mark_server_errors('app_name.book', errors);" in content
    assert "function mark_server_errors(form_id, errors)" in content


@pytest.mark.django_db
def test_create_with_inlines_errors_mark_file_field(auth_client, author):
    """A file field rejected by the server loses the mark when the user picks a file."""
    data = {
        "title": "Title",
        "author": author.pk,
        "cover": SimpleUploadedFile("cover.pdf", b""),
        "chapters-TOTAL_FORMS": "0",
        "chapters-INITIAL_FORMS": "0",
        "reviews-TOTAL_FORMS": "0",
        "reviews-INITIAL_FORMS": "0",
    }
    response = auth_client.post(reverse("app_name:book.create_inlines"), data)
    content = response.content.decode()

    assert response.status_code == 200
    assert '"name":"cover"' in content
    # the file element is an uploader: picking a file sends onAfterFileAdd, not onChange
    assert re.search(r'"view": "uploader"[^}]*"name": "cover"|"name": "cover"[^}]*"view": "uploader"', content)
    assert 'input.attachEvent("onAfterFileAdd", clear_mark);' in content
