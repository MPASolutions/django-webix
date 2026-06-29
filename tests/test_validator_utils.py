"""Tests for django_webix.contrib.validator.utils helpers."""

import pytest

from django_webix.contrib.validator import utils


def test_mime_dict_contains_xlsx():
    assert "xlsx" in utils.MIME
    assert any(
        "spreadsheetml" in m for m in utils.MIME["xlsx"]
    )


def test_mime_dict_contains_xls():
    assert "xls" in utils.MIME
    assert "application/vnd.ms-excel" in utils.MIME["xls"]


def test_mime_dict_contains_csv():
    assert "csv" in utils.MIME
    assert "text/csv" in utils.MIME["csv"]


def test_utils_module_exports_callables():
    """Smoke: utility names are callable or constants."""
    public = [n for n in dir(utils) if not n.startswith("_")]
    assert len(public) > 0
    assert "MIME" in public
