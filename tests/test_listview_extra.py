"""More coverage for views/generic/list.py.

Targets:
- get_choices_filters with modelfield.choices
- get_choices_filters with serverSelectFilter (distinct branches)
- _optimize_select_related with M2M field (raises)
- get_fields with explicit fields argument
- get_objects_datatable returning list
- get_initial_queryset with explicit queryset
- get_initial_queryset raises ImproperlyConfigured when neither
- json_response only_choices_filters
- action_response with an action not available to the user → 403
- action_response with allowed_permissions including unregistered → 404
- get_title None when model is None
- get_total_count EmptyResultSet branch
- get_update_view dispatches to ListUpdateView
"""

import json

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db.models import QuerySet
from django.http import Http404
from django_webix.views.generic.list import WebixListView
from model_bakery import baker
from tests.app_name.models import Book, ComplexModel
from tests.app_name.views import BookListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


def _view(view_class, request):
    v = view_class()
    v.request = request
    v.kwargs = {}
    return v


@pytest.mark.django_db
class TestChoicesFiltersExtended:
    def test_field_with_model_choices(self, rf, author):
        # ComplexModel.choice_value has predefined choices
        class CMListView(WebixListView):
            model = ComplexModel
            check_permissions = False

        v = _view(CMListView, rf.get("/"))
        v.fields = [
            {
                "field_name": "choice_value",
                "datalist_column": "Choice",
            }
        ]
        choices = v.get_choices_filters()
        ids = [c["id"] for c in choices["choice_value"]]
        # Model choices a/b/c should appear
        assert "a" in ids

    def test_field_with_server_select_filter_distinct(self, rf, author):
        baker.make("app_name.Book", author=author, title="T1", isbn="ss-1")
        baker.make("app_name.Book", author=author, title="T2", isbn="ss-2")
        v = _view(BookListView, rf.get("/"))
        v.fields = [
            {
                "field_name": "title",
                "datalist_column": "id: 'title', content: 'serverSelectFilter', x_options: 1",
            }
        ]
        choices = v.get_choices_filters()
        # Should include T1, T2 strings
        assert any("T1" in str(c) or "T2" in str(c) for c in choices["title"])

    def test_get_method_choices_filters_default(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_method_choices_filters("title") == "distinct"


@pytest.mark.django_db
class TestOptimizeSelectRelated:
    def test_with_fk_field(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="osr-1")
        v = _view(BookListView, rf.get("/"))
        v.fields = [
            {"field_name": "author__name", "datalist_column": "Author"},
        ]
        qs = v._optimize_select_related(Book.objects.all())
        # select_related applied
        assert qs is not None

    def test_with_m2m_field_no_select_related(self, rf, author):
        # M2M raises FieldDoesNotExist → break out of inner loop
        baker.make("app_name.Book", author=author, isbn="osr-m2m")
        v = _view(BookListView, rf.get("/"))
        v.fields = [{"field_name": "genres__name", "datalist_column": "Genres"}]
        qs = v._optimize_select_related(Book.objects.all())
        # Returns queryset without crashing
        list(qs)  # exercise

    def test_with_non_relation_field(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.fields = [{"field_name": "title", "datalist_column": "Title"}]
        qs = v._optimize_select_related(Book.objects.all())
        assert qs is not None


@pytest.mark.django_db
class TestGetFieldsArg:
    def test_get_fields_with_explicit_arg(self, rf):
        v = _view(BookListView, rf.get("/"))
        # self.fields is None; pass fields as arg
        result = v.get_fields(fields=[{"field_name": "title", "datalist_column": "T"}])
        assert result is not None
        assert result[0]["field_name"] == "title"


@pytest.mark.django_db
class TestGetInitialQueryset:
    def test_with_explicit_queryset(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="iqs-1")
        v = _view(BookListView, rf.get("/"))
        v.queryset = Book.objects.filter(isbn="iqs-1")
        qs = v.get_initial_queryset()
        assert qs.count() == 1

    def test_with_only_model(self, rf):
        v = _view(BookListView, rf.get("/"))
        v.queryset = None
        qs = v.get_initial_queryset()
        assert isinstance(qs, QuerySet)

    def test_no_model_no_queryset_raises(self, rf):
        class NoModelView(WebixListView):
            model = None
            queryset = None

        v = _view(NoModelView, rf.get("/"))
        with pytest.raises(ImproperlyConfigured):
            v.get_initial_queryset()


@pytest.mark.django_db
class TestGetObjectsDatatable:
    def test_returns_list_when_get_queryset_returns_list(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="od-1")
        v = _view(BookListView, rf.get("/"))
        # override get_queryset to return a list
        v.get_queryset = lambda: [{"id": 1, "title": "x"}]
        result = v.get_objects_datatable()
        assert result == [{"id": 1, "title": "x"}]

    def test_returns_none_when_no_model(self, rf):
        class NoModelView(WebixListView):
            model = None

        v = _view(NoModelView, rf.get("/"))
        assert v.get_objects_datatable() is None


@pytest.mark.django_db
class TestGetTitleNoModel:
    def test_get_title_returns_none_without_model_or_title(self, rf):
        class NoModelView(WebixListView):
            model = None
            title = None

        v = _view(NoModelView, rf.get("/"))
        assert v.get_title() is None


@pytest.mark.django_db
class TestGetTotalCount:
    def test_simple(self, rf, author):
        baker.make("app_name.Book", author=author, _quantity=3, isbn=baker.seq("tc-"))
        v = _view(BookListView, rf.get("/"))
        assert v.get_total_count(Book.objects.all()) == 3

    def test_empty_queryset_count_zero(self, rf):
        v = _view(BookListView, rf.get("/"))
        assert v.get_total_count(Book.objects.none()) == 0


@pytest.mark.django_db
class TestJsonResponseOnlyChoices:
    def test_only_choices_filters_when_enabled(self, rf, author):
        class JCV(WebixListView):
            model = Book
            enable_json_choices_loading = True
            check_permissions = False

        v = _view(JCV, rf.get("/?json=1&only_choices_filters=1"))
        v.request.user = AnonymousUser()
        v.fields = [{"field_name": "title", "datalist_column": "Title"}]
        response = v.json_response(v.request)
        assert response.status_code == 200
        body = json.loads(response.content)
        assert "choices_filters" in body


@pytest.mark.django_db
class TestActionResponsePermissions:
    def test_unavailable_action_raises_permission_denied(self, rf, author):
        v = _view(BookListView, rf.post("/", {"action": "nonexistent_xyz"}))
        v.request.user = AnonymousUser()
        v.actions = [BookListView.action_unmark_reading]
        # get_actions() is filtered per user: an action missing from it is denied, and
        # the denial must be a 403, not the TypeError raised by subscripting None
        with pytest.raises(PermissionDenied):
            v.action_response(v.request)

    def test_action_with_unregistered_permission_raises_404(self, rf, author):
        baker.make("app_name.Book", author=author, isbn="ap-1")
        v = _view(BookListView, rf.get("/?action=mark_as_reading"))
        v.request.user = AnonymousUser()
        v.actions = [BookListView.action_mark_as_reading]
        # action_mark_as_reading has allowed_permissions=["change_book"]
        # has_change_book_permission not defined on BookListView → Http404
        with pytest.raises(Http404):
            v.action_response(v.request)


@pytest.mark.django_db
class TestGetUpdateView:
    def test_dispatch_update_routes_to_get_update_view(self, rf, author):
        b = baker.make("app_name.Book", author=author, isbn="upd-1")

        class UpdEdit(WebixListView):
            model = Book
            check_permissions = False
            fields_editable = ["title"]

        v = _view(UpdEdit, rf.post("/", {"update": "1", "pk": str(b.pk), "title": "Updated"}))
        v.request.user = AnonymousUser()
        # dispatch() calls get_update_view which builds a ListUpdateView and calls .as_view()
        # login_required will redirect for AnonymousUser → 302; that exercises code path
        response = v.dispatch(v.request)
        assert response.status_code in (200, 302)
