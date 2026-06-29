"""Tests for django_webix.contrib.admin (AdminWebixSite + ModelWebixAdmin)."""

import pytest
from django.contrib.auth.models import User


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(username="admin", password="x", email="a@b.it")


def test_admin_app_loaded():
    from django.apps import apps

    assert apps.is_installed("django_webix.contrib.admin")


def test_admin_webix_site_importable():
    from django_webix.contrib.admin import site
    from django_webix.contrib.admin.sites import AdminWebixSite

    assert isinstance(site, AdminWebixSite)


def test_model_webix_admin_importable():
    from django_webix.contrib.admin import ModelWebixAdmin

    assert ModelWebixAdmin is not None
    assert hasattr(ModelWebixAdmin, "get_queryset") or hasattr(ModelWebixAdmin, "model")


def test_admin_register_model():
    """AdminWebixSite supports register() like Django admin."""
    from django_webix.contrib.admin import ModelWebixAdmin
    from django_webix.contrib.admin.sites import AdminWebixSite

    from tests.app_name.models import Author

    local_site = AdminWebixSite(name="testsite")

    class AuthorAdmin(ModelWebixAdmin):
        model = Author

    local_site.register(Author, AuthorAdmin)
    # AdminWebixSite registry keys are (Model, parent_admin_or_None) tuples
    assert any(key[0] is Author for key in local_site._registry)


@pytest.mark.django_db
def test_admin_webix_menu_model_registered():
    """contrib.admin ships WebixAdminMenu (MPTT-based menu builder)."""
    from django.apps import apps

    app = apps.get_app_config("dwadmin")
    model_names = {m.__name__ for m in app.get_models()}
    assert any("WebixAdminMenu" in n for n in model_names)


@pytest.mark.django_db
def test_admin_webix_menu_create():
    from django.apps import apps

    app = apps.get_app_config("dwadmin")
    menu_models = [m for m in app.get_models() if "WebixAdminMenu" in m.__name__ and "Language" not in m.__name__]
    assert menu_models, "Expected at least one WebixAdminMenu* model"
    Model = menu_models[0]

    node = Model.objects.create(label="Root", enabled=True)
    assert node.pk is not None
    assert node.label == "Root"


@pytest.mark.django_db
def test_admin_django_admin_root_accessible(client, admin_user):
    """The standard Django admin (django.contrib.admin) still works alongside."""
    client.force_login(admin_user)
    response = client.get("/admin/")
    assert response.status_code == 200
