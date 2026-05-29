"""Tests for django_webix.contrib.commands_manager."""

import pytest
from django.apps import apps


def test_commands_manager_app_loaded():
    assert apps.is_installed("django_webix.contrib.commands_manager")


@pytest.mark.django_db
def test_command_execution_create():
    from django_webix.contrib.commands_manager.models import CommandExecution

    ce = CommandExecution.objects.create(
        description="Clean sessions",
        command_name="clearsessions",
        parameters={"verbosity": 1},
    )
    assert ce.pk is not None
    assert ce.last_execution_state == "unknown"
    assert ce.parameters == {"verbosity": 1}


@pytest.mark.django_db
def test_command_execution_str():
    from django_webix.contrib.commands_manager.models import CommandExecution

    ce = CommandExecution.objects.create(description="Test", command_name="clearsessions")
    assert "clearsessions" in str(ce)
    assert "Test" in str(ce)


@pytest.mark.django_db
def test_command_execution_state_choices():
    """Verify the state choices are well-defined."""
    from django_webix.contrib.commands_manager.models import CommandExecution

    field = CommandExecution._meta.get_field("last_execution_state")
    choice_keys = {key for key, _ in field.choices}
    assert {"started", "error", "finished", "unknown"} <= choice_keys
