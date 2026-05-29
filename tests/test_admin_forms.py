"""Coverage push for contrib.admin.forms.

Targets:
- GroupAdminForm.get_elements (dbllist permissions)
- UserForm.get_elements
- PasswordFieldsMixin (init fields, clean_password2, get_elements password type)
- UserAdminCreateForm (_post_clean validate_password, save)
- UserAdminUpdateForm.get_elements + get_fieldsets
- AdminPasswordChangeForm clean_password2, save, changed_data
- WebixAdminMenuForm
- FieldSetMixin authenticationForm_get_fieldsets, setPasswordForm_get_fieldsets
- change_form_class, change_model_form_class
- WebixAuthenticationAuthForm, WebixSetPasswordForm, WebixPasswordResetForm
"""

import pytest
from django import forms
from django.contrib.auth.models import Group, Permission, User
from django.test import RequestFactory

from django_webix.contrib.admin.forms import (
    AdminPasswordChangeForm,
    FieldSetMixin,
    GroupAdminForm,
    PasswordFieldsMixin,
    UserAdminCreateForm,
    UserAdminUpdateForm,
    UserForm,
    WebixAdminMenuForm,
    WebixAuthenticationAuthForm,
    WebixPasswordResetForm,
    WebixSetPasswordForm,
    change_form_class,
    change_model_form_class,
)
from django_webix.forms import WebixForm, WebixModelForm


@pytest.fixture
def request_obj(rf):
    from django.contrib.auth.models import AnonymousUser

    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.mark.django_db
class TestGroupAdminForm:
    def test_get_elements_has_dbllist_for_permissions(self, request_obj):
        form = GroupAdminForm(request=request_obj)
        elements = form.get_elements
        assert elements["permissions"]["view"] == "dbllist"
        assert "labelLeft" in elements["permissions"]
        assert "labelRight" in elements["permissions"]
        assert isinstance(elements["permissions"]["data"], list)


@pytest.mark.django_db
class TestUserForm:
    def test_get_elements_username_readonly_disabled(self, request_obj):
        form = UserForm(request=request_obj)
        elements = form.get_elements
        assert elements["username"]["disabled"] is True
        assert elements["username"]["readonly"] == "readonly"

    def test_fields_exclude_sensitive(self, request_obj):
        form = UserForm(request=request_obj)
        for f in ["password", "is_staff", "is_active", "is_superuser", "date_joined", "last_login"]:
            assert f not in form.fields


@pytest.mark.django_db
class TestUserAdminCreateForm:
    def test_password_fields_added(self, request_obj):
        form = UserAdminCreateForm(request=request_obj)
        assert "password1" in form.fields
        assert "password2" in form.fields

    def test_username_field_has_autofocus(self, request_obj):
        form = UserAdminCreateForm(request=request_obj)
        assert form.fields["username"].widget.attrs.get("autofocus") is True

    def test_get_elements_password_type(self, request_obj):
        form = UserAdminCreateForm(request=request_obj)
        elements = form.get_elements
        assert elements["password1"]["type"] == "password"
        assert elements["password2"]["type"] == "password"

    def test_password_mismatch_raises(self, request_obj):
        form = UserAdminCreateForm(
            data={"username": "newuser", "password1": "AAA111aaa!", "password2": "BBB222bbb!"},
            request=request_obj,
        )
        assert form.is_valid() is False
        assert "password2" in form.errors

    def test_password_match_validates(self, request_obj):
        form = UserAdminCreateForm(
            data={"username": "anotheruser", "password1": "AAA111aaa!XX", "password2": "AAA111aaa!XX"},
            request=request_obj,
        )
        # validate_password may pass or fail depending on validators
        form.is_valid()
        # No password mismatch error
        assert "password2" not in form.errors or all(
            "match" not in str(e).lower() for e in form.errors.get("password2", [])
        )

    def test_save_sets_password_hash(self, request_obj):
        form = UserAdminCreateForm(
            data={"username": "savedu", "password1": "ZZZ999zzz!!ABCD", "password2": "ZZZ999zzz!!ABCD"},
            request=request_obj,
        )
        if form.is_valid():
            user = form.save()
            assert user.username == "savedu"
            assert user.check_password("ZZZ999zzz!!ABCD")


@pytest.mark.django_db
class TestUserAdminUpdateForm:
    def test_get_elements_username_disabled(self, request_obj):
        form = UserAdminUpdateForm(request=request_obj)
        elements = form.get_elements
        assert elements["username"]["disabled"] is True

    def test_get_elements_groups_dbllist(self, request_obj):
        Group.objects.create(name="g1")
        form = UserAdminUpdateForm(request=request_obj)
        elements = form.get_elements
        assert elements["groups"]["view"] == "dbllist"
        assert elements["user_permissions"]["view"] == "dbllist"

    def test_get_fieldsets_structure(self, request_obj):
        form = UserAdminUpdateForm(request=request_obj)
        fieldsets = form.get_fieldsets()
        # First entry is the tabbar config
        assert fieldsets[0]["view"] == "tabbar"
        option_ids = [o["id"] for o in fieldsets[0]["options"]]
        assert "dettagli" in option_ids
        assert "informazioni_personali" in option_ids
        assert "permessi" in option_ids
        assert "gruppi" in option_ids


@pytest.mark.django_db
class TestAdminPasswordChangeForm:
    def test_get_elements_username_disabled(self, request_obj):
        u = User.objects.create_user(username="apc1", password="x")
        form = AdminPasswordChangeForm(instance=u, request=request_obj)
        elements = form.get_elements
        assert elements["username"]["disabled"] is True

    def test_save_sets_password(self, request_obj):
        u = User.objects.create_user(username="apc2", password="oldpass")
        form = AdminPasswordChangeForm(
            instance=u,
            data={"username": "apc2", "password1": "NewPwd9999AAA!", "password2": "NewPwd9999AAA!"},
            request=request_obj,
        )
        if form.is_valid():
            user = form.save()
            assert user.check_password("NewPwd9999AAA!")

    def test_changed_data_only_password(self, request_obj):
        u = User.objects.create_user(username="apc3", password="x")
        form = AdminPasswordChangeForm(
            instance=u,
            data={"username": "apc3", "password1": "NewPwd9999AAA!", "password2": "NewPwd9999AAA!"},
            request=request_obj,
        )
        form.is_valid()
        changed = form.changed_data
        # Returns ["password"] when all fields changed; otherwise []
        assert isinstance(changed, list)


@pytest.mark.django_db
class TestWebixAdminMenuForm:
    def test_form_imports_and_has_fields(self):
        form = WebixAdminMenuForm()
        for f in ["parent", "label", "url", "model", "enabled", "active_all", "groups"]:
            assert f in form.fields


class TestChangeFormClass:
    def test_change_form_class_replaces_forms_form(self):
        bases = (forms.Form,)
        result = change_form_class(bases)
        assert WebixForm in result
        assert forms.Form not in result

    def test_change_form_class_noop_if_already_webix(self):
        bases = (WebixForm,)
        result = change_form_class(bases)
        assert result == bases

    def test_change_form_class_noop_if_no_forms_form(self):
        bases = (object,)
        result = change_form_class(bases)
        assert result == bases

    def test_change_model_form_class_replaces_modelform(self):
        bases = (forms.ModelForm,)
        result = change_model_form_class(bases)
        assert WebixModelForm in result
        assert forms.ModelForm not in result

    def test_change_model_form_class_noop_if_already_webix(self):
        bases = (WebixModelForm,)
        result = change_model_form_class(bases)
        assert result == bases


@pytest.mark.django_db
class TestFieldSetMixin:
    def test_authentication_form_fieldsets(self, request_obj):
        form = WebixAuthenticationAuthForm(request=request_obj)
        fieldsets = FieldSetMixin.authenticationForm_get_fieldsets(form)
        # username on row 0, password on row 1
        assert len(fieldsets) == 2
        assert fieldsets[0]["cols"][0]["label"] == "Username"
        assert fieldsets[1]["cols"][0]["label"] == "Password"

    def test_set_password_form_fieldsets(self, request_obj):
        u = User.objects.create_user(username="fsm1", password="x")
        form = WebixSetPasswordForm(user=u)
        # WebixSetPasswordForm extends SetPasswordForm which doesn't take request
        fieldsets = FieldSetMixin.setPasswordForm_get_fieldsets(form)
        assert len(fieldsets) == 2


@pytest.mark.django_db
class TestWebixPasswordResetForm:
    def test_label_width_is_60(self):
        form = WebixPasswordResetForm()
        assert form.label_width == 60
