"""The password view of the user admin follows the permissions of the admin.

The user admin of the package lets only the superusers in. The module mounts its own AdminWebixSite with
a user admin that, like the projects do, skips that rule to let the staff manage the users and forbids
it to change the superusers.
"""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import include, path, reverse
from django_webix.contrib.admin import AdminWebixSite
from django_webix.contrib.admin.dwadmin import UserAdmin

NEW_PASSWORD = "N3w-pass-word!"


class PasswordSite(AdminWebixSite):
    """Site of this module, with its own namespace."""

    urls_namespace = "dwpassword"


site = PasswordSite(name="dwpassword")


class ProjectUserAdmin(UserAdmin):
    """The staff changes the users, but not the superusers."""

    def has_view_permission(self, view, request, obj=None):
        """Lets the staff in."""
        if request.user.is_superuser or request.user.is_staff:
            return super(UserAdmin, self).has_view_permission(view, request, obj)
        return False

    def has_change_permission(self, view, request, obj=None):
        """Lets the staff change the users that are not superusers."""
        if request.user.is_superuser or (request.user.is_staff and obj is not None and not obj.is_superuser):
            return super(UserAdmin, self).has_change_permission(view, request, obj)
        return False


site.register(get_user_model(), ProjectUserAdmin)

urlpatterns = [path("", include("tests.urls")), path("dwpassword/", site.urls)]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def _user_agent_middleware(settings):
    """The admin views read request.user_agent."""
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")


@pytest.fixture
def staff_client(client):
    """Staff user, not superuser, with every Django permission on the users."""
    user = get_user_model().objects.create_user(username="staff", password="x", is_staff=True)
    user.user_permissions.set(Permission.objects.filter(content_type__app_label="auth", content_type__model="user"))
    client.force_login(user)
    return client


def change_password(client, user):
    """Posts a new password for the user and reloads it."""
    response = client.post(
        reverse("dwpassword:auth.user.update_password", kwargs={"pk": user.pk}),
        {"username": user.username, "password1": NEW_PASSWORD, "password2": NEW_PASSWORD},
    )
    user.refresh_from_db()
    return response


class TestPasswordViewFollowsTheAdmin:
    """The rules of the admin decide on the password view as on the update view."""

    def test_staff_does_not_change_the_password_of_a_superuser(self, staff_client):
        """The admin forbids it: the view is denied and the password stays."""
        target = get_user_model().objects.create_superuser(username="target", password="x", email="t@x.it")
        assert change_password(staff_client, target).status_code == 403
        assert target.check_password("x")

    def test_staff_changes_the_password_of_a_user(self, staff_client):
        """The admin allows it: the password changes."""
        target = get_user_model().objects.create_user(username="target", password="x")
        assert change_password(staff_client, target).status_code == 302
        assert target.check_password(NEW_PASSWORD)

    def test_package_admin_denies_the_staff(self, staff_client):
        """The user admin of the package lets only the superusers change a password."""
        target = get_user_model().objects.create_user(username="target", password="x")
        response = staff_client.post(
            reverse("dwadmin:auth.user.update_password", kwargs={"pk": target.pk}),
            {"username": "target", "password1": NEW_PASSWORD, "password2": NEW_PASSWORD},
        )
        assert response.status_code == 403
        target.refresh_from_db()
        assert target.check_password("x")
