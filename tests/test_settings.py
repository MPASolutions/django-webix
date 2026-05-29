"""Tests covering URL/redirect settings on WebixCreate/Update/Delete views.

Exercises the views defined in ``tests/app_name/views_urls.py`` which configure
``success_url``, ``url_update``, ``url_list``, and the ``None`` cases.
UrlsModel is intentionally minimal so we only test routing/redirect behavior.
"""

import pytest
from django.contrib.auth.models import Permission, User

from tests.app_name.models import UrlsModel


@pytest.fixture
def urls_user(db):
    user = User.objects.create_user(username="urlsuser", password="12345")
    for codename in ("add_urlsmodel", "change_urlsmodel", "delete_urlsmodel", "view_urlsmodel"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


@pytest.fixture
def urls_obj(db):
    return UrlsModel.objects.create(field="Sample")


@pytest.mark.django_db
def test_create_success_url_redirects_to_root(client, urls_user):
    client.force_login(urls_user)
    response = client.post("/urlsmodel/create/successurl", {"field": "X"})
    assert response.status_code == 302
    assert response.url == "/"


@pytest.mark.django_db
def test_update_success_url_redirects_to_root(client, urls_user, urls_obj):
    client.force_login(urls_user)
    response = client.post(
        f"/urlsmodel/update/{urls_obj.pk}/successurl", {"field": "Changed"}
    )
    assert response.status_code == 302
    assert response.url == "/"


@pytest.mark.django_db
def test_delete_success_url_redirects_to_root(client, urls_user, urls_obj):
    client.force_login(urls_user)
    response = client.post(f"/urlsmodel/delete/{urls_obj.pk}/successurl")
    assert response.status_code == 302
    assert response.url == "/"


@pytest.mark.django_db
def test_create_nourl_returns_some_response(client, urls_user):
    """CreateNoUrlView has url_update=None and url_list=None.

    Documents current behavior. Tighten contract when None semantics defined.
    """
    client.force_login(urls_user)
    response = client.post("/urlsmodel/create/nourl", {"field": "Y"})
    assert response.status_code in (200, 302)
