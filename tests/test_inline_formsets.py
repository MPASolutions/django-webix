"""Smoke tests for WebixTabularInlineFormSet and WebixStackedInlineFormSet.

Verify the inline configurations load without error. Full coverage of inline
formset behavior (validation, save, delete) requires Webix-side rendering and
is left for future work.
"""

import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse


@pytest.fixture
def inline_user(db):
    user = User.objects.create_user(username="inlineuser", password="12345")
    for codename in ("add_mymodel", "change_mymodel", "view_mymodel"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user


@pytest.mark.django_db
def test_create_view_with_inlines_renders(client, inline_user):
    """MyModelCreateView wires three inlines: InlineModelInline (Tabular),
    InlineStackedModelInline (Stacked), InlineEmptyModelInline (Tabular).
    """
    client.force_login(inline_user)
    response = client.get(reverse("app_name.mymodel.create"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_create_error_view_with_inlines_renders(client, inline_user):
    """MyModelCreateErrorView wires the same inlines under style='error'."""
    client.force_login(inline_user)
    response = client.get(reverse("app_name.mymodel.create_error"))
    assert response.status_code == 200
