"""Tests for AdminWebixSite URL endpoints (rendering)."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(username="dwadmin", password="x", email="a@b.it")


@pytest.fixture
def admin_client(client, admin_user):
    client.force_login(admin_user)
    return client


def test_dwadmin_login_url_resolves():
    url = reverse("dwadmin:login")
    assert url == "/dwadmin/login/"


def test_dwadmin_logout_url_resolves():
    url = reverse("dwadmin:logout")
    assert url.startswith("/dwadmin/")


@pytest.mark.django_db
def test_dwadmin_login_get_renders(client):
    """Login page must be accessible without authentication."""
    response = client.get("/dwadmin/login/")
    assert response.status_code == 200


@pytest.mark.django_db
def test_dwadmin_index_requires_auth(client):
    response = client.get("/dwadmin/")
    assert response.status_code in (302, 401, 403)


@pytest.mark.django_db
def test_dwadmin_index_authenticated(admin_client):
    response = admin_client.get("/dwadmin/")
    assert response.status_code in (200, 302)


@pytest.mark.django_db
def test_dwadmin_dashboard_authenticated(admin_client):
    response = admin_client.get("/dwadmin/dashboard/")
    assert response.status_code in (200, 302)


def test_model_webix_admin_subclass_for_book():
    from django_webix.contrib.admin import ModelWebixAdmin

    from tests.app_name.models import Book

    class BookWebixAdmin(ModelWebixAdmin):
        model = Book
        list_display = ["title", "author", "isbn"]

    assert BookWebixAdmin.model is Book
    assert BookWebixAdmin.list_display == ["title", "author", "isbn"]
