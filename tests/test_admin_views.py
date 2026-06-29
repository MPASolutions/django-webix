"""Coverage push for contrib.admin.views.

UserUpdate.get_object, PasswordResetConfirmViewCustom.form_valid,
PasswordChangeViewCustom.form_valid (ValidationError path)."""

from unittest.mock import MagicMock, patch

import pytest
from django.contrib.auth.forms import AdminPasswordChangeForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.http import Http404
from django.test import RequestFactory

from django_webix.contrib.admin.views import (
    PasswordChangeViewCustom,
    PasswordResetConfirmViewCustom,
    UserUpdate,
)


@pytest.mark.django_db
class TestUserUpdate:
    def test_get_object_returns_request_user(self):
        u = User.objects.create_user(username="uu1", password="x")
        request = RequestFactory().get("/")
        request.user = u

        view = UserUpdate()
        view.request = request
        view.kwargs = {}
        view.object = None

        obj = view.get_object()
        assert obj.pk == u.pk

    def test_get_object_returns_cached(self):
        u = User.objects.create_user(username="uu2", password="x")
        request = RequestFactory().get("/")
        request.user = u

        view = UserUpdate()
        view.request = request
        view.kwargs = {}
        view.object = u

        # When self.object is already set, returns it without querying
        assert view.get_object() is u

    def test_get_object_raises_404_when_user_not_in_queryset(self):
        u = User.objects.create_user(username="uu3", password="x")
        u_other = User.objects.create_user(username="uu_other", password="x")
        request = RequestFactory().get("/")
        request.user = u

        view = UserUpdate()
        view.request = request
        view.kwargs = {}
        view.object = None

        with patch.object(view, "get_queryset", return_value=User.objects.filter(pk=u_other.pk)):
            with pytest.raises(Http404):
                view.get_object()


class TestPasswordResetConfirmViewCustom:
    def test_form_valid_catches_validation_error(self):
        view = PasswordResetConfirmViewCustom()
        view.request = RequestFactory().post("/")
        view.kwargs = {}

        form = MagicMock(spec=SetPasswordForm)
        form.add_error = MagicMock()

        with patch.object(
            PasswordResetConfirmViewCustom.__bases__[0],
            "form_valid",
            side_effect=ValidationError("bad"),
        ), patch.object(view, "get_context_data", return_value={"form": form}), patch.object(
            view, "render_to_response", return_value=MagicMock()
        ) as mock_render:
            view.form_valid(form)
            form.add_error.assert_called_once()
            mock_render.assert_called_once()


class TestPasswordChangeViewCustom:
    def test_init_sets_admin_password_change_form(self):
        view = PasswordChangeViewCustom()
        # gdpr not installed → falls back to AdminPasswordChangeForm
        assert view.form_class.__name__ == "AdminPasswordChangeForm"

    def test_form_valid_catches_validation_error(self):
        view = PasswordChangeViewCustom()
        view.request = RequestFactory().post("/")
        view.kwargs = {}

        form = MagicMock(spec=PasswordChangeForm)
        form.add_error = MagicMock()

        with patch.object(
            PasswordChangeViewCustom.__bases__[0],
            "form_valid",
            side_effect=ValidationError("err"),
        ), patch.object(view, "get_context_data", return_value={"form": form}), patch.object(
            view, "render_to_response", return_value=MagicMock()
        ) as mock_render:
            view.form_valid(form)
            form.add_error.assert_called_once()
            mock_render.assert_called_once()
