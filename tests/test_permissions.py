import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

from tests.app_name.models import MyModel


@pytest.fixture
def mymodel_instance(db):
    return MyModel.objects.create(
        field="Test",
        email="test@test.it",
        floatfield=10.2,
        decimalfield=11.56,
        integerfield=5,
    )


@pytest.fixture
def user_no_perms(db):
    return User.objects.create_user(username="testuser1", password="12345")


@pytest.fixture
def user_with_perms(db):
    user = User.objects.create_user(username="testuser2", password="12345")
    for codename in ("add_mymodel", "change_mymodel", "view_mymodel", "delete_mymodel"):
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
def test_create_denied_without_permission(client, user_no_perms):
    client.force_login(user_no_perms)
    response = client.post(reverse("app_name.mymodel.base.create"), _MYMODEL_PAYLOAD)
    assert response.status_code == 403


@pytest.mark.django_db
def test_create_redirects_with_permission(client, user_with_perms):
    client.force_login(user_with_perms)
    response = client.post(reverse("app_name.mymodel.base.create"), _MYMODEL_PAYLOAD)
    assert response.status_code == 302


@pytest.mark.django_db
def test_update_denied_without_permission(client, user_no_perms, mymodel_instance):
    client.force_login(user_no_perms)
    response = client.post(
        reverse("app_name.mymodel.base.update", kwargs={"pk": mymodel_instance.pk}),
        _MYMODEL_PAYLOAD,
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_update_redirects_with_permission(client, user_with_perms, mymodel_instance):
    client.force_login(user_with_perms)
    response = client.post(
        reverse("app_name.mymodel.base.update", kwargs={"pk": mymodel_instance.pk}),
        _MYMODEL_PAYLOAD,
    )
    assert response.status_code == 302


@pytest.mark.django_db
def test_delete_denied_without_permission(client, user_no_perms, mymodel_instance):
    client.force_login(user_no_perms)
    response = client.post(
        reverse("app_name.mymodel.base.delete", kwargs={"pk": mymodel_instance.pk})
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_delete_redirects_with_permission(client, user_with_perms, mymodel_instance):
    client.force_login(user_with_perms)
    response = client.post(
        reverse("app_name.mymodel.base.delete", kwargs={"pk": mymodel_instance.pk})
    )
    assert response.status_code == 302


@pytest.mark.django_db
def test_list_denied_without_permission(client, user_no_perms):
    client.force_login(user_no_perms)
    response = client.get(reverse("app_name.mymodel.base.list"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_list_ok_with_permission(client, user_with_perms):
    client.force_login(user_with_perms)
    response = client.get(reverse("app_name.mymodel.base.list"))
    assert response.status_code == 200
