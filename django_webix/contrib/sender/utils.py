from typing import TYPE_CHECKING

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Q, Value
from django.utils.module_loading import import_string
from django.utils.text import capfirst, format_lazy
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.sender.models import DjangoWebixSender, MessageRecipient, MessageSent

if TYPE_CHECKING:
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.db.models import QuerySet
    from django.http import HttpRequest

CONF = getattr(settings, "WEBIX_SENDER", None)


def user_can_send(user: "AbstractBaseUser") -> bool:
    if user.is_anonymous:
        return False

    if hasattr(user, "webix_sender_can_send"):
        if callable(user.webix_sender_can_send):
            return user.webix_sender_can_send()
        else:
            return user.webix_sender_can_send

    if (
        "groups_can_send" in CONF
        and not user.groups.intersection(Group.objects.filter(name__in=CONF["groups_can_send"])).exists()
    ):
        return False
    return True


def get_messages_limit_user(
    queryset: "QuerySet", request: "HttpRequest", only_list_enable: bool = False
) -> "QuerySet":
    qset = Q()
    for recipient_config in CONF["recipients"]:
        app_label, model = recipient_config["model"].lower().split(".")
        model_class = apps.get_model(app_label=app_label, model_name=model)
        recipient_queryset = model_class.objects.all()
        recipient_queryset = recipient_queryset.select_related(*model_class.get_select_related())
        recipient_queryset = recipient_queryset.prefetch_related(*model_class.get_prefetch_related())
        recipient_queryset = recipient_queryset.filter(model_class.get_filters_viewers(request.user, request=request))
        qset |= Q(**{"{}_message_recipients__in".format(model): recipient_queryset})
    queryset = queryset.filter(qset)

    if only_list_enable:
        methods_show = [
            "{}.{}".format(i["method"], i["function"])
            for i in filter(lambda x: x["show_in_list"] is True, CONF["send_methods"])
        ]
        queryset = queryset.filter(message_sent__send_method__in=methods_show)

    return queryset


def get_messages_read_required(request: "HttpRequest", queryset: "QuerySet | None" = None) -> "QuerySet":
    """
    Get queryset of messages not read where reading is required

    :param request: request
    :param queryset: initial MessageRecipient queryset
    :return: queryset
    """

    if queryset is None:
        queryset = MessageRecipient.objects.all()

    # Only sent messages
    queryset = queryset.filter(message_sent__status="sent")

    # Limit filter by user
    queryset = get_messages_limit_user(queryset, request)

    # filter for read required
    send_methods_read_required = []
    for send_method in CONF["send_methods"]:
        if send_method.get("read_required", False):
            # MessageSent.send_method stores "<method>.<function>"
            send_methods_read_required.append("{}.{}".format(send_method["method"], send_method["function"]))
    queryset = queryset.filter(
        Q(message_sent__send_method__in=send_methods_read_required)
        | Q(message_sent__typology__read_required=True)
        | Q(message_sent__read_required=True)
    )

    # get only not read messages
    queryset = queryset.exclude(message_sent__messageuserread__user_id=Value(request.user.pk))
    return queryset.distinct().order_by("-creation_date")


def get_extra_context(request: "HttpRequest | None") -> dict | None:
    """
    Build the extra context to persist on the message, as configured in `WEBIX_SENDER["extra"]`:
    - "session": list of session keys copied as `{key: request.session.get(key)}`
    - "function": dotted path of a callable `(request) -> dict`, merged over the session keys
    Both are optional and combinable. Returns None without a request.
    """
    if request is None:
        return None
    extra_conf = CONF.get("extra", {})
    context = None
    if "session" in extra_conf:
        context = {}
        for key in extra_conf["session"]:
            context[key] = request.session.get(key)
    if "function" in extra_conf:
        if context is None:
            context = {}
        context.update(import_string(extra_conf["function"])(request) or {})
    return context


def get_config_from_settings(
    method: str, user: "AbstractBaseUser | None" = None, context: dict | None = None
) -> dict | None:
    """
    Resolve the config of a send method. A callable config (dotted path) receives the user and
    the extra context persisted on the message (`MessageSent.extra`), so it can be resolved both
    with and without a request (celery tasks, management commands).
    """
    config = next((item for item in settings.WEBIX_SENDER["send_methods"] if item["method"] == method), {}).get(
        "config"
    )

    if isinstance(config, str):
        config = import_string(config)(user=user, context=context)
    return config


def get_visible_recipients(recipients: dict[str, list[int]], request: "HttpRequest") -> dict[str, list[int]]:
    """
    The ids of `recipients` that the user of the request finds in the recipient list (`get_filters_viewers`).
    The ids sent by the client are not trusted: without this a user could write to recipients of others.
    A payload that is not `{'<app_label>.<model>': [<id>, ...]}` raises LookupError, TypeError or ValueError.
    """
    if not isinstance(recipients, dict):
        raise TypeError("Recipients must be a dict")
    visible = {}
    for key, value in recipients.items():
        app_label, model = key.lower().split(".")
        model_class = apps.get_model(app_label=app_label, model_name=model)
        if not issubclass(model_class, DjangoWebixSender):
            raise TypeError("{}.{} is not subclass of `DjangoWebixSender`".format(app_label, model))
        # a string would be read one character at a time as a list of ids
        if not isinstance(value, list):
            raise TypeError("The ids of {}.{} must be a list".format(app_label, model))
        queryset = model_class.objects.filter(pk__in=value)
        queryset = queryset.filter(model_class.get_filters_viewers(request.user, request=request))
        visible[key] = list(queryset.values_list("pk", flat=True))
    return visible


def _resolve_recipients_instances(recipients: dict[str, list[int]]) -> list:
    """Resolve the recipient instances (and their related contacts) from a
    `{'<app_label>.<model>': [<id>, ...]}` dict. No request needed, so it can run
    inside a celery task for a deferred (scheduled) send."""
    # 1.a Recupero la lista delle istanze a cui inviare il messaggio (modello, lista destinatari)
    _recipients_instance = []
    for key, value in recipients.items():
        app_label, model = key.lower().split(".")
        model_class = apps.get_model(app_label=app_label, model_name=model)
        if not issubclass(model_class, DjangoWebixSender):
            raise Exception("{}.{} is not subclass of `DjangoWebixSender`".format(app_label, model))
        _recipients_instance += list(model_class.objects.filter(pk__in=value))
    _recipients_instance = list(set(_recipients_instance))

    # 1.b Recupero i contatti collegati ai destinatari principali
    # Iterate over a copy: appended related contacts must not be visited again (a cycle would grow forever)
    for _recipient in list(_recipients_instance):
        if hasattr(_recipient, "get_sms_related"):
            for related in _recipient.get_sms_related:
                if not issubclass(related.__class__, DjangoWebixSender):
                    raise Exception(_("Related is not subclass of `DjangoWebixSender`"))
                _recipients_instance.append(related)
        if hasattr(_recipient, "get_email_related"):
            for related in _recipient.get_email_related:
                if not issubclass(related.__class__, DjangoWebixSender):
                    raise Exception(_("Related is not subclass of `DjangoWebixSender`"))
                _recipients_instance.append(related)
    return list(set(_recipients_instance))


def _get_send_method_conf(send_method: str) -> tuple[str, str, dict | None]:
    """Split `send_method` into (method, function) and return the matching configuration
    from `WEBIX_SENDER["send_methods"]` (or None if not found)."""
    method, function = send_method.split(".", 1)
    send_method_conf = None
    for _send_method in CONF["send_methods"]:
        if _send_method["method"] == method and _send_method["function"] == function:
            send_method_conf = _send_method
    return method, function, send_method_conf


def _clean_recipients(_recipients_instance: list, send_method_conf: dict, request: "HttpRequest | None") -> dict:
    """Build the {valids, duplicates, invalids} dict of (recipient, address) tuples for a
    send method, running its `recipients_clean` callable."""
    _recipients = {
        "valids": {"recipients": [], "address": []},
        "duplicates": {"recipients": [], "address": []},
        "invalids": {"recipients": [], "address": []},
    }
    recipients_clean = import_string(send_method_conf["recipients_clean"])
    recipients_clean(_recipients_instance, _recipients, request)

    # Convert dict in list of tuples
    _recipients["valids"] = list(zip(_recipients["valids"]["recipients"], _recipients["valids"]["address"]))
    _recipients["duplicates"] = list(
        zip(_recipients["duplicates"]["recipients"], _recipients["duplicates"]["address"])
    )
    _recipients["invalids"] = list(zip(_recipients["invalids"]["recipients"], _recipients["invalids"]["address"]))
    return _recipients


def _perform_send(
    method: str,
    function: str,
    _recipients: dict,
    message_sent: "MessageSent",
    request: "HttpRequest | None",
    session_extra: dict | None = None,
) -> tuple[dict, int]:
    """Run the send method function on an already-persisted MessageSent, persisting any
    extra params and flipping a scheduled message to 'sent'."""
    send_function = import_string(function)
    result = send_function(_recipients, message_sent.subject, message_sent.body, message_sent, request)
    status = format_lazy("{method} sent", method=capfirst(method.strip()))

    changed = False
    # Add optional extra params
    if session_extra is not None and isinstance(session_extra, dict):
        if result.extra is None:
            result.extra = {}
        result.extra.update(session_extra)
        changed = True
    if result.status == "scheduled":
        result.status = "sent"
        changed = True
    if changed:
        result.save()

    return {"status": status, "extra": result.extra}, 200


def deliver_message(
    message_sent: "MessageSent",
    recipients: dict[str, list[int]],
    typology: int | None = None,
    session_extra: dict | None = None,
    request: "HttpRequest | None" = None,
) -> tuple[dict, int]:
    """
    Deliver an already-created MessageSent. Used for the deferred (scheduled) send: the
    recipients are resolved and cleaned at delivery time (so addresses/contacts are fresh)
    and the message is sent reusing the configured send method function.

    :param message_sent: the MessageSent to deliver (subject/body/send_method already set)
    :param recipients: Dict {'<app_label>.<model>': [<id>, <id>]}
    :param typology: MessageTypology ID (already stored on message_sent, kept for symmetry)
    :param session_extra: optional extra params to merge into message_sent.extra
    :param request: optional request (None when run from a celery task)
    :return: Tuple[Dict, Code]
    """
    method, function, send_method_conf = _get_send_method_conf(message_sent.send_method)
    if send_method_conf is None:
        return {"status": _("Invalid send method")}, 400

    _recipients_instance = _resolve_recipients_instances(recipients)
    _recipients = _clean_recipients(_recipients_instance, send_method_conf, request)
    return _perform_send(method, function, _recipients, message_sent, request, session_extra=session_extra)


def send_mixin(
    send_method: str,
    typology: int | None,
    subject: str,
    body: str,
    recipients: dict[str, list[int]],
    presend: str | None,
    request: "HttpRequest | None" = None,
    scheduled_at=None,
    **kwargs,
) -> tuple[dict, int]:
    """
    Function to send the message

    :param send_method: <skebby|email|storage>.<function>
    (eg. "skebby.django_webix.contrib.sender.send_methods.email.send_utils")
    :param typology: MessageTypology ID
    :param subject: Subject of message
    :param body: Body of message (email, skebby or storage)
    :param recipients: Dict {'<app_label>.<model>': [<id>, <id>]}
    :param presend: None: verify before the send; Otherwise: send the message
    :param request:
    :param scheduled_at: optional datetime; if set the message is scheduled instead of sent now
    :param kwargs: `user` and `files` (default: user=None, files={})
    :return: Tuple[Dict, Code]
    """

    user = kwargs.get("user")
    files = kwargs.get("files", {})

    # 1. Recupero le istanze dei destinatari (modello, lista destinatari) e i contatti collegati
    _recipients_instance = _resolve_recipients_instances(recipients)

    # 2. Recupero la funzione per inviare e le sue impostazioni
    method, function, send_method_conf = _get_send_method_conf(send_method)
    if send_method_conf is None:
        return {"status": _("Invalid send method")}, 400

    # 3. Creo dizionario dei destinatari
    _recipients = _clean_recipients(_recipients_instance, send_method_conf, request)

    # 4 Verifica prima dell'invio (opzionale) -> non crea MessageSent, lo scheduling non interferisce
    if presend is None:
        presend_check = import_string(send_method_conf["presend_check"])
        result = presend_check(subject, body)
        if result is not None:
            return result
        return {
            "valids": len(_recipients["valids"]),
            "duplicates": len(_recipients["duplicates"]),
            "invalids": len(_recipients["invalids"]),
        }, 200

    # 5. Creo istanza `MessageAttachment` senza collegarlo alla m2m -> da collegare al passo 5
    attachments = import_string(CONF["attachments"]["save_function"])(
        files, send_method=send_method, typology=typology, subject=subject, body=body, recipients=_recipients
    )

    # 6. aggiungo il link del file in fondo al corpo
    if len(attachments) > 0:
        attachments_format = import_string(send_method_conf["attachments_format"])
        result = attachments_format(attachments, body)
        if result is not None:
            body = result

    # 7. Creo il log e collego gli allegati
    # Costo del messaggio
    _cost = 0
    if hasattr(user, "get_cost"):
        _cost = user.get_cost(send_method, context=kwargs.get("extra"))

    # Mittente del messaggio
    _sender = None
    if hasattr(user, "get_sender"):
        _sender = user.get_sender()

    # Il contesto extra viene persistito subito: serve a risolvere la config (subaccount)
    # anche senza request (invio schedulato, task di controllo stato)
    message_sent = MessageSent(
        send_method=send_method,
        subject=subject,
        body=body,
        cost=_cost,
        user=user,
        sender=_sender,
        extra=kwargs.get("extra"),
    )
    # if CONF['typology_model']['enabled']:
    message_sent.typology_id = typology

    # 8a. Invio programmato: persisto il messaggio e creo il task periodico (one-off) dopo il commit
    if scheduled_at is not None:
        from django_webix.contrib.sender.tasks import schedule_message

        message_sent.status = "scheduled"
        message_sent.scheduled_at = scheduled_at
        message_sent.scheduled_data = {
            "recipients": recipients,
            "typology": typology,
            "session_extra": kwargs.get("extra"),
        }
        message_sent.save()
        message_sent.attachments.add(*attachments)
        transaction.on_commit(lambda: schedule_message(message_sent))
        return {
            "status": format_lazy(_("Scheduled for {dt}"), dt=str(scheduled_at)),
            "scheduled_at": str(scheduled_at),
        }, 200

    # 8b. Invio immediato
    message_sent.save()
    message_sent.attachments.add(*attachments)
    return _perform_send(method, function, _recipients, message_sent, request, session_extra=kwargs.get("extra"))
