"""
The deletion is done in form_valid, as in Django: the views that redefine form_valid or still redefine delete() keep
working, and their override runs once.
"""

import pytest
from django.contrib.admin.models import DELETION, LogEntry
from django.http import HttpResponse
from django.test import RequestFactory
from django_webix.views import WebixDeleteView
from tests.app_name.models import Book


def run(view_class, user, book, method="post"):
    """Response of the view to a request with the given method"""
    request = getattr(RequestFactory(), method)("/")
    request.user = user
    return view_class.as_view()(request, pk=book.pk)


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["post", "delete"])
def test_delete_override_with_super(admin_user, book, method):
    """delete() redefined around super().delete(): runs once, the record is deleted and logged"""
    calls = []

    class BookDelete(WebixDeleteView):
        model = Book
        success_url = "/books/"

        def delete(self, request, *args, **kwargs):
            """Records the call"""
            calls.append(self.object.pk)
            return super().delete(request, *args, **kwargs)

    response = run(BookDelete, admin_user, book, method)

    assert response.status_code == 302
    assert calls == [book.pk]
    assert not Book.objects.filter(pk=book.pk).exists()
    assert LogEntry.objects.get().action_flag == DELETION


@pytest.mark.django_db
def test_delete_override_without_super(admin_user, book):
    """delete() redefined without super(): its response, nothing deleted by the view"""

    class BookDelete(WebixDeleteView):
        model = Book
        success_url = "/books/"

        def delete(self, request, *args, **kwargs):
            """Answers without deleting"""
            return HttpResponse("kept")

    response = run(BookDelete, admin_user, book)

    assert response.content == b"kept"
    assert Book.objects.filter(pk=book.pk).exists()
    assert not LogEntry.objects.exists()


@pytest.mark.django_db
def test_form_valid_override_with_super(admin_user, book):
    """form_valid redefined around super(): the record is deleted"""
    calls = []

    class BookDelete(WebixDeleteView):
        model = Book
        success_url = "/books/"

        def form_valid(self, form):
            """Records the call"""
            calls.append(form is not None)
            return super().form_valid(form)

    response = run(BookDelete, admin_user, book)

    assert response.status_code == 302
    assert calls == [True]
    assert not Book.objects.filter(pk=book.pk).exists()


@pytest.mark.django_db
def test_http_delete_without_override(admin_user, book):
    """A DELETE request deletes as a POST does"""

    class BookDelete(WebixDeleteView):
        """Deletion without overrides"""

        model = Book
        success_url = "/books/"

    response = run(BookDelete, admin_user, book, "delete")

    assert response.status_code == 302
    assert not Book.objects.filter(pk=book.pk).exists()
    assert LogEntry.objects.get().action_flag == DELETION
