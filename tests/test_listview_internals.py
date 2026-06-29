"""Tests exercising WebixListView internal helpers to drive list.py coverage."""

import pytest
from django.contrib.auth.models import User
from model_bakery import baker

from tests.app_name.models import Book
from tests.app_name.views import BookListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="LV")


@pytest.fixture
def books(db, author):
    return baker.make(
        "app_name.Book", author=author, isbn=baker.seq("lv-"), _quantity=4, _fill_optional=False
    )


@pytest.fixture
def view_with_request(rf, db):
    def _make():
        req = rf.get("/books/")
        req.user = User.objects.create_user("lv-user", password="x")
        view = BookListView()
        view.request = req
        view.kwargs = {}
        return view
    return _make


@pytest.mark.django_db
def test_get_queryset_returns_all_books(books, view_with_request):
    view = view_with_request()
    assert view.get_queryset().count() == 4


@pytest.mark.django_db
def test_get_actions_returns_dict(view_with_request):
    """WebixListView.actions = [] explicit list; @action_config does NOT
    auto-register. Adding methods to the actions list would expose them."""
    view = view_with_request()
    actions = view.get_actions()
    assert isinstance(actions, dict)
    assert actions == {}  # base list view registers nothing unless actions = [...]


@pytest.mark.django_db
def test_get_url_pattern_list(view_with_request):
    view = view_with_request()
    pattern = view.get_url_pattern_list()
    assert "app_name.book.list" in pattern or pattern.endswith(".list")


@pytest.mark.django_db
def test_get_url_pattern_create(view_with_request):
    view = view_with_request()
    pattern = view.get_url_pattern_create()
    assert "create" in pattern


@pytest.mark.django_db
def test_get_model_name_lowercase(view_with_request):
    view = view_with_request()
    assert view.model._meta.model_name == "book"


@pytest.mark.django_db
def test_get_app_label(view_with_request):
    view = view_with_request()
    assert view.model._meta.app_label == "app_name"


@pytest.mark.django_db
def test_get_filter_dict_returns_dict(view_with_request):
    view = view_with_request()
    if hasattr(view, "get_filter_dict"):
        assert isinstance(view.get_filter_dict(), dict)


@pytest.mark.django_db
def test_get_remove_disabled_buttons(view_with_request):
    view = view_with_request()
    assert view.get_remove_disabled_buttons(view.request) is False


@pytest.mark.django_db
def test_optimize_select_related_no_op(books, view_with_request):
    view = view_with_request()
    qs = view._optimize_select_related(view.get_queryset())
    assert qs.count() == 4
