"""Tests for the scheduled send of django_webix.contrib.sender.tasks: the clocked PeriodicTask of django_celery_beat
that delivers a message later, its cancel, and the task that delivers it only while it is still scheduled.

django_celery_beat is not in the INSTALLED_APPS of the tests: where the task reads its models they are replaced by a
fake module, so the tests check the values passed to PeriodicTask and ClockedSchedule."""

import copy
import datetime
import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from django.apps import AppConfig
from django.contrib.auth.models import User
from django_webix.contrib.sender import tasks, utils as sender_utils

STORAGE_SEND_METHOD = "storage.django_webix.contrib.sender.send_methods.storage.send"

pytestmark = pytest.mark.django_db


@pytest.fixture
def conf(settings):
    conf = copy.deepcopy(settings.WEBIX_SENDER)
    conf["send_methods"] = [
        {
            "method": "storage",
            "verbose_name": "Storage",
            "function": "django_webix.contrib.sender.send_methods.storage.send",
            "recipients_clean": "django_webix.contrib.sender.send_methods.storage.recipients_clean",
            "presend_check": "django_webix.contrib.sender.send_methods.storage.presend_check",
            "attachments_format": "django_webix.contrib.sender.send_methods.storage.attachments_format",
            "show_in_list": False,
            "show_in_chat": False,
        },
    ]
    with patch.object(sender_utils, "CONF", conf), patch.dict(settings.WEBIX_SENDER, conf):
        yield conf


@pytest.fixture
def beat():
    module = ModuleType("django_celery_beat")
    models = ModuleType("django_celery_beat.models")
    models.ClockedSchedule = MagicMock()
    models.PeriodicTask = MagicMock()
    models.ClockedSchedule.objects.get_or_create.return_value = ("orologio", True)
    module.models = models
    is_installed = tasks.apps.is_installed
    with (
        patch.dict(sys.modules, {"django_celery_beat": module, "django_celery_beat.models": models}),
        patch.object(tasks.apps, "is_installed", lambda name: name == "django_celery_beat" or is_installed(name)),
    ):
        yield models


@pytest.fixture
def scheduled(conf):
    from django_webix.contrib.sender.models import Customer, MessageSent

    user = User.objects.create_user("tasks-sender", password="x")
    customer = Customer.objects.create(name="Mario", user=user)
    return MessageSent.objects.create(
        send_method=STORAGE_SEND_METHOD,
        subject="Oggetto",
        body="Corpo",
        status="scheduled",
        scheduled_data={"recipients": {"dwsender.customer": [customer.pk]}, "session_extra": {"anno": 2026}},
    )


class TestBeatAvailable:
    def test_not_installed(self):
        assert tasks.beat_available() is False

    def test_installed(self, beat):
        assert tasks.beat_available() is True

    @pytest.mark.parametrize("entry", ["django_celery_beat", "django_celery_beat.apps.BeatConfig"])
    def test_installed_by_name_or_by_app_config(self, entry):
        """INSTALLED_APPS can name the application or its AppConfig: the registry has the application either way.

        The registry gets the config without loading the application again, which would register its admin in the
        admin site of the other tests.
        """
        pytest.importorskip("django_celery_beat")
        configs = {**tasks.apps.app_configs, "django_celery_beat": AppConfig.create(entry)}
        with patch.object(tasks.apps, "app_configs", configs):
            assert tasks.beat_available() is True


class TestScheduleMessage:
    def test_without_beat_scheduling_is_refused(self):
        with pytest.raises(RuntimeError, match="django_celery_beat is required"):
            tasks.schedule_message(SimpleNamespace(pk=1))

    def test_one_off_task_replaces_the_old_one(self, beat):
        message_sent = SimpleNamespace(pk=42, scheduled_at=datetime.datetime(2026, 7, 1, 9, 30, tzinfo=datetime.UTC))
        tasks.schedule_message(message_sent)
        beat.PeriodicTask.objects.filter.assert_called_once_with(name="webix_sender:scheduled_message:42")
        beat.PeriodicTask.objects.filter.return_value.delete.assert_called_once_with()
        beat.ClockedSchedule.objects.get_or_create.assert_called_once_with(clocked_time=message_sent.scheduled_at)
        beat.PeriodicTask.objects.create.assert_called_once_with(
            name="webix_sender:scheduled_message:42",
            task="django_webix.contrib.sender.tasks.send_scheduled_message",
            clocked="orologio",
            one_off=True,
            enabled=True,
            kwargs=json.dumps({"message_sent_id": 42}),
        )

    def test_naive_time_is_local_time_turned_into_naive_utc(self, beat, settings):
        settings.TIME_ZONE = "Europe/Rome"
        tasks.schedule_message(SimpleNamespace(pk=1, scheduled_at=datetime.datetime(2026, 7, 1, 9, 30)))
        beat.ClockedSchedule.objects.get_or_create.assert_called_once_with(
            clocked_time=datetime.datetime(2026, 7, 1, 7, 30)
        )


class TestCancelScheduledMessage:
    def test_without_beat_nothing_happens(self):
        assert tasks.cancel_scheduled_message(SimpleNamespace(pk=1)) is None

    def test_task_of_the_message_is_removed(self, beat):
        tasks.cancel_scheduled_message(SimpleNamespace(pk=7))
        beat.PeriodicTask.objects.filter.assert_called_once_with(name="webix_sender:scheduled_message:7")
        beat.PeriodicTask.objects.filter.return_value.delete.assert_called_once_with()


class TestSendScheduledMessage:
    def test_scheduled_message_is_delivered_and_its_task_removed(self, scheduled, beat):
        from django_webix.contrib.sender.models import MessageRecipient

        assert tasks.send_scheduled_message(scheduled.pk) == {"status": "sent"}
        scheduled.refresh_from_db()
        assert scheduled.status == "sent"
        assert scheduled.extra == {"anno": 2026}
        assert MessageRecipient.objects.get(message_sent=scheduled).status == "success"
        beat.PeriodicTask.objects.filter.assert_called_once_with(name=f"webix_sender:scheduled_message:{scheduled.pk}")

    def test_message_no_longer_scheduled_is_skipped(self, scheduled):
        from django_webix.contrib.sender.models import MessageRecipient

        scheduled.status = "sent"
        scheduled.save()
        assert tasks.send_scheduled_message(scheduled.pk) == {"status": "skipped"}
        assert not MessageRecipient.objects.exists()

    def test_missing_message(self, caplog):
        assert tasks.send_scheduled_message(999) == {"status": "missing"}
        assert "MessageSent 999 does not exist" in caplog.text

    def test_sender_not_installed_is_refused(self, scheduled):
        with patch("django.apps.apps.is_installed", return_value=False):
            with pytest.raises(Exception, match="Django Webix Sender is not in INSTALLED_APPS"):
                tasks.send_scheduled_message(scheduled.pk)

    def test_send_method_no_longer_configured_is_not_reported_as_sent(self, scheduled):
        scheduled.send_method = "fax.non.esiste"
        scheduled.save()
        assert tasks.send_scheduled_message(scheduled.pk)["status"] == "failed"
        scheduled.refresh_from_db()
        assert scheduled.status == "scheduled"
