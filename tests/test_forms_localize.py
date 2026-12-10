"""Fields are always localized: Django 6 removed the USE_L10N setting."""

import pytest
from django import forms as django_forms
from django_webix.forms import WebixForm, WebixModelForm
from tests.app_name.models import Author


class LocalizeForm(WebixForm):
    amount = django_forms.DecimalField()


class LocalizeModelForm(WebixModelForm):
    class Meta:
        model = Author
        fields = ["name"]


@pytest.fixture
def no_use_l10n(settings):
    """Project settings as Django 6 writes them, without USE_L10N."""
    if hasattr(settings, "USE_L10N"):
        del settings.USE_L10N


@pytest.mark.django_db
@pytest.mark.parametrize("form_class", [LocalizeForm, LocalizeModelForm])
def test_fields_localized_without_use_l10n(no_use_l10n, form_class):
    form = form_class()
    for field in form.fields.values():
        assert field.localize is True
        assert field.widget.is_localized is True
