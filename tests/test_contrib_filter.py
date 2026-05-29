"""Tests for django_webix.contrib.filter."""

import pytest
from django.apps import apps


def test_filter_app_loaded():
    assert apps.is_installed("django_webix.contrib.filter")


def test_django_webix_filter_settings_present(settings):
    assert hasattr(settings, "DJANGO_WEBIX_FILTER")
    assert isinstance(settings.DJANGO_WEBIX_FILTER, dict)
    assert "models" in settings.DJANGO_WEBIX_FILTER


def test_webix_filter_model_importable():
    from django_webix.contrib.filter.models import WebixFilter

    assert WebixFilter._meta.app_label == "dwfilter"


def test_webix_filter_manager_importable():
    from django_webix.contrib.filter.managers import WebixFilterManager

    assert WebixFilterManager is not None


def test_from_dict_to_qset_utility_importable():
    from django_webix.utils.filters import from_dict_to_qset

    assert callable(from_dict_to_qset)
