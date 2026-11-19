"""
get_total_count on annotated and distinct querysets.

The count only needs the primary keys: the annotations that the list shows must not be
computed for every row just to count the rows, while the ones used by a filter still apply.
"""

import pytest
from django.db import connection
from django.db.models import Count, F, OuterRef, Subquery
from django.test.utils import CaptureQueriesContext
from model_bakery import baker
from tests.app_name.models import Author, Book
from tests.app_name.views import BookListView


def _view(cls, request):
    v = cls()
    v.request = request
    v.kwargs = {}
    return v


@pytest.fixture
def books(db):
    first = baker.make("app_name.Author", name="First")
    second = baker.make("app_name.Author", name="Second")
    baker.make("app_name.Book", author=first, isbn="tc-1", title="Alpha")
    baker.make("app_name.Book", author=first, isbn="tc-2", title="Beta")
    baker.make("app_name.Book", author=second, isbn="tc-3", title="Gamma")
    return first, second


def _annotated():
    """Books with a correlated subquery, as the lists use for computed columns."""
    titles = Book.objects.filter(author=OuterRef("author")).order_by("title").values("title")[:1]
    return Book.objects.annotate(first_title_of_author=Subquery(titles)).distinct()


@pytest.mark.django_db
class TestTotalCountAnnotations:
    def test_distinct_annotated_count_is_the_number_of_rows(self, rf, books):
        v = _view(BookListView, rf.get("/"))
        assert v.get_total_count(_annotated()) == 3

    def test_unused_annotations_stay_out_of_the_count(self, rf, books):
        v = _view(BookListView, rf.get("/"))
        with CaptureQueriesContext(connection) as queries:
            v.get_total_count(_annotated())
        assert len(queries.captured_queries) == 1
        assert "first_title_of_author" not in queries.captured_queries[0]["sql"]

    def test_a_filter_on_an_annotation_still_applies(self, rf, books):
        v = _view(BookListView, rf.get("/"))
        qs = _annotated().filter(first_title_of_author="Alpha")
        assert v.get_total_count(qs) == 2

    def test_ordering_on_an_annotation_does_not_change_the_count(self, rf, books):
        v = _view(BookListView, rf.get("/"))
        qs = _annotated().order_by("-first_title_of_author", "pk")
        assert v.get_total_count(qs) == 3

    def test_aggregate_annotation_counts_each_object_once(self, rf, books):
        v = _view(BookListView, rf.get("/"))
        qs = Author.objects.annotate(n_books=Count("books"))
        v.model = Author
        assert v.get_total_count(qs) == 2

    def test_distinct_on_a_reverse_join_counts_each_object_once(self, rf, books):
        # the datatable keys its rows by primary key: the total is the number of objects
        v = _view(BookListView, rf.get("/"))
        v.model = Author
        qs = Author.objects.annotate(book_title=F("books__title")).distinct()
        assert v.get_total_count(qs) == 2
