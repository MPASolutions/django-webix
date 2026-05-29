"""Tests for WebixListView with explicit actions = [...] registration."""

import pytest
from django.contrib.auth.models import User
from django_webix.views import WebixListView
from django_webix.views.generic.decorators import action_config

from tests.app_name.models import Book


class BookActionListView(WebixListView):
    model = Book
    check_permissions = False
    enable_json_loading = False

    @action_config(
        action_key="touch_all", response_type="json", short_description="Touch"
    )
    def action_touch(self, request, qs, **kwargs):
        from django.http import JsonResponse

        return JsonResponse({"ok": True, "count": qs.count()})

    @action_config(
        action_key="purge", response_type="json", short_description="Purge"
    )
    def action_purge(self, request, qs, **kwargs):
        from django.http import JsonResponse

        return JsonResponse({"ok": True})

    # WebixListView.actions expects decorated callable wrappers, not strings.
    # Reference via owning-class attribute lookup to grab the wrappers.


BookActionListView.actions = [BookActionListView.action_touch, BookActionListView.action_purge]


@pytest.fixture
def view_with_request(rf, db):
    req = rf.get("/")
    req.user = User.objects.create_user("act-lv-user", password="x")
    view = BookActionListView()
    view.request = req
    view.kwargs = {}
    return view


@pytest.mark.django_db
def test_actions_registered(view_with_request):
    actions = view_with_request.get_actions()
    assert "touch_all" in actions
    assert "purge" in actions


@pytest.mark.django_db
def test_get_actions_menu_grouped_returns_list(view_with_request):
    grouped = view_with_request.get_actions_menu_grouped()
    assert isinstance(grouped, list)


@pytest.mark.django_db
def test_action_touch_callable(view_with_request):
    from tests.app_name.models import Author
    from model_bakery import baker

    author = baker.make("app_name.Author", name="touch-a")
    baker.make("app_name.Book", author=author, isbn="t-1")
    qs = Book.objects.all()
    response = view_with_request.action_touch(view_with_request.request, qs)
    assert response.status_code == 200


@pytest.mark.django_db
def test_get_actions_dict_shape(view_with_request):
    actions = view_with_request.get_actions()
    for key, cfg in actions.items():
        assert isinstance(cfg, dict)
        assert "action_key" in cfg or "short_description" in cfg
