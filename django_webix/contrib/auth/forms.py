from collections.abc import Generator

from django import forms
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.contrib.auth.models import AbstractBaseUser
from django.utils.translation import gettext_lazy as _
from django_webix.forms import WebixForm


class WebixPasswordResetForm(PasswordResetForm, WebixForm):
    username = forms.CharField(label=_("Username"), required=False, widget=forms.HiddenInput())

    def get_users(self, email: str) -> Generator[AbstractBaseUser, None, None]:
        """The users that Django would send the reset to, only the one with the username given when there is one"""
        username = self.cleaned_data.get("username")
        for user in super().get_users(email):
            if username and user.get_username() != username:
                continue
            yield user

    def clean(self) -> dict[str, str]:
        email = self.cleaned_data.get("email")
        if len(list(self.get_users(email))) > 1:
            self.add_error("username", _("Enter your username"))
            self.fields["username"].widget = forms.TextInput()
        return self.cleaned_data


class WebixSetPasswordForm(SetPasswordForm, WebixForm):
    pass
