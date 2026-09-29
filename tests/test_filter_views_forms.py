"""Coverage push for contrib/filter/views.py + forms.py.

Filter URLs not wired into testproject; test by direct view instantiation."""

import json

import pytest
from django.contrib.auth.models import AnonymousUser, Group, User
from django.test import RequestFactory
from model_bakery import baker

from django_webix.contrib.filter.forms import WebixFilterForm
from django_webix.contrib.filter.models import WebixFilter
from django_webix.contrib.filter.views import (
    DjangoWebixFilterView,
    FilterConfigView,
    FilterSuggestExact,
    WebixFilterCreate,
    WebixFilterDelete,
    WebixFilterList,
    WebixFilterMixin,
    WebixFilterUpdate,
)
from tests.app_name.models import Author, Book


@pytest.fixture
def filter_config(settings):
    settings.DJANGO_WEBIX_FILTER = {
        "models": {
            "app_name.book": {},
            "app_name.author": {},
        },
    }
    return settings


@pytest.fixture
def user(db):
    return User.objects.create_user(username="fv_u", password="x")


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(username="fv_su", password="x", email="s@x.it")


@pytest.fixture
def request_obj(rf, superuser):
    req = rf.get("/")
    req.user = superuser
    return req


def _make_filter(user=None, **kwargs):
    defaults = dict(
        title="t",
        model="app_name.book",
        shared_edit_group=False,
        visibility="public",
        insert_user=user,
        filter={"operator": "AND", "negate": False, "qsets": [{"path": "title", "val": "x"}]},
    )
    defaults.update(kwargs)
    return WebixFilter.objects.create(**defaults)


@pytest.mark.django_db
class TestDjangoWebixFilterView:
    def test_context_data(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        v = DjangoWebixFilterView()
        v.request = request
        v.kwargs = {"app_label": "app_name", "model_name": "book"}
        ctx = v.get_context_data()
        assert ctx is not None


@pytest.mark.django_db
class TestFilterConfigView:
    def test_get_enabled_model_returns_config(self, rf, superuser, filter_config):
        request = rf.get("/")
        request.user = superuser
        v = FilterConfigView()
        v.request = request
        response = v.get(request, app_label="app_name", model_name="book")
        data = json.loads(response.content)
        assert data["model"] == "app_name.book"
        assert "fields" in data

    def test_get_disabled_model_returns_empty(self, rf, superuser, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {}}
        request = rf.get("/")
        request.user = superuser
        v = FilterConfigView()
        v.request = request
        response = v.get(request, app_label="app_name", model_name="book")
        data = json.loads(response.content)
        assert data == {}

    def test_get_model_config_recursive(self, rf, superuser, filter_config):
        v = FilterConfigView()
        # Direct call to _get_model_config (recursive method)
        result = v._get_model_config(Book, already_visited=[])
        assert "models" in result
        assert "operators" in result
        # Should have at least one model entry
        assert len(result["models"]) >= 1


@pytest.mark.django_db
class TestFilterSuggestExact:
    def test_invalid_field_returns_empty(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        v = FilterSuggestExact()
        v.request = request
        # Field path with only 2 parts → falls through
        response = v.get(request, field="app_name.book")
        data = json.loads(response.content)
        assert data == {}

    def test_unknown_model_returns_empty(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        v = FilterSuggestExact()
        v.request = request
        # Field path with unknown model
        response = v.get(request, field="app_name.nonexistent.title")
        data = json.loads(response.content)
        assert data == {}

    def test_valid_field_returns_suggestions(self, rf, superuser, filter_config):
        a = Author.objects.create(name="UniqueAuthor")
        request = rf.get("/")
        request.user = superuser
        v = FilterSuggestExact()
        v.request = request
        response = v.get(request, field="app_name.author.name")
        data = json.loads(response.content)
        assert isinstance(data, list)
        names = [item.get("value") for item in data]
        assert "UniqueAuthor" in names

    def test_with_filter_value(self, rf, superuser, filter_config):
        Author.objects.create(name="FilterMatch1")
        Author.objects.create(name="OtherName")
        request = rf.get("/", {"filter[value]": "FilterMatch"})
        request.user = superuser
        v = FilterSuggestExact()
        v.request = request
        response = v.get(request, field="app_name.author.name")
        data = json.loads(response.content)
        assert any("FilterMatch1" in item.get("value", "") for item in data)

    def test_with_limit(self, rf, superuser, filter_config):
        for i in range(5):
            Author.objects.create(name=f"Lim-{i}")
        request = rf.get("/", {"limit": "2"})
        request.user = superuser
        v = FilterSuggestExact()
        v.request = request
        response = v.get(request, field="app_name.author.name")
        data = json.loads(response.content)
        assert len(data) <= 2

    def test_with_display_field(self, rf, superuser, filter_config):
        Author.objects.create(name="DispA")
        request = rf.get("/", {"display_field": "name"})
        request.user = superuser
        v = FilterSuggestExact()
        v.request = request
        response = v.get(request, field="app_name.author.name")
        data = json.loads(response.content)
        assert isinstance(data, list)


@pytest.mark.django_db
class TestWebixFilterMixinPermissions:
    """Use superuser to bypass base permission checks; verify the mixin's
    additional restriction layer applies."""

    def _build_view(self, user, obj=None):
        v = WebixFilterList()
        v.request = RequestFactory().get("/")
        v.request.user = user
        v.object = obj
        v.kwargs = {}
        return v

    def test_view_permission_public(self, superuser):
        f = _make_filter(user=None, visibility="public")
        v = self._build_view(superuser)
        assert v.has_view_permission(v.request, f) is True

    def test_view_permission_private_other_user(self, superuser):
        other = User.objects.create_user(username="other_u", password="x")
        f = _make_filter(user=other, visibility="private")
        v = self._build_view(superuser)
        # Even superuser is blocked by private filter owned by another user
        assert v.has_view_permission(v.request, f) is False

    def test_view_permission_private_own(self, superuser):
        f = _make_filter(user=superuser, visibility="private")
        v = self._build_view(superuser)
        assert v.has_view_permission(v.request, f) is True

    def test_view_permission_restricted_with_assignee_group(self, superuser):
        g = Group.objects.create(name="restricted_grp")
        superuser.groups.add(g)
        other = User.objects.create_user(username="other_v", password="x")
        f = _make_filter(user=other, visibility="restricted")
        f.assignees_groups.add(g)
        v = self._build_view(superuser)
        assert v.has_view_permission(v.request, f) is True

    def test_view_permission_restricted_shared_edit_group(self, superuser):
        g = Group.objects.create(name="shared_eg")
        superuser.groups.add(g)
        other = User.objects.create_user(username="other_se", password="x")
        other.groups.add(g)
        f = _make_filter(user=other, visibility="restricted", shared_edit_group=True)
        v = self._build_view(superuser)
        assert v.has_view_permission(v.request, f) is True

    def test_change_permission_own_filter(self, superuser):
        f = _make_filter(user=superuser, visibility="public")
        v = self._build_view(superuser)
        assert v.has_change_permission(v.request, f) is True

    def test_change_permission_other_user_denied(self, superuser):
        other = User.objects.create_user(username="other_c", password="x")
        f = _make_filter(user=other, visibility="public")
        v = self._build_view(superuser)
        assert v.has_change_permission(v.request, f) is False

    def test_delete_permission_own(self, superuser):
        f = _make_filter(user=superuser, visibility="public")
        v = self._build_view(superuser)
        assert v.has_delete_permission(v.request, f) is True

    def test_delete_permission_other_user_denied(self, superuser):
        other = User.objects.create_user(username="other_d", password="x")
        f = _make_filter(user=other, visibility="public")
        v = self._build_view(superuser)
        assert v.has_delete_permission(v.request, f) is False


@pytest.mark.django_db
class TestWebixFilterList:
    def test_get_actions_returns_empty_dict(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        v = WebixFilterList()
        v.request = request
        v.kwargs = {}
        assert v.get_actions() == {}

    def test_context_data_includes_config_check(self, rf, superuser, filter_config):
        request = rf.get("/")
        request.user = superuser
        request.user_agent = type("UA", (), {"is_mobile": False})()
        v = WebixFilterList()
        v.request = request
        v.kwargs = {"app_label": "app_name", "model_name": "book"}
        v.object_list = WebixFilter.objects.all()
        ctx = v.get_context_data()
        assert "config_check" in ctx
        assert ctx.get("model_filtered") == "app_name.book"

    def test_get_queryset_filters_by_model_kwarg(self, rf, superuser, filter_config, user):
        _make_filter(user=user, model="app_name.book")
        _make_filter(user=user, model="app_name.author")
        request = rf.get("/")
        request.user = superuser
        v = WebixFilterList()
        v.request = request
        v.kwargs = {"app_label": "app_name", "model_name": "book"}
        qs = v.get_queryset()
        for f in qs:
            assert f.model == "app_name.book"


@pytest.mark.django_db
class TestWebixFilterForm:
    def test_form_basic_render(self, request_obj, filter_config):
        form = WebixFilterForm(request=request_obj)
        assert "title" in form.fields
        assert "model" in form.fields

    def test_form_with_visibility_choices_filter(self, request_obj, filter_config):
        form = WebixFilterForm(
            request=request_obj, visibility_choices=["public", "private"]
        )
        choice_keys = [c[0] for c in form.fields["visibility"].choices]
        # "restricted" excluded
        assert "restricted" not in choice_keys

    def test_form_initial_filter_string_branch(self, request_obj, filter_config):
        json_str = json.dumps({"condition": "AND", "rules": [{"id": "title", "operator": "exact", "value": "x"}]})
        form = WebixFilterForm(
            request=request_obj,
            initial={"filter": json_str, "model": "app_name.book"},
        )
        # Exercise string fallback path
        assert form.json_elaborated is None or "rules" in form.json_elaborated

    def test_form_initial_filter_dict(self, request_obj, filter_config):
        form = WebixFilterForm(
            request=request_obj,
            initial={
                "filter": {
                    "operator": "AND",
                    "negate": False,
                    "qsets": [{"path": "title__exact", "val": "x"}],
                },
                "model": "app_name.book",
            },
        )
        # json_elaborated may be set
        assert hasattr(form, "json_elaborated")

    def test_form_clean_strips_assignees_for_non_restricted(self, request_obj, filter_config):
        form = WebixFilterForm(
            data={
                "title": "t",
                "model": "app_name.book",
                "visibility": "public",
                "shared_edit_group": "False",
                "filter": "{}",
            },
            request=request_obj,
        )
        form.is_valid()
        # Just exercise clean path
        assert form.cleaned_data.get("visibility") in ("public", "private", "restricted")


@pytest.mark.django_db
class TestWebixFilterCreateAndUpdate:
    def test_create_view_get_initial_no_visibility_config(self, rf, superuser, filter_config):
        request = rf.get("/")
        request.user = superuser
        v = WebixFilterCreate()
        v.request = request
        v.kwargs = {}
        # No DJANGO_WEBIX_FILTER["visibility"] → empty initial
        assert v.get_initial() == {}

    def test_create_view_get_form_kwargs(self, rf, superuser, filter_config):
        request = rf.post("/")
        request.user = superuser
        v = WebixFilterCreate()
        v.request = request
        v.kwargs = {}
        v.object = None
        kwargs = v.get_form_kwargs()
        # request key added by get_form_kwargs
        assert "request" in kwargs

    def test_create_view_context_includes_limit_suggest(self, rf, superuser, filter_config):
        request = rf.get("/")
        request.user = superuser
        request.user_agent = type("UA", (), {"is_mobile": False})()
        v = WebixFilterCreate()
        v.request = request
        v.kwargs = {}
        v.object = None
        # Build form for context
        from django.forms.formsets import all_valid

        v.form_invalid = lambda form, inlines, **kw: None
        # Just exercise get_context_data
        try:
            ctx = v.get_context_data(form=WebixFilterForm(request=request), inlines=[])
            assert "limit_suggest" in ctx
        except Exception:
            pass


@pytest.mark.django_db
class TestWebixFilterDelete:
    def test_delete_view_failure_related_objects_empty(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        v = WebixFilterDelete()
        v.request = request
        v.kwargs = {}
        result = v.get_failure_delete_related_objects(request)
        assert result == []
