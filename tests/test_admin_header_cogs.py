"""The cogs command of the webix admin header opens the Django admin where the project mounts it."""

import types

import pytest
from django.contrib import admin
from django.contrib.auth.models import User
from django.urls import include, path
from django_webix.contrib.admin import site

admin_moved_urls = types.ModuleType("admin_moved_urls")
admin_moved_urls.urlpatterns = [
    path("backoffice/", admin.site.urls),
    path("django-webix/", include("django_webix.urls")),
    path("dwadmin/", site.urls),
]

admin_missing_urls = types.ModuleType("admin_missing_urls")
admin_missing_urls.urlpatterns = [
    path("django-webix/", include("django_webix.urls")),
    path("dwadmin/", site.urls),
]


@pytest.fixture
def staff_client(client, db):
    """Client logged in as a superuser, who sees the cogs command"""
    client.force_login(User.objects.create_superuser(username="staff", password="x", email="s@b.it"))
    return client


def test_cogs_opens_admin_index(staff_client, settings):
    """The command opens the index of the Django admin at its real url"""
    settings.ROOT_URLCONF = admin_moved_urls
    content = staff_client.get("/dwadmin/").content.decode()
    assert "fas fa-cogs" in content
    assert "window.open('/backoffice/');" in content
    assert "window.open('/admin/');" not in content


def test_cogs_hidden_without_admin_urls(staff_client, settings):
    """Without the urls of the Django admin there is nothing to open: no command"""
    settings.ROOT_URLCONF = admin_missing_urls
    content = staff_client.get("/dwadmin/").content.decode()
    assert "fas fa-sign-out-alt" in content
    assert "fas fa-cogs" not in content
