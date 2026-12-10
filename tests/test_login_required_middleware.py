"""With Django's LoginRequiredMiddleware the pages an anonymous user needs stay open: login and password reset of
AdminWebixSite and of django_webix.contrib.auth, and the page for the unsupported browsers. Every other page still asks
for the login."""

import pytest
from django.contrib.auth.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def login_required_middleware(settings):
    settings.MIDDLEWARE = (
        *settings.MIDDLEWARE,
        "django_user_agents.middleware.UserAgentMiddleware",
        "django.contrib.auth.middleware.LoginRequiredMiddleware",
    )
    settings.LOGIN_URL = "/dwadmin/login/"


@pytest.mark.parametrize(
    "url",
    [
        "/dwadmin/login/",
        "/dwadmin/password_reset/",
        "/dwadmin/password_reset/done/",
        "/dwadmin/reset/MQ/set-password/",
        "/dwadmin/reset/done/",
        "/django_webix/auth/password_reset/",
        "/django_webix/auth/password_reset/form/",
        "/django_webix/auth/password_reset/done/",
        "/django_webix/auth/reset/MQ/set-password/",
        "/django_webix/auth/reset/done/",
        "/django-webix/user_agent/limit/",
    ],
)
def test_public_page_opens_for_the_anonymous_user(client, url):
    response = client.get(url)
    assert response.status_code == 200


def test_anonymous_user_logs_in(client):
    User.objects.create_user(username="anon-login", password="Password-1")
    data = {"username": "anon-login", "password": "Password-1", "next": "/dwadmin/"}
    response = client.post("/dwadmin/login/", data)
    assert response.status_code == 302
    assert response["Location"] == "/dwadmin/"
    assert client.session.get("_auth_user_id") is not None


def test_anonymous_user_asks_the_reset_email(client, mailoutbox):
    User.objects.create_user(username="anon-reset", password="Password-1", email="anon@x.it")
    response = client.post("/dwadmin/password_reset/", {"email": "anon@x.it"})
    assert response.status_code == 302
    assert len(mailoutbox) == 1


@pytest.mark.parametrize("url", ["/dwadmin/", "/dwadmin/dashboard/", "/dwadmin/account/update/"])
def test_private_page_still_asks_for_the_login(client, url):
    response = client.get(url)
    assert response.status_code == 302
    assert response["Location"].startswith("/dwadmin/login/?next=")
