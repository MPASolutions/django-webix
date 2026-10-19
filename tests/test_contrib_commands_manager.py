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


def test_arg_elaborate_marks_required_parameters():
    """Required command arguments reach the parameters form with the required flag."""
    from argparse import ArgumentParser

    from django_webix.contrib.commands_manager.views_js import arg_elaborate

    parser = ArgumentParser()
    required = parser.add_argument("--data", type=str, required=True)
    optional = parser.add_argument("--limit", type=str, required=False)
    assert arg_elaborate(required, {})["required"] is True
    assert "required" not in arg_elaborate(optional, {})


def _form_data(parameters):
    """POST data of the command execution form with the given parameters."""
    import json

    return {"description": "Test", "command_name": "clearsessions", "parameters": json.dumps(parameters)}


@pytest.mark.parametrize("form_class", ["CommandExecutionFormCreate", "CommandExecutionFormUpdate"])
@pytest.mark.parametrize("value", [None, "", "  "])
def test_form_rejects_empty_required_parameter(form_class, value):
    """An empty required parameter blocks the save instead of failing later on the worker."""
    from django_webix.contrib.commands_manager import forms

    parameters = [{"field_name": "--data", "data_type": "string", "required": True}]
    if value is not None:
        parameters[0]["value"] = value
    form = getattr(forms, form_class)(data=_form_data(parameters))
    assert not form.is_valid()
    assert "--data" in str(form.errors["parameters"])


@pytest.mark.parametrize(
    "parameters",
    [
        [{"field_name": "--data", "data_type": "string", "required": True, "value": "2026-01-01"}],
        [{"field_name": "--data", "data_type": "int", "required": True, "value": 0}],
        [{"field_name": "--limit", "data_type": "string", "value": ""}],
        [],
    ],
)
def test_form_accepts_filled_or_optional_parameters(parameters):
    """Filled required parameters (zero included), empty optional ones and old rows without the flag pass."""
    from django_webix.contrib.commands_manager.forms import CommandExecutionFormCreate

    form = CommandExecutionFormCreate(data=_form_data(parameters))
    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_task_command_error_is_saved_and_not_raised():
    """A wrong parameter is a user error: it ends up in the output, not in the worker exceptions."""
    from django_webix.contrib.commands_manager.models import CommandExecution
    from django_webix.contrib.commands_manager.tasks import execute_command_task

    ce = CommandExecution.objects.create(
        description="Test",
        command_name="clearsessions",
        parameters=[{"field_name": "--unknown", "data_type": "string", "value": "1"}],
    )
    execute_command_task(ce.id)
    ce.refresh_from_db()
    assert ce.last_execution_state == "error"
    assert "--unknown" in ce.output


@pytest.mark.django_db
def test_task_unexpected_error_is_raised(mocker):
    """Any other error is saved in the output and still raised, so it keeps reaching the error tracking."""
    from django_webix.contrib.commands_manager.models import CommandExecution
    from django_webix.contrib.commands_manager.tasks import execute_command_task

    mocker.patch("django_webix.contrib.commands_manager.tasks.call_command", side_effect=ValueError("boom"))
    ce = CommandExecution.objects.create(description="Test", command_name="clearsessions", parameters=[])
    with pytest.raises(Exception, match="boom"):
        execute_command_task(ce.id)
    ce.refresh_from_db()
    assert ce.last_execution_state == "error"
