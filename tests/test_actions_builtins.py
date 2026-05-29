"""Coverage push for django_webix.views.generic.actions module:
multiple_delete_action, multiple_download_attachments, DeleteRelatedObjectsView."""

import io
import zipfile

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from model_bakery import baker


def _attach_user(request):
    request.user = AnonymousUser()
    return request

from django_webix.views.generic.actions import (
    DeleteRelatedObjectsView,
    multiple_delete_action,
    multiple_download_attachments,
)
from tests.app_name.models import Book, ComplexModel
from tests.app_name.views import BookListView


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


@pytest.mark.django_db
class TestMultipleDeleteAction:
    def test_decorator_metadata(self):
        assert multiple_delete_action.action_key == "delete"
        assert multiple_delete_action.response_type == "json"
        assert "delete" in multiple_delete_action.allowed_permissions
        assert multiple_delete_action.reload_list is True

    def test_deletes_queryset(self, author, rf):
        books = baker.make("app_name.Book", author=author, _quantity=3, isbn=baker.seq("isbn-"))
        qs = Book.objects.filter(pk__in=[b.pk for b in books])
        request = _attach_user(rf.post("/books/"))
        view = BookListView()
        view.request = request
        response = multiple_delete_action(view, request, qs)
        assert response.status_code == 200
        assert Book.objects.filter(pk__in=[b.pk for b in books]).count() == 0

    def test_response_contains_count(self, author, rf):
        baker.make("app_name.Book", author=author, _quantity=2, isbn=baker.seq("isbn-"))
        qs = Book.objects.all()
        request = _attach_user(rf.post("/books/"))
        view = BookListView()
        view.request = request
        response = multiple_delete_action(view, request, qs)
        import json as _json
        body = _json.loads(response.content)
        assert body["status"] is True
        assert "2" in body["message"]


@pytest.mark.django_db
class TestMultipleDownloadAttachments:
    def test_decorator_metadata(self):
        assert multiple_download_attachments.action_key == "download_attachments"
        assert multiple_download_attachments.response_type == "blank"
        assert "view" in multiple_download_attachments.allowed_permissions

    def test_empty_queryset_returns_empty_zip(self, rf):
        qs = Book.objects.none()
        request = _attach_user(rf.post("/"))
        view = BookListView()
        view.request = request
        response = multiple_download_attachments(view, request, qs)
        assert response.status_code == 200
        assert response["Content-Type"] == "application/force-download"
        assert "all_attachments.zip" in response["Content-Disposition"]

    def test_with_file_field(self, rf):
        cm = ComplexModel.objects.create(
            name="t",
            file_value=SimpleUploadedFile("hello.txt", b"hello world", content_type="text/plain"),
        )
        qs = ComplexModel.objects.filter(pk=cm.pk)
        request = _attach_user(rf.post("/"))
        view = BookListView()  # any view; only qs.model matters
        view.request = request
        response = multiple_download_attachments(view, request, qs)
        assert response.status_code == 200
        buf = io.BytesIO(b"".join(response.streaming_content) if hasattr(response, "streaming_content") else response.content)
        with zipfile.ZipFile(buf) as zf:
            names = zf.namelist()
        assert any("hello" in n for n in names)
        cm.file_value.delete(save=False)


@pytest.mark.django_db
class TestDeleteRelatedObjectsView:
    def test_get_context_data_no_related(self, author, rf):
        books = baker.make("app_name.Book", author=author, _quantity=2, isbn=baker.seq("isbn-"))
        qs = Book.objects.filter(pk__in=[b.pk for b in books])
        request = _attach_user(rf.get("/"))
        view = DeleteRelatedObjectsView()
        view.request = request
        view.kwargs = {}
        ctx = view.get_context_data(queryset=qs)
        assert "failure_delete_related_objects" in ctx
        assert ctx["failure_delete_related_objects"] == []
        assert "related_objects" in ctx
        assert "related_summary" in ctx

    def test_get_context_data_with_related(self, author, book, rf):
        # Book has chapters/reviews; create some
        baker.make("app_name.Chapter", book=book, number=baker.seq(1), _quantity=2)
        baker.make("app_name.Review", book=book, rating=5)
        qs = Book.objects.filter(pk=book.pk)
        request = _attach_user(rf.get("/"))
        view = DeleteRelatedObjectsView()
        view.request = request
        view.kwargs = {}
        ctx = view.get_context_data(queryset=qs)
        summary = ctx["related_summary"]
        models_listed = [s["model_name"] for s in summary]
        # at least chapters and reviews should be referenced
        assert any("chapter" in m.lower() or "review" in m.lower() for m in models_listed)
