"""Tests for the password pages of AdminWebixSite over HTTP: the change of the password of the logged user and the
reset by email, with the javascript templates for the logged user and the html ones for the anonymous one."""

import re

import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.urls import include, path
from django_webix.contrib.admin import AdminWebixSite


class PasswordTemplatesSite(AdminWebixSite):
    urls_namespace = "dwpwd"
    password_change_template = "django_webix/admin/account/password_change.js"
    password_change_done_template = "django_webix/admin/account/password_change_done.js"


site = PasswordTemplatesSite(name="dwpwd")

urlpatterns = [path("", include("tests.urls")), path("dwpwd/", site.urls)]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def user_agent_middleware(settings):
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")


@pytest.fixture
def superuser():
    return User.objects.create_superuser(username="pwd-su", password="vecchia-Password-1", email="pwd@x.it")


@pytest.fixture
def su_client(client, superuser):
    client.force_login(superuser)
    return client


def password_data(new_password1, new_password2):
    return {"old_password": "vecchia-Password-1", "new_password1": new_password1, "new_password2": new_password2}


def template_names(response):
    return [t.name for t in response.templates]


class TestPasswordChange:
    def test_form_is_the_javascript_page(self, su_client):
        response = su_client.get("/dwadmin/password_change/")
        assert response.status_code == 200
        assert template_names(response)[0] == "django_webix/admin/account/password_change.js"
        assert list(response.context["form"].fields) == ["old_password", "new_password1", "new_password2"]

    def test_new_password_is_saved_and_the_user_stays_logged(self, su_client, superuser):
        response = su_client.post("/dwadmin/password_change/", password_data("nuova-Password-2", "nuova-Password-2"))
        assert response.status_code == 302
        assert response["Location"] == "/dwadmin/password_change/done/"
        superuser.refresh_from_db()
        assert superuser.check_password("nuova-Password-2")
        assert su_client.get("/dwadmin/password_change/done/").status_code == 200

    def test_different_passwords_are_refused(self, su_client, superuser):
        response = su_client.post("/dwadmin/password_change/", password_data("nuova-Password-2", "altra-Password-3"))
        assert response.status_code == 200
        assert list(response.context["form"].errors) == ["new_password2"]
        superuser.refresh_from_db()
        assert superuser.check_password("vecchia-Password-1")

    def test_done_page(self, su_client):
        response = su_client.get("/dwadmin/password_change/done/")
        assert response.status_code == 200
        assert template_names(response)[0] == "django_webix/admin/account/password_change_done.js"

    def test_done_page_uses_its_own_template(self, su_client):
        response = su_client.get("/dwpwd/password_change/done/")
        assert template_names(response)[0] == "django_webix/admin/account/password_change_done.js"


class TestPasswordReset:
    def test_anonymous_gets_the_html_page(self, client):
        response = client.get("/dwadmin/password_reset/")
        assert response.status_code == 200
        assert template_names(response)[0] == "django_webix/admin/account/password_reset_form.html"
        assert response.context["urls_namespace"] == "dwadmin"
        assert response.context["domain"] == "example.com"

    def test_logged_user_gets_the_javascript_page(self, su_client):
        response = su_client.get("/dwadmin/password_reset/")
        assert template_names(response)[0] == "django_webix/admin/account/password_reset_form.js"

    def test_email_with_the_confirm_link_is_sent(self, client, superuser):
        response = client.post("/dwadmin/password_reset/", {"email": "pwd@x.it"})
        assert response.status_code == 302
        assert response["Location"] == "/dwadmin/password_reset/done/"
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["pwd@x.it"]
        link = re.search(r"/dwadmin/reset/[^/]+/[^/]+/", mail.outbox[0].body)
        assert link is not None
        confirm = client.get(link.group(0), follow=True)
        assert confirm.status_code == 200
        assert template_names(confirm)[0] == "django_webix/admin/account/password_reset_confirm.html"
        assert confirm.context["validlink"] is True

    def test_unknown_email_sends_nothing(self, client, superuser):
        response = client.post("/dwadmin/password_reset/", {"email": "nessuno@x.it"})
        assert response["Location"] == "/dwadmin/password_reset/done/"
        assert mail.outbox == []

    def test_done_page_for_anonymous(self, client):
        response = client.get("/dwadmin/password_reset/done/")
        assert response.status_code == 200
        assert template_names(response)[0] == "django_webix/admin/account/password_reset_done.html"

    def test_done_page_for_logged_user(self, su_client):
        response = su_client.get("/dwadmin/password_reset/done/")
        assert template_names(response)[0] == "django_webix/admin/account/password_reset_done.js"

    def test_complete_page(self, client):
        response = client.get("/dwadmin/reset/done/")
        assert response.status_code == 200
        assert template_names(response)[0] == "django_webix/admin/account/password_reset_complete.html"
