"""Lookups sent by the client (autocomplete filters and to_field, filters of the merger) never reach the models and
fields protected by WEBIX_PROTECTED_LOOKUPS: tokens, sessions, the sensitive fields of the user. A project changes
the lists or lets single paths through for a model."""

import json

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import SuspiciousOperation
from django.urls import reverse
from django_filtersmerger.params import DictFilterParams
from django_webix.filters.defaults import DjangoBaseLockedWebixFilter, DjangoBaseWebixFilter
from django_webix.utils.lookups import (
    get_lookup_fields,
    get_protected_lookups,
    is_lookup_allowed,
    is_protected_lookup,
    is_protected_model,
)
from model_bakery import baker
from tests.app_name.models import Author, AuthorProxy, Book, Ticket

pytestmark = pytest.mark.django_db


@pytest.fixture
def user_lookup(client, monkeypatch):
    client.force_login(User.objects.create_user(username="caller", password="x"))
    User.objects.create_user(username="victim", password="secret", email="victim@example.com")
    monkeypatch.setattr(
        User, "autocomplete_search_fields", staticmethod(lambda: ("username__icontains",)), raising=False
    )

    def lookup(**params):
        data = {"filter[value]": "victim", "app_label": "auth", "model_name": "user", **params}
        return json.loads(client.get(reverse("webix_autocomplete_lookup"), data).content)

    return lookup


def test_defaults_protect_tokens_sessions_and_user_fields(settings):
    settings.OAUTH2_PROVIDER_ACCESS_TOKEN_MODEL = "mpaoauth.AccessToken"
    protected = get_protected_lookups()
    assert "mpaoauth.accesstoken" in protected["models"]
    assert "sessions.session" in protected["models"]
    assert protected["fields"]["auth.user"] == ["email", "last_login", "is_superuser", "is_staff"]
    assert protected["allowed"] == {}


def test_a_key_of_the_setting_replaces_only_its_default(settings):
    settings.WEBIX_PROTECTED_LOOKUPS = {"fields": {}}
    protected = get_protected_lookups()
    assert protected["fields"] == {}
    assert "sessions.session" in protected["models"]


@pytest.mark.parametrize("to_field", ["email", "last_login", "is_superuser", "is_staff"])
def test_autocomplete_to_field_on_protected_user_fields_is_refused(user_lookup, to_field):
    assert user_lookup(to_field=to_field) == []


def test_autocomplete_filter_on_the_email_is_refused(user_lookup):
    assert len(user_lookup(query_string="username=victim")) == 1
    assert user_lookup(query_string="email__startswith=victim") == []


def test_autocomplete_on_a_protected_model_is_refused(user_lookup, settings):
    settings.WEBIX_PROTECTED_LOOKUPS = {"models": ["auth.user"]}
    assert user_lookup() == []


def test_a_path_allowed_for_the_model_goes_through(user_lookup, settings):
    settings.WEBIX_PROTECTED_LOOKUPS = {"allowed": {"auth.user": ["email"]}}
    assert user_lookup(to_field="email") == [{"id": "victim@example.com", "value": "victim"}]
    assert len(user_lookup(query_string="email__startswith=victim")) == 1


def test_password_stays_refused_whatever_the_setting(user_lookup, settings):
    settings.WEBIX_PROTECTED_LOOKUPS = {"fields": {}, "allowed": {"auth.user": ["password"]}}
    assert user_lookup(to_field="password") == []


def test_a_relation_into_a_protected_model_is_refused(settings):
    settings.WEBIX_PROTECTED_LOOKUPS = {"models": ["app_name.author"]}
    assert is_protected_lookup(Book, "author__name__startswith")
    assert is_protected_lookup(Book, "author_id")
    assert not is_protected_lookup(Book, "title__icontains")
    assert not is_protected_lookup(Author, "name")  # the model is protected only when a lookup enters it


def test_a_reverse_relation_into_a_protected_model_is_refused(settings):
    settings.WEBIX_PROTECTED_LOOKUPS = {"models": ["app_name.book"]}
    assert is_protected_lookup(Author, "books__title")


@pytest.mark.parametrize(
    "filter_class, param", [(DjangoBaseWebixFilter, "filters"), (DjangoBaseLockedWebixFilter, "LOCKEDFILTER")]
)
def test_merger_filters_refuse_protected_paths(settings, filter_class, param):
    settings.WEBIX_PROTECTED_LOOKUPS = {"models": ["app_name.author"]}
    baker.make("app_name.Book", title="x")
    payload = json.dumps({"operator": "AND", "qsets": [{"path": "author__name__startswith", "val": "a"}]})
    flt = filter_class()
    flt.set_params(DictFilterParams({param: payload}))
    with pytest.raises(SuspiciousOperation):
        flt.filter_queryset(Book.objects.all())


@pytest.mark.parametrize(
    "filter_class, param", [(DjangoBaseWebixFilter, "filters"), (DjangoBaseLockedWebixFilter, "LOCKEDFILTER")]
)
def test_merger_filters_keep_ordinary_paths(filter_class, param):
    book = baker.make("app_name.Book", title="barone")
    payload = json.dumps({"operator": "AND", "qsets": [{"path": "author__name__isnull", "val": False}]})
    flt = filter_class()
    flt.set_params(DictFilterParams({param: payload}))
    assert book in flt.filter_queryset(Book.objects.all())


def test_merger_filters_trust_the_paths_checked_by_the_list(rf, settings):
    """A Webix list allows only the paths it declares and marks the request: a declared column stays filterable"""
    from django_filtersmerger.params import RequestFilterParams

    settings.WEBIX_PROTECTED_LOOKUPS = {"models": ["app_name.author"]}
    book = baker.make("app_name.Book", author__name="Calvino")
    payload = json.dumps({"operator": "AND", "qsets": [{"path": "author__name__startswith", "val": "Cal"}]})
    request = rf.get("/", {"filters": payload})
    request.webix_lookups_checked = True
    flt = DjangoBaseWebixFilter()
    flt.set_params(RequestFilterParams(request))
    assert book in flt.filter_queryset(Book.objects.all())


@pytest.mark.parametrize(
    "lookup",
    [
        "profile__user__email__startswith",
        "profile__pk__email__startswith",
        "staff__profile_ptr__user__email__startswith",
        "staff__pk__user__is_superuser",
        "staff__pk__pk__is_staff",
        "staff__user__email__startswith",
    ],
)
def test_a_primary_key_that_is_a_relation_goes_on_into_the_user(lookup):
    """A OneToOne primary key or a parent link is a relation: the walk follows it into the user, as Django does"""

    assert '"auth_user"' in str(Ticket.objects.filter(**{lookup: True}).query)  # Django walks into the user
    assert is_protected_lookup(Ticket, lookup)


@pytest.mark.parametrize(
    "lookup, path",
    [
        ("profile_id", "profile"),
        ("profile__pk", "profile"),
        ("profile__user__in", "profile"),
        ("staff__pk__in", "staff"),
    ],
)
def test_a_primary_key_reached_through_a_relation_is_the_relation(lookup, path):
    """A primary key followed by nothing or by a lookup is the relation that reaches it"""

    assert get_lookup_fields(Ticket, lookup) == get_lookup_fields(Ticket, path)
    assert not is_protected_lookup(Ticket, lookup)
    assert is_lookup_allowed(Ticket, lookup, [path])


def test_a_path_through_a_relation_primary_key_does_not_allow_the_fields_behind_it():
    """A path declared by a list does not let through the fields behind its relation primary key"""

    assert not is_lookup_allowed(Ticket, "profile__pk__email__startswith", ["profile"])
    assert not is_lookup_allowed(Ticket, "staff__profile_ptr__user__email", ["staff"])


def test_a_generic_foreign_key_is_refused():
    """A generic foreign key has no model to check"""

    assert is_protected_lookup(Ticket, "content_object")


def test_autocomplete_filter_on_a_generic_foreign_key_is_refused(client):
    """The autocomplete answers an empty list, not a server error"""

    client.force_login(User.objects.create_user(username="caller", password="x"))
    data = {
        "filter[value]": "x",
        "app_label": "app_name",
        "model_name": "ticket",
        "query_string": "content_object=1",
    }
    response = client.get(reverse("webix_autocomplete_lookup"), data)
    assert response.status_code == 200
    assert json.loads(response.content) == []


@pytest.mark.parametrize("label", ["app_name.author", "app_name.authorproxy"])
def test_a_proxy_is_protected_like_its_concrete_model(settings, label):
    """A proxy shares the table of its concrete model: protecting one of them protects both"""

    settings.WEBIX_PROTECTED_LOOKUPS = {"models": [label]}
    assert is_protected_model(Author)
    assert is_protected_model(AuthorProxy)
    assert is_protected_lookup(Book, "author__name")
    assert is_protected_lookup(Ticket, "author__name")


@pytest.mark.parametrize("label", ["app_name.author", "app_name.authorproxy"])
def test_a_field_protected_on_a_proxy_is_protected_on_its_concrete_model(settings, label):
    """The field is compared with the model that defines it, the concrete one"""

    settings.WEBIX_PROTECTED_LOOKUPS = {"fields": {label: ["name"]}}
    assert is_protected_lookup(Book, "author__name__startswith")
    assert is_protected_lookup(Ticket, "author__name__startswith")
    assert is_protected_lookup(AuthorProxy, "name")
    assert not is_protected_lookup(Ticket, "author__bio")


def test_fields_of_a_proxy_and_of_its_concrete_model_add_up(settings):
    """The fields declared on a proxy join the ones declared on its concrete model"""

    settings.WEBIX_PROTECTED_LOOKUPS = {"fields": {"app_name.author": ["name"], "app_name.authorproxy": ["bio"]}}
    assert get_protected_lookups()["fields"] == {"app_name.author": ["name", "bio"]}
