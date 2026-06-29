"""Tests for @action_config-decorated batch actions on BookListView."""

import pytest
from django.contrib.auth.models import User
from model_bakery import baker

from tests.app_name.models import Book
from tests.app_name.views import BookListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Calvino")


def test_action_mark_as_reading_decorator_metadata():
    """The decorator attaches metadata as direct attributes on the wrapper."""
    method = BookListView.action_mark_as_reading
    assert method.action_key == "mark_as_reading"
    assert method.response_type == "json"
    assert "change_book" in method.allowed_permissions


def test_action_unmark_reading_decorator_metadata():
    method = BookListView.action_unmark_reading
    assert method.action_key == "unmark_reading"
    assert method.response_type == "json"


@pytest.mark.django_db
def test_action_mark_as_reading_executes_on_queryset(author, rf):
    """Direct method call (smoke): action body flips is_reading."""
    books = baker.make("app_name.Book", author=author, _quantity=3, isbn=baker.seq("isbn-"))
    qs = Book.objects.filter(pk__in=[b.pk for b in books])
    user = User.objects.create_user(username="u", password="x")
    request = rf.post("/books/")
    request.user = user

    view = BookListView()
    view.request = request
    response = view.action_mark_as_reading(request, qs)
    assert response.status_code == 200
    assert Book.objects.filter(pk__in=qs.values("pk"), is_reading=True).count() == 3


@pytest.mark.django_db
def test_action_unmark_reading_executes_on_queryset(author, rf):
    books = baker.make(
        "app_name.Book", author=author, is_reading=True, _quantity=2, isbn=baker.seq("isbn-")
    )
    qs = Book.objects.filter(pk__in=[b.pk for b in books])
    user = User.objects.create_user(username="u", password="x")
    request = rf.post("/books/")
    request.user = user

    view = BookListView()
    view.request = request
    response = view.action_unmark_reading(request, qs)
    assert response.status_code == 200
    assert Book.objects.filter(pk__in=qs.values("pk"), is_reading=False).count() == 2
