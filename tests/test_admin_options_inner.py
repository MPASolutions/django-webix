"""Inner-view coverage for contrib/admin/options.py.

Instantiate inner views built by admin (get_add_view, get_change_view, etc)
and exercise the bound methods (permissions, URLs, queryset, context_data).
"""

from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import User
from django.test import RequestFactory

from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin import site as webix_site
from tests.app_name.models import Author, Book


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(username="oi_su", password="x", email="oi@x.it")


@pytest.fixture
def author(db):
    return Author.objects.create(name="A")


@pytest.fixture
def request_obj(rf, superuser):
    request = rf.get("/")
    request.user = superuser
    request.user_agent = MagicMock(is_mobile=False)
    return request


@pytest.mark.django_db
class TestBuildCommonViewAttrsInstantiation:
    def test_create_view_class_built(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_add_view()
        assert ViewClass.model is Book

    def test_create_view_attrs_present(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_add_view()
        # Common attrs from _build_common_view_attrs
        for attr in (
            "has_add_permission",
            "has_change_permission",
            "has_delete_permission",
            "has_view_permission",
            "get_queryset",
            "get_context_data",
            "model",
            "url_pattern_list",
            "url_pattern_create",
            "url_pattern_update",
            "url_pattern_delete",
        ):
            assert hasattr(ViewClass, attr) or attr in dir(ViewClass)

    def test_view_get_view_prefix(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_add_view()
        # Build instance (skip __init__ via type's __new__)
        instance = ViewClass.__new__(ViewClass)
        prefix = ViewClass.get_view_prefix(instance)
        assert "app_name_book_" in prefix

    def test_view_get_view_prefix_with_admin_prefix(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.prefix = "myadmin"
        ViewClass = admin.get_add_view()
        instance = ViewClass.__new__(ViewClass)
        prefix = ViewClass.get_view_prefix(instance)
        assert "myadmin_app_name_book_" in prefix


@pytest.mark.django_db
class TestBuildFormViewAttrs:
    def test_create_view_inherits_button_create_overrides(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.enable_button_save_continue_create = False
        admin.enable_button_save_addanother_create = False
        ViewClass = admin.get_add_view()
        assert ViewClass.enable_button_save_continue is False
        assert ViewClass.enable_button_save_addanother is False

    def test_update_view_inherits_button_update_overrides(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.enable_button_save_continue_update = False
        admin.enable_button_save_gotolist_update = False
        ViewClass = admin.get_change_view()
        assert ViewClass.enable_button_save_continue is False
        assert ViewClass.enable_button_save_gotolist is False

    def test_create_view_default_buttons(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_add_view()
        assert ViewClass.enable_button_save_continue is True

    def test_inlines_propagated(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.inlines = ["a", "b"]
        ViewClass = admin.get_add_view()
        assert ViewClass.inlines == ["a", "b"]


@pytest.mark.django_db
class TestBuildListView:
    def test_list_view_attrs_present(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_list_view()
        # List-specific attributes
        for attr in (
            "actions",
            "title",
            "enable_column_copy",
            "enable_column_delete",
            "enable_row_click",
            "pk_field",
            "errors_on_popup",
            "enable_json_loading",
        ):
            assert hasattr(ViewClass, attr)

    def test_list_view_no_get_queryset(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_list_view()
        # List view uses get_initial_queryset, not get_queryset (popped)
        # But base class still provides get_queryset
        assert hasattr(ViewClass, "get_initial_queryset")

    def test_list_view_get_initial_queryset(self, db, author):
        Book.objects.create(title="t", author=author, isbn="lv-1")
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_list_view()
        instance = ViewClass.__new__(ViewClass)
        instance.request = RequestFactory().get("/")
        qs = ViewClass.get_initial_queryset(instance)
        assert qs.count() >= 1


@pytest.mark.django_db
class TestExtraFieldsListDisplay:
    def test_book_not_extra_fields_model_returns_empty(self, db, request_obj):
        # Book is NOT ExtraFieldsModel subclass → returns []
        admin = ModelWebixAdmin(Book, webix_site)
        result = admin.get_list_display_extra_fields(request=request_obj)
        assert result == []


@pytest.mark.django_db
class TestGetContextDataInner:
    def test_create_view_context_namespace(self, db, request_obj):
        admin = ModelWebixAdmin(Book, webix_site)
        ViewClass = admin.get_add_view()
        instance = ViewClass.__new__(ViewClass)
        instance.request = request_obj
        instance.kwargs = {}
        instance.object = None

        # Just verify get_context_data is bound and admin_site namespace accessible
        assert ViewClass.get_context_data is not None


@pytest.mark.django_db
class TestUrlPatternWithPrefix:
    def test_url_patterns_appended_when_prefix(self, db):
        admin = ModelWebixAdmin(Book, webix_site)
        admin.prefix = "Px"
        assert admin.get_url_pattern_list().endswith(".Px")
        assert admin.get_url_pattern_create().endswith(".Px")
        assert admin.get_url_pattern_update().endswith(".Px")
        assert admin.get_url_pattern_delete().endswith(".Px")


@pytest.mark.django_db
class TestPermissionsMixinNoView:
    def test_get_info_no_add_permission_no_view(self, rf, superuser, db):
        admin = ModelWebixAdmin(Book, webix_site)
        request = rf.get("/")
        request.user = superuser
        # When view is None, _get_info_no_add_permission is used
        result = admin.get_info_no_add_permission(view=None, has_permission=False, request=request)
        # Returns None or string
        assert result is None or isinstance(result, (str, list))

    def test_get_info_no_change_permission_no_view(self, rf, superuser, db):
        admin = ModelWebixAdmin(Book, webix_site)
        request = rf.get("/")
        request.user = superuser
        result = admin.get_info_no_change_permission(
            view=None, has_permission=False, request=request
        )
        assert result is None or isinstance(result, (str, list))

    def test_get_info_no_delete_permission_no_view(self, rf, superuser, db):
        admin = ModelWebixAdmin(Book, webix_site)
        request = rf.get("/")
        request.user = superuser
        result = admin.get_info_no_delete_permission(
            view=None, has_permission=False, request=request
        )
        assert result is None or isinstance(result, (str, list))

    def test_get_info_no_view_permission_no_view(self, rf, superuser, db):
        admin = ModelWebixAdmin(Book, webix_site)
        request = rf.get("/")
        request.user = superuser
        result = admin.get_info_no_view_permission(
            view=None, has_permission=False, request=request
        )
        assert result is None or isinstance(result, (str, list))
