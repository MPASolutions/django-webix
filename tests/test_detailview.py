import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

from tests.app_name.models import MyModel


@pytest.fixture
def viewer_user(db):
    user = User.objects.create_user(username="viewer", password="12345")
    user.user_permissions.add(Permission.objects.get(codename="view_mymodel"))
    return user


@pytest.fixture
def mymodel_instance(db):
    return MyModel.objects.create(
        field="DetailTest",
        email="detail@test.it",
        floatfield=1.0,
        decimalfield=2.0,
        integerfield=3,
    )


@pytest.mark.django_db
def test_base_detail_view_get(client, viewer_user, mymodel_instance):
    client.force_login(viewer_user)
    url = reverse("app_name.mymodel.base.detail", kwargs={"pk": mymodel_instance.pk})
    response = client.get(url)
    assert response.status_code == 200


@pytest.mark.django_db
def test_base_detail_view_404_unknown_pk(client, viewer_user):
    client.force_login(viewer_user)
    url = reverse("app_name.mymodel.base.detail", kwargs={"pk": 99999})
    response = client.get(url)
    assert response.status_code == 404
