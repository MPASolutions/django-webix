import datetime
import importlib
from io import StringIO

from django.conf import settings
from django.core.management import CommandError, call_command, get_commands, load_command_class
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.commands_manager.models import CommandExecution

app = importlib.import_module(
    getattr(settings, "CELERY_APP", getattr(settings, "DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY"))
).app

# options every Django command has: the form does not show them and the task does not pass them
COMMON_OPTIONS = [
    "help",
    "version",
    "verbosity",
    "settings",
    "pythonpath",
    "traceback",
    "no_color",
    "force_color",
    "skip_checks",
]


def _ord(e: dict) -> int:
    if "pos_id" in e:
        return e["pos_id"]
    return 100


@app.task(name="Execute command")
def execute_command_task(ce_id: int):
    ce = CommandExecution.objects.filter(id=ce_id).first()
    if ce is None:
        raise Exception(_("Command execution id is not valid"))
    else:
        parameters_pos = []
        parameters = []

        par = ce.parameters
        par.sort(key=_ord)

        for el in par:
            if el["field_name"] != "help":
                if "pos_id" in el:
                    if "value" in el:
                        parameters_pos.append(str(el["value"]))
                else:
                    if el["data_type"] == "bool":
                        if "value" in el and el["value"] == 1:
                            parameters.append(el["field_name"])
                    elif el["data_type"] == "date":
                        if "value" in el and str(el["value"]).strip() != "":
                            parameters.append(
                                el["field_name"]
                                + "="
                                + datetime.date.fromisoformat(el["value"].split("Z")[0]).strftime("%m/%d/%Y")
                            )
                    else:
                        if "value" in el and str(el["value"]).strip() != "":
                            parameters.append(el["field_name"] + "=" + str(el["value"]))

        out = StringIO()

        try:
            # the execution can be older than the setting: only the commands still offered by the manager run
            if ce.command_name not in get_commands() or ce.command_name not in settings.COMMANDS_MANAGER_ENABLED:
                raise CommandError(_("Invalid command name"))
            app_name = get_commands()[ce.command_name]
            parser = load_command_class(app_name, ce.command_name).create_parser(app_name, ce.command_name)
            # the parameters are saved by the client: only the options declared by the command reach it
            options = [
                option_string
                for action in parser._actions
                if action.dest not in COMMON_OPTIONS
                for option_string in action.option_strings
            ]
            for parameter in parameters:
                if parameter.split("=")[0] not in options:
                    raise CommandError(_("Option not allowed: {}").format(parameter.split("=")[0]))
            # after '--' the positional values stay values, also when they start with '-'
            if len(parameters_pos) > 0:
                parameters_pos = ["--"] + parameters_pos
            call_command(ce.command_name, parameters, parameters_pos, stdout=out, stderr=out)
            ce.last_execution_state = "finished"
            ce.output = out.getvalue()
            ce.save()
        except Exception as e:
            ce.last_execution_state = "error"
            ce.output = out.getvalue() + "\n" + str(e)
            ce.save()
            # CommandError is a user error (e.g. missing or wrong parameter), already shown in the output
            if not isinstance(e, CommandError):
                raise Exception(e)
