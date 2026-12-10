"""Smoke tests for WebixTabularInlineFormSet and WebixStackedInlineFormSet.

Verify the inline configurations load without error. Full coverage of inline
formset behavior (validation, save, delete) requires Webix-side rendering and
is left for future work.
"""

import re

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


def chapters_badge(content):
    """Number in the badge of the chapters tab of a page"""
    return re.search(r"Chapters <span class='webix_badge'[^>]*><strong>\" \+ (\d+) \+", content).group(1)


def inlines_data(chapters, initial=0):
    """Management forms of the chapters and reviews inlines, with the rows of the chapters"""
    data = {
        "chapters-TOTAL_FORMS": str(len(chapters)),
        "chapters-INITIAL_FORMS": str(initial),
        "chapters-MIN_NUM_FORMS": "0",
        "chapters-MAX_NUM_FORMS": "1000",
        "reviews-TOTAL_FORMS": "0",
        "reviews-INITIAL_FORMS": "0",
        "reviews-MIN_NUM_FORMS": "0",
        "reviews-MAX_NUM_FORMS": "1000",
    }
    for index, row in enumerate(chapters):
        for key, value in row.items():
            data[f"chapters-{index}-{key}"] = value
    return data


@pytest.mark.django_db
def test_badge_of_a_creation_sent_back_counts_the_rows_filled(admin_client):
    """A creation refused by the server comes back with its rows: the badge counts the filled ones not deleted"""
    rows = [
        {"number": "1", "title": "One"},
        {"number": "2", "title": "Two"},
        {"number": "3", "title": "Deleted", "DELETE": "2"},
        {"number": "", "title": ""},
    ]

    response = admin_client.post(reverse("app_name:book.create_inlines"), {"title": "", **inlines_data(rows)})

    assert response.status_code == 200
    assert chapters_badge(response.content.decode()) == "2"


@pytest.mark.django_db
def test_badge_of_a_page_counts_the_saved_rows(admin_client, book, chapters):
    """Update counts the saved rows, a new creation none: the empty rows to fill are not counted"""
    update = admin_client.get(reverse("app_name:book.update_inlines", kwargs={"pk": book.pk})).content.decode()
    create = admin_client.get(reverse("app_name:book.create_inlines")).content.decode()

    assert chapters_badge(update) == str(len(chapters))
    assert chapters_badge(create) == "0"
