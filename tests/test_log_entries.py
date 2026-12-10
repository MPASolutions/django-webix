"""
History of the changes: the generic views and the actions write the log entries as the Django admin does.

The change message is the JSON structure of Django, translated when it is read: the fields of the form and the rows
added, changed or deleted by the inlines and by their nested inlines. The history of the Django admin shows it.
"""

import json
from types import SimpleNamespace

import pytest
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.db.models import Count
from django.http import JsonResponse
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import resolve, reverse
from django.utils import translation
from django_webix.views import WebixDeleteView
from django_webix.views.generic.decorators import action_config
from tests.app_name.models import Book, Chapter, Paragraph
from tests.app_name.views import BookListView


def management(prefix, total, initial=0):
    """Management form of a formset"""
    return {f"{prefix}-TOTAL_FORMS": str(total), f"{prefix}-INITIAL_FORMS": str(initial)}


@pytest.fixture(autouse=True)
def _english(settings):
    """Pages and messages in English"""
    settings.LANGUAGE_CODE = "en-us"


@pytest.fixture
def chapter(book):
    """A saved chapter with one paragraph"""
    chapter = Chapter.objects.create(book=book, number=1, title="Uno")
    Paragraph.objects.create(chapter=chapter, title="Primo", lines=10)
    return chapter


def update_data(book, chapter, **data):
    """The book with its chapter and its paragraph, unchanged unless data says otherwise"""
    paragraph = chapter.paragraphs.get()
    result = {
        "title": book.title,
        "author": book.author_id,
        "isbn": book.isbn,
        "published_year": book.published_year,
        **management("chapters", 1, 1),
        "chapters-0-id": str(chapter.pk),
        "chapters-0-number": "1",
        "chapters-0-title": "Uno",
        **management("chapters-0-paragraphs", 1, 1),
        "chapters-0-paragraphs-0-id": str(paragraph.pk),
        "chapters-0-paragraphs-0-title": "Primo",
        "chapters-0-paragraphs-0-lines": "10",
    }
    result.update(data)
    return result


@pytest.mark.django_db
def test_create_logs_the_rows_of_every_level(admin_client, author):
    """A new book: added, with its chapter and its paragraph"""
    data = {
        "title": "Il barone rampante",
        "author": author.pk,
        "isbn": "",
        "published_year": "",
        **management("chapters", 1),
        "chapters-0-number": "1",
        "chapters-0-title": "Uno",
        **management("chapters-0-paragraphs", 1),
        "chapters-0-paragraphs-0-title": "Primo",
        "chapters-0-paragraphs-0-lines": "10",
    }

    admin_client.post(reverse("app_name:book.nested_a_create"), data)

    entry = LogEntry.objects.get()
    assert entry.action_flag == ADDITION
    assert entry.object_id == str(Book.objects.get().pk)
    assert json.loads(entry.change_message) == [
        {"added": {}},
        {"added": {"name": "chapter", "object": "Ch. 1: Uno"}},
        {"added": {"name": "paragraph", "object": "Primo"}},
    ]
    assert entry.get_change_message() == "Added. Added chapter “Ch. 1: Uno”. Added paragraph “Primo”."


@pytest.mark.django_db
def test_update_logs_the_fields_and_the_nested_rows(admin_client, book, chapter):
    """The title of the book changed, a paragraph changed and one added: a chapter changed only through them is not
    named"""
    data = update_data(
        book,
        chapter,
        title="Nuovo titolo",
        **management("chapters-0-paragraphs", 2, 1),
        **{
            "chapters-0-paragraphs-0-lines": "11",
            "chapters-0-paragraphs-1-title": "Nuovo",
            "chapters-0-paragraphs-1-lines": "5",
        },
    )

    admin_client.post(reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}), data)

    entry = LogEntry.objects.get()
    assert entry.action_flag == CHANGE
    assert json.loads(entry.change_message) == [
        {"changed": {"fields": ["Title"]}},
        {"added": {"name": "paragraph", "object": "Nuovo"}},
        {"changed": {"name": "paragraph", "object": "Primo", "fields": ["Lines"]}},
    ]


@pytest.mark.django_db
def test_update_logs_the_deleted_rows(admin_client, book, chapter):
    """A paragraph deleted is in the message"""
    data = update_data(book, chapter, **{"chapters-0-paragraphs-0-DELETE": "on"})

    admin_client.post(reverse("app_name:book.nested_b_update", kwargs={"pk": book.pk}), data)

    assert json.loads(LogEntry.objects.get().change_message) == [{"deleted": {"name": "paragraph", "object": "Primo"}}]


@pytest.mark.django_db
def test_message_is_translated_when_read(admin_client, book, chapter):
    """Written untranslated, read in the language of the reader"""
    admin_client.post(
        reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}),
        update_data(book, chapter, title="Nuovo titolo"),
    )
    entry = LogEntry.objects.get()

    with translation.override("it"):
        message = entry.get_change_message()

    assert entry.change_message == '[{"changed": {"fields": ["Title"]}}]'
    assert message == "Modificati Titolo."


@pytest.mark.django_db
def test_history_of_the_django_admin_shows_the_message(admin_client, book, chapter):
    """The change made from a webix view is in the history page of the Django admin"""
    admin_client.post(
        reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}),
        update_data(book, chapter, title="Nuovo titolo"),
    )

    response = admin_client.get(reverse("admin:app_name_book_history", args=[book.pk]))

    assert response.status_code == 200
    assert "Changed Title." in response.content.decode()


@pytest.mark.django_db
def test_webix_log_list_shows_the_readable_message(admin_client, admin_user, book, chapter):
    """The log list of the webix admin shows the message as text, not the JSON stored"""
    admin_client.post(
        reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}),
        update_data(book, chapter, title="Nuovo titolo"),
    )
    url = reverse("dwadmin:admin.logentry.list")
    request = RequestFactory().get(url, {"json": "1"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    request.user = admin_user
    request.user_agent = SimpleNamespace(is_mobile=False)

    response = resolve(url).func(request)

    assert [row["change_message"] for row in json.loads(response.content)["data"]] == ["Changed Title."]


@pytest.mark.django_db
def test_delete_logs_the_record(admin_user, book):
    """The deletion is logged before the record goes, with its pk and its name"""

    class BookDelete(WebixDeleteView):
        model = Book
        success_url = "/books/"

    request = RequestFactory().post("/")
    request.user = admin_user
    pk = book.pk

    BookDelete.as_view()(request, pk=pk)

    entry = LogEntry.objects.get()
    assert (entry.action_flag, entry.object_id, entry.object_repr) == (DELETION, str(pk), book.title)
    assert not Book.objects.filter(pk=pk).exists()


@pytest.mark.django_db
def test_action_logs_one_entry_per_record(admin_user, author):
    """An action on three books: three log entries, each with its book"""
    books = [Book.objects.create(title=f"Libro {i}", author=author, isbn=f"act-{i}") for i in range(3)]

    @action_config(action_key="log_test", response_type="json", short_description="Mark")
    def my_action(self, request, qs):
        return JsonResponse({"count": qs.count()})

    request = RequestFactory().post("/")
    request.user = admin_user
    view = BookListView()
    view.request = request

    response = my_action(view, request, Book.objects.all())

    entries = LogEntry.objects.order_by("object_id")
    assert json.loads(response.content) == {"count": 3}
    assert [(e.object_id, e.object_repr) for e in entries] == [(str(b.pk), b.title) for b in books]
    assert {e.action_flag for e in entries} == {CHANGE}
    assert {e.change_message for e in entries} == {"Action success: Mark"}


@pytest.mark.django_db
def test_action_log_reads_the_records_without_the_list_annotations(admin_user, author):
    """
    The log reads the records once, without the annotations and the ordering of the list: the queries do not grow
    with the records, as long as __str__ reads no relation
    """

    @action_config(action_key="log_queries", response_type="json", short_description="Mark")
    def my_action(self, request, qs):
        """Does nothing: only the log is measured"""
        return JsonResponse({})

    def log_queries(count):
        """SQL of the action on count books, read from a list queryset with annotation and ordering"""
        Book.objects.all().delete()
        LogEntry.objects.all().delete()
        for i in range(count):
            Book.objects.create(title=f"Libro {i}", author=author, isbn=f"q{count}-{i}")
        request = RequestFactory().post("/")
        request.user = admin_user
        view = BookListView()
        view.request = request
        qs = (
            Book.objects.annotate(chapters_count=Count("chapters"))
            .filter(chapters_count=0)
            .order_by("-chapters_count")
        )
        with CaptureQueriesContext(connection) as context:
            my_action(view, request, qs)
        assert LogEntry.objects.count() == count
        return [query["sql"] for query in context.captured_queries]

    # the content type is read once and then cached: not part of the measure
    ContentType.objects.get_for_model(Book, for_concrete_model=False)
    small, large = log_queries(5), log_queries(50)

    assert len(small) == len(large)
    reads = [sql for sql in large if sql.startswith('SELECT "app_name_book"."id"')]
    assert len(reads) == 1
    assert "ORDER BY" not in reads[0]
    assert reads[0].count("COUNT(") == 1


@pytest.mark.django_db
def test_anonymous_action_is_not_logged(author):
    """No user, no log entry"""
    Book.objects.create(title="Libro", author=author, isbn="act-anon")

    @action_config(action_key="log_anon", response_type="json")
    def my_action(self, request, qs):
        return JsonResponse({})

    request = RequestFactory().post("/")
    request.user = AnonymousUser()
    view = BookListView()
    view.request = request

    my_action(view, request, Book.objects.all())

    assert not LogEntry.objects.exists()
