import datetime

from celery import shared_task
from django.conf import settings
from django.utils import timezone
from django_webix.contrib.sender.send_methods.skebby.exceptions import SkebbyException
from django_webix.contrib.sender.send_methods.skebby.gateway import Skebby

SKEBBY_SEND_METHOD = "skebby.django_webix.contrib.sender.send_methods.skebby.send"


@shared_task
def check_state(order_id: str) -> dict[str, str]:
    from django_webix.contrib.sender.models import MessageSent
    from django_webix.contrib.sender.utils import get_config_from_settings

    if "django_webix.contrib.sender" not in settings.INSTALLED_APPS:
        raise Exception("Django Webix Sender is not in INSTALLED_APPS")

    try:
        message_sent = MessageSent.objects.get(extra__order_id=order_id)
    except MessageSent.DoesNotExist:
        return {"status": "Invalid order id"}

    try:
        # La config (subaccount) viene risolta con user e contesto persistiti sul messaggio:
        # lo stato è interrogabile solo con le stesse credenziali usate all'invio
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
    if "django_webix.contrib.sender" not in settings.INSTALLED_APPS:
        raise Exception("Django Webix Sender is not in INSTALLED_APPS")

    from django_webix.contrib.sender.models import MessageRecipient, MessageSent
    from django_webix.contrib.sender.utils import get_config_from_settings

    # Recupero i messaggi con destinatari in stato unknown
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

    # Raggruppo i messaggi per credenziali risolte: con i subaccount Skebby lo storico è
    # interrogabile solo con le stesse credenziali usate all'invio (user + contesto persistito)
    credential_groups: dict[tuple, list] = {}
    for message_sent in messages_sent:
        config = get_config_from_settings("skebby", user=message_sent.user, context=message_sent.extra)
        key = (config["username"], config["password"], config["sender_string"])
        credential_groups.setdefault(key, []).append(message_sent.pk)

    # Un subaccount con errori non deve bloccare il controllo degli altri
    errors = []
    for (username, password, sender_string), message_sent_ids in credential_groups.items():
        try:
            # Connection
            skebby = Skebby()
            skebby.authentication.session_key(username=username, password=password)

            # Recupero tutti i destinatari con stato unknown di questo gruppo di credenziali
            recipients = (
                MessageRecipient.objects.filter(
                    message_sent_id__in=message_sent_ids,
                    status="unknown",
                )
                .values_list("recipient_address", flat=True)
                .order_by()
                .distinct()
            )

            # Ciclo sui singoli destinatari
            for recipient in recipients:
                # Recupero il messaggio più vecchio di questo destinatario
                date_from = (
                    MessageRecipient.objects.filter(
                        message_sent_id__in=message_sent_ids,
                        status="unknown",
                        recipient_address=recipient,
                    )
                    .values_list("creation_date", flat=True)
                    .order_by("creation_date")
                    .first()
                )

                results = skebby.sms_history.get_sent_sms_to_recipient(
                    recipient=recipient, date_from=date_from.strftime("%Y%m%d000000"), page_size=1000
                )

                for communication in results["rcpthistory"]:
                    if same_sender_name is True and communication["sender"] != sender_string:
                        continue

                    # some times there is no order_id
                    if communication.get("order_id") is None:
                        continue

                    # Estraggo la comunicazione con lo stesso order_id
                    message_recipient = MessageRecipient.objects.filter(
                        message_sent_id__in=message_sent_ids,
                        message_sent__extra__order_id=communication["order_id"],
                        status="unknown",
                        recipient_address=recipient,
                    )

                    # 2 = In attesa
                    # 4 = OK
                    # 9 = Errore generico
                    # 10 = Messaggio scaduto
                    if communication["status"] == 4:
                        message_recipient.update(extra=communication, status="success")
                    elif communication["status"] in [9, 10]:
                        message_recipient.update(extra=communication, status="failed")
                    elif communication["status"] == 2:
                        pass
                    else:
                        raise SkebbyException("Status sconosciuto: {}".format(communication))

        except SkebbyException as e:
            errors.append({"username": username, "status": "{}".format(e)})

    result = {
        "remaining": MessageRecipient.objects.filter(
            message_sent__send_method=SKEBBY_SEND_METHOD, status="unknown"
        )
        .only(MessageRecipient._meta.pk.name)
        .count()
    }
    if len(errors) > 0:
        result["errors"] = errors
    return result
