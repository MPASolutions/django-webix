"""More coverage for views/generic/list.

Targets:
- get_annotations_geoavailable
- get_choices_filters server filter with field_pk (key/value)
- actions_menu_grouped with group entries
- get_total_count UNION branch
- get_total_count pk_field not in model fields
- json_response with custom queryset returning list
- json_response with empty model
- action_response raises Http404 when permission key missing
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import Http404
from model_bakery import baker

from django_webix.views.generic.actions_groups import ActionsGroup
from django_webix.views.generic.list import WebixListView
from tests.app_name.models import Book
from tests.app_name.views import BookListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


def _view(cls, request):
    v = cls()
    v.request = request
    v.kwargs = {}
    return v


@pytest.mark.django_db
class TestGetAnnotationsGeoAvailable:
    def test_returns_dict_with_case_when(self, rf):
        v = _view(BookListView, rf.get("/"))
        annotations = v.get_annotations_geoavailable(["geom"])
        assert "geom_available" in annotations

    def test_empty_field_list(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_annotations_geoavailable([]) == {}


@pytest.mark.django_db
class TestChoicesFilterServerWithFieldPk:
    def test_field_pk_branch_distinct(self, rf, author):
        baker.make("app_name.Book", author=author, title="ABC", isbn="kv-1")
        v = _view(BookListView, rf.get("/"))
        v.fields = [
            {
                "field_name": "title",
                "field_pk": "id",
                "datalist_column": "id:'title', content:'serverSelectFilter', x_options: 1",
            }
        ]
        choices = v.get_choices_filters()
        # Should produce key/value dict entries
        assert "title" in choices


@pytest.mark.django_db
class TestActionsMenuGrouped:
    def test_grouped_actions(self, rf):
        v = _view(BookListView, rf.get("/"))

        # Create a custom action group
        group = ActionsGroup(name="grp_a", order=1, icon="fa-test")

        # Build a fake action with group attribute
        def fake_action(self, req, qs):
            pass

        fake_action.action_key = "g1"
        fake_action.response_type = "json"
        fake_action.allowed_permissions = []
        fake_action.short_description = "Group A action"
        fake_action.modal_header = ""
        fake_action.modal_title = ""
        fake_action.modal_click = ""
        fake_action.modal_ok = ""
        fake_action.modal_cancel = ""
        fake_action.reload_list = False
        fake_action.maximum_count = None
        fake_action.template_view = None
        fake_action.dynamic = False
        fake_action.form_view_template = None
        fake_action.form_view = None
        fake_action.group = group
        fake_action.icon = "fa-x"

        v.actions = [fake_action]
        menu = v.get_actions_menu_grouped()
        # Find the group entry in the menu
        assert any(
            isinstance(m, dict) and m.get("value") == "grp_a"
            for m in menu
        )


@pytest.mark.django_db
class TestGetTotalCountUnion:
    def test_union_query_uses_count(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="u-1")
        baker.make("app_name.Book", author=author, isbn="u-2")
        v = _view(BookListView, rf.get("/"))
        qs = Book.objects.filter(isbn="u-1").union(Book.objects.filter(isbn="u-2"))
        # UNION queries hit the unoptimized count branch
        count = v.get_total_count(qs)
        assert count == 2


@pytest.mark.django_db
class TestActionResponsePermissionsMissing:
    def test_permission_not_registered_raises_404(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="ap-x")

        # Build a fake action that requires a permission method not on view
        def fake_action(self, req, qs):
            pass

        fake_action.action_key = "no_perm_check"
        fake_action.allowed_permissions = ["nonexistent_perm"]
        fake_action.response_type = "json"
        fake_action.short_description = "F"
        fake_action.modal_header = ""
        fake_action.modal_title = ""
        fake_action.modal_click = ""
        fake_action.modal_ok = ""
        fake_action.modal_cancel = ""
        fake_action.reload_list = False
        fake_action.maximum_count = None
        fake_action.template_view = None
        fake_action.dynamic = False
        fake_action.form_view_template = None
        fake_action.form_view = None
        fake_action.group = None
        fake_action.icon = None

        v = _view(BookListView, rf.get("/?action=no_perm_check"))
        v.request.user = AnonymousUser()
        v.actions = [fake_action]
        with pytest.raises(Http404):
            v.action_response(v.request)


@pytest.mark.django_db
class TestJsonResponseEmpty:
    def test_json_no_model_returns_zero_data(self, rf):
        class NoModelView(WebixListView):
            model = None

            def get_queryset(self, **kw):
                return None

        v = _view(NoModelView, rf.get("/?json=1"))
        v.request.user = AnonymousUser()
        response = v.json_response(v.request)
        assert response.status_code == 200
        import json

        data = json.loads(response.content)
        assert data["total_count"] == 0


@pytest.mark.django_db
class TestJsonResponseReturnsListRaises:
    def test_get_queryset_returns_list_raises(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="jr-1")
        v = _view(BookListView, rf.get("/?json=1"))
        v.request.user = AnonymousUser()
        # paginate_queryset returns list slice from a list → exception
        v.get_initial_queryset = lambda: [{"id": 1}]
        v.get_queryset = lambda initial_queryset=None, apply_translations=True, **kw: [{"id": 1}, {"id": 2}]
        with pytest.raises(Exception):
            v.json_response(v.request)
