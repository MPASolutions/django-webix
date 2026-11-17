"""A callable initial on a ModelChoiceField, as a model field with a callable default produces.

Django resolves a callable initial in BoundField.initial. get_elements reads field.initial
and form.initial directly, so it has to resolve the callable itself: left as it is, the
function itself became the combo value and the label lookup failed on it.
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from django_webix.forms import WebixModelForm
from tests.app_name.models import Author, Book


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.fixture
def author(db):
    return Author.objects.create(name="Primo Levi")


class BookForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author"]


def test_callable_field_initial_is_resolved(db, request_obj, author):
    # a ForeignKey with default=<callable> puts the callable in field.initial
    form = BookForm(request=request_obj)
    form.fields["author"].initial = lambda: author.pk

    elements = form.get_elements

    assert elements["author"]["value"] == str(author.pk)
    assert elements["author"]["initial"] == {"id": str(author.pk), "value": str(author)}


def test_callable_form_initial_returning_instance_is_resolved(db, request_obj, author):
    form = BookForm(initial={"author": lambda: author}, request=request_obj)

    elements = form.get_elements

    assert elements["author"]["value"] == str(author.pk)
    assert elements["author"]["initial"] == {"id": str(author.pk), "value": str(author)}


def test_callable_initial_returning_none_leaves_the_combo_empty(db, request_obj, author):
    # with a single choice a required combo is preselected: a second author keeps it empty
    Author.objects.create(name="Italo Calvino")
    form = BookForm(request=request_obj)
    form.fields["author"].initial = lambda: None

    elements = form.get_elements

    assert "initial" not in elements["author"]
    assert elements["author"].get("value") in (None, "")
