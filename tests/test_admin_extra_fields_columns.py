"""ModelWebixAdmin on an ExtraFieldsModel: the inline of the extra values and the extra columns of the list,
read from the database or from the cache (WEBIX_EXTRA_FIELDS_ENABLE_CACHE)."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django_webix.contrib.admin import ModelWebixAdmin, site
from django_webix.contrib.extra_fields.dwadmin_inline_utils import ModelFieldValueInline
from django_webix.contrib.extra_fields.models import ModelField, ModelFieldChoice
from django_webix.contrib.extra_fields.utils_cache import set_cache_extra_fields
from tests.app_name.models import Book, Magazine

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    # extra_header is a class attribute: a copy per test keeps the tests independent
    monkeypatch.setattr(ModelWebixAdmin, "extra_header", {})
    cache.delete("django_webix_extra_fields")
    yield
    cache.delete("django_webix_extra_fields")


def extra_field(model, field_name, field_type="CharField", choices=()):
    field = ModelField.objects.create(
        content_type=ContentType.objects.get_for_model(model),
        label=field_name.title(),
        field_name=field_name,
        field_type=field_type,
    )
    for key in choices:
        ModelFieldChoice.objects.create(model_field=field, key=key, value=key.upper())
    return field


def magazine_admin():
    admin = ModelWebixAdmin(Magazine, site)
    admin.list_display = ["title"]
    return admin


def column(columns, field_name):
    return next(c for c in columns if c["field_name"] == field_name)


class TestInlines:
    def test_no_extra_field_no_inline(self):
        assert ModelFieldValueInline not in magazine_admin().get_inlines(view=None, object=None, request=None)

    def test_extra_field_adds_the_values_inline(self):
        extra_field(Magazine, "colore")
        assert ModelFieldValueInline in magazine_admin().get_inlines(view=None, object=None, request=None)

    def test_model_without_extra_fields_mixin(self):
        extra_field(Magazine, "colore")
        assert ModelFieldValueInline not in ModelWebixAdmin(Book, site).get_inlines(
            view=None, object=None, request=None
        )


class TestColumnsFromDatabase:
    def test_extra_columns_follow_the_model_columns_by_name(self):
        extra_field(Magazine, "peso", "IntegerField")
        extra_field(Magazine, "colore", choices=["r", "g"])
        extra_field(Book, "tiratura", "IntegerField")
        columns = magazine_admin().get_list_display()
        assert [c["field_name"] for c in columns] == ["title", "colore", "peso"]

    def test_extra_columns_are_hidden_and_adjusted(self):
        extra_field(Magazine, "peso", "IntegerField")
        datalist = column(magazine_admin().get_list_display(), "peso")["datalist_column"]
        assert "hidden:true" in datalist
        assert 'adjust:"all"' in datalist

    def test_no_extra_field_only_model_columns(self):
        assert [c["field_name"] for c in magazine_admin().get_list_display()] == ["title"]


class TestColumnsFromCache:
    def test_columns_from_cache_match_the_database(self, settings):
        extra_field(Magazine, "peso", "IntegerField")
        extra_field(Magazine, "colore", choices=["r"])
        from_database = magazine_admin().get_list_display()
        set_cache_extra_fields(force=True)
        settings.WEBIX_EXTRA_FIELDS_ENABLE_CACHE = True
        assert magazine_admin().get_list_display() == from_database

    def test_columns_from_cache_keep_the_database_order(self, settings):
        extra_field(Magazine, "peso", "IntegerField")
        extra_field(Magazine, "colore")
        set_cache_extra_fields(force=True)
        settings.WEBIX_EXTRA_FIELDS_ENABLE_CACHE = True
        assert [c["field_name"] for c in magazine_admin().get_list_display()] == ["title", "colore", "peso"]

    def test_empty_cache_only_model_columns(self, settings):
        extra_field(Magazine, "peso", "IntegerField")
        settings.WEBIX_EXTRA_FIELDS_ENABLE_CACHE = True
        assert [c["field_name"] for c in magazine_admin().get_list_display()] == ["title"]

    def test_cache_of_other_models_only(self, settings):
        extra_field(Book, "tiratura", "IntegerField")
        set_cache_extra_fields(force=True)
        settings.WEBIX_EXTRA_FIELDS_ENABLE_CACHE = True
        assert [c["field_name"] for c in magazine_admin().get_list_display()] == ["title"]


class TestChoiceFlag:
    @pytest.mark.parametrize("enable_cache", [False, True])
    def test_extra_field_with_choices_does_not_change_other_models(self, settings, enable_cache):
        book_isbn = column(ModelWebixAdmin(Book, site).create_list_display(["isbn"]), "isbn")
        extra_field(Magazine, "isbn", choices=["a"])
        set_cache_extra_fields(force=True)
        settings.WEBIX_EXTRA_FIELDS_ENABLE_CACHE = enable_cache
        magazine_admin().get_list_display()
        assert column(ModelWebixAdmin(Book, site).create_list_display(["isbn"]), "isbn") == book_isbn
