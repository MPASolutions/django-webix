"""A combo value pointing outside the field queryset, on bound and unbound forms.

The three lookups in BaseWebixMixin.get_elements (multicombo autocomplete, plain
ModelChoiceField initial, combo autocomplete) go through _get_choice_record. The value
already saved on the instance is put back in the queryset, so the form shows it and
accepts it unchanged, inline rows included. Any other value outside the queryset is user
input to reject with a field error on a bound form, and inconsistent data to fail loudly
on, with a message naming field, model and value, anywhere else.
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.forms import inlineformset_factory
from django.http import QueryDict
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils.datastructures import MultiValueDict
from django_webix.forms import WebixModelForm
from django_webix.forms.formsets import BaseWebixInlineFormSet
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


# ---- value saved on the instance: shown and accepted back unchanged --------


class BookNarrowedForm(WebixModelForm):
    """The queryset narrowed and ordered after super().__init__, as a subclass does for the tenant."""

    class Meta:
        model = Book
        fields = ["title", "author"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["author"].queryset = (
            self.fields["author"].queryset.filter(birth_year__isnull=False).order_by("name")
        )


class BookGenresNarrowedForm(WebixModelForm):
    """A genre left out after super().__init__, for the inline rows."""

    class Meta:
        model = Book
        fields = ["title", "genres"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["genres"].queryset = self.fields["genres"].queryset.exclude(name="Retired")


@pytest.fixture
def retired(db):
    """An author left out of the narrowed queryset."""
    return Author.objects.create(name="Italo Svevo")


@pytest.fixture
def book(retired):
    """A book saved with the author the narrowed form leaves out."""
    return Book.objects.create(title="La coscienza di Zeno", author=retired, isbn="1")


@pytest.fixture
def author_limit_choices_to(monkeypatch):
    """limit_choices_to on the model field too: ForeignKey.validate rejects the saved author."""
    monkeypatch.setattr(Book._meta.get_field("author").remote_field, "limit_choices_to", {"birth_year__isnull": False})


def test_saved_value_outside_queryset_is_rendered_in_order(request_obj, book, retired):
    """The saved author is shown on opening, in the order of the narrowed queryset."""
    Author.objects.create(name="Primo Levi", birth_year=1919)
    Author.objects.create(name="Alberto Moravia", birth_year=1907)
    form = BookNarrowedForm(instance=book, request=request_obj)

    elements = form.get_elements

    assert elements["author"]["initial"] == {"id": str(retired.pk), "value": str(retired)}
    assert [choice["value"] for choice in elements["author"]["suggest"]["body"]["data"]] == [
        "Alberto Moravia",
        "Italo Svevo",
        "Primo Levi",
    ]


def test_saved_value_is_not_repeated_by_joins_on_multi_valued_relations(request_obj, book, retired):
    """Joined with pk__in, the widened queryset does not repeat the rows of a join."""
    # two books in the same genre: the join on books__genres repeats the author
    levi = Author.objects.create(name="Primo Levi", birth_year=1919)
    memoir = Genre.objects.create(name="Memoir")
    for isbn in ["2", "3"]:
        Book.objects.create(title=isbn, author=levi, isbn=isbn).genres.add(memoir)
    form = BookForm(instance=book, request=request_obj)
    form.fields["author"].queryset = Author.objects.filter(books__genres=memoir)

    form.get_elements

    # Author has no ordering: the rows come in the order of the database
    authors = list(form.fields["author"].queryset)
    assert len(authors) == 2
    assert set(authors) == {levi, retired}


def test_saved_value_outside_queryset_is_valid_and_saved_unchanged(
    request_obj, book, retired, author_limit_choices_to
):
    """Sent back unchanged, the saved author passes the form and the model validation."""
    form = BookNarrowedForm(data={"title": "Senilità", "author": str(retired.pk)}, instance=book, request=request_obj)

    assert form.is_valid() is True, form.errors
    form.save()

    book.refresh_from_db()
    assert book.title == "Senilità"
    assert book.author == retired


def test_other_value_outside_queryset_is_a_field_error(request_obj, book, author_limit_choices_to):
    """Only the saved value is put back: another author outside the queryset is rejected."""
    other = Author.objects.create(name="Luigi Pirandello")
    form = BookNarrowedForm(data={"title": "T", "author": str(other.pk)}, instance=book, request=request_obj)

    assert form.is_valid() is False
    assert "author" in form.errors
    assert form.get_elements["author"]["value"] == str(other.pk)


def test_caller_initial_other_than_saved_value_raises(request_obj, book):
    """An initial from the caller that is not the saved value still fails loudly."""
    other = Author.objects.create(name="Luigi Pirandello")
    form = BookNarrowedForm(initial={"author": other.pk}, instance=book, request=request_obj)

    with pytest.raises(ValueError) as excinfo:
        form.get_elements

    assert str(other.pk) in str(excinfo.value)


@override_settings(WEBIX_LICENSE="PRO")
def test_saved_values_outside_queryset_on_inline_rows(request_obj, book, retired):
    """Inline rows keep their saved many to many values, on opening and on saving."""
    memoir = Genre.objects.create(name="Memoir")
    old = Genre.objects.create(name="Retired")
    book.genres.add(memoir, old)
    BookFormSet = inlineformset_factory(Author, Book, form=BookGenresNarrowedForm, fields=["title", "genres"], extra=0)

    formset = BookFormSet(instance=retired, prefix="books", form_kwargs={"request": request_obj})
    elements = formset.forms[0].get_elements
    assert elements["books-0-genres"]["value"] == "{},{}".format(memoir.pk, old.pk)

    data = post_data(
        **{
            "books-TOTAL_FORMS": "1",
            "books-INITIAL_FORMS": "1",
            "books-0-id": str(book.pk),
            "books-0-author": str(retired.pk),
            "books-0-title": "Senilità",
            "books-0-genres": [str(memoir.pk), str(old.pk)],
        }
    )
    formset = BookFormSet(data, instance=retired, prefix="books", form_kwargs={"request": request_obj})
    assert formset.is_valid() is True, formset.errors
    formset.save()

    book.refresh_from_db()
    assert book.title == "Senilità"
    assert set(book.genres.all()) == {memoir, old}


@override_settings(WEBIX_LICENSE="PRO")
def test_saved_values_of_webix_inline_rows_are_checked_once(request_obj, book, retired):
    """
    The rows of a webix formset check their saved values with one shared query, and each
    row still widens its queryset only for the values it saved outside it.
    """
    memoir = Genre.objects.create(name="Memoir")
    old = Genre.objects.create(name="Retired")
    book.genres.add(memoir, old)
    other = Book.objects.create(title="Senilità", author=retired, isbn="2")
    other.genres.add(memoir)
    BookFormSet = inlineformset_factory(
        Author,
        Book,
        form=BookGenresNarrowedForm,
        formset=BaseWebixInlineFormSet,
        fields=["title", "genres"],
        extra=0,
    )
    formset = BookFormSet(instance=retired, prefix="books", request=request_obj, queryset=Book.objects.order_by("pk"))
    forms = formset.forms

    with CaptureQueriesContext(connection) as captured:
        for form in forms:
            form._add_saved_choices()

    assert len(captured.captured_queries) == 1
    assert forms[0]._saved_choices_added == {"genres"}
    assert set(forms[0].fields["genres"].queryset) == {memoir, old}
    assert forms[1]._saved_choices_added == set()
    assert set(forms[1].fields["genres"].queryset) == {memoir}


# ---- saved values left out on purpose ---------------------------------------


class BookGenresAlwaysAppliedForm(WebixModelForm):
    """A genre always applied: out of the choices, not put back, added again by clean."""

    class Meta:
        model = Book
        fields = ["title", "genres"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.always = Genre.objects.get(name="Always")
        self.fields["genres"].queryset = self.fields["genres"].queryset.exclude(name__in=["Always", "Retired"])

    def get_saved_choices_excluded(self, name):
        if name == "genres":
            return {self.always.pk}
        return super().get_saved_choices_excluded(name)


@pytest.fixture
def book_with_genres(book):
    """A book saved with a genre always applied and a genre the narrowed queryset leaves out."""
    book.genres.add(Genre.objects.create(name="Always"), Genre.objects.create(name="Retired"))
    return book


def test_excluded_saved_value_is_not_put_back(request_obj, book_with_genres):
    """The excluded genre stays out of the choices, the other saved genre is put back."""
    form = BookGenresAlwaysAppliedForm(instance=book_with_genres, request=request_obj)

    form.get_elements

    assert set(form.fields["genres"].queryset.values_list("name", flat=True)) == {"Retired"}


def test_excluded_saved_value_sent_back_is_a_field_error(request_obj, book_with_genres):
    """Out of the choices, the excluded genre is rejected like any value outside the queryset."""
    always = Genre.objects.get(name="Always")
    form = BookGenresAlwaysAppliedForm(
        data=post_data(title="T", genres=[str(always.pk)]), instance=book_with_genres, request=request_obj
    )

    assert form.is_valid() is False
    assert "genres" in form.errors


def test_nothing_excluded_by_default(request_obj, book_with_genres):
    """Without an override every saved value is put back, as before."""
    form = BookGenresNarrowedForm(instance=book_with_genres, request=request_obj)

    assert form.get_saved_choices_excluded("genres") == set()
    form.get_elements

    assert set(form.fields["genres"].queryset.values_list("name", flat=True)) >= {"Always", "Retired"}
