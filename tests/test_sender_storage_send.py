"""Tests for the storage send method of django_webix.contrib.sender: the message is only stored, every recipient
gets a MessageRecipient whose status says whether it was valid or duplicated, the address is the recipient pk.

CONF is replaced with a configuration whose recipient is dwsender.Customer and whose only method is storage, with
the keys apps.ready() would fill in."""

import copy
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django_webix.contrib.sender import utils as sender_utils
from django_webix.contrib.sender.send_methods import storage
from django_webix.contrib.sender.send_methods.storage import send_utils

STORAGE_FUNCTION = "django_webix.contrib.sender.send_methods.storage.send"
STORAGE_SEND_METHOD = "storage." + STORAGE_FUNCTION

pytestmark = pytest.mark.django_db


@pytest.fixture
def conf(settings):
    conf = copy.deepcopy(settings.WEBIX_SENDER)
    conf["attachments"]["save_function"] = "django_webix.contrib.sender.models.save_attachments"
    conf["send_methods"] = [
        {
            "method": "storage",
            "verbose_name": "Storage",
            "function": STORAGE_FUNCTION,
            "recipients_clean": "django_webix.contrib.sender.send_methods.storage.recipients_clean",
            "presend_check": "django_webix.contrib.sender.send_methods.storage.presend_check",
            "attachments_format": "django_webix.contrib.sender.send_methods.storage.attachments_format",
            "show_in_list": False,
            "show_in_chat": False,
        },
    ]
    conf["recipients"] = [{"model": "dwsender.Customer", "datatable_fields": ["name"]}]
    with patch.object(sender_utils, "CONF", conf), patch.dict(settings.WEBIX_SENDER, conf):
        yield conf


@pytest.fixture
def user(db):
    return User.objects.create_user("storage-sender", password="x")


@pytest.fixture
def customers(user):
    from django_webix.contrib.sender.models import Customer

    return [
        Customer.objects.create(name="Mario", user=user),
        Customer.objects.create(name="Luigi", user=user),
    ]


def empty_recipients():
    return {
        "valids": {"recipients": [], "address": []},
        "duplicates": {"recipients": [], "address": []},
        "invalids": {"recipients": [], "address": []},
    }


class TestRecipientsClean:
    def test_first_occurrence_is_valid_the_second_duplicate(self, customers):
        recipients = empty_recipients()
        storage.recipients_clean([customers[0], customers[1], customers[0]], recipients)
        assert recipients["valids"] == {"recipients": customers, "address": [customers[0].pk, customers[1].pk]}
        assert recipients["duplicates"] == {"recipients": [customers[0]], "address": [customers[0].pk]}
        assert recipients["invalids"] == {"recipients": [], "address": []}


class TestSend:
    def test_presend_counts_every_recipient_as_valid(self, conf, user, customers):
        result = sender_utils.send_mixin(
            STORAGE_SEND_METHOD,
            None,
            "Oggetto",
            "Corpo",
            {"dwsender.customer": [c.pk for c in customers]},
            None,
            user=user,
        )
        assert result == ({"valids": 2, "duplicates": 0, "invalids": 0}, 200)

    def test_message_is_stored_with_a_successful_recipient_each(self, conf, customers):
        from django_webix.contrib.sender.models import MessageRecipient, MessageSent

        result, code = sender_utils.send_mixin(
            STORAGE_SEND_METHOD,
            None,
            "Oggetto",
            "Corpo",
            {"dwsender.customer": [c.pk for c in customers]},
            "send",
        )
        assert code == 200
        assert str(result["status"]) == "Storage sent"
        message_sent = MessageSent.objects.get()
        assert (message_sent.subject, message_sent.body, message_sent.cost) == ("Oggetto", "Corpo", 0)
        rows = MessageRecipient.objects.filter(message_sent=message_sent).order_by("object_id")
        assert [(r.object_id, r.recipient_address, r.sent_number, r.status) for r in rows] == [
            (customers[0].pk, str(customers[0].pk), 1, "success"),
            (customers[1].pk, str(customers[1].pk), 1, "success"),
        ]

    def test_user_without_storage_config_can_send(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageSent

        result, code = sender_utils.send_mixin(
            STORAGE_SEND_METHOD,
            None,
            "Oggetto",
            "Corpo",
            {"dwsender.customer": [customers[0].pk]},
            "send",
            user=user,
        )
        assert code == 200
        assert MessageSent.objects.get().user == user

    def test_invalid_and_duplicate_recipients_are_stored_as_not_sent(self, user, customers):
        from django_webix.contrib.sender.models import MessageRecipient, MessageSent

        message_sent = MessageSent.objects.create(send_method=STORAGE_SEND_METHOD, user=user)
        recipients = {
            "valids": [],
            "duplicates": [(customers[0], customers[0].pk)],
            "invalids": [(customers[1], "")],
        }
        assert storage.send(recipients, "Oggetto", "Corpo", message_sent) is message_sent
        rows = MessageRecipient.objects.order_by("object_id")
        assert [(r.object_id, r.recipient_address, r.sent_number, r.status) for r in rows] == [
            (customers[0].pk, str(customers[0].pk), 0, "duplicate"),
            (customers[1].pk, "", 0, "invalid"),
        ]

    @pytest.mark.parametrize(
        "recipients, subject, body, message",
        [
            ([], "Oggetto", "Corpo", "`recipients` must be a dict"),
            ({"valids": [], "duplicates": []}, "Oggetto", "Corpo", "`recipients` must be a dict"),
            ({"valids": [], "duplicates": [], "invalids": {}}, "Oggetto", "Corpo", "`recipients` must be a dict"),
            ({"valids": [], "duplicates": [], "invalids": []}, None, "Corpo", "`subject` must be a string"),
            ({"valids": [], "duplicates": [], "invalids": []}, "Oggetto", 3, "`body` must be a string"),
        ],
    )
    def test_wrong_parameters_are_refused(self, user, recipients, subject, body, message):
        from django_webix.contrib.sender.models import MessageRecipient, MessageSent

        message_sent = MessageSent.objects.create(send_method=STORAGE_SEND_METHOD, user=user)
        with pytest.raises(Exception, match=message):
            storage.send(recipients, subject, body, message_sent)
        assert not MessageRecipient.objects.exists()

    def test_message_sent_must_be_a_model_instance(self):
        recipients = {"valids": [], "duplicates": [], "invalids": []}
        with pytest.raises(Exception, match="`message_sent` must be MessageSent instance"):
            storage.send(recipients, "Oggetto", "Corpo", None)

    def test_sender_not_installed_is_refused(self, user):
        from django_webix.contrib.sender.models import MessageSent

        message_sent = MessageSent.objects.create(send_method=STORAGE_SEND_METHOD, user=user)
        recipients = {"valids": [], "duplicates": [], "invalids": []}
        with patch.object(send_utils, "settings", SimpleNamespace(INSTALLED_APPS=["django_webix"])):
            with pytest.raises(Exception, match="Django Webix Sender is not in INSTALLED_APPS"):
                send_utils.send(recipients, "Oggetto", "Corpo", message_sent)

    def test_presend_check_and_attachments_format_change_nothing(self):
        assert storage.presend_check("Oggetto", "Corpo") is None
        assert storage.attachments_format([], "Corpo") is None
