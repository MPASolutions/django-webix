"""Tests for the Skebby send method: send_utils (send, recipients_clean, presend_check), the state check tasks
and the skebby_manage command.

The test settings configure only the email method, so the Skebby config is patched on
get_config_from_settings; the Skebby client is replaced with a mock, so nothing goes on the network."""

import datetime
from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.utils import timezone
from django_webix.contrib.sender.send_methods.skebby import send_utils
from django_webix.contrib.sender.send_methods.skebby.enums import SkebbyBoolean, SkebbyMessageType
from django_webix.contrib.sender.send_methods.skebby.exceptions import SkebbyException
from django_webix.contrib.sender.send_methods.skebby.tasks import SKEBBY_SEND_METHOD, check_state, check_state_history
from tests.app_name.models import Author

GET_CONFIG = "django_webix.contrib.sender.utils.get_config_from_settings"
SEND_UTILS_SKEBBY = "django_webix.contrib.sender.send_methods.skebby.send_utils.Skebby"
TASKS_SKEBBY = "django_webix.contrib.sender.send_methods.skebby.tasks.Skebby"

CONFIG_SKEBBY = {
    "region": "IT",
    "method": SkebbyMessageType.GP,
    "username": "user",
    "password": "secret",
    "sender_string": "MPA",
    "cost": 0.05,
}


@pytest.fixture
def config():
    with patch(GET_CONFIG, return_value=dict(CONFIG_SKEBBY)) as get_config:
        yield get_config


@pytest.fixture
def user(db):
    return User.objects.create_user("skebby-test", password="x")


@pytest.fixture
def authors(db):
    return [Author.objects.create(name="Autore {}".format(i)) for i in range(3)]


@pytest.fixture
def message_sent(user):
    from django_webix.contrib.sender.models import MessageSent

    return MessageSent.objects.create(send_method=SKEBBY_SEND_METHOD, body="Ciao", user=user, extra={"anno": 2026})


def empty_recipients():
    return {key: {"recipients": [], "address": []} for key in ("valids", "duplicates", "invalids")}


def add_recipient(message_sent, author, address, status="unknown"):
    from django_webix.contrib.sender.models import MessageRecipient

    return MessageRecipient.objects.create(
        message_sent=message_sent,
        content_type=ContentType.objects.get_for_model(Author),
        object_id=author.pk,
        recipient_address=address,
        status=status,
    )


class TestCheckConfig:
    def test_complete_config(self):
        send_utils.check_config_skebby(dict(CONFIG_SKEBBY))

    def test_not_a_dict(self):
        with pytest.raises(AssertionError, match="dictionary"):
            send_utils.check_config_skebby(None)

    @pytest.mark.parametrize("key", ["region", "method", "username", "password", "sender_string", "cost"])
    def test_missing_key(self, key):
        config = dict(CONFIG_SKEBBY)
        del config[key]
        with pytest.raises(AssertionError, match=key):
            send_utils.check_config_skebby(config)


class TestPresendCheck:
    def test_gsm_body_is_valid(self):
        assert send_utils.presend_check("", "Ciao Mario, è tutto ok? 10€") is None

    def test_invalid_characters_are_returned(self):
        result, status = send_utils.presend_check("", "Ciao 😀 ✓x✓")
        assert status == 400
        assert result["data"] == "😀✓✓"


class TestAttachmentsFormat:
    def test_appends_the_short_urls(self):
        attachments = [
            SimpleNamespace(get_short_url=lambda: "https://s/1"),
            SimpleNamespace(get_short_url=lambda: "https://s/2"),
        ]
        assert send_utils.attachments_format(attachments, "Ciao") == "Ciao\nhttps://s/1\nhttps://s/2"

    def test_without_attachments(self):
        assert send_utils.attachments_format([], "Ciao") == "Ciao"


class TestRecipientsClean:
    def test_valid_duplicate_and_invalid_numbers(self, config):
        first = SimpleNamespace(get_sms="333 123 4567")
        second = SimpleNamespace(get_sms=["+39 333 1234567", "not a number"])
        third = SimpleNamespace(get_sms="12")
        recipients = empty_recipients()

        send_utils.recipients_clean([first, second, third], recipients)

        assert recipients["valids"] == {"recipients": [first], "address": ["+393331234567"]}
        assert recipients["duplicates"] == {"recipients": [second], "address": ["+393331234567"]}
        assert recipients["invalids"]["recipients"] == [second, third]
        assert recipients["invalids"]["address"] == ["not a number", "+3912"]

    def test_config_resolved_with_request_user(self, config):
        request = SimpleNamespace(user="request-user")
        with patch("django_webix.contrib.sender.utils.get_extra_context", return_value={"anno": 2026}):
            send_utils.recipients_clean([], empty_recipients(), request)
        config.assert_called_once_with("skebby", user="request-user", context={"anno": 2026})


@pytest.mark.django_db
class TestSend:
    def recipients(self, authors):
        return {
            "valids": [(authors[0], "+393331111111"), (authors[1], "+393332222222")],
            "duplicates": [(authors[2], "+393331111111")],
            "invalids": [(authors[2], None)],
        }

    def test_success(self, config, message_sent, authors):
        from django_webix.contrib.sender.models import MessageRecipient

        with patch(SEND_UTILS_SKEBBY) as skebby_class:
            skebby = skebby_class.return_value
            skebby.sms_send.send_sms.return_value = {"result": "OK", "order_id": "ORD1", "total_sent": 4}
            result = send_utils.send(self.recipients(authors), "", "Riga 1\r\nRiga 2", message_sent)

        config.assert_called_once_with("skebby", user=message_sent.user, context={"anno": 2026})
        skebby.authentication.session_key.assert_called_once_with(username="user", password="secret")
        skebby.sms_send.send_sms.assert_called_once_with(
            message_type=SkebbyMessageType.GP,
            message="Riga 1\nRiga 2",
            recipient=["+393331111111", "+393332222222"],
            sender="MPA",
            return_credits=SkebbyBoolean.TRUE,
        )
        assert result is message_sent
        message_sent.refresh_from_db()
        assert message_sent.extra == {
            "anno": 2026,
            "result": "OK",
            "order_id": "ORD1",
            "total_sent": 4,
            "status": "success",
        }

        statuses = dict(MessageRecipient.objects.values_list("recipient_address", "status"))
        assert statuses == {"+393331111111": "duplicate", "+393332222222": "unknown", "invalid": "invalid"}
        valids = MessageRecipient.objects.filter(status="unknown")
        assert set(valids.values_list("sent_number", flat=True)) == {2}

    def test_optional_config_keys_are_passed(self, config, message_sent, authors):
        config.return_value.update(
            {"encoding": "ucs2", "truncate": SkebbyBoolean.FALSE, "max_fragments": 3, "allow_invalid_recipients": True}
        )
        with patch(SEND_UTILS_SKEBBY) as skebby_class:
            skebby_class.return_value.sms_send.send_sms.return_value = {"result": "OK"}
            send_utils.send(self.recipients(authors), "", "Ciao", message_sent)
        kwargs = skebby_class.return_value.sms_send.send_sms.call_args.kwargs
        assert kwargs["encoding"] == "ucs2"
        assert kwargs["truncate"] == SkebbyBoolean.FALSE
        assert kwargs["max_fragments"] == 3
        assert kwargs["allow_invalid_recipients"] is True

    def test_without_total_sent_the_counter_stays_zero(self, config, message_sent, authors):
        from django_webix.contrib.sender.models import MessageRecipient

        with patch(SEND_UTILS_SKEBBY) as skebby_class:
            skebby_class.return_value.sms_send.send_sms.return_value = {"result": "OK"}
            send_utils.send(self.recipients(authors), "", "Ciao", message_sent)
        assert set(MessageRecipient.objects.filter(status="unknown").values_list("sent_number", flat=True)) == {0}

    def test_gateway_error_marks_recipients_failed(self, config, message_sent, authors):
        from django_webix.contrib.sender.models import MessageRecipient

        with patch(SEND_UTILS_SKEBBY) as skebby_class:
            skebby_class.return_value.authentication.session_key.side_effect = SkebbyException("login failed")
            send_utils.send(self.recipients(authors), "", "Ciao", message_sent)

        message_sent.refresh_from_db()
        assert message_sent.extra == {"anno": 2026, "status": "failed", "error": "login failed"}
        assert MessageRecipient.objects.filter(status="failed").count() == 2
        assert set(MessageRecipient.objects.filter(status="failed").values_list("sent_number", flat=True)) == {0}

    @pytest.mark.parametrize(
        "recipients",
        [
            [],
            {"valids": [], "duplicates": []},
            {"valids": [], "duplicates": [], "invalids": None},
            {"valids": (), "duplicates": [], "invalids": []},
        ],
        ids=["not_a_dict", "missing_key", "invalids_not_list", "valids_not_list"],
    )
    def test_wrong_recipients(self, message_sent, recipients):
        with pytest.raises(Exception, match="recipients"):
            send_utils.send(recipients, "", "Ciao", message_sent)

    def test_wrong_body(self, message_sent):
        with pytest.raises(Exception, match="body"):
            send_utils.send({"valids": [], "duplicates": [], "invalids": []}, "", None, message_sent)

    def test_wrong_message_sent(self):
        with pytest.raises(Exception, match="message_sent"):
            send_utils.send({"valids": [], "duplicates": [], "invalids": []}, "", "Ciao", None)

    def test_sender_not_installed(self, settings, message_sent):
        settings.INSTALLED_APPS = [app for app in settings.INSTALLED_APPS if app != "django_webix.contrib.sender"]
        with pytest.raises(Exception, match="INSTALLED_APPS"):
            send_utils.send({"valids": [], "duplicates": [], "invalids": []}, "", "Ciao", message_sent)


@pytest.mark.django_db
class TestCheckState:
    def test_unknown_order_id(self):
        assert check_state("missing") == {"status": "Invalid order id"}

    def test_updates_the_recipients(self, config, message_sent, authors):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        delivered = add_recipient(message_sent, authors[0], "+393331111111")
        waiting = add_recipient(message_sent, authors[1], "+393332222222")
        rejected = add_recipient(message_sent, authors[2], "+393333333333")
        state = {
            "recipients": [
                {"destination": "+393331111111", "status": "DLVRD"},
                {"destination": "+393332222222", "status": "WAIT4DLVR"},
                {"destination": "+393333333333", "status": "KO"},
            ]
        }
        with patch(TASKS_SKEBBY) as skebby_class:
            skebby_class.return_value.sms_send.get_sms_state.return_value = state
            assert check_state("ORD1") == {"status": "incomplete"}

        skebby_class.return_value.sms_send.get_sms_state.assert_called_once_with("ORD1")
        for recipient, status in [(delivered, "success"), (waiting, "unknown"), (rejected, "failed")]:
            recipient.refresh_from_db()
            assert recipient.status == status

    def test_all_updated_after_the_check(self, config, message_sent, authors):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        add_recipient(message_sent, authors[0], "+393331111111")
        with patch(TASKS_SKEBBY) as skebby_class:
            skebby_class.return_value.sms_send.get_sms_state.return_value = {
                "recipients": [{"destination": "+393331111111", "status": "SENT"}]
            }
            assert check_state("ORD1") == {"status": "all_updated"}

    def test_nothing_to_check(self, config, message_sent, authors):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        add_recipient(message_sent, authors[0], "+393331111111", status="success")
        with patch(TASKS_SKEBBY) as skebby_class:
            assert check_state("ORD1") == {"status": "all_updated"}
        skebby_class.return_value.sms_send.get_sms_state.assert_not_called()

    def test_gateway_error(self, config, message_sent):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        error = SkebbyException("login failed")
        with patch(TASKS_SKEBBY) as skebby_class:
            skebby_class.return_value.authentication.session_key.side_effect = error
            assert check_state("ORD1") == {"status": error}

    def test_sender_not_installed(self, settings):
        settings.INSTALLED_APPS = [app for app in settings.INSTALLED_APPS if app != "django_webix.contrib.sender"]
        with pytest.raises(Exception, match="INSTALLED_APPS"):
            check_state("ORD1")


@pytest.mark.django_db
class TestCheckStateHistory:
    def history(self, *communications):
        skebby = MagicMock()
        skebby.sms_history.get_sent_sms_to_recipient.return_value = {"rcpthistory": list(communications)}
        return skebby

    def test_updates_matching_order_ids(self, config, message_sent, authors):
        message_sent.extra = {"order_id": 77}
        message_sent.save()
        ok = add_recipient(message_sent, authors[0], "+393331111111")
        skebby = self.history(
            {"sender": "MPA", "order_id": "77", "status": 4},
            {"sender": "MPA", "order_id": "99", "status": 4},
            {"sender": "ALTRO", "order_id": "77", "status": 9},
            {"sender": "MPA", "status": 9},
        )
        with patch(TASKS_SKEBBY, return_value=skebby):
            assert check_state_history() == {"remaining": 0}

        skebby.authentication.session_key.assert_called_once_with(username="user", password="secret")
        kwargs = skebby.sms_history.get_sent_sms_to_recipient.call_args.kwargs
        assert kwargs["recipient"] == "+393331111111"
        assert kwargs["page_size"] == 1000
        ok.refresh_from_db()
        assert ok.status == "success"

    @pytest.mark.parametrize("status, expected", [(9, "failed"), (10, "failed"), (2, "unknown")])
    def test_status_mapping(self, config, message_sent, authors, status, expected):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        recipient = add_recipient(message_sent, authors[0], "+393331111111")
        with patch(TASKS_SKEBBY, return_value=self.history({"sender": "MPA", "order_id": "ORD1", "status": status})):
            check_state_history()
        recipient.refresh_from_db()
        assert recipient.status == expected

    def test_all_sender_names(self, config, message_sent, authors):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        recipient = add_recipient(message_sent, authors[0], "+393331111111")
        skebby = self.history({"sender": "ALTRO", "order_id": "ORD1", "status": 4})
        with patch(TASKS_SKEBBY, return_value=skebby):
            check_state_history(same_sender_name=False)
        recipient.refresh_from_db()
        assert recipient.status == "success"

    def test_oldest_date_is_used(self, config, message_sent, authors):
        from django_webix.contrib.sender.models import MessageRecipient

        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        newer = add_recipient(message_sent, authors[0], "+393331111111")
        older = add_recipient(message_sent, authors[1], "+393331111111")
        MessageRecipient.objects.filter(pk=older.pk).update(
            creation_date=newer.creation_date - datetime.timedelta(days=3)
        )
        skebby = self.history()
        with patch(TASKS_SKEBBY, return_value=skebby):
            check_state_history()
        expected = (newer.creation_date - datetime.timedelta(days=3)).strftime("%Y%m%d000000")
        assert skebby.sms_history.get_sent_sms_to_recipient.call_args.kwargs["date_from"] == expected

    def test_days_filter(self, config, message_sent, authors):
        from django_webix.contrib.sender.models import MessageSent

        add_recipient(message_sent, authors[0], "+393331111111")
        MessageSent.objects.filter(pk=message_sent.pk).update(
            creation_date=timezone.now() - datetime.timedelta(days=10)
        )
        skebby = self.history()
        with patch(TASKS_SKEBBY, return_value=skebby):
            assert check_state_history(days=5) == {"remaining": 1}
        skebby.authentication.session_key.assert_not_called()

    def test_unknown_status_is_reported_per_account(self, config, message_sent, authors):
        message_sent.extra = {"order_id": "ORD1"}
        message_sent.save()
        add_recipient(message_sent, authors[0], "+393331111111")
        with patch(TASKS_SKEBBY, return_value=self.history({"sender": "MPA", "order_id": "ORD1", "status": 5})):
            result = check_state_history()
        assert result["remaining"] == 1
        assert result["errors"][0]["username"] == "user"
        assert "Status sconosciuto" in result["errors"][0]["status"]

    def test_accounts_are_checked_separately(self, message_sent, user, authors):
        from django_webix.contrib.sender.models import MessageSent

        other = MessageSent.objects.create(
            send_method=SKEBBY_SEND_METHOD, body="Ciao", user=user, extra={"account": "b"}
        )
        add_recipient(message_sent, authors[0], "+393331111111")
        add_recipient(other, authors[1], "+393332222222")

        def config_for(method, user=None, context=None):
            username = "b" if (context or {}).get("account") == "b" else "a"
            return dict(CONFIG_SKEBBY, username=username)

        failing = MagicMock()
        failing.authentication.session_key.side_effect = SkebbyException("account b locked")
        working = self.history()
        with patch(GET_CONFIG, side_effect=config_for):
            with patch(TASKS_SKEBBY, side_effect=[working, failing]):
                result = check_state_history()
        assert result["remaining"] == 2
        assert result["errors"] == [{"username": "b", "status": "account b locked"}]
        working.sms_history.get_sent_sms_to_recipient.assert_called_once()

    def test_sender_not_installed(self, settings):
        settings.INSTALLED_APPS = [app for app in settings.INSTALLED_APPS if app != "django_webix.contrib.sender"]
        with pytest.raises(Exception, match="INSTALLED_APPS"):
            check_state_history()


class TestSkebbyManageCommand:
    def test_check_state(self):
        out = StringIO()
        result = {"remaining": 3, "errors": [{"username": "user", "status": "login failed"}]}
        path = "django_webix.contrib.sender.management.commands.skebby_manage.check_state_history"
        with patch(path, return_value=result) as check:
            call_command("skebby_manage", "check-state", "--days", "7", stdout=out)
        check.assert_called_once_with(same_sender_name=True, days=7)
        assert "Error (user): login failed" in out.getvalue()
        assert "Remaining: 3" in out.getvalue()

    def test_check_state_all_sender_names(self):
        path = "django_webix.contrib.sender.management.commands.skebby_manage.check_state_history"
        with patch(path, return_value={}) as check:
            call_command("skebby_manage", "check-state", "--all-sender-name", stdout=StringIO())
        check.assert_called_once_with(same_sender_name=False, days=None)
