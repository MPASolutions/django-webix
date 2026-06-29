"""Functional tests for django_webix.contrib.filter."""

import pytest
from django.contrib.auth.models import User
from django_webix.contrib.filter.models import WebixFilter
from django_webix.utils.filters import from_dict_to_qset
from model_bakery import baker

from tests.app_name.models import Book


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Calvino")


@pytest.mark.django_db
def test_webix_filter_create():
    user = User.objects.create_user("filter-user", password="x")
    wf = WebixFilter.objects.create(
        title="Libri Calvino",
        model="app_name.Book",
        filter={"operator": "AND", "qsets": []},
        insert_user=user,
        visibility="private",
        shared_edit_group=False,
    )
    assert wf.pk is not None
    assert wf.title == "Libri Calvino"
    assert wf.visibility == "private"


@pytest.mark.django_db
def test_webix_filter_get_model_class():
    user = User.objects.create_user("u2", password="x")
    wf = WebixFilter.objects.create(
        title="t",
        model="app_name.Book",
        insert_user=user,
        shared_edit_group=False,
    )
    assert wf.get_model_class() is Book


@pytest.mark.django_db
def test_webix_filter_get_model_class_bogus_raises():
    """get_model_class on non-existent model raises (does not return None).
    Documenting actual behavior; spec gap upstream."""
    user = User.objects.create_user("u3", password="x")
    wf = WebixFilter.objects.create(
        title="t",
        model="nonexistent.Model",
        insert_user=user,
        shared_edit_group=False,
    )
    with pytest.raises((LookupError, AttributeError, ValueError)):
        wf.get_model_class()


@pytest.mark.django_db
def test_from_dict_to_qset_empty(author):
    """Empty qsets returns Q() (matches all books)."""
    baker.make("app_name.Book", title="A", author=author, isbn="z1")
    baker.make("app_name.Book", title="B", author=author, isbn="z2")
    q = from_dict_to_qset({"operator": "AND", "qsets": []}, model=Book)
    assert Book.objects.filter(q).count() == 2


@pytest.mark.django_db
def test_from_dict_to_qset_returns_q_object():
    """Smoke: function returns a Q object, importable, callable.

    Full path-based filter format requires the exact contract used by the
    WebixFilter UI; documenting upstream contract is needed before adding
    deeper assertions on filter semantics.
    """
    from django.db.models import Q

    result = from_dict_to_qset({"operator": "AND", "qsets": []}, model=Book)
    assert isinstance(result, Q)
