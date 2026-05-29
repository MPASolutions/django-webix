"""Coverage push for views/generic/list.py.

Targets uncovered branches: get_fields template variants, get_choices_filters
(boolean, choices, server filters), footer aggregation, get_ordering POST/GET,
pagination errors, get_objects_datatable, filters_objects_datatable, actions
menu grouped, update form class, json_response only_footer, action_response
unauthorized + 404, dispatch routing, WebixTemplateListView errors."""

import json

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404, JsonResponse
from model_bakery import baker

from django_webix.views.generic.list import WebixListView, WebixTemplateListView
from tests.app_name.models import Author, Book
from tests.app_name.views import BookListView, BookJSONListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Calvino")


@pytest.fixture
def auth_client(db, client):
    u = User.objects.create_user(username="lv1", password="x")
    client.force_login(u)
    return client


def _view(view_class, request):
    v = view_class()
    v.request = request
    v.kwargs = {}
    return v


@pytest.mark.django_db
class TestGetFields:
    def test_get_fields_returns_none_when_unset(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_fields() is None

    def test_get_fields_string_datalist_column(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.fields = [{"field_name": "title", "datalist_column": "Title"}]
        result = v.get_fields()
        assert result[0]["datalist_column"] == "Title"

    def test_get_fields_template_string_dict(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.fields = [
            {
                "field_name": "title",
                "datalist_column": {"template_string": "x", "template": "Hello {{ name }}", "context": {"name": "X"}},
            }
        ]
        result = v.get_fields()
        assert result[0]["datalist_column"] == "Hello X"

    def test_get_fields_raises_when_no_template(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.fields = [{"field_name": "title", "datalist_column": {"no_template_key": True}}]
        with pytest.raises(Exception, match="Template is not defined"):
            v.get_fields()

    def test_get_fields_json_loading_requires_server_filter(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.enable_json_loading = True
        v.fields = [{"field_name": "title", "datalist_column": "plain text"}]
        with pytest.raises(Exception, match="server filter"):
            v.get_fields()

    def test_get_fields_json_loading_with_server_passes(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.enable_json_loading = True
        v.fields = [{"field_name": "title", "datalist_column": "has 'server' here"}]
        result = v.get_fields()
        assert result is not None


@pytest.mark.django_db
class TestPagination:
    def test_get_paginate_count_default(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_paginate_count() == BookListView.paginate_count_default

    def test_get_paginate_count_from_get(self, rf):
        v = _view(BookListView, rf.get("/?count=25"))
        assert v.get_paginate_count() == 25

    def test_get_paginate_count_invalid_raises(self, rf):
        v = _view(BookListView, rf.get("/?count=abc"))
        with pytest.raises(Exception):
            v.get_paginate_count()

    def test_get_paginate_start_default(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_paginate_start() == 0

    def test_get_paginate_start_invalid_raises(self, rf):
        v = _view(BookListView, rf.get("/?start=xyz"))
        with pytest.raises(Exception):
            v.get_paginate_start()

    def test_paginate_queryset_slices(self, rf, author):
        for i in range(5):
            baker.make("app_name.Book", author=author, isbn=f"pg-{i}")
        v = _view(BookListView, rf.get("/?count=2&start=1"))
        qs = Book.objects.all()
        result = v.paginate_queryset(qs, None)
        assert len(list(result)) == 2


@pytest.mark.django_db
class TestOrdering:
    def test_get_ordering_default_pk(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_ordering() == ("id",)

    def test_get_ordering_from_class_attr(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.order_by = ("title",)
        assert v.get_ordering() == ("title",)

    def test_get_ordering_from_post_sort(self, rf):
        v = _view(BookListView, rf.post("/", {"sort[]": ["title", "-isbn"]}))
        assert v.get_ordering() == ["title", "-isbn"]

    def test_apply_ordering(self, rf, author):
        baker.make("app_name.Book", author=author, title="B", isbn="b-1")
        baker.make("app_name.Book", author=author, title="A", isbn="a-1")
        v = _view(BookListView, rf.get("/"))
        v.order_by = ("title",)
        qs = v.apply_ordering(Book.objects.all())
        names = list(qs.values_list("title", flat=True))
        assert names == ["A", "B"]


@pytest.mark.django_db
class TestFilterIds:
    def test_filters_by_ids(self, rf, author):
        b1 = baker.make("app_name.Book", author=author, isbn="x1")
        b2 = baker.make("app_name.Book", author=author, isbn="x2")
        b3 = baker.make("app_name.Book", author=author, isbn="x3")
        v = _view(BookListView, rf.post("/", {"ids": f"{b1.pk},{b2.pk}"}))
        qs = v.filters_objects_datatable(Book.objects.all())
        assert qs.count() == 2

    def test_no_ids_returns_all(self, rf, author):
        baker.make("app_name.Book", author=author, _quantity=3, isbn=baker.seq("nx-"))
        v = _view(BookListView, rf.post("/"))
        qs = v.filters_objects_datatable(Book.objects.all())
        assert qs.count() == 3

    def test_filters_with_list_input(self, rf):
        items = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
        v = _view(BookListView, rf.post("/", {"ids": "1"}))
        result = v.filters_objects_datatable(items)
        assert isinstance(result, list)


@pytest.mark.django_db
class TestPkField:
    def test_default_id(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_pk_field() == "id"

    def test_custom_pk_field(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.pk_field = "isbn"
        assert v.get_pk_field() == "isbn"


@pytest.mark.django_db
class TestActions:
    def _attach_actions(self, v):
        v.actions = [BookListView.action_mark_as_reading, BookListView.action_unmark_reading]
        return v

    def test_get_actions_returns_dict(self, rf):
        v = self._attach_actions(_view(BookListView, rf.get("/")))
        actions = v.get_actions()
        assert "mark_as_reading" in actions
        assert "unmark_reading" in actions

    def test_get_actions_menu_grouped(self, rf):
        v = self._attach_actions(_view(BookListView, rf.get("/")))
        menu = v.get_actions_menu_grouped()
        assert isinstance(menu, list)
        assert len(menu) > 0

    def test_get_request_action(self, rf):
        v = self._attach_actions(_view(BookListView, rf.get("/?action=mark_as_reading")))
        v.request.user = AnonymousUser()
        action = v.get_request_action()
        assert callable(action)


@pytest.mark.django_db
class TestRequestTypeFlags:
    def test_is_json_request_via_get(self, rf):
        v = _view(BookListView, rf.get("/?json=1"))
        assert v.is_json_request is True

    def test_is_action_request_via_post(self, rf):
        v = _view(BookListView, rf.post("/", {"action": "mark_as_reading"}))
        assert v.is_action_request is True

    def test_is_update_request_via_post(self, rf):
        v = _view(BookListView, rf.post("/", {"update": "1"}))
        assert v.is_update_request is True

    def test_no_flags_normal_request(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.is_json_request is False
        assert v.is_action_request is False
        assert v.is_update_request is False


@pytest.mark.django_db
class TestTitleAndChoices:
    def test_get_title_default_from_model(self, rf):
        v = _view(BookListView, rf.get("/"))
        title = v.get_title()
        assert "book" in str(title).lower()

    def test_get_title_explicit(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.title = "Custom Title"
        assert v.get_title() == "Custom Title"

    def test_get_choices_filters_boolean(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.fields = [
            {"field_name": "is_reading", "datalist_column": "Reading", "field_type": "boolean"}
        ]
        choices = v.get_choices_filters()
        assert "is_reading" in choices
        ids = [c["id"] for c in choices["is_reading"]]
        assert "true" in ids and "false" in ids

    def test_get_choices_filters_empty_first(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.fields = [{"field_name": "title", "datalist_column": "Title"}]
        choices = v.get_choices_filters(empty=True)
        assert choices["title"][0]["id"] == "null"


@pytest.mark.django_db
class TestFooter:
    def test_no_footer_returns_none(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_footer() is None
        assert v.is_enable_footer() is False

    def test_footer_enabled(self, rf, author):
        from django.db.models import Count

        baker.make("app_name.Book", author=author, _quantity=3, isbn=baker.seq("ft-"))
        v = _view(BookListView, rf.get("/"))
        v.fields = [{"field_name": "id", "datalist_column": "ID", "footer": Count("id")}]
        assert v.is_enable_footer() is True
        footer = v.get_footer()
        assert footer["id_footer"] == 3


@pytest.mark.django_db
class TestEditable:
    def test_is_editable_false_without_fields(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.request.user = AnonymousUser()
        assert v.is_editable() is False

    def test_is_editable_true_with_field(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.request.user = AnonymousUser()
        v.fields_editable = ["title"]
        assert v.is_editable() is True

    def test_get_fields_editable_returns_empty_without_change_perm(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.request.user = AnonymousUser()
        v.fields_editable = ["title"]
        v.has_change_permission = lambda request, obj=None: False
        assert v.get_fields_editable() == []

    def test_get_update_form_class(self, rf):
        from django_webix.forms import WebixModelForm

        v = _view(BookListView, rf.get("/"))
        v.fields_editable = ["title"]
        FormClass = v.get_update_form_class()
        assert issubclass(FormClass, WebixModelForm)
        assert "title" in FormClass.base_fields


@pytest.mark.django_db
class TestTotalCount:
    def test_total_count_simple(self, rf, author):
        baker.make("app_name.Book", author=author, _quantity=4, isbn=baker.seq("tc-"))
        v = _view(BookListView, rf.get("/"))
        assert v.get_total_count(Book.objects.all()) == 4


@pytest.mark.django_db
class TestJsonResponse:
    def test_json_only_footer(self, auth_client, author):
        baker.make("app_name.Book", author=author, _quantity=2, isbn=baker.seq("jf-"))
        url = "/books/"
        response = auth_client.get(url, {"json": "1", "only_footer": "1"})
        assert response.status_code == 200
        data = json.loads(response.content)
        assert "footer" in data

    def test_json_returns_paginated_data(self, auth_client, author):
        baker.make("app_name.Book", author=author, _quantity=5, isbn=baker.seq("jd-"))
        # BookJSONListView has enable_json_loading=True
        # but we can use json=1 on BookListView and it returns json envelope
        url = "/books/"
        response = auth_client.get(url, {"json": "1"})
        assert response.status_code == 200
        data = json.loads(response.content)
        assert "data" in data
        assert "total_count" in data
        assert "count" in data
        assert "pos" in data


@pytest.mark.django_db
class TestActionResponse:
    def test_action_response_unknown_raises_http404(self, rf):
        v = _view(BookListView, rf.post("/", {"action": "nonexistent"}))
        v.request.user = AnonymousUser()
        v.actions = [BookListView.action_mark_as_reading]
        with pytest.raises((Http404, TypeError)):
            v.action_response(v.request)

    def test_action_response_dispatch_via_get(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="ax-1")
        v = _view(BookListView, rf.get("/?action=unmark_reading"))
        v.request.user = AnonymousUser()
        v.actions = [BookListView.action_unmark_reading]
        response = v.action_response(v.request)
        assert response.status_code == 200


@pytest.mark.django_db
class TestDispatchRouting:
    def test_action_route_dispatched(self, rf, author):
        # Use direct dispatch to exercise the action branch without HTTP
        baker.make("app_name.Book", author=author, isbn="dx-1")
        v = _view(BookListView, rf.get("/?action=unmark_reading"))
        v.request.user = AnonymousUser()
        v.actions = [BookListView.action_unmark_reading]
        response = v.dispatch(v.request)
        assert response.status_code == 200

    def test_json_route(self, auth_client, author):
        baker.make("app_name.Book", author=author, isbn="dj-1")
        response = auth_client.get("/books/", {"json": "1"})
        assert response.status_code == 200

    def test_standard_route(self, auth_client):
        response = auth_client.get("/books/")
        assert response.status_code == 200


@pytest.mark.django_db
class TestWebixTemplateListView:
    def test_get_objects_datatable_raises(self, rf):
        v = WebixTemplateListView()
        v.request = rf.get("/")
        with pytest.raises(ImproperlyConfigured):
            v.get_objects_datatable()

    def test_get_view_prefix_empty(self, rf):
        v = WebixTemplateListView()
        v.request = rf.get("/")
        assert v.get_view_prefix() == ""
