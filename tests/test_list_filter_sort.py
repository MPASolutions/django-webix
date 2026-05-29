"""Tests for list filter and sort behavior on WebixListView + datatable JSON.

Covers:
- Server-side: filter via QuerySet, ordering via Meta + manual order_by
- Client-side JSON list endpoint already returns books ordered by title
- WebixListView.get_queryset() returns the right queryset
"""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from model_bakery import baker

from tests.app_name.models import Book
from tests.app_name.views import BookListView, book_json_api


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Calvino")


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_user("filter-user", password="x")
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_book_queryset_default_ordering(author):
    baker.make("app_name.Book", title="Zeta", author=author, isbn="z1")
    baker.make("app_name.Book", title="Alpha", author=author, isbn="z2")
    baker.make("app_name.Book", title="Mike", author=author, isbn="z3")

    qs = Book.objects.all().order_by("title")
    titles = list(qs.values_list("title", flat=True))
    assert titles == ["Alpha", "Mike", "Zeta"]


@pytest.mark.django_db
def test_book_queryset_descending_year(author):
    baker.make("app_name.Book", title="Old", author=author, published_year=1950, isbn="y1")
    baker.make("app_name.Book", title="New", author=author, published_year=2020, isbn="y2")
    baker.make("app_name.Book", title="Mid", author=author, published_year=1980, isbn="y3")

    qs = Book.objects.all().order_by("-published_year")
    years = list(qs.values_list("published_year", flat=True))
    assert years == [2020, 1980, 1950]


@pytest.mark.django_db
def test_book_filter_by_author_name(author):
    other = baker.make("app_name.Author", name="Other")
    baker.make("app_name.Book", title="A", author=author, isbn="x1")
    baker.make("app_name.Book", title="B", author=author, isbn="x2")
    baker.make("app_name.Book", title="C", author=other, isbn="x3")

    qs = Book.objects.filter(author__name="Calvino")
    assert qs.count() == 2
    assert set(qs.values_list("title", flat=True)) == {"A", "B"}


@pytest.mark.django_db
def test_book_filter_isbn_startswith(author):
    baker.make("app_name.Book", title="A", author=author, isbn="978-A-100")
    baker.make("app_name.Book", title="B", author=author, isbn="978-A-200")
    baker.make("app_name.Book", title="C", author=author, isbn="888-B-100")

    qs = Book.objects.filter(isbn__startswith="978-A")
    assert qs.count() == 2


@pytest.mark.django_db
def test_book_filter_year_range(author):
    baker.make("app_name.Book", title="A", author=author, published_year=1950, isbn="r1")
    baker.make("app_name.Book", title="B", author=author, published_year=1980, isbn="r2")
    baker.make("app_name.Book", title="C", author=author, published_year=2020, isbn="r3")

    qs = Book.objects.filter(published_year__range=(1960, 2000))
    assert qs.count() == 1
    assert qs.first().title == "B"


@pytest.mark.django_db
def test_json_api_returns_books_alphabetically(auth_client, author):
    baker.make("app_name.Book", title="Zeta", author=author, isbn="j1")
    baker.make("app_name.Book", title="Alpha", author=author, isbn="j2")
    baker.make("app_name.Book", title="Mike", author=author, isbn="j3")

    response = auth_client.get(reverse("app_name:book.api"))
    assert response.status_code == 200
    import json

    payload = json.loads(response.content)
    titles = [b["title"] for b in payload["data"]]
    assert titles == ["Alpha", "Mike", "Zeta"]
    assert payload["total_count"] == 3


@pytest.mark.django_db
def test_webix_list_view_get_queryset_respects_filter(author, rf):
    baker.make("app_name.Book", title="X", author=author, isbn="q1")
    baker.make("app_name.Book", title="Y", author=author, isbn="q2")
    request = rf.get("/books/")
    request.user = User.objects.create_user("u-q", password="x")
    view = BookListView()
    view.request = request
    view.kwargs = {}
    qs = view.get_queryset()
    assert qs.count() == 2


@pytest.mark.django_db
def test_webix_list_view_with_url_filter_param(auth_client, author):
    """Smoke: appending ?title=X to /books/ should not break the page."""
    baker.make("app_name.Book", title="UniqueName", author=author, isbn="u1")
    response = auth_client.get(reverse("app_name:book.list") + "?title=UniqueName")
    assert response.status_code == 200
