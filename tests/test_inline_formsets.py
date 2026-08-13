"""Smoke tests for WebixTabularInlineFormSet and WebixStackedInlineFormSet.

Verify the inline configurations load without error. Full coverage of inline
formset behavior (validation, save, delete) requires Webix-side rendering and
is left for future work.
"""

import pytest
from django.contrib.auth.models import Permission, User
from django.test import RequestFactory
from django.urls import reverse
from django_webix.forms import WebixModelForm, WebixStackedInlineFormSet
from tests.app_name.models import InlineModel, MyModel


class MetaLeakInlineForm(WebixModelForm):
    """Form declaring Meta.fields as a list, without the parent FK."""

    class Meta:
        model = InlineModel
        fields = ["inline_field"]


class MetaLeakFormClassInline(WebixStackedInlineFormSet):
    model = InlineModel
    form_class = MetaLeakInlineForm


class MetaLeakFieldsInline(WebixStackedInlineFormSet):
    """Inline declaring the field list on the factory instead of a form class."""

    model = InlineModel
    fields = ["inline_field"]


def build_formset(inline_class):
    request = RequestFactory().get("/")
    inline = inline_class(MyModel, request, MyModel(), {}, None)
    return inline.construct_formset()


@pytest.fixture
def inline_user(db):
    user = User.objects.create_user(username="inlineuser", password="12345")
    for codename in ("add_mymodel", "change_mymodel", "view_mymodel"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


@pytest.mark.django_db
def test_create_view_with_inlines_renders(client, inline_user, inline_default_target):
    """MyModelCreateView wires three inlines: InlineModelInline (Tabular),
    InlineStackedModelInline (Stacked), InlineEmptyModelInline (Tabular).
    """
    client.force_login(inline_user)
    response = client.get(reverse("app_name.mymodel.create"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_create_error_view_with_inlines_renders(client, inline_user, inline_default_target):
    """MyModelCreateErrorView wires the same inlines under style='error'."""
    client.force_login(inline_user)
    response = client.get(reverse("app_name.mymodel.create_error"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_declared_form_meta_fields_not_polluted_by_parent_fk():
    """The parent FK appended by Django must not survive in the declaring form class.

    A leaked append is visible half applied by concurrent requests and raises
    FieldError("Unknown field(s) (my_model) specified for InlineModel").
    """
    declared = list(MetaLeakInlineForm.Meta.fields)

    for _ in range(3):
        formset = build_formset(MetaLeakFormClassInline)
        # Django still appends it on the per request form class: inline validation
        # of the FK must keep working.
        assert "my_model" in formset.form._meta.fields

    assert MetaLeakInlineForm.Meta.fields == declared
    assert MetaLeakInlineForm._meta.fields == declared


@pytest.mark.django_db
def test_inline_fields_attribute_not_polluted_by_parent_fk():
    """Same guarantee when the field list is declared on the inline factory."""
    declared = list(MetaLeakFieldsInline.fields)

    for _ in range(3):
        formset = build_formset(MetaLeakFieldsInline)
        assert "my_model" in formset.form._meta.fields

    assert MetaLeakFieldsInline.fields == declared
