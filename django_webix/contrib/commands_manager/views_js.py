# noinspection PyUnresolvedReferences
from argparse import Action, _StoreFalseAction, _StoreTrueAction

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.management import get_commands, load_command_class
from django.db.models import QuerySet
from django.http import Http404, HttpRequest, JsonResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django.views.generic import DetailView
from django_webix.contrib.commands_manager.models import CommandExecution
from django_webix.contrib.commands_manager.tasks import COMMON_OPTIONS, execute_command_task

# example fields command parameters
# arguments = [
#     {
#         'field_name' : '', # must match the parameter definition
#         'data_type': 'int', # field type displayed: int (does not expect null, use string), string, bool, combo, date
#         'value': '' # optional, default value, on bool put 0/1
#         'options' : [' ', 'ATTUALE', 'PUBBLICATO'], # on combo only, leave option with space to allow null
#         'pos_id' : id # only for position them with position number, for these field_name it is only visual
#     },
# ]


def arg_elaborate(arg: Action, par: dict) -> dict:
    if arg.help:
        par["help"] = arg.help
    if arg.required:
        par["required"] = True
    if arg.choices is not None:
        par["data_type"] = "choice"
        if arg.required:
            par["options"] = arg.choices
            par["value"] = arg.choices[0]
        else:
            # a copy: the choices of the command must not grow at every request
            par["options"] = list(arg.choices) + [" "]
            par["value"] = " "
    elif arg.type is int:
        if arg.required:
            par["data_type"] = "int"
        else:
            par["data_type"] = "string"
        if arg.default:
            par["value"] = arg.default
    elif type(arg) is _StoreTrueAction or type(arg) is _StoreFalseAction:
        par["data_type"] = "bool"
        par["value"] = 0
    else:
        par["data_type"] = "string"
        if arg.default:
            par["value"] = arg.default
    return par


# for use direct parameters
# if hasattr(command, 'arguments'):
#     return JsonResponse({'parameters': command.arguments}, safe=False)


@method_decorator(login_required, name="dispatch")
class CommandParameters(DetailView):
    def get_object(self, queryset: QuerySet | None = None) -> str:
        command_name = self.kwargs.get("command_name")
        # only the commands offered by the manager describe their options
        if command_name not in get_commands() or command_name not in settings.COMMANDS_MANAGER_ENABLED:
            raise Http404(_("Invalid command name"))
        else:
            return command_name

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        command_name = self.get_object()
        app_name = get_commands()[command_name]
        command = load_command_class(app_name, command_name)
        pars = command.create_parser(app_name, command_name)
        args_p = pars._action_groups[0]._group_actions
        # the options every Django command has are not shown in the form
        args = [arg for arg in pars._action_groups[1]._group_actions if arg.dest not in COMMON_OPTIONS]
        params = []
        for _id, arg_p in zip(range(len(args_p)), args_p):
            par = {"field_name": arg_p.dest, "pos_id": _id}
            arg_elaborate(arg_p, par)
            params.append(par)
        for arg in args:
            par = {
                "field_name": arg.option_strings[-1],
            }
            arg_elaborate(arg, par)
            params.append(par)
        if hasattr(command, "help"):
            params.append({"field_name": "help", "value": command.help})
        return JsonResponse({"parameters": params}, safe=False)


@method_decorator(login_required, name="dispatch")
class CommandExecute(DetailView):
    model = CommandExecution
    # a command can write or load the server: never from a link, only from who can change the executions
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        opts = CommandExecution._meta
        if not request.user.has_perm("{}.change_{}".format(opts.app_label, opts.model_name)):
            raise PermissionDenied
        ce = self.get_object()
        ce.last_execution_state = "started"
        ce.last_execution_date = timezone.now()
        ce.save()
        execute_command_task.delay(ce.id)
        return JsonResponse({"status": True}, safe=False)
