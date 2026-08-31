"""A combo value pointing outside the field queryset, on bound and unbound forms.

The three lookups in BaseWebixMixin.get_elements (multicombo autocomplete, plain
ModelChoiceField initial, combo autocomplete) go through _get_choice_record. On a bound
form the value is user input and has to surface as a field error; anywhere else it is
inconsistent data and has to fail loudly with a message naming field, model and value.
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import QueryDict
from django.test import override_settings
from django.utils.datastructures import MultiValueDict
from django_webix.forms import WebixModelForm
from tests.app_name.models import Author, Book, Genre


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


class BookAutocompleteForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author"]

    def __init__(self, *args, **kwargs):
        # autocomplete_fields is reset by BaseWebixMixin.__init__, so it is filled after it
        super().__init__(*args, **kwargs)
        self.autocomplete_fields = ["author"]


class BookGenresForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "genres"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.autocomplete_fields = ["genres"]


def post_data(**values):
    """Form data as it arrives from a request: a QueryDict, lists included."""
    qdict = QueryDict(mutable=True)
    for key, value in values.items():
        if isinstance(value, list):
            qdict.setlist(key, value)
        else:
            qdict[key] = value
    return qdict


def missing_pk(model):
    """A pk no row can match."""
    last = model.objects.order_by("-pk").first()
    return (last.pk if last is not None else 0) + 1000


# ---- unbound form: inconsistent data, fail loudly ---------------------------


def test_unbound_initial_outside_queryset_raises_with_context(db, request_obj):
    absent = missing_pk(Author)
    form = BookForm(initial={"author": absent}, request=request_obj)

    with pytest.raises(ValueError) as excinfo:
        form.get_elements

    message = str(excinfo.value)
    assert "does not exist" in message
    assert "'author'" in message
    assert "app_name.Author" in message
    assert str(absent) in message


def test_unbound_initial_inside_queryset_is_rendered(db, request_obj, author):
    form = BookForm(initial={"author": author.pk}, request=request_obj)
    elements = form.get_elements

    assert elements["author"]["value"] == str(author.pk)
    assert elements["author"]["initial"] == {"id": str(author.pk), "value": str(author)}


# ---- bound form: user input, ordinary validation error ----------------------


def test_bound_value_outside_queryset_renders_and_reports_field_error(db, request_obj):
    absent = missing_pk(Author)
    form = BookForm(data={"title": "T", "author": str(absent)}, request=request_obj)

    assert form.is_valid() is False
    assert "author" in form.errors

    elements = form.get_elements  # must not raise: the form is redisplayed with its errors
    assert elements["author"]["value"] == str(absent)
    assert "initial" not in elements["author"]


def test_bound_value_outside_queryset_on_autocomplete_combo(db, request_obj):
    absent = missing_pk(Author)
    form = BookAutocompleteForm(data=post_data(title="T", author=str(absent)), request=request_obj)

    assert form.is_valid() is False

    elements = form.get_elements
    assert elements["author"]["view"] == "combo"
    assert elements["author"]["suggest"]["body"]["data"] == []


@override_settings(WEBIX_LICENSE="PRO")
def test_bound_value_outside_queryset_on_autocomplete_multicombo(db, request_obj, author):
    known = Genre.objects.create(name="Memoir")
    absent = missing_pk(Genre)
    # a MultiValueDict, not a QueryDict: BaseWebixMixin.__init__ keeps every value of a
    # multiple field only for the former
    form = BookGenresForm(
        data=MultiValueDict({"title": ["T"], "genres": [str(known.pk), str(absent)]}),
        request=request_obj,
    )

    assert form.is_valid() is False

    elements = form.get_elements
    assert elements["genres"]["view"] == "multicombo"
    suggested = elements["genres"]["suggest"]["body"]["data"]
    assert suggested == [{"id": str(known.pk), "value": str(known)}]


def test_bound_valid_value_keeps_rendering_initial(db, request_obj, author):
    form = BookForm(data={"title": "T", "author": str(author.pk)}, request=request_obj)

    assert form.is_valid() is True

    elements = form.get_elements
    assert elements["author"]["initial"] == {"id": str(author.pk), "value": str(author)}
