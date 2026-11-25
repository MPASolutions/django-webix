"""Tests for the create, update, delete and list views of django_webix.contrib.filter called over HTTP: the filter
saved in the database format, the defaults given by the group of the user, the links back to the list of the
model when the view is opened in a popup.

The filter urls are not in tests/urls.py: they are mounted here with pytest.mark.urls(__name__)."""

import json
import re

import pytest
from django.contrib.auth.models import Group, User
from django.urls import include, path, reverse
from django_webix.contrib.filter.enums import FilterVisibility
from django_webix.contrib.filter.models import WebixFilter
from tests.test_webix_js_strings import js_text
from tests.test_webix_template_injection import JS_STRING

urlpatterns = [path("", include("tests.urls")), path("f/", include("django_webix.contrib.filter.urls"))]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

DB_FILTER = {"operator": "AND", "negate": False, "qsets": [{"path": "title__icontains", "val": "Tregua"}]}


@pytest.fixture(autouse=True)
def filter_settings(settings):
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")
    settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.book": {}, "app_name.author": {}}, "AUTOCOMPLETE_LIMITS": 10}
    return settings


@pytest.fixture
def superuser():
    return User.objects.create_superuser(username="filter-su", password="x", email="su@x.it")


@pytest.fixture
def su_client(client, superuser):
    client.force_login(superuser)
    return client


@pytest.fixture
def book_filter(superuser):
    return WebixFilter.objects.create(
        title="Libri",
        model="app_name.book",
        visibility="public",
        shared_edit_group=False,
        insert_user=superuser,
        filter=DB_FILTER,
    )


def form_data(**kwargs):
    data = {
        "title": "Libri",
        "description": "",
        "model": "app_name.book",
        "visibility": "public",
        "filter": json.dumps(
            {"condition": "AND", "not": False, "rules": [{"id": "title", "operator": "icontains", "value": "Tregua"}]}
        ),
    }
    data.update(kwargs)
    return data


class TestWebixFilterList:
    def test_create_link_of_a_model_list(self, su_client):
        response = su_client.get(reverse("dwfilter.webixfilter.list_model", args=["app_name", "book"]))
        assert response.status_code == 200
        assert response.context["url_create"] == "/f/webixfilter/create?model=app_name.book&SEND_INITIAL_DATA=true"

    def test_create_link_of_a_model_list_in_popup(self, su_client):
        response = su_client.get(reverse("dwfilter.webixfilter.list_model", args=["app_name", "book"]) + "?_popup")
        assert response.context["url_create"] == (
            "/f/webixfilter/create?_popup&model=app_name.book&SEND_INITIAL_DATA=true"
        )

    def test_create_link_in_the_script_has_no_html_entities(self, su_client):
        """The url of the "Change temporary filter" button is written in a JS string: no `&amp;` in it"""
        response = su_client.get(reverse("dwfilter.webixfilter.list_model", args=["app_name", "book"]))
        js = response.content.decode()
        assert "&amp;" not in js
        urls = [
            js_text(literal) for literal in re.findall(r"load_js\((%s), undefined, undefined, 'POST'" % JS_STRING, js)
        ]
        assert urls == ["/f/webixfilter/create?model=app_name.book&SEND_INITIAL_DATA=true"] * 2

    def test_create_link_of_the_full_list(self, su_client):
        response = su_client.get(reverse("dwfilter.webixfilter.list"))
        assert response.context["url_create"] == "/f/webixfilter/create"

    def test_prefix_of_the_list_comes_from_the_model(self, su_client):
        response = su_client.get(reverse("dwfilter.webixfilter.list_model", args=["app_name", "Book"]))
        assert response.context["list_view_prefix"] == "app_name_book_"
        assert response.context["model_filtered"] == "app_name.book"

    def test_unknown_model_does_not_inject_code(self, su_client):
        response = su_client.get(
            reverse("dwfilter.webixfilter.list_model", args=["app_name", "book;alert(document.domain);var x"])
        )
        assert b"alert(document.domain)" not in response.content
        assert response.status_code == 404


class TestWebixFilterCreate:
    def test_popup_list_link_is_the_list_of_the_model(self, su_client):
        response = su_client.get(reverse("dwfilter.webixfilter.create") + "?_popup&model=app_name.book")
        assert response.status_code == 200
        assert response.context["url_list"] == "/f/webixfilter/list/app_name/book?_popup"
        assert response.context["limit_suggest"] == 10

    def test_list_link_outside_popup(self, su_client):
        response = su_client.get(reverse("dwfilter.webixfilter.create") + "?model=app_name.book")
        assert response.context["url_list"] == "/f/webixfilter/list"

    def test_filter_is_saved_in_database_format(self, su_client, superuser):
        response = su_client.post(reverse("dwfilter.webixfilter.create") + "?_popup", form_data())
        assert response.status_code == 302
        assert response["Location"] == "/f/webixfilter/list/app_name/book?_popup&full_state"
        saved = WebixFilter.objects.get()
        assert (saved.title, saved.insert_user, saved.filter) == ("Libri", superuser, DB_FILTER)

    def test_defaults_of_the_group_of_the_user(self, su_client, superuser, filter_settings):
        superuser.groups.add(Group.objects.create(name="Tecnici"))
        filter_settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {}},
            "visibility": {"Tecnici": {"default": FilterVisibility.PRIVATE}},
            "shared_edit_groups": {"Tecnici": {"default": True}},
        }
        response = su_client.get(reverse("dwfilter.webixfilter.create"))
        assert response.context["form"].initial == {"visibility": "private", "shared_edit_group": True}

    def test_no_default_for_a_user_outside_the_groups(self, su_client, filter_settings):
        filter_settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {}},
            "visibility": {"Tecnici": {"default": FilterVisibility.PRIVATE}},
            "shared_edit_groups": {"Tecnici": {"default": True}},
        }
        response = su_client.get(reverse("dwfilter.webixfilter.create"))
        assert response.context["form"].initial == {}

    def test_visibility_choices_of_the_admin_group(self, su_client, superuser, filter_settings):
        superuser.groups.add(Group.objects.create(name="Admin"))
        filter_settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {}},
            "visibility": {"Admin": {"choices": [FilterVisibility.PUBLIC, FilterVisibility.PRIVATE]}},
        }
        response = su_client.get(reverse("dwfilter.webixfilter.create"))
        assert [c[0] for c in response.context["form"].fields["visibility"].choices] == ["public", "private"]

    def test_visibility_choices_of_another_group(self, su_client, superuser, filter_settings):
        superuser.groups.add(Group.objects.create(name="Tecnici"))
        filter_settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {}},
            "visibility": {"Tecnici": {"choices": [FilterVisibility.PRIVATE]}},
        }
        response = su_client.get(reverse("dwfilter.webixfilter.create"))
        assert [c[0] for c in response.context["form"].fields["visibility"].choices] == ["private"]


class TestWebixFilterUpdate:
    def test_valid_filter_is_checked(self, su_client, book_filter):
        response = su_client.get(reverse("dwfilter.webixfilter.update", args=[book_filter.pk]) + "?_popup")
        assert response.status_code == 200
        assert response.context["check_filter"] is True
        assert response.context["url_list"] == "/f/webixfilter/list/app_name/book?_popup"
        assert response.context["limit_suggest"] == 10

    def test_filter_on_a_field_not_offered_is_not_valid(self, su_client, book_filter, filter_settings):
        filter_settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.book": {"exclude": ["title"]}}}
        response = su_client.get(reverse("dwfilter.webixfilter.update", args=[book_filter.pk]))
        assert response.context["check_filter"] is False

    def test_filter_of_an_unknown_model_is_not_valid(self, su_client, book_filter):
        WebixFilter.objects.filter(pk=book_filter.pk).update(model="app_name.nonesiste")
        response = su_client.get(reverse("dwfilter.webixfilter.update", args=[book_filter.pk]))
        assert response.context["check_filter"] is False
        assert response.context["url_list"] == "/f/webixfilter/list"

    def test_filter_is_saved_in_database_format(self, su_client, book_filter):
        rules = {"condition": "OR", "not": True, "rules": [{"id": "isbn", "operator": "exact", "value": "1"}]}
        response = su_client.post(
            reverse("dwfilter.webixfilter.update", args=[book_filter.pk]) + "?_popup",
            form_data(title="ISBN", filter=json.dumps(rules)),
        )
        assert response.status_code == 302
        assert response["Location"] == "/f/webixfilter/list/app_name/book?_popup&full_state"
        book_filter.refresh_from_db()
        assert book_filter.title == "ISBN"
        assert book_filter.filter == {"operator": "OR", "negate": True, "qsets": [{"path": "isbn__exact", "val": "1"}]}


class TestWebixFilterDelete:
    def test_popup_goes_back_to_the_list_of_the_model(self, su_client, book_filter):
        response = su_client.post(reverse("dwfilter.webixfilter.delete", args=[book_filter.pk]) + "?_popup")
        assert response.status_code == 302
        assert response["Location"] == "/f/webixfilter/list/app_name/book?_popup&full_state"
        assert not WebixFilter.objects.exists()

    def test_outside_popup_goes_back_to_the_full_list(self, su_client, book_filter):
        response = su_client.post(reverse("dwfilter.webixfilter.delete", args=[book_filter.pk]))
        assert response["Location"] == "/f/webixfilter/list?full_state"
        assert not WebixFilter.objects.exists()
