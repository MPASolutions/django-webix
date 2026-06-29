"""Tests for ModelWebixAdmin fieldsets, autocomplete_fields, and mobile list_display."""

from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import User
from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin.sites import AdminWebixSite
from django_webix.forms import WebixModelForm

from tests.app_name.models import Author, Book


@pytest.fixture
def request_factory(rf, db):
    def _make(is_mobile: bool = False):
        req = rf.get("/")
        req.user = User.objects.create_user(f"req-{is_mobile}", password="x")
        req.user_agent = MagicMock()
        req.user_agent.is_mobile = is_mobile
        return req
    return _make


def test_admin_with_complex_fieldsets():
    local_site = AdminWebixSite(name="complex_fs")

    class AuthorAdmin(ModelWebixAdmin):
        model = Author
        fieldsets = (
            ("Anagrafica", {"fields": ("name", "birth_year"), "classes": ("wide",)}),
            ("Biografia", {"fields": ("bio", "photo"), "description": "Opzionale"}),
        )

    local_site.register(Author, AuthorAdmin)
    admin = local_site._registry[(Author, None)]
    assert len(admin.fieldsets) == 2
    assert admin.fieldsets[0][1]["fields"] == ("name", "birth_year")
    assert admin.fieldsets[1][1]["fields"] == ("bio", "photo")
    assert admin.fieldsets[1][1]["description"] == "Opzionale"


def test_admin_list_display_mobile_vs_desktop(request_factory):
    local_site = AdminWebixSite(name="mobile_dt")

    class BookAdmin(ModelWebixAdmin):
        model = Book
        list_display = ["title", "author", "isbn", "published_year"]
        list_display_mobile = ["title", "author"]

    local_site.register(Book, BookAdmin)
    admin = local_site._registry[(Book, None)]
    assert admin.list_display == ["title", "author", "isbn", "published_year"]
    assert admin.list_display_mobile == ["title", "author"]

    desktop_req = request_factory(is_mobile=False)
    mobile_req = request_factory(is_mobile=True)
    desktop_fields = admin.get_list_display(request=desktop_req)
    mobile_fields = admin.get_list_display(request=mobile_req)
    assert len(desktop_fields) >= len(mobile_fields)


def test_webix_model_form_with_autocomplete_fields():
    """WebixModelForm can declare autocomplete_fields for FK widget rendering."""

    class BookAutocompleteForm(WebixModelForm):
        autocomplete_fields = ["author"]

        class Meta:
            model = Book
            fields = ["title", "author", "isbn"]

    assert "author" in BookAutocompleteForm.autocomplete_fields


def test_admin_register_with_readonly_fields():
    local_site = AdminWebixSite(name="readonly_admin")

    class BookAdmin(ModelWebixAdmin):
        model = Book
        readonly_fields = ["slug"]

    local_site.register(Book, BookAdmin)
    admin = local_site._registry[(Book, None)]
    assert admin.readonly_fields == ["slug"]


def test_admin_register_with_list_filter_param():
    local_site = AdminWebixSite(name="lf_admin")

    class BookAdmin(ModelWebixAdmin):
        model = Book
        list_filter = ["author", "published_year", "is_reading"]

    local_site.register(Book, BookAdmin)
    admin = local_site._registry[(Book, None)]
    assert "author" in admin.list_filter
    assert "is_reading" in admin.list_filter


def test_admin_get_list_display_with_empty_list(request_factory):
    """Empty list_display should not crash."""
    local_site = AdminWebixSite(name="empty_ld")

    class AuthorAdmin(ModelWebixAdmin):
        model = Author
        list_display = []

    local_site.register(Author, AuthorAdmin)
    admin = local_site._registry[(Author, None)]
    req = request_factory(is_mobile=False)
    fields = admin.get_list_display(request=req)
    assert isinstance(fields, list)


def test_admin_create_list_display_with_tuple_format():
    """list_display can mix str and tuple entries (custom header)."""
    local_site = AdminWebixSite(name="tuple_ld")

    class BookAdmin(ModelWebixAdmin):
        model = Book
        list_display = [("title", "Titolo libro"), "author"]

    local_site.register(Book, BookAdmin)
    admin = local_site._registry[(Book, None)]
    assert admin.list_display[0] == ("title", "Titolo libro")


def test_author_autocomplete_search_fields_classmethod():
    """Author exposes autocomplete_search_fields used by AutocompleteWebixLookup."""
    assert Author.autocomplete_search_fields() == ("name__icontains",)
