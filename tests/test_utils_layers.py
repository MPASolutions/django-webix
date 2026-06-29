"""Cover django_webix/utils/layers.py public helpers.

qxs is not installed in test env, so get_layers short-circuits to [].
Tests document both helpers' behaviour in absence of qxs and exercise
get_model_geo_field_names on a model with no geo fields.
"""
import pytest

from django_webix.utils.layers import (
    geo_field_classes,
    get_layers,
    get_model_geo_field_names,
)
from tests.app_name.models import Author, Book


def test_geo_field_classes_has_expected_keys():
    assert set(geo_field_classes.keys()) >= {
        "POINT",
        "MULTIPOINT",
        "LINESTRING",
        "MULTILINESTRING",
        "POLYGON",
        "MULTIPOLYGON",
        "GEOMETRYCOLLECTION",
        "GEOMETRY",
    }


def test_get_model_geo_field_names_returns_empty_for_non_geo_model():
    assert get_model_geo_field_names(Book) == []
    assert get_model_geo_field_names(Author) == []


def test_get_layers_returns_empty_when_qxs_not_installed():
    """qxs not in INSTALLED_APPS → early return []."""
    assert get_layers(Book) == []


def test_get_layers_with_qxs_layers_argument_when_qxs_absent():
    """Even passing qxs_layers, returns [] because apps.is_installed('qxs') is False."""
    assert get_layers(Book, qxs_layers=["foo"]) == []


def test_get_layers_with_none_model_returns_empty():
    assert get_layers(None) == []


def test_get_layers_with_geo_field_name_filter_when_qxs_absent():
    assert get_layers(Book, geo_field_name="point") == []
