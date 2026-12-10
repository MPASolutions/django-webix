import re
from typing import TYPE_CHECKING

from django.apps import apps
from django.core.mail import EmailMultiAlternatives, get_connection
from django.utils.html import strip_tags
from django.utils.translation import gettext

if TYPE_CHECKING:
    from django.http import HttpRequest
    from django_webix.contrib.sender.models import MessageSent


def send(
    recipients: dict, subject: str, body: str, message_sent: "MessageSent", request: "HttpRequest | None" = None
) -> "MessageSent":
    """
    Send email

    :param recipients: Dict {'<app_label>.<model>': [<id>, <id>]}
    :param subject: Subject of email
    :param body: Body of message
    :param message_sent: MessageSent instance
    :param request:
    :return: MessageSent instance
    """

    from django_webix.contrib.sender.models import MessageRecipient, MessageSent
    from django_webix.contrib.sender.utils import get_config_from_settings

    if not apps.is_installed("django_webix.contrib.sender"):
        raise Exception("Django Webix Sender is not in INSTALLED_APPS")

    # Check the correctness of parameters
    if (
        not isinstance(recipients, dict)
        or "valids" not in recipients
        or not isinstance(recipients["valids"], list)
        or "duplicates" not in recipients
        or not isinstance(recipients["duplicates"], list)
        or "invalids" not in recipients
        or not isinstance(recipients["invalids"], list)
    ):
        raise Exception("`recipients` must be a dict")
    if not isinstance(subject, str):
        raise Exception("`subject` must be a string")
    if not isinstance(body, str):
        raise Exception("`body` must be a string")
    if not isinstance(message_sent, MessageSent):
        raise Exception("`message_sent` must be MessageSent instance")

    config_email = get_config_from_settings("email", user=message_sent.user, context=message_sent.extra)

    mail_connection = get_connection(
        backend=config_email.get("backend"),
        fail_silently=config_email.get("fail_silently", False),
        **config_email.get("backend_arguments", {}),
    )

    # For each recipient instance, loop through
    for recipient, recipient_address in recipients["valids"]:

        email = EmailMultiAlternatives(
            connection=mail_connection,
            subject=subject,
            body=strip_tags(body),
            from_email=config_email["from_email"],
            to=[recipient_address],
        )
        if bool(re.search(r"<[a-zA-Z][^>]*>|</[a-zA-Z]+>", body)):
            email.attach_alternative(body, "text/html")

        try:
            email.send()

            _extra = {
                "status": gettext("Email {address} ({recipient}) sent successfully").format(
                    address=recipient_address, recipient=recipient
                )
            }
            _status = "success"
        except Exception as e:
            _extra = {"status": "{}".format(e)}
            _status = "failed"

        MessageRecipient.objects.create(
            message_sent=message_sent,
            recipient=recipient,
            sent_number=1,
            status=_status,
            recipient_address=recipient_address,
            extra=_extra,
        )

    # Save recipients without a number and therefore to whom the message was not sent
    for recipient, recipient_address in recipients["invalids"]:
        message_recipient = MessageRecipient(
            message_sent=message_sent,
            recipient=recipient,
            sent_number=0,
            status="invalid",
            recipient_address=recipient_address or "",
            extra={"status": gettext("Email address missing ({recipient}), not sent").format(recipient=recipient)},
        )
        message_recipient.save()

    # Save duplicate recipients and therefore to whom the message was not sent
    for recipient, recipient_address in recipients["duplicates"]:
        message_recipient = MessageRecipient(
            message_sent=message_sent,
            recipient=recipient,
            sent_number=0,
            status="duplicate",
            recipient_address=recipient_address or "",
            extra={"status": gettext("Duplicate email {recipient}").format(recipient=recipient)},
        )
        message_recipient.save()

    return message_sent


def recipients_clean(recipients_instance: list, recipients: dict, request: "HttpRequest | None" = None):
    for recipient in recipients_instance:
        # Retrieve the email address and put it in a list if it's not already a list
        _get_email = recipient.get_email
        if not isinstance(_get_email, list):
            _get_email = [_get_email]

        # For each email, verify its status and add it to the correct key
        for _email in _get_email:
            # Contact not yet present in the list
            if _email and _email not in recipients["valids"]["address"]:
                recipients["valids"]["address"].append(_email)
                recipients["valids"]["recipients"].append(recipient)
            # Contact already present in the list (duplicate)
            elif _email:
                recipients["duplicates"]["address"].append(_email)
                recipients["duplicates"]["recipients"].append(recipient)
            # Address not present
            else:
                recipients["invalids"]["address"].append(_email)
                recipients["invalids"]["recipients"].append(recipient)


def presend_check(subject: str, body: str):
    pass


def attachments_format(attachments: list, body: str) -> str:
    body += "<br/><br/>"
    for attachment in attachments:
        body += "<a href='{attachment}'>{attachment}</a><br/>".format(attachment=attachment.get_short_url())
    return body
