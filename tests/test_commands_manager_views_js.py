"""Tests for the JSON views of django_webix.contrib.commands_manager: the parameters of a management command
described for the Webix form, and the execution started in background.

The commands_manager urls are not in tests/urls.py: they are mounted here with pytest.mark.urls(__name__)."""

from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.urls import include, path, reverse
from django.utils import timezone
from django_webix.contrib.commands_manager import views_js
from django_webix.contrib.commands_manager.models import CommandExecution

urlpatterns = [path("", include("tests.urls")), path("cm/", include("django_webix.contrib.commands_manager.urls"))]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

SHARED_CHOICES = ["giorno", "mese"]


class Command(BaseCommand):
    help = "esporta i dati"

    def add_arguments(self, parser):
        parser.add_argument("tipo", choices=["csv", "xlsx"], help="formato")
        parser.add_argument("anno", type=int)
        parser.add_argument("--livello", choices=["alto", "basso"])
        parser.add_argument("--limite", type=int, default=10)
        parser.add_argument("--quantita", type=int, required=True)
        parser.add_argument("--prova", action="store_true")
        parser.add_argument("--salta", action="store_false")
        parser.add_argument("--nome", default="tutti")
        parser.add_argument("--cartella")


class NoChecksCommand(BaseCommand):
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--anno", type=int, default=2026)


class SharedChoicesCommand(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--periodo", choices=SHARED_CHOICES)


class TupleChoicesCommand(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--periodo", choices=("giorno", "mese"))


@pytest.fixture
def logged(client):
    client.force_login(User.objects.create_user("cm-user", password="x"))
    return client


def parameters(client, command):
    commands = {"esporta": "tests"}
    with (
        patch.object(views_js, "get_commands", return_value=commands),
        patch.object(views_js, "load_command_class", return_value=command),
    ):
        return client.get(reverse("dwcommands_manager.commandexecution.parameters", args=["esporta"]))


class TestCommandParameters:
    def test_every_kind_of_argument_is_described(self, logged):
        response = parameters(logged, Command())
        assert response.status_code == 200
        assert response.json()["parameters"] == [
            {
                "field_name": "tipo",
                "pos_id": 0,
                "help": "formato",
                "required": True,
                "data_type": "choice",
                "options": ["csv", "xlsx"],
                "value": "csv",
            },
            {"field_name": "anno", "pos_id": 1, "required": True, "data_type": "int"},
            {"field_name": "--livello", "data_type": "choice", "options": ["alto", "basso", " "], "value": " "},
            {"field_name": "--limite", "data_type": "string", "value": 10},
            {"field_name": "--quantita", "required": True, "data_type": "int"},
            {"field_name": "--prova", "data_type": "bool", "value": 0},
            {"field_name": "--salta", "data_type": "bool", "value": 0},
            {"field_name": "--nome", "data_type": "string", "value": "tutti"},
            {"field_name": "--cartella", "data_type": "string"},
            {"field_name": "help", "value": "esporta i dati"},
        ]

    def test_unknown_command_is_not_found(self, logged):
        response = logged.get(reverse("dwcommands_manager.commandexecution.parameters", args=["non_esiste"]))
        assert response.status_code == 404

    def test_anonymous_is_sent_to_login(self, client):
        response = client.get(reverse("dwcommands_manager.commandexecution.parameters", args=["esporta"]))
        assert response.status_code == 302
        assert "login" in response["Location"]

    def test_command_without_system_checks_keeps_its_first_option(self, logged):
        response = parameters(logged, NoChecksCommand())
        assert response.json()["parameters"][0] == {"field_name": "--anno", "data_type": "string", "value": 2026}

    def test_shared_choices_are_not_changed(self, logged):
        parameters(logged, SharedChoicesCommand())
        response = parameters(logged, SharedChoicesCommand())
        assert response.json()["parameters"][0]["options"] == ["giorno", "mese", " "]
        assert SHARED_CHOICES == ["giorno", "mese"]

    def test_tuple_choices(self, logged):
        response = parameters(logged, TupleChoicesCommand())
        assert response.json()["parameters"][0]["options"] == ["giorno", "mese", " "]


class TestCommandExecute:
    def test_execution_is_started_in_background(self, logged):
        execution = CommandExecution.objects.create(description="Pulizia", command_name="clearsessions")
        before = timezone.now()
        with patch.object(views_js, "execute_command_task") as task:
            response = logged.get(reverse("dwcommands_manager.commandexecution.execute", args=[execution.pk]))
        assert response.status_code == 200
        assert response.json() == {"status": True}
        task.delay.assert_called_once_with(execution.pk)
        execution.refresh_from_db()
        assert execution.last_execution_state == "started"
        assert execution.last_execution_date >= before

    def test_unknown_execution_is_not_found(self, logged):
        with patch.object(views_js, "execute_command_task") as task:
            response = logged.get(reverse("dwcommands_manager.commandexecution.execute", args=[999]))
        assert response.status_code == 404
        task.delay.assert_not_called()
