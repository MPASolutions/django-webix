"""Tests for the cell edit of WebixListView over HTTP: the edited row sent back when update_row_after_edit is set,
the refused edit, the row outside the list; and for the permissions an action asks and the filter type of the
columns.

The list views are mounted here with pytest.mark.urls(__name__)."""

import pytest
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.urls import include, path
from django_webix.views import WebixListView
from django_webix.views.generic.decorators import action_config
from tests.app_name.models import Author, Book


class EditableBookList(WebixListView):
    model = Book
    check_permissions = False
    enable_json_loading = False
    fields = [
        {"field_name": "title", "datalist_column": '{id: "title", serverFilterType: "icontains"}'},
        {"field_name": "author_ref", "field_pk": "author__name", "datalist_column": '{id: "author_ref"}'},
        {"field_name": "isbn", "datalist_column": "{id: 'isbn'}"},
    ]
    fields_editable = ["title"]
    update_row_after_edit = True


class ReadingBookList(EditableBookList):
    def get_initial_queryset(self):
        return Book.objects.filter(is_reading=True)

    def get_update_queryset(self):
        return Book.objects.all()


class NoChangeBookList(EditableBookList):
    def has_change_permission(self, request, obj=None):
        return False

    @action_config(action_key="segna", response_type="json", short_description="Segna", allowed_permissions=["change"])
    def action_segna(self, request, qs, **kwargs):
        qs.update(is_reading=True)
        return JsonResponse({"status": "ok"})

    actions = [action_segna]


urlpatterns = [
    path("", include("tests.urls")),
    path("books-edit/", EditableBookList.as_view()),
    path("books-reading/", ReadingBookList.as_view()),
    path("books-nochange/", NoChangeBookList.as_view()),
]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def user_agent_middleware(settings):
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")


@pytest.fixture
def logged(client):
    client.force_login(User.objects.create_superuser("edit-su", "su@x.it", "x"))
    return client


@pytest.fixture
def book():
    return Book.objects.create(title="La tregua", author=Author.objects.create(name="Primo Levi"), isbn="1")


class TestRowEdit:
    def test_edited_row_is_sent_back(self, logged, book):
        response = logged.post("/books-edit/?update", {"pk": book.pk, "title": "Se questo è un uomo"})
        assert response.json() == {
            "status": True,
            "row": {"id": book.pk, "title": "Se questo è un uomo", "author_ref": "Primo Levi", "isbn": "1"},
        }
        book.refresh_from_db()
        assert book.title == "Se questo è un uomo"

    def test_refused_edit_changes_nothing(self, logged, book):
        response = logged.post("/books-edit/?update", {"pk": book.pk, "title": ""})
        assert response.json() == {"status": False}
        book.refresh_from_db()
        assert book.title == "La tregua"

    def test_row_leaving_the_list_comes_back_empty(self, logged, book):
        response = logged.post("/books-reading/?update", {"pk": book.pk, "title": "Il sistema periodico"})
        assert response.json() == {"status": True, "row": None}
        book.refresh_from_db()
        assert book.title == "Il sistema periodico"


class TestActionPermissions:
    def test_action_needing_a_permission_the_user_lacks_is_denied(self, logged, book):
        response = logged.post("/books-nochange/?action=segna", {"ids": str(book.pk)})
        assert response.status_code == 403
        book.refresh_from_db()
        assert book.is_reading is False


class TestColumnFilterTypes:
    def test_filter_type_of_every_column(self, rf):
        view = EditableBookList()
        view.request = rf.get("/")
        view.kwargs = {}
        assert view.get_column_filter_types() == {"title": "icontains", "author_ref": "", "isbn": ""}
