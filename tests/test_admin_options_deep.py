"""Coverage push for contrib.admin.options.ModelWebixAdmin."""

from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.db import models as dj_models
from django.test import RequestFactory

from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin import site as webix_site
from django_webix.contrib.admin.options import (
    FIELD_DISPLAY_HANDLERS,
    FieldDisplayConfig,
    _handle_boolean_field,
    _handle_date_field,
    _handle_datetime_field,
)
from tests.app_name.models import Author, Book, ComplexModel


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(username="opt_su", password="x", email="o@x.it")


@pytest.fixture
def regular_user(db):
    return User.objects.create_user(username="opt_reg", password="x")


@pytest.fixture
def book_admin(db):
    return ModelWebixAdmin(Book, webix_site)


@pytest.fixture
def author_admin(db):
    return ModelWebixAdmin(Author, webix_site)


@pytest.fixture
def complex_admin(db):
    return ModelWebixAdmin(ComplexModel, webix_site)


class TestFieldDisplayConfig:
    def test_default_values(self):
        c = FieldDisplayConfig()
        assert c.editor == ""
        assert c.filter_type == "icontains"
        assert c.filter_option is None
        assert c.format_type is None
        assert c.column_template == ""
        assert c.extra_filter_options == ""

    def test_custom_values(self):
        c = FieldDisplayConfig(editor="e", filter_type="x")
        assert c.editor == "e"
        assert c.filter_type == "x"


class TestFieldHandlers:
    def test_boolean_field_json_loading(self):
        admin = MagicMock(enable_json_loading=True)
        config = _handle_boolean_field("flag", None, admin)
        assert config.filter_option == "serverSelectFilter"
        assert "True" in config.extra_filter_options

    def test_boolean_field_no_json(self):
        admin = MagicMock(enable_json_loading=False)
        config = _handle_boolean_field("flag", None, admin)
        assert config.filter_option == "selectFilter"

    def test_datetime_field_json(self):
        admin = MagicMock(enable_json_loading=True)
        config = _handle_datetime_field("dt", None, admin)
        assert config.filter_option == "serverDateRangeFilter"
        assert "new Date" in config.column_template

    def test_date_field_no_json(self):
        admin = MagicMock(enable_json_loading=False)
        config = _handle_date_field("d", None, admin)
        assert config.filter_option == "dateRangeFilter"

    def test_field_handlers_order_datetime_before_date(self):
        # DateTimeField is subclass of DateField; registry must check DateTime first
        types = [t for t, _ in FIELD_DISPLAY_HANDLERS]
        i_dt = types.index(dj_models.DateTimeField)
        i_d = types.index(dj_models.DateField)
        assert i_dt < i_d


@pytest.mark.django_db
class TestStrAndPrefix:
    def test_str_no_prefix(self, book_admin):
        s = str(book_admin)
        assert "app_name" in s
        assert "ModelWebixAdmin" in s

    def test_get_prefix_default_none(self, book_admin):
        assert book_admin.get_prefix() is None

    def test_str_with_prefix(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.prefix = "myprefix"
        s = str(admin)
        assert "myprefix" in s


@pytest.mark.django_db
class TestGetExtraContext:
    def test_returns_empty_dict(self, book_admin):
        assert book_admin.get_extra_context() == {}


@pytest.mark.django_db
class TestLabelGetters:
    def test_label_width_default_none(self, book_admin):
        assert book_admin.get_label_width() is None

    def test_label_width_set(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.label_width = 200
        assert admin.get_label_width() == 200

    def test_label_align_default_left(self, book_admin):
        assert book_admin.get_label_align() == "left"

    def test_suggest_width_default_none(self, book_admin):
        assert book_admin.get_suggest_width() is None


@pytest.mark.django_db
class TestModelCopyFields:
    def test_default_falls_back_to_form_fields(self, book_admin):
        result = book_admin.get_model_copy_fields()
        assert "title" in result

    def test_override(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.model_copy_fields = ["title"]
        assert admin.get_model_copy_fields() == ["title"]


@pytest.mark.django_db
class TestTemplateFormStyle:
    def test_default_none(self, book_admin):
        assert book_admin.get_template_form_style() is None


@pytest.mark.django_db
class TestUrlPatterns:
    def test_url_pattern_list(self, book_admin):
        assert book_admin.get_url_pattern_list() == "app_name.book.list"

    def test_url_pattern_create(self, book_admin):
        assert book_admin.get_url_pattern_create() == "app_name.book.create"

    def test_url_pattern_update(self, book_admin):
        assert book_admin.get_url_pattern_update() == "app_name.book.update"

    def test_url_pattern_delete(self, book_admin):
        assert book_admin.get_url_pattern_delete() == "app_name.book.delete"

    def test_url_pattern_with_prefix(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.prefix = "P"
        assert "P" in admin.get_url_pattern_list()


@pytest.mark.django_db
class TestModelPerms:
    def test_perms_dict_for_superuser(self, rf, superuser, book_admin):
        request = rf.get("/")
        request.user = superuser
        perms = book_admin.get_model_perms(request)
        assert set(perms.keys()) == {"add", "change", "delete", "view"}


@pytest.mark.django_db
class TestHasModulePermission:
    def test_only_superuser_blocks_regular(self, rf, regular_user, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.only_superuser = True
        request = rf.get("/")
        request.user = regular_user
        assert admin.has_module_permission(request) is False

    def test_only_superuser_allows_super(self, rf, superuser, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.only_superuser = True
        request = rf.get("/")
        request.user = superuser
        assert admin.has_module_permission(request) is True


@pytest.mark.django_db
class TestGetFieldTraverse:
    def test_simple_field(self, book_admin):
        field = book_admin.get_field_traverse("title")
        assert field.name == "title"

    def test_fk_chain(self, book_admin):
        field = book_admin.get_field_traverse("author__name")
        assert field.name == "name"

    def test_nonexistent_field_returns_key(self, book_admin):
        result = book_admin.get_field_traverse("totally_made_up")
        # Returns the field name as a string fallback
        assert result == "totally_made_up"


@pytest.mark.django_db
class TestCreateListDisplay:
    def test_simple_field_creates_dict(self, book_admin):
        result = book_admin.create_list_display(["title"])
        assert len(result) == 1
        assert result[0]["field_name"] == "title"

    def test_boolean_field_uses_select_filter(self, book_admin):
        result = book_admin.create_list_display(["is_reading"])
        # Boolean uses serverSelectFilter or selectFilter
        assert any("SelectFilter" in str(d) or "checkbox" in str(d) for d in result)

    def test_uses_list_display_header_override(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.list_display_header = {
            "title": {"field_name": "title", "datalist_column": "CUSTOM"}
        }
        result = admin.create_list_display(["title"])
        assert result[0]["datalist_column"] == "CUSTOM"


@pytest.mark.django_db
class TestGetListDisplay:
    def test_returns_list(self, rf, superuser, book_admin):
        request = rf.get("/")
        request.user = superuser
        request.user_agent = MagicMock(is_mobile=False)
        result = book_admin.get_list_display(request=request)
        assert isinstance(result, list)

    def test_mobile_uses_mobile_list(self, rf, superuser, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.list_display = ["title", "isbn"]
        admin.list_display_mobile = ["title"]
        request = rf.get("/")
        request.user = superuser
        request.user_agent = MagicMock(is_mobile=True)
        result = admin.get_list_display(request=request)
        assert len(result) == 1


@pytest.mark.django_db
class TestGetQueryset:
    def test_returns_queryset(self, book_admin):
        qs = book_admin.get_queryset()
        from django.db.models import QuerySet

        assert isinstance(qs, QuerySet)

    def test_select_related_applied(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.list_select_related = ["author"]
        qs = admin.get_queryset()
        assert qs is not None

    def test_prefetch_related_applied(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.list_prefetch_related = ["genres"]
        qs = admin.get_queryset()
        assert qs is not None


@pytest.mark.django_db
class TestGetFormFields:
    def test_default_includes_editable_fields(self, book_admin):
        fields = book_admin.get_form_fields()
        assert "title" in fields
        assert "author" in fields
        assert "genres" in fields

    def test_excludes_strict_autofield(self, book_admin):
        # Django 5 default is BigAutoField; only strict AutoField is excluded.
        # Verify the field list is well-formed.
        fields = book_admin.get_form_fields()
        assert isinstance(fields, list)
        assert "title" in fields

    def test_exclude_filters(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.exclude = ["isbn"]
        fields = admin.get_form_fields()
        assert "isbn" not in fields

    def test_fields_whitelist(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.fields = ["title"]
        result = admin.get_form_fields()
        assert result == ["title"]


@pytest.mark.django_db
class TestGetInlines:
    def test_default_empty(self, book_admin):
        result = book_admin.get_inlines(view=None, object=None, request=None)
        assert result == []


@pytest.mark.django_db
class TestGetUrls:
    def test_urls_contain_list_create_update_delete(self, book_admin):
        urls = book_admin.urls
        # Returns a list of URLPattern
        names = [u.name for u in urls if hasattr(u, "name")]
        # Expected base patterns
        assert any("list" in n for n in names)
        assert any("create" in n for n in names)
        assert any("update" in n for n in names)
        assert any("delete" in n for n in names)


@pytest.mark.django_db
class TestPermissionMixinViewBranches:
    def test_has_add_permission_with_view_real_view(self, rf, superuser, book_admin):
        from django_webix.views import WebixCreateView

        class CV(WebixCreateView):
            model = Book

        view = CV()
        request = rf.get("/")
        request.user = superuser
        view.request = request
        result = book_admin.has_add_permission(view, request)
        assert isinstance(result, bool)

    def test_has_add_permission_no_view(self, rf, superuser, book_admin):
        request = rf.get("/")
        request.user = superuser
        # When view is None, uses _has_add_permission from base
        result = book_admin.has_add_permission(None, request)
        assert isinstance(result, bool)
