"""Tests for the send pipeline of django_webix.contrib.sender.utils: send_mixin, deliver_message and their helpers,
the read required and visibility filters, the extra context.

CONF is replaced with a configuration whose recipient is dwsender.Customer (a DjangoWebixSender) and whose
email method has every key apps.ready() would fill in; the email goes to the locmem backend."""

import ast
import copy
import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone, translation
from django_webix.contrib.sender import utils as sender_utils

EMAIL_FUNCTION = "django_webix.contrib.sender.send_methods.email.send"
EMAIL_SEND_METHOD = "email." + EMAIL_FUNCTION

pytestmark = pytest.mark.django_db


def extra_from_request(request):
    """extra function used by the tests."""
    return {"anno": 2026, "cantina": request.session.get("cantina")}


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()


@pytest.fixture
def conf(settings):
    conf = copy.deepcopy(settings.WEBIX_SENDER)
    conf["attachments"]["save_function"] = "django_webix.contrib.sender.models.save_attachments"
    conf["send_methods"] = [
        {
            "method": "email",
            "verbose_name": "Email",
            "function": EMAIL_FUNCTION,
            "recipients_clean": "django_webix.contrib.sender.send_methods.email.recipients_clean",
            "presend_check": "django_webix.contrib.sender.send_methods.email.presend_check",
            "attachments_format": "django_webix.contrib.sender.send_methods.email.attachments_format",
            "show_in_list": True,
            "show_in_chat": False,
            "config": {"from_email": "noreply@test.local"},
        },
        {
            "method": "storage",
            "verbose_name": "Storage",
            "function": "django_webix.contrib.sender.send_methods.storage.send",
            "show_in_list": False,
            "show_in_chat": False,
        },
    ]
    conf["recipients"] = [{"model": "dwsender.Customer", "datatable_fields": ["name"]}]
    with patch.object(sender_utils, "CONF", conf), patch.dict(settings.WEBIX_SENDER, conf):
        yield conf


@pytest.fixture
def user(db):
    return User.objects.create_user("utils-sender", password="x")


@pytest.fixture
def customers(user):
    from django_webix.contrib.sender.models import Customer

    return [
        Customer.objects.create(name="Mario", email="mario@b.it", user=user),
        Customer.objects.create(name="Luigi", email="luigi@b.it", user=user),
        Customer.objects.create(name="Senza email", user=user),
    ]


def request_for(user, session=None):
    return SimpleNamespace(user=user, session=session or {})


def message(user, recipient, send_method=EMAIL_SEND_METHOD, status="sent", **kwargs):
    from django_webix.contrib.sender.models import MessageRecipient, MessageSent

    message_sent = MessageSent.objects.create(send_method=send_method, user=user, status=status, **kwargs)
    return MessageRecipient.objects.create(
        message_sent=message_sent,
        content_type=ContentType.objects.get_for_model(recipient),
        object_id=recipient.pk,
        recipient_address=recipient.email or "",
    )


class TestMessagesLimitUser:
    def test_user_sees_only_his_recipients(self, conf, user, customers):
        from django_webix.contrib.sender.models import Customer, MessageRecipient

        other = User.objects.create_user("altro", password="x")
        mine = message(user, customers[0])
        message(other, Customer.objects.create(name="Altro", email="altro@b.it", user=other))
        queryset = sender_utils.get_messages_limit_user(MessageRecipient.objects.all(), request_for(user))
        assert list(queryset) == [mine]

    def test_superuser_sees_every_recipient(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageRecipient

        message(user, customers[0])
        message(user, customers[1])
        superuser = User.objects.create_superuser("utils-su", "su@b.it", "x")
        queryset = sender_utils.get_messages_limit_user(MessageRecipient.objects.all(), request_for(superuser))
        assert queryset.count() == 2

    def test_only_list_enable(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageRecipient

        listed = message(user, customers[0])
        message(user, customers[1], send_method="storage.django_webix.contrib.sender.send_methods.storage.send")
        queryset = sender_utils.get_messages_limit_user(
            MessageRecipient.objects.all(), request_for(user), only_list_enable=True
        )
        assert list(queryset) == [listed]


class TestMessagesReadRequired:
    def test_typology_and_message_flags(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageTypology

        typology = MessageTypology.objects.create(typology="Obbligatoria", read_required=True)
        by_typology = message(user, customers[0], typology=typology)
        by_message = message(user, customers[1], read_required=True)
        message(user, customers[0])
        queryset = sender_utils.get_messages_read_required(request_for(user))
        assert set(queryset) == {by_typology, by_message}

    def test_read_and_not_sent_messages_are_excluded(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageUserRead

        read = message(user, customers[0], read_required=True)
        MessageUserRead.objects.create(user=user, message_sent=read.message_sent)
        message(user, customers[1], read_required=True, status="scheduled")
        assert sender_utils.get_messages_read_required(request_for(user)).count() == 0

    def test_initial_queryset(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageRecipient

        first = message(user, customers[0], read_required=True)
        message(user, customers[1], read_required=True)
        queryset = sender_utils.get_messages_read_required(
            request_for(user), MessageRecipient.objects.filter(pk=first.pk)
        )
        assert list(queryset) == [first]

    def test_send_method_flag(self, conf, user, customers):
        conf["send_methods"][0]["read_required"] = True
        required = message(user, customers[0])
        assert list(sender_utils.get_messages_read_required(request_for(user))) == [required]


class TestExtraContext:
    def test_without_request(self, conf):
        assert sender_utils.get_extra_context(None) is None

    def test_without_configuration(self, conf, user):
        conf.pop("extra", None)
        assert sender_utils.get_extra_context(request_for(user)) is None

    def test_session_keys(self, conf, user):
        conf["extra"] = {"session": ["anno", "manca"]}
        assert sender_utils.get_extra_context(request_for(user, {"anno": 2026})) == {"anno": 2026, "manca": None}

    def test_function_merged_over_session(self, conf, user):
        conf["extra"] = {"session": ["anno"], "function": "tests.test_sender_utils_send.extra_from_request"}
        context = sender_utils.get_extra_context(request_for(user, {"anno": 2025, "cantina": 7}))
        assert context == {"anno": 2026, "cantina": 7}

    def test_function_only(self, conf, user):
        conf["extra"] = {"function": "tests.test_sender_utils_send.extra_from_request"}
        assert sender_utils.get_extra_context(request_for(user, {"cantina": 3})) == {"anno": 2026, "cantina": 3}


class TestResolveRecipients:
    def test_instances_without_duplicates(self, conf, customers):
        resolved = sender_utils._resolve_recipients_instances(
            {"dwsender.Customer": [customers[0].pk, customers[0].pk]}
        )
        assert resolved == [customers[0]]

    def test_model_not_a_sender(self, conf, user):
        with pytest.raises(Exception, match="DjangoWebixSender"):
            sender_utils._resolve_recipients_instances({"auth.user": [user.pk]})

    @pytest.mark.parametrize("attribute", ["get_sms_related", "get_email_related"])
    def test_related_contacts_are_added(self, conf, customers, attribute):
        from django_webix.contrib.sender.models import Customer

        with patch.object(Customer, attribute, new_callable=PropertyMock, return_value=[customers[1]]):
            resolved = sender_utils._resolve_recipients_instances({"dwsender.customer": [customers[0].pk]})
        assert set(resolved) == {customers[0], customers[1]}

    @pytest.mark.parametrize("attribute", ["get_sms_related", "get_email_related"])
    def test_related_not_a_sender(self, conf, customers, user, attribute):
        from django_webix.contrib.sender.models import Customer

        with patch.object(Customer, attribute, new_callable=PropertyMock, return_value=[user]):
            with pytest.raises(Exception, match="DjangoWebixSender"):
                sender_utils._resolve_recipients_instances({"dwsender.customer": [customers[0].pk]})


class TestSendMixin:
    def recipients(self, customers):
        return {"dwsender.customer": [customer.pk for customer in customers]}

    def test_unknown_send_method(self, conf, customers):
        result, status = sender_utils.send_mixin("fax.module.send", None, "", "", self.recipients(customers), "1")
        assert status == 400

    def test_presend_counts_the_recipients(self, conf, customers):
        result, status = sender_utils.send_mixin(
            EMAIL_SEND_METHOD, None, "Oggetto", "Testo", self.recipients(customers), None
        )
        assert status == 200
        assert result == {"valids": 2, "duplicates": 0, "invalids": 1}

    def test_presend_check_error_is_returned(self, conf, customers):
        conf["send_methods"][0]["presend_check"] = "django_webix.contrib.sender.send_methods.skebby.presend_check"
        result, status = sender_utils.send_mixin(
            EMAIL_SEND_METHOD, None, "", "Ciao 😀", self.recipients(customers), None
        )
        assert status == 400
        assert result["data"] == "😀"

    def test_send(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageTypology

        typology = MessageTypology.objects.create(typology="Avvisi")
        user.get_cost = lambda send_method, context=None: Decimal("0.0500")
        user.get_sender = lambda: "MPA"
        mail.outbox = []
        result, status = sender_utils.send_mixin(
            EMAIL_SEND_METHOD,
            typology.pk,
            "Oggetto",
            "Testo",
            self.recipients(customers),
            "1",
            user=user,
            files={"allegato": SimpleUploadedFile("doc.txt", b"data")},
            extra={"anno": 2026},
        )
        assert status == 200
        assert str(result["status"]) == "Email sent"
        assert result["extra"] == {"anno": 2026}
        assert sorted(email.to[0] for email in mail.outbox) == ["luigi@b.it", "mario@b.it"]

        message_sent = user.messagesent_set.get()
        assert message_sent.status == "sent"
        assert message_sent.typology == typology
        assert message_sent.cost == Decimal("0.0500")
        assert message_sent.sender == "MPA"
        assert message_sent.attachments.count() == 1
        assert message_sent.attachments.get().get_short_url() in message_sent.body
        statuses = sorted(message_sent.messagerecipient_set.values_list("status", flat=True))
        assert statuses == ["invalid", "success", "success"]

    @pytest.mark.parametrize(
        "language, notes",
        [
            (
                "en",
                [
                    "Duplicate email Mario bis",
                    "Email address missing (Senza email), not sent",
                    "Email luigi@b.it (Luigi) sent successfully",
                    "Email mario@b.it (Mario) sent successfully",
                ],
            ),
            (
                "it",
                [
                    "Email duplicata Mario bis",
                    "Email luigi@b.it (Luigi) inviata con successo",
                    "Email mario@b.it (Mario) inviata con successo",
                    "Email non presente (Senza email), non inviata",
                ],
            ),
        ],
    )
    def test_notes_of_the_recipients_in_the_language_of_the_sender(self, conf, user, customers, language, notes):
        """The note of each recipient is written in the language of who sends: it is shown as it was saved"""
        from django_webix.contrib.sender.models import Customer, MessageRecipient

        customers.append(Customer.objects.create(name="Mario bis", email="mario@b.it", user=user))
        with translation.override(language):
            sender_utils.send_mixin(
                EMAIL_SEND_METHOD, None, "Oggetto", "Testo", self.recipients(customers), "1", user=user
            )

        # extra is a text field: the dict is saved as its repr
        extras = MessageRecipient.objects.values_list("extra", flat=True)
        assert sorted(ast.literal_eval(extra)["status"] for extra in extras) == notes

    def test_send_without_user(self, conf, customers):
        result, status = sender_utils.send_mixin(
            EMAIL_SEND_METHOD, None, "Oggetto", "Testo", self.recipients(customers), "1"
        )
        assert status == 200

    def test_scheduled(self, conf, user, customers, django_capture_on_commit_callbacks):
        scheduled_at = timezone.now() + datetime.timedelta(days=1)
        mail.outbox = []
        with patch("django_webix.contrib.sender.tasks.schedule_message") as schedule:
            with django_capture_on_commit_callbacks(execute=True):
                result, status = sender_utils.send_mixin(
                    EMAIL_SEND_METHOD,
                    None,
                    "Oggetto",
                    "Testo",
                    self.recipients(customers),
                    "1",
                    scheduled_at=scheduled_at,
                    user=user,
                    extra={"anno": 2026},
                )
        assert status == 200
        assert result["scheduled_at"] == str(scheduled_at)
        assert mail.outbox == []
        message_sent = user.messagesent_set.get()
        assert message_sent.status == "scheduled"
        assert message_sent.scheduled_data == {
            "recipients": self.recipients(customers),
            "typology": None,
            "session_extra": {"anno": 2026},
        }
        schedule.assert_called_once_with(message_sent)


class TestDeliverMessage:
    def test_unknown_send_method(self, conf, user):
        from django_webix.contrib.sender.models import MessageSent

        message_sent = MessageSent.objects.create(send_method="fax.module.send", user=user)
        result, status = sender_utils.deliver_message(message_sent, {})
        assert status == 400

    def test_scheduled_message_is_sent(self, conf, user, customers):
        from django_webix.contrib.sender.models import MessageSent

        message_sent = MessageSent.objects.create(
            send_method=EMAIL_SEND_METHOD, subject="Oggetto", body="Testo", user=user, status="scheduled"
        )
        mail.outbox = []
        result, status = sender_utils.deliver_message(
            message_sent, {"dwsender.customer": [customers[0].pk]}, session_extra={"anno": 2026}
        )
        assert status == 200
        assert [email.to for email in mail.outbox] == [["mario@b.it"]]
        message_sent.refresh_from_db()
        assert message_sent.status == "sent"
        assert message_sent.extra == {"anno": 2026}
