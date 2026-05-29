"""Tests for django_webix.filters.defaults : three RequestFilter subclasses.

Covers PARAM None/empty branch and active-filter branch for each.
"""
import json

import pytest
from django_filtersmerger.params import DictFilterParams

from django_webix.filters.defaults import (
    DjangoBaseLockedWebixFilter,
    DjangoBaseSqlFilter,
    DjangoBaseWebixFilter,
)
from tests.app_name.models import Book


def _attach_params(flt, params: dict):
    flt.set_params(DictFilterParams(params))
    return flt


def test_django_base_webix_filter_importable():
    assert DjangoBaseWebixFilter is not None


def test_django_base_locked_webix_filter_importable():
    assert DjangoBaseLockedWebixFilter is not None


def test_django_base_webix_filter_is_subclassable():
    class CustomFilter(DjangoBaseWebixFilter):
        pass

    assert issubclass(CustomFilter, DjangoBaseWebixFilter)


def test_param_constants_match_expected():
    assert DjangoBaseLockedWebixFilter.PARAM == "LOCKEDFILTER"
    assert DjangoBaseWebixFilter.PARAM == "filters"
    assert DjangoBaseSqlFilter.PARAM == "sql"


@pytest.mark.django_db
def test_locked_filter_no_param_returns_queryset_unchanged(book):
    qs = Book.objects.all()
    flt = _attach_params(DjangoBaseLockedWebixFilter(), {})
    assert list(flt.filter_queryset(qs)) == list(qs)


@pytest.mark.django_db
def test_locked_filter_empty_string_param_returns_qs_unchanged(book):
    qs = Book.objects.all()
    flt = _attach_params(DjangoBaseLockedWebixFilter(), {"LOCKEDFILTER": ""})
    assert list(flt.filter_queryset(qs)) == list(qs)


@pytest.mark.django_db
def test_locked_filter_applies_when_param_present(book):
    qs = Book.objects.all()
    payload = json.dumps(
        {
            "operator": "AND",
            "qsets": [{"path": "title__icontains", "val": "barone"}],
        }
    )
    flt = _attach_params(DjangoBaseLockedWebixFilter(), {"LOCKEDFILTER": payload})
    result = flt.filter_queryset(qs)
    assert book in result


@pytest.mark.django_db
def test_webix_filter_no_param_returns_qs_unchanged(book):
    qs = Book.objects.all()
    flt = _attach_params(DjangoBaseWebixFilter(), {})
    assert list(flt.filter_queryset(qs)) == list(qs)


@pytest.mark.django_db
def test_webix_filter_empty_string_returns_qs_unchanged(book):
    qs = Book.objects.all()
    flt = _attach_params(DjangoBaseWebixFilter(), {"filters": ""})
    assert list(flt.filter_queryset(qs)) == list(qs)


@pytest.mark.django_db
def test_webix_filter_applies(book):
    qs = Book.objects.all()
    payload = json.dumps(
        {
            "operator": "AND",
            "qsets": [{"path": "title__icontains", "val": "rampante"}],
        }
    )
    flt = _attach_params(DjangoBaseWebixFilter(), {"filters": payload})
    result = flt.filter_queryset(qs)
    assert book in result


@pytest.mark.django_db
def test_sql_filter_no_param_returns_qs_unchanged(book):
    qs = Book.objects.all()
    flt = _attach_params(DjangoBaseSqlFilter(), {})
    assert list(flt.filter_queryset(qs)) == list(qs)


@pytest.mark.django_db
def test_sql_filter_empty_string_returns_qs_unchanged(book):
    qs = Book.objects.all()
    flt = _attach_params(DjangoBaseSqlFilter(), {"sql": ""})
    assert list(flt.filter_queryset(qs)) == list(qs)


@pytest.mark.django_db
def test_sql_filter_applies_extra_where(book):
    qs = Book.objects.all()
    payload = json.dumps(["1=1"])
    flt = _attach_params(DjangoBaseSqlFilter(), {"sql": payload})
    result = flt.filter_queryset(qs)
    assert book in result
