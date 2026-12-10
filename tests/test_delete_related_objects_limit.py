"""The tree of the objects deleted together with the main one, shown by WebixDeleteView, follows `exclude_models` and
`only_models`."""

import json

import pytest
from django.contrib.auth.models import User
from django.urls import include, path
from django.utils.text import capfirst
from django_webix.views.generic.delete import WebixDeleteView
from tests.app_name.models import Author, Book, Chapter, Paragraph, Review


class BookDeleteExcludeChapterView(WebixDeleteView):
    model = Book
    url_list = None
    exclude_models = [Chapter]


class BookDeleteOnlyChapterView(WebixDeleteView):
    model = Book
    url_list = None
    only_models = [Book, Chapter]


urlpatterns = [
    path("", include("tests.urls")),
    path("limit/exclude/<int:pk>/", BookDeleteExcludeChapterView.as_view()),
    path("limit/only/<int:pk>/", BookDeleteOnlyChapterView.as_view()),
]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture
def su_client(client):
    client.force_login(User.objects.create_superuser(username="limit-su", password="x", email="limit@x.it"))
    return client


@pytest.fixture
def book():
    book = Book.objects.create(title="Tree", author=Author.objects.create(name="A"), isbn="tree-1")
    chapter = Chapter.objects.create(book=book, number=1, title="Chapter one")
    Paragraph.objects.create(chapter=chapter, title="Paragraph one", lines=3)
    Review.objects.create(book=book, reviewer="R", rating=4)
    return book


def verbose_name(model):
    return capfirst(model._meta.verbose_name)


def tree_values(nodes):
    """Values of the tree nodes, depth first"""
    values = []
    for node in nodes:
        values.append(node["value"].split(":")[0])
        values += tree_values(node.get("data", []))
    return values


def test_exclude_models_leaves_the_model_out_of_the_tree(su_client, book):
    response = su_client.get(f"/limit/exclude/{book.pk}/")
    assert response.status_code == 200
    values = tree_values(json.loads(response.context["related_objects"]))
    assert values == [verbose_name(Book), verbose_name(Review)]


def test_only_models_keeps_only_those_models_in_the_tree(su_client, book):
    response = su_client.get(f"/limit/only/{book.pk}/")
    assert response.status_code == 200
    values = tree_values(json.loads(response.context["related_objects"]))
    assert values == [verbose_name(Book), verbose_name(Chapter)]
