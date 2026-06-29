import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

from tests.app_name.models import MyModel


@pytest.fixture
def updater_user(db):
    user = User.objects.create_user(username="updater", password="12345")
    for codename in ("change_mymodel", "view_mymodel"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


@pytest.fixture
def mymodel_instance(db):
    return MyModel.objects.create(
        field="Initial",
        email="initial@test.it",
        floatfield=1.0,
        decimalfield=2.0,
        integerfield=3,
    )


@pytest.mark.django_db
def test_base_update_view_get(client, updater_user, mymodel_instance):
    client.force_login(updater_user)
    response = client.get(
        reverse("app_name.mymodel.base.update", kwargs={"pk": mymodel_instance.pk})
    )
    assert response.status_code == 200


@pytest.mark.django_db
def test_base_update_view_post_changes_field(client, updater_user, mymodel_instance):
    client.force_login(updater_user)
    response = client.post(
        reverse("app_name.mymodel.base.update", kwargs={"pk": mymodel_instance.pk}),
        {
            "field": "Changed",
            "email": "changed@test.it",
            "floatfield": 9.9,
            "decimalfield": 8.8,
            "integerfield": 7,
        },
    )
    assert response.status_code == 302
    mymodel_instance.refresh_from_db()
    assert mymodel_instance.field == "Changed"
    assert mymodel_instance.email == "changed@test.it"


@pytest.mark.django_db
def test_update_view_with_inlines_get(client, updater_user, mymodel_instance):
    client.force_login(updater_user)
    response = client.get(
        reverse("app_name.mymodel.update", kwargs={"pk": mymodel_instance.pk})
    )
    assert response.status_code == 200
