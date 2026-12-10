from django import forms
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.commands_manager.models import CommandExecution
from django_webix.forms import WebixModelForm


class CommandParametersMixin:
    """Mixin rejecting a command execution whose required parameters are empty."""

    def clean_parameters(self) -> list[dict] | None:
        """The command parser would fail on the worker: report the missing parameters on save instead."""
        parameters = self.cleaned_data.get("parameters")
        missing = []
        for par in parameters or []:
            value = par.get("value")
            if par.get("required") and (value is None or str(value).strip() == ""):
                missing.append(par["field_name"])
        if missing:
            raise forms.ValidationError(
                _("Required parameters missing: %(parameters)s"),
                code="required_parameters",
                params={"parameters": ", ".join(missing)},
            )
        return parameters

    def set_parameters_element(self, fs: dict) -> None:
        """The parameters are edited in the fields built from the command: their JSON stays hidden behind them."""
        # the package writes a JSON field as JSON text only on PostgreSQL: here it is written on every database
        value = self["parameters"].value()
        fs["parameters"].update({"value": "" if value == "null" else value, "hidden": True})


class CommandExecutionFormCreate(CommandParametersMixin, WebixModelForm):
    """Form to create a command execution, with the parameters built from the command parser."""

    label_width = 150

    class Meta:
        model = CommandExecution
        localized_fields = "__all__"
        fields = ["description", "command_name", "parameters"]

    def get_fieldsets(self, **kwargs) -> list[dict]:
        fs = self.get_elements
        self.set_parameters_element(fs)

        return [
            {"cols": [fs["description"]]},
            {"cols": [fs["command_name"]]},
            {"cols": [{"id": "command_help", "height": 20, "rows": []}]},
            {"cols": [{"id": "form_parameters", "rows": [{}]}, fs["parameters"]]},
        ]


class CommandExecutionFormUpdate(CommandParametersMixin, WebixModelForm):
    """Form to edit a command execution and read its last result."""

    label_width = 150

    class Meta:
        model = CommandExecution
        localized_fields = "__all__"
        fields = ["description", "command_name", "parameters", "last_execution_date", "last_execution_state", "output"]

    def get_fieldsets(self, **kwargs) -> list[dict]:
        fs = self.get_elements
        self.set_parameters_element(fs)

        for field_name in ["last_execution_date", "last_execution_state"]:
            fs[field_name].update({"readonly": "readonly", "disabled": True})

        fs["output"].update({"readonly": "readonly", "labelWidth": 0})

        return [
            {
                "view": "tabview",
                "cells": [
                    {
                        "header": _("Parameters"),
                        "rows": [
                            {"cols": [fs["description"]]},
                            {"cols": [fs["command_name"]]},
                            {"cols": [{"id": "command_help", "height": 20, "rows": []}]},
                            {"cols": [{"id": "form_parameters", "rows": [{}]}, fs["parameters"]]},
                            {"cols": [fs["last_execution_date"], fs["last_execution_state"]]},
                        ],
                    },
                    {
                        "header": _("Output"),
                        "rows": [
                            {"cols": [fs["output"]]},
                        ],
                    },
                ],
            }
        ]
