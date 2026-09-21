"""Coverage push for views_autocomplete.

Exercises: ajax_response, get_label, RelatedLookup.check_user_permission,
get_model invalid, get_filtered_queryset (query_string variations), and
AutocompleteWebixLookup edge cases (missing model, no search_fields,
query_string with TRUE/FALSE/None, to_field, nolimit)."""

import json

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from django.urls import reverse
from django_webix.views.views_autocomplete import AutocompleteWebixLookup, RelatedLookup, ajax_response, get_label
from model_bakery import baker
from tests.app_name.models import Author, Book


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_user(username="ac_searcher", password="x")
    client.force_login(user)
    return client


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


class TestHelpers:
    @pytest.mark.django_db
    def test_get_label_default_str(self, author):
        assert get_label(author) == "A"

    @pytest.mark.django_db
    def test_get_label_related_label(self, author):
        author.related_label = lambda: "CUSTOM_LABEL"
        assert get_label(author) == "CUSTOM_LABEL"

    def test_ajax_response_is_json(self):
        response = ajax_response([{"id": "1", "value": "x"}])
        assert response["Content-Type"].startswith("application/javascript")
        assert json.loads(response.content) == [{"id": "1", "value": "x"}]


@pytest.mark.django_db
class TestRelatedLookup:
    def _view(self, get_data, user=None):
        rf = RequestFactory()
        request = rf.get("/", get_data)
        request.user = user if user is not None else AnonymousUser()
        v = RelatedLookup()
        v.request = request
        v.GET = request.GET
        return v

    def test_check_user_permission_anonymous_raises(self):
        v = self._view({})
        with pytest.raises(PermissionDenied):
            v.check_user_permission()

    def test_check_user_permission_authenticated_passes(self):
        u = User.objects.create_user(username="ac1", password="x")
        v = self._view({}, user=u)
        v.check_user_permission()  # no raise

    def test_check_user_permission_inactive_raises(self):
        u = User.objects.create_user(username="ac2", password="x")
        u.is_active = False
        v = self._view({}, user=u)
        with pytest.raises(PermissionDenied):
            v.check_user_permission()

    def test_get_model_valid(self):
        v = self._view({"app_label": "app_name", "model_name": "author"})
        model = v.get_model()
        assert model is Author

    def test_get_model_invalid_returns_none(self):
        v = self._view({"app_label": "nonexistent", "model_name": "noway"})
        assert v.get_model() is None

    def test_get_filtered_queryset_no_query_string(self):
        v = self._view({})
        v.model = Author
        qs = v.get_filtered_queryset(Author.objects.all())
        assert qs.count() == Author.objects.count()

    def test_get_filtered_queryset_with_filter(self):
        baker.make("app_name.Author", name="FilterMe")
        baker.make("app_name.Author", name="Other")
        v = self._view({"query_string": "name=FilterMe"})
        v.model = Author
        qs = v.get_filtered_queryset(Author.objects.all())
        assert qs.count() == 1
        assert qs.first().name == "FilterMe"

    def test_get_filtered_queryset_or_pipe(self):
        baker.make("app_name.Author", name="OrA")
        baker.make("app_name.Author", name="OrB")
        baker.make("app_name.Author", name="NotMe")
        v = self._view({"query_string": "name=OrA|name=OrB"})
        v.model = Author
        qs = v.get_filtered_queryset(Author.objects.all())
        names = set(qs.values_list("name", flat=True))
        assert names == {"OrA", "OrB"}

    def test_get_filtered_queryset_true_value(self):
        baker.make("app_name.Book", author=baker.make("app_name.Author"), is_reading=True, isbn="b-t")
        baker.make("app_name.Book", author=baker.make("app_name.Author"), is_reading=False, isbn="b-f")
        v = self._view({"query_string": "is_reading=TRUE"})
        v.model = Book
        qs = v.get_filtered_queryset(Book.objects.all())
        assert qs.count() == 1

    def test_get_filtered_queryset_false_value(self):
        baker.make("app_name.Book", author=baker.make("app_name.Author"), is_reading=True, isbn="b-t2")
        baker.make("app_name.Book", author=baker.make("app_name.Author"), is_reading=False, isbn="b-f2")
        v = self._view({"query_string": "is_reading=FALSE"})
        v.model = Book
        qs = v.get_filtered_queryset(Book.objects.all())
        assert qs.count() == 1
        assert qs.first().is_reading is False

    def test_get_filtered_queryset_to_field_skipped(self):
        baker.make("app_name.Author", name="ToFieldKeep")
        v = self._view({"query_string": "_to_field=ignored"})
        v.model = Author
        qs = v.get_filtered_queryset(Author.objects.all())
        # _to_field key is skipped; empty filter Q
        assert qs.count() == Author.objects.count()

    def test_get_filtered_queryset_invalid_filter_returns_empty(self):
        v = self._view({"query_string": "nonexistent_field=x"})
        v.model = Author
        qs = v.get_filtered_queryset(Author.objects.all())
        assert qs.count() == 0

    def test_get_queryset_uses_objects_autocomplete_if_present(self):
        from django.db.models import Manager

        class FakeManager(Manager):
            def get_queryset(self):
                return Author.objects.filter(name__startswith="OA")

        baker.make("app_name.Author", name="OA-1")
        baker.make("app_name.Author", name="Other")
        v = self._view({})
        v.model = Author
        v.model.objects_autocomplete = FakeManager()
        v.model.objects_autocomplete.model = Author
        try:
            qs = v.get_queryset()
            assert all(a.name.startswith("OA") for a in qs)
        finally:
            del v.model.objects_autocomplete


@pytest.mark.django_db
class TestAutocompleteWebixLookup:
    def test_request_is_valid_true(self):
        rf = RequestFactory()
        request = rf.get("/", {"filter[value]": "x", "app_label": "app_name", "model_name": "author"})
        v = AutocompleteWebixLookup()
        v.request = request
        v.GET = request.GET
        assert v.request_is_valid() is True

    def test_request_is_valid_missing_keys_false(self):
        rf = RequestFactory()
        request = rf.get("/", {"filter[value]": "x"})
        v = AutocompleteWebixLookup()
        v.request = request
        v.GET = request.GET
        assert v.request_is_valid() is False

    def test_view_returns_empty_when_invalid_request(self, auth_client):
        url = reverse("webix_autocomplete_lookup")
        response = auth_client.get(url, {})
        assert response.status_code == 200
        assert response.content == b"[]"

    def test_view_returns_empty_when_model_not_found(self, auth_client):
        url = reverse("webix_autocomplete_lookup")
        response = auth_client.get(url, {"filter[value]": "x", "app_label": "nope", "model_name": "nope"})
        assert response.status_code == 200
        assert response.content == b"[]"

    def test_view_to_field_parameter(self, auth_client):
        baker.make("app_name.Author", name="TfA")
        url = reverse("webix_autocomplete_lookup")
        response = auth_client.get(
            url,
            {"filter[value]": "TfA", "app_label": "app_name", "model_name": "author", "to_field": "name"},
        )
        data = json.loads(response.content)
        assert len(data) == 1
        assert data[0]["id"] == "TfA"  # id == name field

    def test_view_nolimit_returns_more(self, auth_client):
        for i in range(60):
            baker.make("app_name.Author", name=f"NL-{i}")
        url = reverse("webix_autocomplete_lookup")
        response_default = auth_client.get(
            url, {"filter[value]": "NL", "app_label": "app_name", "model_name": "author"}
        )
        response_nolimit = auth_client.get(
            url,
            {
                "filter[value]": "NL",
                "app_label": "app_name",
                "model_name": "author",
                "nolimit": "1",
            },
        )
        default_data = json.loads(response_default.content)
        nolimit_data = json.loads(response_nolimit.content)
        assert len(default_data) == 50
        assert len(nolimit_data) == 60

    def test_view_no_search_fields_returns_empty(self, auth_client):
        baker.make("app_name.Genre", name="GenreOne")
        url = reverse("webix_autocomplete_lookup")
        # Genre model has no autocomplete_search_fields method
        response = auth_client.get(url, {"filter[value]": "Genre", "app_label": "app_name", "model_name": "genre"})
        assert response.status_code == 200
        assert response.content == b"[]"

    def test_view_anonymous_redirected(self, client):
        url = reverse("webix_autocomplete_lookup")
        response = client.get(url, {"filter[value]": "x", "app_label": "app_name", "model_name": "author"})
        assert response.status_code in (302, 403)


@pytest.mark.django_db
class TestGetFinalOrdering:
    def test_returns_list_for_default_model(self):
        # Author has no Meta.ordering → empty list
        v = AutocompleteWebixLookup()
        ordering = v.get_final_ordering(Author)
        assert ordering == []

    def test_chapter_orders_by_number(self):
        # Chapter._meta.ordering = ["number"]
        from tests.app_name.models import Chapter

        v = AutocompleteWebixLookup()
        ordering = v.get_final_ordering(Chapter)
        assert ordering == ["number"]


@pytest.mark.django_db
class TestAutocompleteTermAdjust:
    def test_term_adjust_called_when_available(self, auth_client):
        baker.make("app_name.Author", name="adjusted")
        Author.autocomplete_term_adjust = staticmethod(lambda t: t.lower())
        try:
            url = reverse("webix_autocomplete_lookup")
            response = auth_client.get(
                url, {"filter[value]": "ADJUSTED", "app_label": "app_name", "model_name": "author"}
            )
            data = json.loads(response.content)
            assert len(data) == 1
        finally:
            del Author.autocomplete_term_adjust


@pytest.mark.django_db
class TestProtectedFields:
    @pytest.fixture
    def user_lookup(self, auth_client, monkeypatch):
        User.objects.create_user(username="victim", password="secret")
        monkeypatch.setattr(
            User, "autocomplete_search_fields", staticmethod(lambda: ("username__icontains",)), raising=False
        )

        def lookup(**params):
            url = reverse("webix_autocomplete_lookup")
            data = {"filter[value]": "victim", "app_label": "auth", "model_name": "user", **params}
            return json.loads(auth_client.get(url, data).content)

        return lookup

    def test_to_field_username_returned(self, user_lookup):
        assert user_lookup(to_field="username") == [{"id": "victim", "value": "victim"}]

    def test_to_field_password_refused(self, user_lookup):
        assert user_lookup(to_field="password") == []

    def test_query_string_on_password_refused(self, user_lookup):
        assert len(user_lookup(query_string="username=victim")) == 1
        assert user_lookup(query_string="password__startswith=pbkdf2") == []

    def test_to_field_method_refused(self, auth_client):
        baker.make("app_name.Author", name="MethodAuthor")
        url = reverse("webix_autocomplete_lookup")
        response = auth_client.get(
            url,
            {"filter[value]": "MethodAuthor", "app_label": "app_name", "model_name": "author", "to_field": "delete"},
        )
        assert json.loads(response.content) == []

    def test_password_refused_through_relation(self):
        assert RelatedLookup().is_lookup_allowed("user__password__startswith") is False
        assert RelatedLookup().is_lookup_allowed("user__username") is True
