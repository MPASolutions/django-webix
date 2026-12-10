import datetime

from django.apps import apps
from django.utils import timezone
from django_webix.contrib.sender.send_methods.skebby.exceptions import SkebbyException
from django_webix.contrib.sender.send_methods.skebby.gateway import Skebby

try:
    from celery import shared_task
except ModuleNotFoundError as e:  # celery is in the sender extra
    raise ImportError("The Skebby tasks need celery: pip install django-webix[sender]") from e

SKEBBY_SEND_METHOD = "skebby.django_webix.contrib.sender.send_methods.skebby.send"


@shared_task
def check_state(order_id: str) -> dict[str, str]:
    from django_webix.contrib.sender.models import MessageSent
    from django_webix.contrib.sender.utils import get_config_from_settings

    if not apps.is_installed("django_webix.contrib.sender"):
        raise Exception("Django Webix Sender is not in INSTALLED_APPS")

    try:
        message_sent = MessageSent.objects.get(extra__order_id=order_id)
    except MessageSent.DoesNotExist:
        return {"status": "Invalid order id"}

    try:
        # The config (subaccount) is resolved with the user and the context stored on the message:
        # the status can be queried only with the same credentials used to send it
        CONFIG_SKEBBY = get_config_from_settings("skebby", user=message_sent.user, context=message_sent.extra)

        skebby = Skebby()
        skebby.authentication.session_key(username=CONFIG_SKEBBY["username"], password=CONFIG_SKEBBY["password"])

        if message_sent.messagerecipient_set.filter(status="unknown").exists():
            response = skebby.sms_send.get_sms_state(order_id)

            for recipient in response["recipients"]:
                _recipients = message_sent.messagerecipient_set.filter(
                    recipient_address=recipient["destination"], status="unknown"
                )
                for r in _recipients:
                    if recipient["status"] in ["SENT", "DLVRD"]:
                        r.status = "success"
                    elif recipient["status"] in ["WAITING", "WAIT4DLVR", "SCHEDULED"]:
                        r.status = "unknown"
                    else:
                        r.status = "failed"
                    r.extra = recipient
                    r.save()
                message_sent.save()
            if not message_sent.messagerecipient_set.filter(status="unknown").exists():
                return {"status": "all_updated"}
        else:
            return {"status": "all_updated"}
        return {"status": "incomplete"}
    except SkebbyException as e:
        return {"status": e}


@shared_task
def check_state_history(same_sender_name: bool = True, days: int | None = None) -> dict:
    if not apps.is_installed("django_webix.contrib.sender"):
        raise Exception("Django Webix Sender is not in INSTALLED_APPS")

    from django_webix.contrib.sender.models import MessageRecipient, MessageSent
    from django_webix.contrib.sender.utils import get_config_from_settings

    # Messages with recipients in unknown status
    messages_sent = (
        MessageSent.objects.filter(
            send_method=SKEBBY_SEND_METHOD,
            messagerecipient__status="unknown",
        )
        .select_related("user")
        .distinct()
    )
    if days is not None:
        messages_sent = messages_sent.filter(creation_date__gte=timezone.now() - datetime.timedelta(days=days))

    # Messages grouped by resolved credentials: with Skebby subaccounts the history can be
    # queried only with the same credentials used to send (user + stored context)
    credential_groups: dict[tuple, list] = {}
    for message_sent in messages_sent:
        config = get_config_from_settings("skebby", user=message_sent.user, context=message_sent.extra)
        key = (config["username"], config["password"], config["sender_string"])
        credential_groups.setdefault(key, []).append(message_sent.pk)

    # A subaccount with errors must not stop the check of the others
    errors = []
    for (username, password, sender_string), message_sent_ids in credential_groups.items():
        try:
            # Connection
            skebby = Skebby()
            skebby.authentication.session_key(username=username, password=password)

            # One read per group of credentials. Each recipient needs the date of its oldest
            # message and the map order_id -> rows to update: building them here avoids querying
            # the database inside the loop over the history, where they cost one query for every
            # SMS returned by Skebby (up to 1000 per recipient), almost always without a match.
            da_aggiornare: dict[str, dict] = {}
            for pk, indirizzo, creazione, order_id in MessageRecipient.objects.filter(
                message_sent_id__in=message_sent_ids,
                status="unknown",
            ).values_list("pk", "recipient_address", "creation_date", "message_sent__extra__order_id"):
                dati = da_aggiornare.setdefault(indirizzo, {"date_from": creazione, "per_order_id": {}})
                if creazione < dati["date_from"]:
                    dati["date_from"] = creazione
                if order_id is not None:
                    # order_id is compared as a string because in the JSON it can be a number
                    # or a text, while Skebby always returns it as text
                    dati["per_order_id"].setdefault(str(order_id), []).append(pk)

            # Loop over the single recipients
            for recipient, dati in da_aggiornare.items():
                results = skebby.sms_history.get_sent_sms_to_recipient(
                    recipient=recipient, date_from=dati["date_from"].strftime("%Y%m%d000000"), page_size=1000
                )

                for communication in results["rcpthistory"]:
                    if same_sender_name is True and communication["sender"] != sender_string:
                        continue

                    # some times there is no order_id
                    if communication.get("order_id") is None:
                        continue

                    # The history also holds SMS closed in the past: without a match
                    # there is nothing to update
                    order_id = str(communication["order_id"])
                    pks = dati["per_order_id"].get(order_id)
                    if not pks:
                        continue

                    # 2 = Waiting
                    # 4 = OK
                    # 9 = Generic error
                    # 10 = Message expired
                    if communication["status"] == 4:
                        nuovo_stato = "success"
                    elif communication["status"] in [9, 10]:
                        nuovo_stato = "failed"
                    elif communication["status"] == 2:
                        continue
                    else:
                        raise SkebbyException("Status sconosciuto: {}".format(communication))

                    # the condition on the status stays even when filtering by primary key: the rows
                    # were read at the start of the loop and meanwhile another process may
                    # have closed them
                    MessageRecipient.objects.filter(pk__in=pks, status="unknown").update(
                        extra=communication, status=nuovo_stato
                    )
                    # once updated the rows are no longer in unknown status
                    del dati["per_order_id"][order_id]

        except SkebbyException as e:
            errors.append({"username": username, "status": "{}".format(e)})

    result = {
        "remaining": MessageRecipient.objects.filter(message_sent__send_method=SKEBBY_SEND_METHOD, status="unknown")
        .only(MessageRecipient._meta.pk.name)
        .count()
    }
    if len(errors) > 0:
        result["errors"] = errors
    return result
