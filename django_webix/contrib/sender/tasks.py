import datetime
import json
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

try:
    from celery import shared_task
except ImportError:  # celery is an optional dependency of the library

    def shared_task(func):
        return func


# Send method tasks live in their own packages: importing them here registers them in the
# worker together with the sender ones (autodiscover only loads <app>.tasks).
try:
    from django_webix.contrib.sender.send_methods.skebby.tasks import check_state, check_state_history  # noqa: F401
except ImportError:  # celery is an optional dependency of the library
    pass


logger = logging.getLogger(__name__)

NAME_PREFIX = "webix_sender:scheduled_message:"

# Dotted path of the task, used both as `PeriodicTask.task` and for autodiscovery
TASK_PATH = "django_webix.contrib.sender.tasks.send_scheduled_message"


def _periodic_task_name(message_sent_id) -> str:
    return "{}{}".format(NAME_PREFIX, message_sent_id)


def beat_available() -> bool:
    """
    True only if `django_celery_beat` is installed and enabled: scheduling relies on
    `PeriodicTask` + `ClockedSchedule`, so without it scheduling must be refused while
    immediate send keeps working.
    """
    if "django_celery_beat" not in settings.INSTALLED_APPS:
        return False
    try:
        import django_celery_beat.models  # noqa: F401
    except ImportError:
        return False
    return True


def schedule_message(message_sent) -> None:
    """
    Create (or recreate) the one-off clocked PeriodicTask that will deliver `message_sent`
    at `message_sent.scheduled_at`. The deterministic name (based on the pk) makes this
    safe for reschedule/cancel. Must be called after the MessageSent has been committed.
    """
    if not beat_available():
        raise RuntimeError("Scheduling not available: django_celery_beat is required")

    from django_celery_beat.models import ClockedSchedule, PeriodicTask

    name = _periodic_task_name(message_sent.pk)
    # Remove obsolete tasks for this message (reschedule-safe)
    PeriodicTask.objects.filter(name=name).delete()

    # django_celery_beat's clocked() interprets naive datetimes as UTC (celery
    # maybe_make_aware with naive_as_utc=True): with USE_TZ=False the project works
    # in naive local time, so convert to naive UTC or the task fires with the
    # UTC-offset delay (e.g. 2h late with Europe/Rome in summer).
    clocked_time = message_sent.scheduled_at
    if timezone.is_naive(clocked_time):
        clocked_time = (
            timezone.make_aware(clocked_time, timezone.get_default_timezone())
            .astimezone(datetime.timezone.utc)
            .replace(tzinfo=None)
        )

    clocked, _ = ClockedSchedule.objects.get_or_create(clocked_time=clocked_time)
    PeriodicTask.objects.create(
        name=name,
        task=TASK_PATH,
        clocked=clocked,
        one_off=True,
        enabled=True,
        kwargs=json.dumps({"message_sent_id": message_sent.pk}),
    )


def cancel_scheduled_message(message_sent) -> None:
    """Remove the scheduled PeriodicTask for a message (soft cancel: the task also skips
    any MessageSent whose status is no longer 'scheduled')."""
    if not beat_available():
        return
    from django_celery_beat.models import PeriodicTask

    PeriodicTask.objects.filter(name=_periodic_task_name(message_sent.pk)).delete()


@shared_task
def send_scheduled_message(message_sent_id) -> dict:
    """Deliver a previously scheduled message. Triggered by the clocked PeriodicTask."""
    from django_webix.contrib.sender.models import MessageSent
    from django_webix.contrib.sender.utils import deliver_message

    if "django_webix.contrib.sender" not in settings.INSTALLED_APPS:
        raise Exception("Django Webix Sender is not in INSTALLED_APPS")

    with transaction.atomic():
        try:
            message_sent = MessageSent.objects.select_for_update().get(pk=message_sent_id)
        except MessageSent.DoesNotExist:
            logger.warning("send_scheduled_message: MessageSent %s does not exist", message_sent_id)
            return {"status": "missing"}

        # Idempotency: only deliver messages still scheduled (guards against double runs / cancel)
        if message_sent.status != "scheduled":
            return {"status": "skipped"}

        data = message_sent.scheduled_data or {}
        result, code = deliver_message(
            message_sent,
            data.get("recipients", {}),
            data.get("typology"),
            session_extra=data.get("session_extra"),
            request=None,
        )

    if code != 200:
        # not delivered: the message stays scheduled and the result of the task says why
        return {"status": "failed", "detail": str(result.get("status"))}

    # Clean up the (now disabled) one-off task
    cancel_scheduled_message(message_sent)
    return {"status": "sent"}
