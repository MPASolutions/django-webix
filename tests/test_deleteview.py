import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse
from tests.app_name.models import MyModel


@pytest.fixture
def admin_user(db):
    user = User.objects.create_user(username="deleter", password="12345")
    for codename in ("delete_mymodel", "view_mymodel"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


@pytest.fixture
def mymodel_instance(db):
    return MyModel.objects.create(
        field="ToDelete",
        email="del@test.it",
        floatfield=1.0,
        decimalfield=2.0,
        integerfield=3,
    )


@pytest.mark.django_db
def test_base_delete_view_get_confirmation(client, admin_user, mymodel_instance):
    client.force_login(admin_user)
    response = client.get(reverse("app_name.mymodel.base.delete", kwargs={"pk": mymodel_instance.pk}))
    assert response.status_code == 200


@pytest.mark.django_db
def test_base_delete_view_post_removes_object(client, admin_user, mymodel_instance):
    client.force_login(admin_user)
    pk = mymodel_instance.pk
    response = client.post(reverse("app_name.mymodel.base.delete", kwargs={"pk": pk}))
    assert response.status_code == 302
    assert not MyModel.objects.filter(pk=pk).exists()


@pytest.mark.django_db
def test_base_delete_view_button_says_deletion(client, admin_user, mymodel_instance, settings):
    """In English "cancellation" means aborting: the button that deletes says "deletion"."""
    settings.LANGUAGE_CODE = "en"
    client.force_login(admin_user)
    response = client.get(reverse("app_name.mymodel.base.delete", kwargs={"pk": mymodel_instance.pk}))
    content = response.content.decode()
    assert 'label: "Confirm deletion"' in content
    assert "Confirm cancellation" not in content
