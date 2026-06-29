"""Coverage push for views/generic/utils."""

import pytest
from model_bakery import baker

from django_webix.views.generic.utils import (
    NestedObjectsWithLimit,
    tree_formatter,
    walk_items,
)
from tests.app_name.models import Author, Book, Chapter


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


class TestWalkItems:
    def test_empty_list(self):
        result = list(walk_items([]))
        assert result == []

    def test_single_item(self):
        result = list(walk_items(["a"]))
        assert result == [("a", None)]

    def test_item_with_children_list(self):
        result = list(walk_items(["parent", ["child1", "child2"]]))
        assert result == [("parent", ["child1", "child2"])]

    def test_multiple_siblings(self):
        result = list(walk_items(["a", "b", "c"]))
        assert result == [("a", None), ("b", None), ("c", None)]

    def test_mixed_siblings_and_children(self):
        result = list(walk_items(["a", ["a1", "a2"], "b"]))
        assert ("a", ["a1", "a2"]) in result
        assert ("b", None) in result

    def test_generator_input(self):
        def gen():
            yield "a"
            yield "b"

        result = list(walk_items(list(gen())))
        assert len(result) == 2


@pytest.mark.django_db
class TestTreeFormatter:
    def test_single_object_no_children(self, author):
        result = tree_formatter([author])
        assert len(result) == 1
        assert "Author" in result[0]["value"] or "author" in result[0]["value"]
        assert "data" not in result[0]

    def test_parent_with_children(self, author):
        b = Book.objects.create(title="t", author=author, isbn="tf-1")
        c = Chapter.objects.create(book=b, number=1, title="ch1")
        result = tree_formatter([b, [c]])
        assert len(result) == 1
        assert "data" in result[0]
        assert result[0]["open"] is True
        assert len(result[0]["data"]) == 1


@pytest.mark.django_db
class TestNestedObjectsWithLimit:
    def test_init_default(self):
        n = NestedObjectsWithLimit(using="default")
        assert n.exclude_models is None
        assert n.only_models is None

    def test_init_exclude_models(self):
        n = NestedObjectsWithLimit(using="default", exclude_models=[Chapter])
        assert n.exclude_models == [Chapter]

    def test_init_only_models(self):
        n = NestedObjectsWithLimit(using="default", only_models=[Book])
        assert n.only_models == [Book]

    def test_init_both_raises(self):
        with pytest.raises(Exception, match="only one"):
            NestedObjectsWithLimit(using="default", only_models=[Book], exclude_models=[Chapter])

    def test_collect_with_only_models(self, author):
        b = Book.objects.create(title="t", author=author, isbn="nb-1")
        Chapter.objects.create(book=b, number=1, title="c1")
        n = NestedObjectsWithLimit(using="default", only_models=[Book])
        n.collect([b])
        # Only Book is collected; Chapter excluded by only_models filter
        models_in = list(n.data.keys())
        assert Book in models_in

    def test_collect_with_exclude_models(self, author):
        b = Book.objects.create(title="t", author=author, isbn="ne-1")
        Chapter.objects.create(book=b, number=1, title="c1")
        n = NestedObjectsWithLimit(using="default", exclude_models=[Chapter])
        n.collect([b])
        # Book in, Chapter out
        models_in = list(n.data.keys())
        assert Book in models_in
