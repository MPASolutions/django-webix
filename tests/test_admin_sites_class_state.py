"""The auth pages of AdminWebixSite pass their settings to the Django views per request: a site never writes them on
the Django classes, where they would reach the other sites and the Django admin."""

import pytest
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.models import User
from django.contrib.auth.views import LogoutView, PasswordResetView
from django.core import mail
from django.urls import include, path
from django_webix.contrib.admin import AdminWebixSite


class OtherSite(AdminWebixSite):
    urls_namespace = "dwother"
    site_title = "Other site title"


other_site = OtherSite(name="dwother")

urlpatterns = [path("", include("tests.urls")), path("dwother/", other_site.urls)]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def user_agent_middleware(settings):
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")


@pytest.fixture
def superuser():
    return User.objects.create_superuser(username="state-su", password="Password-1", email="state@x.it")


def template_names(response):
    return [t.name for t in response.templates]


class TestPasswordReset:
    def test_django_class_keeps_its_email_context(self, client, superuser):
        response = client.post("/dwother/password_reset/", {"email": "state@x.it"})
        assert response.status_code == 302
        assert len(mail.outbox) == 1
        assert PasswordResetView.extra_email_context is None

    def test_email_gets_the_site_context(self, client, superuser, mocker):
        send_mail = mocker.spy(PasswordResetForm, "send_mail")
        client.post("/dwother/password_reset/", {"email": "state@x.it"})
        context = send_mail.call_args.args[3]
        assert context["site_title"] == "Other site title"
        assert context["urls_namespace"] == "dwother"


class TestLogout:
    def test_django_class_keeps_its_template(self, client, superuser):
        client.force_login(superuser)
        response = client.post("/dwother/logout/")
        assert template_names(response)[0] == "django_webix/admin/logged_out.html"
        assert LogoutView.template_name == "registration/logged_out.html"

    def test_django_admin_logout_after_a_webix_logout(self, client, superuser):
        client.force_login(superuser)
        client.post("/dwother/logout/")
        client.force_login(superuser)
        response = client.post("/admin/logout/")
        assert "django_webix/admin/logged_out.html" not in template_names(response)
        assert template_names(response)[0] == "registration/logged_out.html"
