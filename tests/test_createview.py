"""Tests for WebixCreateView base and inline-decorated variants."""

import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse
from tests.app_name.models import MyModel


@pytest.fixture
def creator_user(db):
    user = User.objects.create_user(username="creator", password="12345")
    for codename in ("add_mymodel", "change_mymodel", "view_mymodel"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


_MYMODEL_PAYLOAD = {
    "field": "Test",
    "email": "test@test.it",
    "floatfield": 10.2,
    "decimalfield": 11.56,
    "integerfield": 5,
}


@pytest.mark.django_db
def test_base_create_view_get(client, creator_user):
    client.force_login(creator_user)
    response = client.get(reverse("app_name.mymodel.base.create"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_base_create_view_post_persists(client, creator_user):
    client.force_login(creator_user)
    response = client.post(reverse("app_name.mymodel.base.create"), _MYMODEL_PAYLOAD)
    assert response.status_code == 302
    assert MyModel.objects.filter(field="Test", email="test@test.it").exists()


@pytest.mark.django_db
def test_create_view_with_inlines_get(client, creator_user, inline_default_target):
    """MyModelCreateView documents permissions=False which is a no-op (the real
    attribute is check_permissions). Granting perms drives the path correctly.
    """
    client.force_login(creator_user)
    response = client.get(reverse("app_name.mymodel.create"))
    assert response.status_code == 200
