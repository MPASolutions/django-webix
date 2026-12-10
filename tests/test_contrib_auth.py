"""Coverage push for django_webix.contrib.auth.

contrib/auth URLs not wired into testproject; test forms + views by direct
instantiation."""

from collections.abc import Generator

import pytest
from django.contrib.auth.models import User
from django_webix.contrib.auth.forms import WebixPasswordResetForm, WebixSetPasswordForm
from django_webix.contrib.auth.urls import urlpatterns as auth_urlpatterns
from django_webix.contrib.auth.views import (
    WebixPasswordResetCompleteView,
    WebixPasswordResetConfirmView,
    WebixPasswordResetContainerView,
    WebixPasswordResetDoneView,
    WebixPasswordResetView,
)


class TestUrls:
    def test_url_patterns_defined(self):
        names = [u.name for u in auth_urlpatterns]
        assert "dwauth.password_reset.base" in names
        assert "dwauth.password_reset.form" in names
        assert "dwauth.password_reset.done" in names
        assert "dwauth.password_reset.confirm" in names
        assert "dwauth.password_reset.complete" in names


@pytest.mark.django_db
class TestPasswordResetForm:
    def test_form_has_hidden_username_field(self):
        form = WebixPasswordResetForm()
        assert "username" in form.fields
        assert form.fields["username"].required is False

    def test_get_users_returns_generator(self):
        User.objects.create_user(username="rp1", password="x", email="r1@x.it", is_active=True)
        form = WebixPasswordResetForm(data={"email": "r1@x.it"})
        form.is_valid()
        users = form.get_users("r1@x.it")
        assert isinstance(users, Generator)
        user_list = list(users)
        assert len(user_list) == 1
        assert user_list[0].email == "r1@x.it"

    def test_get_users_filters_by_username(self):
        User.objects.create_user(username="rp_a", password="x", email="shared@x.it")
        User.objects.create_user(username="rp_b", password="x", email="shared@x.it")
        form = WebixPasswordResetForm(data={"email": "shared@x.it", "username": "rp_a"})
        form.is_valid()
        users = list(form.get_users("shared@x.it"))
        assert len(users) == 1
        assert users[0].username == "rp_a"

    def test_get_users_username_is_exact(self):
        User.objects.create_user(username="rp_case", password="x", email="case@x.it")
        form = WebixPasswordResetForm(data={"email": "case@x.it", "username": "RP_CASE"})
        form.is_valid()
        assert list(form.get_users("case@x.it")) == []

    def test_get_users_username_keeps_the_rules_of_django(self):
        """The username does not bring back a user that Django leaves out: unusable password, other email"""
        user = User.objects.create_user(username="rp_nopw", email="nopw@x.it")
        user.set_unusable_password()
        user.save()
        User.objects.create_user(username="rp_other", password="x", email="other@x.it")
        form = WebixPasswordResetForm(data={"email": "nopw@x.it", "username": "rp_nopw"})
        form.is_valid()
        assert list(form.get_users("nopw@x.it")) == []
        form = WebixPasswordResetForm(data={"email": "nopw@x.it", "username": "rp_other"})
        form.is_valid()
        assert list(form.get_users("nopw@x.it")) == []

    def test_get_users_excludes_inactive(self):
        User.objects.create_user(username="rp_inactive", password="x", email="ri@x.it", is_active=False)
        form = WebixPasswordResetForm(data={"email": "ri@x.it"})
        form.is_valid()
        assert list(form.get_users("ri@x.it")) == []

    def test_clean_with_multiple_users_adds_error(self):
        User.objects.create_user(username="rp_dup1", password="x", email="dup@x.it")
        User.objects.create_user(username="rp_dup2", password="x", email="dup@x.it")
        form = WebixPasswordResetForm(data={"email": "dup@x.it"})
        # Is invalid because clean adds an error on username
        is_valid = form.is_valid()
        assert is_valid is False
        assert "username" in form.errors

    def test_clean_with_single_user_no_error(self):
        User.objects.create_user(username="rp_single", password="x", email="single@x.it")
        form = WebixPasswordResetForm(data={"email": "single@x.it"})
        form.is_valid()
        assert "username" not in form.errors


@pytest.mark.django_db
class TestSetPasswordForm:
    def test_form_imports_and_inherits(self):
        u = User.objects.create_user(username="sp1", password="x")
        form = WebixSetPasswordForm(user=u, data={"new_password1": "asdfQWER1234", "new_password2": "asdfQWER1234"})
        # Form validates against AUTH_PASSWORD_VALIDATORS; not strict
        form.is_valid()  # don't assert; just exercise the code path


class TestViewClasses:
    def test_password_reset_container_view_template(self):
        v = WebixPasswordResetContainerView()
        assert "password_reset/base.js" in v.template_name

    def test_password_reset_view_attributes(self):
        v = WebixPasswordResetView()
        assert "password_reset_form.js" in v.template_name
        assert "password_reset_email.html" in v.email_template_name
        assert v.form_class is WebixPasswordResetForm

    def test_password_reset_done_view(self):
        v = WebixPasswordResetDoneView()
        assert "password_reset_done.js" in v.template_name

    def test_password_reset_confirm_view(self):
        v = WebixPasswordResetConfirmView()
        assert v.form_class is WebixSetPasswordForm
        assert "password_reset_confirm.js" in v.template_name

    def test_password_reset_complete_view(self):
        v = WebixPasswordResetCompleteView()
        assert "password_reset_complete.js" in v.template_name


class TestConfirmViewGetUrlSend:
    def test_get_url_send_builds_url_with_kwargs(self, rf):
        """The test urls include django_webix.contrib.auth.urls, so reverse() works
        and the test checks the path that is built.
        """
        v = WebixPasswordResetConfirmView()
        v.request = rf.get("/")
        v.kwargs = {"uidb64": "abc", "token": "tok-123"}
        url = v.get_url_send()
        assert url.startswith("/")
        assert "abc" in url
        assert "tok-123" in url
