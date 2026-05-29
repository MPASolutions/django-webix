"""Tests for action_config variants: json/json+form/blank/script+template.

These exercise the decorator-attached metadata AND the action body directly
(no Webix UI dispatcher). UI dispatch is tested separately via Playwright.
"""

import pytest
from django.contrib.auth.models import User
from model_bakery import baker

from tests.app_name.models import Book
from tests.app_name.views import BookListView, SetRatingForm


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Calvino")


@pytest.fixture
def books_qs(db, author):
    baker.make(
        "app_name.Book",
        author=author,
        isbn=baker.seq("act-isbn-"),
        _quantity=3,
        _fill_optional=False,
    )
    return Book.objects.filter(author=author)


@pytest.fixture
def view():
    return BookListView()


def test_set_rating_action_has_form_metadata():
    method = BookListView.action_set_rating
    assert method.action_key == "set_rating"
    assert method.response_type == "json"
    assert method.form is SetRatingForm
    assert method.modal_ok == "Salva"
    assert method.modal_cancel == "Annulla"


def test_export_titles_action_blank_response_type():
    method = BookListView.action_export_titles
    assert method.action_key == "export_titles"
    assert method.response_type == "blank"


def test_archive_confirm_action_template_view():
    method = BookListView.action_archive_confirm
    assert method.action_key == "archive_confirm"
    assert method.response_type == "script"
    assert method.template_view is not None


@pytest.mark.django_db
def test_set_rating_action_executes(books_qs, view, rf):
    """Decorator wraps form actions: POST payload must be JSON-encoded under
    the `params` key (see decorators.py:165)."""
    request = rf.post("/", {"params": '{"rating": "4", "note": "Test"}'})
    request.user = User.objects.create_user("u-rating", password="x")
    view.request = request
    response = view.action_set_rating(request, books_qs)
    assert response.status_code == 200


@pytest.mark.django_db
def test_export_titles_action_returns_attachment(books_qs, view, rf):
    request = rf.post("/")
    request.user = User.objects.create_user("u-export", password="x")
    view.request = request
    response = view.action_export_titles(request, books_qs)
    assert response.status_code == 200
    assert response["Content-Type"] == "text/plain"
    assert "attachment" in response["Content-Disposition"]
    assert "titles.txt" in response["Content-Disposition"]
    body = response.content.decode()
    assert len(body.splitlines()) == 3


@pytest.mark.django_db
def test_archive_confirm_action_executes(books_qs, view, rf):
    for b in books_qs:
        b.is_reading = True
        b.save()
    request = rf.post("/")
    request.user = User.objects.create_user("u-arch", password="x")
    view.request = request
    response = view.action_archive_confirm(request, books_qs)
    assert response.status_code == 200
    for b in books_qs:
        b.refresh_from_db()
        assert b.is_reading is False


def test_set_rating_form_validation_passes():
    form = SetRatingForm(data={"rating": 4, "note": "Ok"})
    assert form.is_valid()


def test_set_rating_form_validation_rejects_out_of_range():
    form = SetRatingForm(data={"rating": 10})
    assert not form.is_valid()
    assert "rating" in form.errors


def test_set_rating_form_note_optional():
    form = SetRatingForm(data={"rating": 3})
    assert form.is_valid()
