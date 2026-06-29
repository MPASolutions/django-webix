"""Import-smoke tests to drive coverage of modules that are otherwise hard to
exercise without a complete HTTP flow (sender views, validator utils, etc.).

These verify the modules can be imported without side-effect crashes.
"""


def test_import_sender_views():
    from django_webix.contrib.sender import views

    assert views is not None


def test_import_sender_utils():
    from django_webix.contrib.sender import utils

    assert utils is not None


def test_import_sender_urls():
    from django_webix.contrib.sender import urls

    assert hasattr(urls, "urlpatterns")


def test_import_validator_utils():
    from django_webix.contrib.validator import utils

    assert utils is not None


def test_import_commands_manager_views():
    from django_webix.contrib.commands_manager import views

    assert views is not None


def test_import_commands_manager_tasks():
    """tasks.py imports Celery which may not be configured here."""
    import pytest

    try:
        from django_webix.contrib.commands_manager import tasks

        assert tasks is not None
    except ImportError as exc:
        pytest.skip(f"Celery configuration missing: {exc}")


def test_import_filter_admin():
    from django_webix.contrib.filter import admin

    assert admin is not None


def test_import_filter_views():
    from django_webix.contrib.filter import views

    assert views is not None


def test_import_tutorial_views():
    from django_webix.contrib.tutorial import views

    assert views is not None


def test_import_tutorial_urls():
    from django_webix.contrib.tutorial import urls

    assert hasattr(urls, "urlpatterns")


def test_import_extra_fields_views():
    from django_webix.contrib.extra_fields import views

    assert views is not None


def test_import_extra_fields_dwadmin():
    from django_webix.contrib.extra_fields import dwadmin

    assert dwadmin is not None


def test_import_formsets_generic():
    from django_webix.forms import formsets_generic

    assert formsets_generic is not None


def test_import_views_user_agent_limit():
    from django_webix.views import views_user_agent_limit

    assert views_user_agent_limit is not None


def test_import_middleware():
    from django_webix import middleware

    assert middleware is not None


def test_import_filters_defaults():
    from django_webix.filters import defaults

    assert defaults is not None


def test_import_utils_filters():
    from django_webix.utils import filters

    assert filters is not None


def test_import_utils_layers():
    from django_webix.utils import layers

    assert layers is not None


def test_import_utils_annotations():
    from django_webix.utils import annotations

    assert annotations is not None


def test_import_actions_groups():
    from django_webix.views.generic import actions_groups

    assert actions_groups is not None


def test_import_templatetags_utils():
    from django_webix.templatetags import django_webix_utils

    assert django_webix_utils is not None


def test_import_admin_options():
    from django_webix.contrib.admin import options

    assert options is not None


def test_import_admin_views():
    from django_webix.contrib.admin import views

    assert views is not None


def test_import_admin_forms():
    from django_webix.contrib.admin import forms

    assert forms is not None


def test_import_admin_django_admin_utils():
    from django_webix.contrib.admin import django_admin_utils

    assert django_admin_utils is not None


def test_import_admin_decorators():
    from django_webix.contrib.admin import decorators

    assert decorators is not None
