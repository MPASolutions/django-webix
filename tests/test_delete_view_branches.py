"""Cover branches in django_webix/views/generic/delete.py.

Targets missing lines: get_json, dispatch json branch, permission denied,
get_success_url/failure_url variants, response_valid/invalid, full POST
delete flow with LogEntry path and signals.
"""

import json

import pytest
from django.contrib.auth.models import Permission, User
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.test import RequestFactory
from django.urls import reverse
from django_webix.views.generic.delete import WebixDeleteView
from django_webix.views.generic.signals import django_webix_view_post_delete, django_webix_view_pre_delete
from tests.app_name.models import Book


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(username="admin_del", password="x", email="d@t.it")


@pytest.fixture
def admin_client(client, admin_user):
    client.force_login(admin_user)
    return client


@pytest.mark.django_db
def test_delete_get_json_returns_permission_payload(admin_client, book):
    """GET ?json=1 returns JsonResponse with permission flags (lines 40-41, 52)."""
    url = reverse("app_name:book.delete", kwargs={"pk": book.pk}) + "?json=1"
    response = admin_client.get(url)
    assert response.status_code == 200
    payload = json.loads(response.content)
    assert "has_delete_permission" in payload
    assert "info_no_delete_permission" in payload


@pytest.mark.django_db
def test_delete_post_full_flow_deletes_and_logs(admin_user, book):
    """POST delete: log entry, signals, response_valid (lines 133-159)."""

    class _Sub(WebixDeleteView):
        model = Book
        success_url = "/books/"
        check_permissions = False

    received = {"pre": False, "post": False}

    def on_pre(sender, instance, **kwargs):
        received["pre"] = True

    def on_post(sender, instance, **kwargs):
        received["post"] = True

    django_webix_view_pre_delete.connect(on_pre)
    django_webix_view_post_delete.connect(on_post)
    try:
        factory = RequestFactory()
        request = factory.post("/books/{}/delete/".format(book.pk))
        request.user = admin_user
        view = _Sub()
        view.request = request
        view.kwargs = {"pk": book.pk}
        response = view.dispatch(request, pk=book.pk)
        assert response.status_code == 302
        assert not Book.objects.filter(pk=book.pk).exists()
        assert received["pre"] is True
        assert received["post"] is True
    finally:
        django_webix_view_pre_delete.disconnect(on_pre)
        django_webix_view_post_delete.disconnect(on_post)


@pytest.mark.django_db
def test_delete_post_creates_admin_log_entry(admin_user, book):
    """When admin app installed and not anonymous, LogEntry written."""
    from django.contrib.admin.models import LogEntry

    class _Sub(WebixDeleteView):
        model = Book
        success_url = "/books/"
        check_permissions = False

    before = LogEntry.objects.count()
    factory = RequestFactory()
    request = factory.post("/books/{}/delete/".format(book.pk))
    request.user = admin_user
    view = _Sub()
    view.request = request
    view.kwargs = {"pk": book.pk}
    view.dispatch(request, pk=book.pk)
    assert LogEntry.objects.count() == before + 1


@pytest.mark.django_db
def test_get_success_url_explicit_success_url():
    """success_url set explicitly → returned as-is (line 84-85)."""
    view = WebixDeleteView()
    view.success_url = "/custom/redirect/"
    view.model = Book
    assert view.get_success_url() == "/custom/redirect/"


@pytest.mark.django_db
def test_get_success_url_appends_full_state_with_existing_query(book):
    """url_list already has '?' → '&full_state' appended (line 89)."""
    view = WebixDeleteView()
    view.model = Book
    view.success_url = None
    view.url_pattern_list = None
    view.request = RequestFactory().get("/")
    # url_list reverses to "/books/" : no '?', so we monkeypatch get_url_list
    view.get_url_list = lambda: "/books/?foo=1"
    url = view.get_success_url()
    assert url == "/books/?foo=1&full_state"


@pytest.mark.django_db
def test_get_success_url_appends_full_state_no_query(book):
    """url_list no '?' → '?full_state' appended (line 91)."""
    view = WebixDeleteView()
    view.model = Book
    view.success_url = None
    view.url_pattern_list = None
    view.request = RequestFactory().get("/")
    view.get_url_list = lambda: "/books/"
    assert view.get_success_url() == "/books/?full_state"


@pytest.mark.django_db
def test_get_success_url_raises_when_no_url():
    """No success_url and no url_list → ImproperlyConfigured (lines 92-95)."""
    view = WebixDeleteView()
    view.success_url = None
    view.model = Book
    view.get_url_list = lambda: None
    with pytest.raises(ImproperlyConfigured):
        view.get_success_url()


@pytest.mark.django_db
def test_get_failure_url_explicit(book):
    """failure_url set → returned as-is (lines 99-100)."""
    view = WebixDeleteView()
    view.failure_url = "/fail/here/"
    view.object = book
    view.model = Book
    assert view.get_failure_url() == "/fail/here/"


@pytest.mark.django_db
def test_get_failure_url_from_get_delete(book):
    """failure_url None, get_delete returns url → that url (lines 101-102)."""
    view = WebixDeleteView()
    view.failure_url = None
    view.object = book
    view.model = Book
    view.get_delete = lambda obj=None: "/some/delete-url/"
    assert view.get_failure_url() == "/some/delete-url/"


@pytest.mark.django_db
def test_get_failure_url_raises_when_no_url(book):
    """failure_url None and no get_delete → ImproperlyConfigured (104-109)."""
    view = WebixDeleteView()
    view.failure_url = None
    view.object = book
    view.model = Book
    view.get_delete = lambda obj=None: None
    with pytest.raises(ImproperlyConfigured):
        view.get_failure_url()


@pytest.mark.django_db
def test_response_valid_returns_redirect():
    """response_valid (lines 118-124)."""
    view = WebixDeleteView()
    resp = view.response_valid(success_url="/ok/")
    assert resp.status_code == 302
    assert resp.url == "/ok/"


@pytest.mark.django_db
def test_response_valid_query_string_branch():
    """success_url already contains '?' triggers branch (lines 120-121)."""
    view = WebixDeleteView()
    resp = view.response_valid(success_url="/ok/?x=1")
    assert resp.status_code == 302


@pytest.mark.django_db
def test_response_invalid_returns_redirect():
    """response_invalid (line 127)."""
    view = WebixDeleteView()
    resp = view.response_invalid(failure_url="/nope/")
    assert resp.status_code == 302
    assert resp.url == "/nope/"


@pytest.mark.django_db
def test_form_valid_delegates_to_delete(admin_user, book):
    """form_valid calls delete() and returns redirect (line 130)."""

    class _Sub(WebixDeleteView):
        model = Book
        success_url = "/books/"
        check_permissions = False

    factory = RequestFactory()
    request = factory.post("/books/{}/delete/".format(book.pk))
    request.user = admin_user
    view = _Sub()
    view.request = request
    view.kwargs = {"pk": book.pk}
    view.object = book
    response = view.form_valid(form=None)
    assert response.status_code == 302
    assert not Book.objects.filter(pk=book.pk).exists()


@pytest.mark.django_db
def test_delete_blocked_by_failure_related_objects(admin_client, monkeypatch, book):
    """If get_failure_delete_related_objects returns non-empty,
    response_invalid path is taken (line 138-139)."""

    def fake_related(self, request, obj=None):
        return [{"model": "X", "obj": "Y"}]

    monkeypatch.setattr(
        "django_webix.views.generic.base.WebixPermissionsBaseMixin.get_failure_delete_related_objects",
        fake_related,
    )

    class _SubView(WebixDeleteView):
        model = Book
        check_permissions = False
        failure_url = "/blocked/"

    factory = RequestFactory()
    request = factory.post("/whatever/")
    # Need authenticated user for log_action path to potentially run
    request.user = User.objects.create_user(username="u_block", password="x")
    view = _SubView()
    view.request = request
    view.kwargs = {"pk": book.pk}
    response = view.delete(request)
    assert response.status_code == 302
    assert response.url == "/blocked/"
    # Object not deleted
    assert Book.objects.filter(pk=book.pk).exists()


@pytest.mark.django_db
def test_dispatch_view_permission_denied(client, book):
    """GET without view permission and not json → PermissionDenied (54-57)."""

    class _Sub(WebixDeleteView):
        model = Book

        def has_view_permission(self, request, obj=None):
            return False

    factory = RequestFactory()
    request = factory.get("/books/{}/delete/".format(book.pk))
    request.user = User.objects.create_user(username="u_noview", password="x")
    view = _Sub()
    view.kwargs = {"pk": book.pk}
    view.request = request
    with pytest.raises(PermissionDenied):
        view.dispatch(request, pk=book.pk)


def _user_with_book_permissions(username, codenames):
    """User with the given app_name permissions, reloaded to reset the permission cache."""
    user = User.objects.create_user(username=username, password="x")
    user.user_permissions.add(*Permission.objects.filter(content_type__app_label="app_name", codename__in=codenames))
    return User.objects.get(pk=user.pk)


class _CheckedBookDeleteView(WebixDeleteView):
    """Book delete view with the default permission checks."""

    model = Book


def _dispatch_get_json(user, book):
    """Dispatch GET ?json on the checked view for the given user."""
    request = RequestFactory().get("/books/{}/delete/".format(book.pk), {"json": "true"})
    request.user = user
    view = _CheckedBookDeleteView()
    view.kwargs = {"pk": book.pk}
    view.request = request
    return view.dispatch(request, pk=book.pk)


@pytest.mark.django_db
def test_dispatch_json_view_permission_denied(book):
    """GET ?json without view permission → PermissionDenied, as the page."""
    user = _user_with_book_permissions("u_json_noview", ["delete_book"])
    with pytest.raises(PermissionDenied):
        _dispatch_get_json(user, book)


@pytest.mark.django_db
def test_dispatch_json_with_view_permission(book):
    """GET ?json with view permission → permission payload."""
    user = _user_with_book_permissions("u_json_view", ["view_book", "delete_book"])
    response = _dispatch_get_json(user, book)
    assert response.status_code == 200
    assert json.loads(response.content) == {"has_delete_permission": True, "info_no_delete_permission": []}


@pytest.mark.django_db
def test_dispatch_json_with_view_permission_without_delete(book):
    """GET ?json with view and without delete permission → payload with the denial."""
    user = _user_with_book_permissions("u_json_view_nodel", ["view_book"])
    response = _dispatch_get_json(user, book)
    assert response.status_code == 200
    assert json.loads(response.content)["has_delete_permission"] is False


@pytest.mark.django_db
def test_dispatch_delete_permission_denied(client, book):
    """POST without delete permission → PermissionDenied (56-57)."""

    class _Sub(WebixDeleteView):
        model = Book

        def has_delete_permission(self, request, obj=None):
            return False

    factory = RequestFactory()
    request = factory.post("/books/{}/delete/".format(book.pk))
    request.user = User.objects.create_user(username="u_nodel", password="x")
    view = _Sub()
    view.kwargs = {"pk": book.pk}
    view.request = request
    with pytest.raises(PermissionDenied):
        view.dispatch(request, pk=book.pk)


@pytest.mark.django_db
def test_get_object_returns_cached_when_set(book):
    """get_object short-circuits when self.object is set (line 35-36)."""
    view = WebixDeleteView()
    view.object = book
    assert view.get_object() is book


@pytest.mark.django_db
def test_pre_post_delete_valid_send_signals(book):
    """pre_delete_valid and post_delete_valid emit signals (113, 116)."""
    received = []

    def listener_pre(sender, instance, **kwargs):
        received.append(("pre", instance.pk))

    def listener_post(sender, instance, **kwargs):
        received.append(("post", instance.pk))

    django_webix_view_pre_delete.connect(listener_pre)
    django_webix_view_post_delete.connect(listener_post)
    try:
        view = WebixDeleteView()
        view.object = book
        view.copied_object = book
        view.pre_delete_valid()
        view.post_delete_valid()
        kinds = {k for k, _ in received}
        assert "pre" in kinds and "post" in kinds
    finally:
        django_webix_view_pre_delete.disconnect(listener_pre)
        django_webix_view_post_delete.disconnect(listener_post)


@pytest.mark.django_db
def test_get_exclude_only_models_default_none():
    """get_exclude_models / get_only_models return None by default."""
    view = WebixDeleteView()
    assert view.get_exclude_models() is None
    assert view.get_only_models() is None
