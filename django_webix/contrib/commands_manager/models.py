from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


def get_command_choices() -> list[tuple[str, str]]:
    """
    Commands that can be executed, read from the setting when they are needed: the migrations keep this function
    instead of the commands of the project that generated them
    """
    return [(i, i) for i in settings.COMMANDS_MANAGER_ENABLED]


class CommandExecution(models.Model):
    description = models.CharField(_("Description"), max_length=64)
    command_name = models.CharField(_("Command name"), max_length=64, choices=get_command_choices)
    parameters = models.JSONField(_("Parameters"), blank=True, null=True)
    insert_date = models.DateTimeField(_("Insert date"), auto_now_add=True)
    last_execution_date = models.DateTimeField(_("Last Execution"), blank=True, null=True)
    last_execution_state = models.CharField(
        max_length=32,
        choices=(
            ("started", _("Started")),
            ("error", _("Error")),
            ("finished", _("Finished")),
            ("unknown", _("Unknown")),
        ),
        default="unknown",
    )
    output = models.TextField(_("Output"), blank=True, null=True)

    class Meta:
        verbose_name = _("Command execution")
        verbose_name_plural = _("Commands executions")

    def __str__(self) -> str:
        return self.command_name + ": " + self.description
