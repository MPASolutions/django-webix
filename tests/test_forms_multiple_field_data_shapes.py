"""Both shapes a multiple field arrives in, through get_fields_data_with_prefix.

Webix packs every selection into one comma separated value, while a plain multiple
select, an API client or a mobile form repeat the key. QueryDict is a MultiValueDict,
so reading data[key] on it would keep the last repeated value only.
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import QueryDict
from django.urls import reverse
from django.utils.datastructures import MultiValueDict
from django_webix.forms import WebixModelForm
from model_bakery import baker
from tests.app_name.models import Author, Book


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.fixture
def author(db):
    return Author.objects.create(name="Italo Calvino")


class BookM2MForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "genres"]


def book_data(container, author, genres):
    """Fill container with a valid book, genres passed as the container allows."""
    container["title"] = "t"
    container["author"] = str(author.pk)
    container["isbn"] = "shapes-1"
    if isinstance(genres, list):
        container.setlist("genres", genres)
    else:
        container["genres"] = genres
    return container


# ---- shapes reaching get_fields_data_with_prefix ----------------------------


def test_querydict_with_repeated_key_keeps_every_value(db, request_obj, author):
    qdict = book_data(QueryDict("", mutable=True), author, ["1", "2", "3"])
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(qdict)

    assert out.getlist("genres") == ["1", "2", "3"]


def test_querydict_with_comma_separated_value_is_split(db, request_obj, author):
    qdict = book_data(QueryDict("", mutable=True), author, "1,2")
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(qdict)

    assert out.getlist("genres") == ["1", "2"]


def test_multi_value_dict_keeps_every_value(db, request_obj, author):
    mvd = MultiValueDict({"title": ["t"], "author": [str(author.pk)], "isbn": ["s2"], "genres": ["1", "2"]})
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(mvd)

    assert out.getlist("genres") == ["1", "2"]


def test_multi_value_dict_with_a_single_value(db, request_obj, author):
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(
        MultiValueDict({"title": ["t"], "author": [str(author.pk)], "isbn": ["s3"], "genres": ["7"]})
    )

    assert out.getlist("genres") == ["7"]


def test_querydict_updated_with_a_list_keeps_every_value(db, request_obj, author):
    # QueryDict.update() appends the list as a single value instead of repeating the key
    qdict = QueryDict("", mutable=True)
    qdict.update({"title": "t", "author": str(author.pk), "isbn": "shapes-1", "genres": ["1", "2"]})
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(qdict)

    assert out.getlist("genres") == ["1", "2"]


def test_querydict_updated_with_a_one_item_list(db, request_obj, author):
    qdict = QueryDict("", mutable=True)
    qdict.update({"title": "t", "author": str(author.pk), "isbn": "shapes-1", "genres": ["771"]})
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(qdict)

    assert out.getlist("genres") == ["771"]


def test_empty_values_are_dropped(db, request_obj, author):
    qdict = book_data(QueryDict("", mutable=True), author, ["", "4", ""])
    form = BookM2MForm(request=request_obj)

    out = form.get_fields_data_with_prefix(qdict)

    assert out.getlist("genres") == ["4"]


# ---- end to end: the records actually get assigned --------------------------


@pytest.fixture
def auth_client(db, client):
    from django.contrib.auth.models import User

    user = User.objects.create_superuser(username="shapes-admin", password="x", email="a@b.it")
    client.force_login(user)
    return client


def test_create_assigns_every_genre_sent_as_repeated_key(auth_client, author):
    fiction = baker.make("app_name.Genre", name="Fiction")
    drama = baker.make("app_name.Genre", name="Drama")

    response = auth_client.post(
        reverse("app_name:book.create"),
        {
            "title": "Il barone rampante",
            "author": author.pk,
            "isbn": "9788804668312",
            "published_year": 1957,
            "genres": [fiction.pk, drama.pk],  # the test client repeats the key
        },
    )

    assert response.status_code in (200, 302)
    book = Book.objects.get(title="Il barone rampante")
    assert set(book.genres.values_list("name", flat=True)) == {"Fiction", "Drama"}
