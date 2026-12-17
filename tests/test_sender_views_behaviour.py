"""Behaviour tests for django_webix.contrib.sender.views.

The recipients configured in tests.settings point at auth.User, which is not a DjangoWebixSender: here CONF is
replaced with a configuration whose recipient is dwsender.Customer, so the views run their real code paths."""

import copy
import datetime
import json
from unittest.mock import patch
from urllib.parse import quote

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django_webix.contrib.sender import utils as sender_utils, views as sender_views
from tests.test_webix_js_strings import TEXT, assert_strings

pytestmark = pytest.mark.django_db

EMAIL_SEND_METHOD = "email.django_webix.contrib.sender.send_methods.email.send"


def read_required(request):
    """read_required hook used by the tests: every recipient row of the request user."""
    from django_webix.contrib.sender.models import MessageRecipient

    return MessageRecipient.objects.filter(message_sent__user=request.user)


def attachments_read_not_required(message_sent):
    """attachments_read_not_required hook used by the tests: the attachments named "mine"."""
    return message_sent.attachments.filter(file__contains="/mine")


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()


@pytest.fixture(autouse=True)
def dal_user(db):
    from django_dal.params import cxpr

    superuser = User.objects.create_superuser("sender-dal", "dal@b.it", "x")
    original = getattr(cxpr, "user", None)
    cxpr.user = superuser
    yield
    cxpr.user = original


@pytest.fixture
def conf(settings):
    conf = copy.deepcopy(settings.WEBIX_SENDER)
    conf["send_methods"] = [
        {
            "method": "email",
            "verbose_name": "Email",
            "function": "django_webix.contrib.sender.send_methods.email.send",
            "show_in_list": True,
            "show_in_chat": True,
            "config": {"from_email": "noreply@test.local"},
        },
        {
            "method": "storage",
            "verbose_name": "Storage",
            "function": "django_webix.contrib.sender.send_methods.storage.send",
            "show_in_list": False,
            "show_in_chat": False,
            "show_in_sendmethods": False,
        },
    ]
    conf["recipients"] = [
        {"model": "dwsender.Customer", "datatable_fields": ["name", "sms", "typology__typology", "creation_date"]}
    ]
    conf["read_required"] = "tests.test_sender_views_behaviour.read_required"
    with patch.object(sender_views, "CONF", conf), patch.object(sender_utils, "CONF", conf):
        yield conf


@pytest.fixture
def admin(client):
    user = User.objects.create_superuser("sender-admin", "admin@b.it", "x")
    client.force_login(user)
    return user


@pytest.fixture
def customers(admin):
    from django_webix.contrib.sender.models import Customer, CustomerTypology

    typology = CustomerTypology.objects.create(typology="Socio")
    return [
        Customer.objects.create(name="Mario", sms="+393331111111", email="mario@b.it", typology=typology, user=admin),
        Customer.objects.create(name="Luigi", sms="+393332222222", email="luigi@b.it", user=admin),
    ]


def message(user, recipient, status="sent", send_method=EMAIL_SEND_METHOD, recipient_status="success", **kwargs):
    from django_webix.contrib.sender.models import MessageRecipient, MessageSent

    message_sent = MessageSent.objects.create(send_method=send_method, user=user, status=status, **kwargs)
    MessageRecipient.objects.create(
        message_sent=message_sent,
        content_type=ContentType.objects.get_for_model(recipient),
        object_id=recipient.pk,
        recipient_address=recipient.email,
        status=recipient_status,
        is_sender=status == "received",
    )
    return message_sent


def attachment(name, content=b"data"):
    from django_webix.contrib.sender.models import MessageAttachment

    item = MessageAttachment()
    item.file.save(name, ContentFile(content))
    return item


class TestPermission:
    def test_user_not_allowed_gets_403(self, client, conf):
        client.force_login(User.objects.create_user("no-sender", password="x"))
        conf["groups_can_send"] = ["senders"]
        assert client.get(reverse("dwsender.list")).status_code == 403


class TestMessageUnread:
    def test_get_renders_the_first_unread(self, client, conf, admin, customers):
        message(admin, customers[0], body="Leggimi")
        response = client.get(reverse("dwsender.message_unread"))
        assert response.status_code == 200
        assert response.context["message_unread"].message_sent.body == "Leggimi"

    def test_post_marks_the_message_read(self, client, conf, admin, customers):
        from django_webix.contrib.sender.models import MessageRecipient, MessageUserRead

        message_sent = message(admin, customers[0])
        recipient = MessageRecipient.objects.get(message_sent=message_sent)
        response = client.post(reverse("dwsender.message_unread"), {"message_read_id": recipient.pk})
        assert response.status_code == 200
        assert MessageUserRead.objects.filter(user=admin, message_sent=message_sent).count() == 1

    def test_every_attachment_must_be_opened_without_the_hook(self, client, conf, admin, customers):
        message_sent = message(admin, customers[0])
        message_sent.attachments.add(attachment("mine.png"), attachment("reply.pdf"))
        response = client.get(reverse("dwsender.message_unread"))
        assert response.context["attachments_read_not_required"] == []
        assert response.content.decode().count("'read':false") == 2

    def test_hook_attachments_start_as_already_opened(self, client, conf, admin, customers):
        conf["attachments_read_not_required"] = "tests.test_sender_views_behaviour.attachments_read_not_required"
        mine = attachment("mine.png")
        message_sent = message(admin, customers[0])
        message_sent.attachments.add(mine, attachment("reply.pdf"))
        response = client.get(reverse("dwsender.message_unread"))
        content = response.content.decode()
        assert response.context["attachments_read_not_required"] == [mine.pk]
        assert content.count("'read':true") == 1
        assert content.count("'read':false") == 1

    def test_post_with_unknown_id_marks_nothing(self, client, conf, admin, customers):
        from django_webix.contrib.sender.models import MessageUserRead

        message(admin, customers[0])
        client.post(reverse("dwsender.message_unread"), {"message_read_id": 999999})
        assert MessageUserRead.objects.count() == 0


class TestGetList:
    def test_returns_the_configured_fields(self, client, conf, customers):
        response = client.get(reverse("dwsender.getlist"), {"contentype": "dwsender.Customer"})
        assert response.status_code == 200
        rows = {row["name"]: row for row in response.json()}
        assert rows["Mario"]["sms"] == "+393331111111"
        assert rows["Mario"]["typology__typology"] == "Socio"
        assert rows["Luigi"]["typology__typology"] is None
        assert rows["Mario"]["creation_date"] == str(customers[0].creation_date)

    def test_model_not_in_recipients(self, client, conf, customers):
        response = client.get(reverse("dwsender.getlist"), {"contentype": "dwsender.ExternalSubject"})
        assert response.json() == {}

    def test_filters_exist_but_none_selected(self, client, conf, admin, customers):
        from django_webix.contrib.filter.models import WebixFilter

        WebixFilter.objects.create(
            title="Tutti", model="dwsender.customer", insert_user=admin, shared_edit_group=False
        )
        response = client.get(reverse("dwsender.getlist"), {"contentype": "dwsender.Customer"})
        assert response.status_code == 400

    def test_filter_of_another_model(self, client, conf, admin, customers):
        from django_webix.contrib.filter.models import WebixFilter

        WebixFilter.objects.create(title="C", model="dwsender.customer", insert_user=admin, shared_edit_group=False)
        other = WebixFilter.objects.create(
            title="E", model="dwsender.externalsubject", insert_user=admin, shared_edit_group=False
        )
        response = client.get(reverse("dwsender.getlist"), {"contentype": "dwsender.Customer", "filter_pk": other.pk})
        assert response.status_code == 400

    def test_invalid_and_or_filter(self, client, conf, admin, customers):
        from django_webix.contrib.filter.models import WebixFilter

        selected = WebixFilter.objects.create(
            title="C", model="dwsender.customer", insert_user=admin, shared_edit_group=False
        )
        response = client.get(
            reverse("dwsender.getlist"),
            {"contentype": "dwsender.Customer", "filter_pk": selected.pk, "and_or_filter": "xor"},
        )
        assert "message" in response.json()

    @pytest.mark.parametrize("and_or", ["and", "or"])
    def test_selected_filters_are_applied(self, client, conf, admin, customers, and_or):
        from django_webix.contrib.filter.models import WebixFilter

        mario = WebixFilter.objects.create(
            title="Mario",
            model="dwsender.customer",
            insert_user=admin,
            shared_edit_group=False,
            filter={"operator": "AND", "qsets": [{"path": "name", "lookup": "exact", "val": "Mario"}]},
        )
        response = client.get(
            reverse("dwsender.getlist"),
            {"contentype": "dwsender.Customer", "filter_pk": mario.pk, "and_or_filter": and_or},
        )
        assert [row["name"] for row in response.json()] == ["Mario"]

    def test_missing_content_type_is_a_bad_request(self, client, conf, customers):
        response = client.get(reverse("dwsender.getlist"))
        assert response.status_code == 400


class TestSend:
    def test_invalid_recipients_json(self, client, conf, admin):
        response = client.post(reverse("dwsender.send"), {"send_methods": "email", "recipients": "{"})
        assert response.status_code == 400

    @pytest.mark.parametrize(
        "recipients",
        [
            ["dwsender.customer"],  # not a dict
            {"dwsendercustomer": [1]},  # key without the dot
            {"dwsender.customer.x": [1]},
            {"dwsender.unknown": [1]},  # unknown model
            {"auth.user": [1]},  # not a DjangoWebixSender
            {"dwsender.customer": 5},  # not a list
            {"dwsender.customer": "12"},
            {"dwsender.customer": ["abc"]},
            {"dwsender.customer": [[1]]},
        ],
    )
    def test_malformed_recipients_are_a_bad_request(self, client, conf, admin, customers, recipients):
        """A payload the recipient list never sends is refused with a 400, not a server error"""

        response = client.post(
            reverse("dwsender.send"), {"send_methods": "email", "recipients": json.dumps(recipients)}
        )
        assert response.status_code == 400

    def test_invalid_scheduled_at(self, client, conf, admin):
        response = client.post(reverse("dwsender.send"), {"send_methods": "email", "scheduled_at": "domani"})
        assert response.status_code == 400

    def test_scheduled_at_in_the_past(self, client, conf, admin):
        response = client.post(
            reverse("dwsender.send"), {"send_methods": "email", "scheduled_at": "2000-01-01T10:00:00"}
        )
        assert response.status_code == 400
        assert response.json()[0]["status"] == 400

    def test_scheduling_without_beat(self, client, conf, admin):
        future = (timezone.now() + datetime.timedelta(days=1)).replace(tzinfo=None).isoformat()
        with patch("django_webix.contrib.sender.tasks.beat_available", return_value=False):
            response = client.post(reverse("dwsender.send"), {"send_methods": "email", "scheduled_at": future})
        assert response.status_code == 501

    def test_only_the_recipients_the_user_sees_are_sent(self, rf, conf, customers):
        """The ids come from the client: a recipient outside the list of the user is dropped before the send"""
        from django_webix.contrib.sender.models import Customer

        request = rf.post("/")
        request.user = User.objects.create_user("sender-user", "user@b.it", "x")
        mine = Customer.objects.create(name="Mio", email="mio@b.it", user=request.user)
        recipients = {"dwsender.customer": [mine.pk, customers[0].pk]}
        assert sender_utils.get_visible_recipients(recipients, request) == {"dwsender.customer": [mine.pk]}

    def test_each_send_method_is_called(self, client, conf, admin, customers):
        recipients = {"dwsender.customer": [customers[0].pk, customers[1].pk]}
        future = (timezone.now() + datetime.timedelta(days=1)).isoformat()
        with patch("django_webix.contrib.sender.tasks.beat_available", return_value=True):
            with patch.object(sender_views, "send_mixin", side_effect=[({"ok": 1}, 200), ({"ko": 1}, 400)]) as send:
                response = client.post(
                    reverse("dwsender.send"),
                    {
                        "send_methods": "email,skebby",
                        "typology": "1",
                        "subject": "Oggetto",
                        "body": "Testo",
                        "recipients": json.dumps(recipients),
                        "scheduled_at": future,
                    },
                )
        assert response.status_code == 400
        assert response.json() == [
            {"send_method": "email", "result": {"ok": 1}, "status": 200},
            {"send_method": "skebby", "result": {"ko": 1}, "status": 400},
        ]
        args, kwargs = send.call_args_list[0]
        assert args == ("email", "1", "Oggetto", "Testo", recipients, None)
        assert kwargs["user"] == admin
        assert kwargs["scheduled_at"] is not None


class TestSenderWindow:
    def test_context(self, client, conf, admin):
        with patch("django_webix.contrib.sender.tasks.beat_available", return_value=True):
            response = client.get(reverse("dwsender.sender_window"))
        assert response.status_code == 200
        assert response.context["send_method_types"] == ["email"]
        assert response.context["scheduling_enabled"] is True
        assert response.context["lenght_attachment_url"] > 0


class TestCheckAttachment:
    def test_without_pk(self, client, conf, admin):
        assert client.get(reverse("dwsender.attachment_check")).json() == {"exist": False}

    def test_existing_file(self, client, conf, admin):
        item = attachment("documento.txt")
        data = client.get(reverse("dwsender.attachment_check"), {"pk_attachment": item.pk}).json()
        assert data["exist"] is True
        assert data["name"] == item.file.name.split("/")[-1]
        assert data["is_pdf"] is False

    @pytest.mark.parametrize(
        "license, pdf_preview, expected", [("PRO", True, True), ("PRO", False, False), (None, True, False)]
    )
    def test_pdf_preview(self, client, conf, admin, settings, license, pdf_preview, expected):
        settings.WEBIX_LICENSE = license
        conf["attachments"]["pdf_preview"] = pdf_preview
        item = attachment("documento.pdf", b"%PDF-1.4")
        data = client.get(reverse("dwsender.attachment_check"), {"pk_attachment": item.pk}).json()
        assert data["is_pdf"] is expected

    def test_file_removed_from_storage(self, client, conf, admin):
        item = attachment("documento.txt")
        item.file.storage.delete(item.file.name)
        assert client.get(reverse("dwsender.attachment_check"), {"pk_attachment": item.pk}).json() == {"exist": False}


class TestDownloadAttachment:
    def test_redirects_to_the_file(self, client, conf):
        item = attachment("documento.txt")
        response = client.get(reverse("dwsender.attachment_download", kwargs={"uuid": item.uuid}))
        assert response.status_code == 302
        assert response.url == item.file.url

    def test_unknown_uuid(self, client, conf):
        attachment("documento.txt")
        response = client.get(
            reverse("dwsender.attachment_download", kwargs={"uuid": "00000000-0000-0000-0000-000000000000"})
        )
        assert response.status_code == 404

    def test_file_removed_from_storage(self, client, conf):
        item = attachment("documento.txt")
        item.file.storage.delete(item.file.name)
        response = client.get(reverse("dwsender.attachment_download", kwargs={"uuid": item.uuid}))
        assert response.status_code == 404


class TestChat:
    def url(self, section):
        return reverse("dwsender.messages_chat", kwargs={"section": section})

    def test_users_section(self, client, conf, admin, customers):
        message(admin, customers[0], body="Primo")
        message(admin, customers[1], body="Secondo")
        message(admin, customers[1], send_method="storage.x", body="Non in chat")
        response = client.get(self.url("users"))
        assert response.status_code == 200
        recipients = response.context["recipients"]
        assert [recipient["representation"] for recipient in recipients] == ["Luigi", "Mario"]
        assert {recipient["send_method"] for recipient in recipients} == {EMAIL_SEND_METHOD}

    def test_messages_section(self, client, conf, admin, customers):
        from django_webix.contrib.sender.models import MessageUserRead

        sent = message(admin, customers[0], body="Ciao", sender="MPA")
        received = message(admin, customers[0], status="received", body="Risposta")
        response = client.get(
            self.url("messages"),
            {"contenttype": "dwsender.customer", "recipient": customers[0].pk, "send_method": EMAIL_SEND_METHOD},
        )
        assert response.status_code == 200
        context = response.context
        assert context["recipient"] == customers[0]
        assert context["send_method_type"] == "email"
        messages = {item["id"]: item for item in context["messages"]}
        assert messages[sent.pk]["position"] == "right"
        assert messages[received.pk]["position"] == "left"
        assert MessageUserRead.objects.filter(user=admin).count() == 2

    def test_messages_section_for_a_user_who_cannot_send(self, client, conf, admin, customers):
        sent = message(admin, customers[0], body="Ciao")
        with patch.object(sender_views, "user_can_send", return_value=False):
            response = client.get(
                self.url("messages"),
                {"contenttype": "dwsender.customer", "recipient": customers[0].pk, "send_method": EMAIL_SEND_METHOD},
            )
        assert response.context["messages"][0]["id"] == sent.pk
        assert response.context["messages"][0]["position"] == "left"

    def test_messages_section_without_parameters(self, client, conf, admin):
        assert client.get(self.url("messages")).status_code == 404

    def test_messages_template(self, client, conf, admin, customers):
        response = client.get(
            self.url("messages"),
            {"contenttype": "dwsender.customer", "recipient": customers[0].pk, "send_method": EMAIL_SEND_METHOD},
        )
        assert response.templates[0].name == "django_webix/sender/chat_messages.js"

    def test_users_section_writes_the_name_as_text(self, client, conf, admin, customers):
        customers[0].name = TEXT
        customers[0].save()
        message(admin, customers[0], body="Ciao")
        js = client.get(self.url("users")).content.decode()
        assert_strings(js, TEXT, before="representation:")

    def test_messages_section_writes_names_as_text(self, client, conf, admin, customers):
        customers[0].name = TEXT
        customers[0].save()
        message(User.objects.create_user(TEXT, "x@b.it", "x"), customers[0], body="Ciao", sender=TEXT)
        js = client.get(
            self.url("messages"),
            {"contenttype": "dwsender.customer", "recipient": customers[0].pk, "send_method": EMAIL_SEND_METHOD},
        ).content.decode()
        assert_strings(js, TEXT, before="label:")
        assert_strings(js, TEXT, before="sender:")
        assert_strings(js, TEXT, before="user:")

    def test_messages_section_writes_the_send_method_as_text(self, client, conf, admin, customers):
        js = client.get(
            self.url("messages"),
            {"contenttype": "dwsender.customer", "recipient": customers[0].pk, "send_method": TEXT},
        ).content.decode()
        assert_strings(js, TEXT, before="data.append('send_methods',")
        # in the url of the chat the send method is url encoded
        assert "&send_method=" + quote(TEXT, safe="") + '");' in js


class TestMessagesList:
    def test_json_rows(self, client, conf, admin, customers):
        message(admin, customers[0], subject="Oggetto")
        message(admin, customers[1], send_method="storage.x", subject="Non in lista")
        response = client.get(reverse("dwsender.messages_list"), {"json": ""})
        assert response.status_code == 200
        rows = response.json()["data"]
        assert [row["recipient_str"] for row in rows] == ["Mario"]
        assert rows[0]["send_method_type"] == "email"

    def test_attachments_listed_once(self, client, conf, admin, customers):
        """Every attachment once, also with the joins of the list"""
        sent = message(admin, customers[0])
        first, second = attachment("a.txt"), attachment("b.txt")
        sent.attachments.add(first, second)
        rows = client.get(reverse("dwsender.messages_list"), {"json": ""}).json()["data"]
        assert [sorted(row["attachments"].split("|")) for row in rows] == [sorted([str(first.pk), str(second.pk)])]

    def test_filter_by_typology(self, client, conf, admin, customers):
        from django_webix.contrib.sender.models import MessageTypology

        typology = MessageTypology.objects.create(typology="Avvisi")
        message(admin, customers[0], typology=typology)
        message(admin, customers[1])
        url = reverse("dwsender.messages_list.typology", kwargs={"typology_pk": typology.pk})
        rows = client.get(url, {"json": ""}).json()["data"]
        assert [row["recipient_str"] for row in rows] == ["Mario"]
        assert client.get(url).context["title"] == "Avvisi"

    def test_filter_by_typologies_group(self, client, conf, admin, customers):
        from django_webix.contrib.sender.models import MessageTypologiesGroup, MessageTypology

        typology = MessageTypology.objects.create(typology="Avvisi")
        group = MessageTypologiesGroup.objects.create(group_typologies="Comunicazioni", icon="fas fa-bell")
        group.message_typologies.add(typology)
        message(admin, customers[0], typology=typology)
        message(admin, customers[1])
        url = reverse("dwsender.messages_list.typologiesgroup", kwargs={"typologiesgroup_pk": group.pk})
        rows = client.get(url, {"json": ""}).json()["data"]
        assert [row["recipient_str"] for row in rows] == ["Mario"]
        assert client.get(url).context["title"] == "Comunicazioni"


class TestGroupedMessagesList:
    def test_json_rows(self, client, conf, admin, customers):
        """Recipients and attachments of each message, on every database"""
        sent = message(admin, customers[0])
        first, second = attachment("a.txt"), attachment("b.txt")
        sent.attachments.add(first, second)
        rows = client.get(reverse("dwsender.groupedmessages_list"), {"json": ""}).json()["data"]
        assert [row["recipients_count"] for row in rows] == [1]
        assert sorted(rows[0]["attachments_txt"].split("|")) == sorted([str(first.pk), str(second.pk)])


class TestInvoices:
    def test_periods_and_totals(self, client, conf, admin, customers):
        now = timezone.now()
        message(admin, customers[0], sender="MPA", cost="0.0500")
        message(admin, customers[1], sender="", cost="0.0500", recipient_status="failed")
        response = client.get(reverse("dwsender.invoices"), {"year": now.year})
        assert response.status_code == 200
        senders = {sender["name"]: sender for sender in response.context["senders"]}
        assert set(senders) == {"MPA", _("Sender not specified")}
        assert len(senders["MPA"]["periods"]) == 12
        current = senders["MPA"]["periods"][now.month - 1]
        assert current["messages_success"] == 1
        assert current["messages_to_be_invoiced"] == 1
        assert senders[_("Sender not specified")]["periods"][now.month - 1]["messages_fail"] == 1

    def test_quarter_period(self, client, conf, admin, customers):
        conf["invoices_period"] = "quarter"
        message(admin, customers[0], sender="MPA")
        response = client.get(reverse("dwsender.invoices"))
        assert len(response.context["senders"][0]["periods"]) == 4

    def test_invalid_period_group(self, client, conf, admin):
        conf["invoices_period"] = "weekly"
        assert client.get(reverse("dwsender.invoices")).status_code == 404

    def test_mark_invoiced(self, client, conf, admin, customers):
        now = timezone.now()
        sent = message(admin, customers[0], sender="MPA")
        anonymous = message(admin, customers[1], sender=None)
        # the client splits a lazy string into characters: the label goes as plain text
        period = str(sender_views.SenderInvoiceManagementView.groups["monthly"][now.month - 1])
        data = {"year": now.year, "period": period, "send_method": EMAIL_SEND_METHOD}
        assert client.post(reverse("dwsender.invoices"), dict(data, sender="MPA")).status_code == 200
        assert (
            client.post(reverse("dwsender.invoices"), dict(data, sender=_("Sender not specified"))).status_code == 200
        )
        sent.refresh_from_db()
        anonymous.refresh_from_db()
        assert sent.invoiced is True
        assert anonymous.invoiced is True


class TestInvoicesPost:
    def test_invalid_period(self, client, conf, admin):
        response = client.post(reverse("dwsender.invoices"), {"period": "Smarch", "send_method": EMAIL_SEND_METHOD})
        assert response.status_code == 400

    def test_missing_send_method(self, client, conf, admin):
        response = client.post(reverse("dwsender.invoices"), {"period": "Jan"})
        assert response.status_code == 400
