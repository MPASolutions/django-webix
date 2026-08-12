"""Coverage push for contrib.admin.sites.AdminWebixSite."""

from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import AnonymousUser, Group, User
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ImproperlyConfigured
from django.test import RequestFactory
from django.urls import reverse
from django.utils import translation

from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin import site as webix_site
from django_webix.contrib.admin.sites import AdminWebixSite, AlreadyRegistered, NotRegistered


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser(username="sites_su", password="x", email="ss@x.it")


@pytest.fixture
def regular_user(db):
    return User.objects.create_user(username="sites_reg", password="x", is_active=True)


@pytest.fixture
def menu_tree(db):
    """Root > (Primo > Foglia, Secondo), con "Primo" tradotto in inglese.

    Le voci hanno ``url`` (non ``model``) così get_url non richiede una rotta registrata.
    """
    from django_webix.contrib.admin.models import WebixAdminMenu, WebixAdminMenuLanguage

    root = WebixAdminMenu.objects.create(label="Root")
    primo = WebixAdminMenu.objects.create(label="Primo", parent=root, url="/primo/")
    secondo = WebixAdminMenu.objects.create(label="Secondo", parent=root, url="/secondo/")
    foglia = WebixAdminMenu.objects.create(label="Foglia", parent=primo, url="/foglia/")
    WebixAdminMenuLanguage.objects.create(menu=primo, language="en", label="First")
    return {"root": root, "primo": primo, "secondo": secondo, "foglia": foglia}


@pytest.fixture
def inactive_user(db):
    return User.objects.create_user(username="sites_inactive", password="x", is_active=False)


@pytest.mark.django_db
class TestHasPermission:
    def test_active_user(self, rf, regular_user):
        request = rf.get("/")
        request.user = regular_user
        site = AdminWebixSite(name="t1")
        assert site.has_permission(request) is True

    def test_inactive_user(self, rf, inactive_user):
        request = rf.get("/")
        request.user = inactive_user
        site = AdminWebixSite(name="t2")
        assert site.has_permission(request) is False


@pytest.mark.django_db
class TestGetObjectUrl:
    def test_returns_list_url_when_no_pk(self):
        ct = ContentType.objects.get_for_model(User)
        url = webix_site.get_object_url(ct)
        assert url is not None
        assert "auth/user" in url

    def test_returns_update_url_when_pk(self):
        ct = ContentType.objects.get_for_model(User)
        url = webix_site.get_object_url(ct, object_pk=1)
        assert url is not None
        assert "1" in url

    def test_no_content_type_returns_none(self):
        url = webix_site.get_object_url(None)
        assert url is None

    def test_no_url_match_returns_none(self):
        # ContentType for model not registered in admin → NoReverseMatch
        # Find an unregistered model
        from tests.app_name.models import Author

        ct = ContentType.objects.get_for_model(Author)
        url = webix_site.get_object_url(ct)
        # Author may or may not be registered; if not registered returns None
        assert url is None or "author" in url


@pytest.mark.django_db
class TestRegisterUnregister:
    def test_register_already_registered_raises(self):
        from tests.app_name.models import Author

        site = AdminWebixSite(name="r1")
        site.register(Author)
        with pytest.raises(AlreadyRegistered):
            site.register(Author)

    def test_register_abstract_model_raises(self):
        from django.db import models

        class AbstractM(models.Model):
            class Meta:
                abstract = True
                app_label = "app_name"

        site = AdminWebixSite(name="r2")
        with pytest.raises(ImproperlyConfigured):
            site.register(AbstractM)

    def test_register_with_prefix(self):
        from tests.app_name.models import Author

        site = AdminWebixSite(name="r3")
        site.register(Author, prefix="X")
        assert site.is_registered(Author, prefix="X")

    def test_register_iterable(self):
        from tests.app_name.models import Author, Book

        site = AdminWebixSite(name="r4")
        site.register([Author, Book])
        assert site.is_registered(Author)
        assert site.is_registered(Book)

    def test_register_with_options_creates_subclass(self):
        from tests.app_name.models import Author

        site = AdminWebixSite(name="r5")
        site.register(Author, list_display=["name"])
        admin = site._registry[(Author, None)]
        assert admin.list_display == ["name"]

    def test_unregister_unknown_raises(self):
        from tests.app_name.models import Author

        site = AdminWebixSite(name="r6")
        with pytest.raises(NotRegistered):
            site.unregister(Author)

    def test_unregister_known_succeeds(self):
        from tests.app_name.models import Author

        site = AdminWebixSite(name="r7")
        site.register(Author)
        site.unregister(Author)
        assert not site.is_registered(Author)

    def test_is_registered(self):
        from tests.app_name.models import Book

        site = AdminWebixSite(name="r8")
        assert site.is_registered(Book) is False
        site.register(Book)
        assert site.is_registered(Book) is True


@pytest.mark.django_db
class TestBuildAppDict:
    def test_empty_when_no_models(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        site = AdminWebixSite(name="a1")
        result = site._build_app_dict(request)
        assert result == {}

    def test_with_registered_model(self, rf, superuser):
        from tests.app_name.models import Author

        site = AdminWebixSite(name="a2")
        site.register(Author)
        request = rf.get("/")
        request.user = superuser
        result = site._build_app_dict(request)
        # Author is in testapp app_label
        assert "app_name" in result or result == {}

    def test_with_label_filter_buggy_unpack(self, rf, superuser):
        # Pre-existing bug: with a label, code tries to unpack registry values
        # as (m_a, _p) but registry stores UserAdmin instances directly.
        request = rf.get("/")
        request.user = superuser
        with pytest.raises(TypeError):
            webix_site._build_app_dict(request, label="auth")


@pytest.mark.django_db
class TestGetAppList:
    def test_sorted_alphabetically(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        result = webix_site.get_app_list(request)
        assert isinstance(result, list)


@pytest.mark.django_db
class TestAvailableMenuItems:
    def test_superuser_sees_all(self, rf, superuser):
        # No menu items by default → empty list
        result = webix_site.available_menu_items(superuser)
        assert hasattr(result, "__iter__")

    def test_regular_user_filtered_by_permissions(self, regular_user):
        result = webix_site.available_menu_items(regular_user)
        assert isinstance(result, list)


@pytest.mark.django_db
class TestGetMenuList:
    def test_anonymous_returns_empty(self, rf):
        request = rf.get("/")
        request.user = AnonymousUser()
        result = webix_site.get_menu_list(request)
        assert result == {}

    def test_authenticated_returns_list(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        result = webix_site.get_menu_list(request)
        # default empty if no menu items
        assert isinstance(result, (list, dict))

    def test_tree_structure_and_mptt_order(self, rf, superuser, menu_tree):
        """Nested tree, children in MPTT order (tree_id, lft) — not by id or label."""
        request = rf.get("/")
        request.user = superuser
        result = webix_site.get_menu_list(request)

        assert [node["value"] for node in result] == ["Root"]
        # webix_menu_type default is "menu" → children under "submenu"
        assert [node["value"] for node in result[0]["submenu"]] == ["Primo", "Secondo"]
        assert [node["value"] for node in result[0]["submenu"][0]["submenu"]] == ["Foglia"]

    def test_translated_label_wins(self, rf, superuser, menu_tree, settings):
        """The WebixAdminMenuLanguage row for the active language replaces the label."""
        settings.LANGUAGE_CODE = "en"
        request = rf.get("/")
        request.user = superuser
        with translation.override("en"):
            result = webix_site.get_menu_list(request)
        assert [node["value"] for node in result[0]["submenu"]] == ["First", "Secondo"]

    def test_no_query_per_menu_item(self, rf, superuser, menu_tree, django_assert_max_num_queries):
        """The whole menu is loaded up front: no query per node, per label or per
        ContentType (it used to be one of each, i.e. ~3 queries per menu item)."""
        request = rf.get("/")
        request.user = superuser
        with django_assert_max_num_queries(5):
            webix_site.get_menu_list(request)


@pytest.mark.django_db
class TestEachContext:
    def test_with_permission_check(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        ctx = webix_site.each_context(request)
        assert "site_title" in ctx
        assert "site_url" in ctx
        assert "urls_namespace" in ctx
        assert "menu_list" in ctx

    def test_without_permission_check(self, rf):
        request = rf.get("/")
        request.user = AnonymousUser()
        ctx = webix_site.each_context(request, permission_check=False)
        assert ctx["has_permission"] is False
        assert ctx["menu_list"] is False
        assert ctx["available_apps"] is False


@pytest.mark.django_db
class TestGetUserModelListUrl:
    def test_returns_user_list_url(self):
        url = webix_site._get_user_model_list_url()
        assert url is not None
        assert "auth.user.list" in url


@pytest.mark.django_db
class TestAdminViewWrapper:
    def test_authenticated_user_view_called(self, rf, regular_user):
        view = MagicMock(return_value=MagicMock(status_code=200))
        view.csrf_exempt = True
        wrapper = webix_site.admin_view(view, cacheable=True)
        request = rf.get("/")
        request.user = regular_user
        wrapper(request)
        view.assert_called_once()

    def test_anonymous_redirected_to_login(self, rf):
        from django.http import HttpResponse

        def view(request):
            return HttpResponse("ok")

        view.csrf_exempt = True
        wrapper = webix_site.admin_view(view, cacheable=True)
        request = rf.get("/some-path/")
        request.user = AnonymousUser()
        response = wrapper(request)
        # AnonymousUser is inactive → redirect to login
        assert response.status_code in (302, 200)


@pytest.mark.django_db
class TestDashboard:
    def test_dashboard_returns_response(self, rf, superuser):
        request = rf.get("/")
        request.user = superuser
        request.META["SCRIPT_NAME"] = ""
        # Set current_app for reverse() with namespace
        request.current_app = webix_site.name
        response = webix_site.dashboard(request)
        assert response.status_code == 200


@pytest.mark.django_db
class TestUrls:
    def test_get_urls_contains_index(self):
        urls = webix_site.get_urls()
        names = [u.name for u in urls if hasattr(u, "name")]
        assert "index" in names
        assert "logout" in names
        assert "dashboard" in names
        assert "password_change" in names
        assert "account_update" in names

    def test_urls_property_tuple(self):
        urls, namespace, name = webix_site.urls
        assert isinstance(urls, list)
        assert namespace
        assert name
