"""Tests for django_webix.contrib.sender.send_methods.skebby.gateway.

The gateway is a thin client of the Skebby REST API: requests.get and requests.post are replaced with
mocks returning canned responses, so the tests check the URL, the headers, the payload sent and how
the response is read, without network access."""

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django_webix.contrib.sender.send_methods.skebby.enums import SkebbyBoolean, SkebbyEncoding, SkebbyMessageType
from django_webix.contrib.sender.send_methods.skebby.exceptions import SkebbyException
from django_webix.contrib.sender.send_methods.skebby.gateway import Skebby

GATEWAY = "django_webix.contrib.sender.send_methods.skebby.gateway"
URL = "https://api.skebby.it/API/v1.0/REST/"


def response(status_code, text=""):
    return SimpleNamespace(status_code=status_code, text=text, content=text.encode())


@pytest.fixture
def skebby():
    """Skebby client already authenticated with a session key."""
    client = Skebby()
    client.authentication._user_key = "USER"
    client.authentication._session_key = "SESSION"
    return client


class TestAuthentication:
    def test_headers_without_login_raise(self):
        with pytest.raises(SkebbyException):
            Skebby.Authentication().headers

    def test_headers_with_user_key_only_raise(self):
        authentication = Skebby.Authentication()
        authentication._user_key = "USER"
        with pytest.raises(SkebbyException):
            authentication.headers

    def test_headers_with_session_key(self):
        authentication = Skebby.Authentication()
        authentication._user_key = "USER"
        authentication._session_key = "SESSION"
        assert authentication.headers == {
            "user_key": "USER",
            "Session_key": "SESSION",
            "Content-type": "application/json",
        }

    def test_headers_with_access_token(self):
        authentication = Skebby.Authentication()
        authentication._user_key = "USER"
        authentication._access_token = "TOKEN"
        assert authentication.headers == {
            "user_key": "USER",
            "Access_token": "TOKEN",
            "Content-type": "application/json",
        }

    def test_session_key_wins_over_access_token(self):
        authentication = Skebby.Authentication()
        authentication._user_key = "USER"
        authentication._session_key = "SESSION"
        authentication._access_token = "TOKEN"
        assert "Session_key" in authentication.headers
        assert "Access_token" not in authentication.headers

    def test_session_key_login(self):
        authentication = Skebby.Authentication()
        with patch(GATEWAY + ".requests.get", return_value=response(200, "USER;SESSION")) as get:
            authentication.session_key("name", "secret")
        get.assert_called_once_with(URL + "login", params={"username": "name", "password": "secret"})
        assert authentication._user_key == "USER"
        assert authentication._session_key == "SESSION"
        assert authentication._access_token is None

    def test_user_token_login(self):
        authentication = Skebby.Authentication()
        with patch(GATEWAY + ".requests.get", return_value=response(200, "USER;TOKEN")) as get:
            authentication.user_token("name", "secret")
        get.assert_called_once_with(URL + "token", params={"username": "name", "password": "secret"})
        assert authentication._user_key == "USER"
        assert authentication._access_token == "TOKEN"
        assert authentication._session_key is None

    @pytest.mark.parametrize("method", ["session_key", "user_token"])
    def test_login_error_raises_and_keeps_state(self, method):
        authentication = Skebby.Authentication()
        with patch(GATEWAY + ".requests.get", return_value=response(401, "denied")):
            with pytest.raises(SkebbyException, match="401"):
                getattr(authentication, method)("name", "wrong")
        assert authentication._user_key is None


class TestUser:
    def test_dashboard(self, skebby):
        with patch(GATEWAY + ".requests.get", return_value=response(200, "https://dashboard")) as get:
            assert skebby.user.dashboard() == "https://dashboard"
        get.assert_called_once_with(URL + "dashboard", headers=skebby.authentication.headers)

    @pytest.mark.parametrize("text, expected", [("true", True), ("false", False)])
    def test_verify_session(self, skebby, text, expected):
        with patch(GATEWAY + ".requests.get", return_value=response(200, text)) as get:
            assert skebby.user.verify_session() is expected
        get.assert_called_once_with(URL + "checksession", headers=skebby.authentication.headers)

    @pytest.mark.parametrize("text, expected", [("true", True), ("false", False)])
    def test_reset_password(self, skebby, text, expected):
        with patch(GATEWAY + ".requests.get", return_value=response(200, text)) as get:
            assert skebby.user.reset_password("new") is expected
        get.assert_called_once_with(
            URL + "pwdreset", params={"password": "new"}, headers=skebby.authentication.headers
        )

    def test_user_status(self, skebby):
        status = {"money": 1.5, "sms": [{"type": "GP", "quantity": 10}]}
        with patch(GATEWAY + ".requests.get", return_value=response(200, json.dumps(status))) as get:
            assert skebby.user.user_status(get_money=SkebbyBoolean.TRUE) == status
        get.assert_called_once_with(
            URL + "status",
            params={"getMoney": "true", "typeAliases": "false"},
            headers=skebby.authentication.headers,
        )

    @pytest.mark.parametrize(
        "kwargs", [{"get_money": True}, {"type_aliases": "false"}], ids=["get_money", "type_aliases"]
    )
    def test_user_status_accepts_only_enum(self, skebby, kwargs):
        with patch(GATEWAY + ".requests.get") as get:
            with pytest.raises(SkebbyException):
                skebby.user.user_status(**kwargs)
        get.assert_not_called()

    @pytest.mark.parametrize(
        "call",
        [
            lambda client: client.user.dashboard(),
            lambda client: client.user.verify_session(),
            lambda client: client.user.reset_password("new"),
            lambda client: client.user.user_status(),
        ],
        ids=["dashboard", "verify_session", "reset_password", "user_status"],
    )
    def test_http_error_raises(self, skebby, call):
        with patch(GATEWAY + ".requests.get", return_value=response(500, "error")):
            with pytest.raises(SkebbyException, match="500"):
                call(skebby)


class TestContacts:
    def test_add_contact_payload(self, skebby):
        with patch(GATEWAY + ".requests.post", return_value=response(201, '{"id": "AB12"}')) as post:
            result = skebby.contacts.add_contact("a@b.it", "+393331234567", name="Mario", zip_code="38100")
        assert result == {"id": "AB12"}
        args, kwargs = post.call_args
        assert args == (URL + "contact",)
        assert kwargs["headers"] == skebby.authentication.headers
        payload = json.loads(kwargs["data"])
        assert payload["email"] == "a@b.it"
        assert payload["phoneNumber"] == "+393331234567"
        assert payload["name"] == "Mario"
        assert payload["zip"] == "38100"
        assert payload["groupIds"] == []
        assert payload["custom10"] == ""

    def test_add_contact_skips_none_fields(self, skebby):
        with patch(GATEWAY + ".requests.post", return_value=response(201, "{}")) as post:
            skebby.contacts.add_contact("a@b.it", "+393331234567", name=None, custom1=None, group_ids=["G1"])
        payload = json.loads(post.call_args.kwargs["data"])
        assert "name" not in payload
        assert "custom1" not in payload
        assert payload["groupIds"] == ["G1"]

    def test_add_contact_error_raises(self, skebby):
        with patch(GATEWAY + ".requests.post", return_value=response(200, "{}")):
            with pytest.raises(SkebbyException, match="200"):
                skebby.contacts.add_contact("a@b.it", "+393331234567")


class TestSmsSend:
    def test_send_sms_payload(self, skebby):
        answer = {"result": "OK", "order_id": "ORD1", "total_sent": 1}
        with patch(GATEWAY + ".requests.post", return_value=response(201, json.dumps(answer))) as post:
            result = skebby.sms_send.send_sms(
                SkebbyMessageType.GP,
                "Ciao",
                ["+393331234567"],
                sender="MPA",
                order_id="ORD1",
                encoding=SkebbyEncoding.UCS2,
                campaign_name="prova",
            )
        assert result == answer
        args, kwargs = post.call_args
        assert args == (URL + "sms",)
        payload = json.loads(kwargs["data"])
        assert payload == {
            "message_type": "GP",
            "message": "Ciao",
            "recipient": ["+393331234567"],
            "sender": "MPA",
            "order_id": "ORD1",
            "returnCredits": "false",
            "returnRemaining": "false",
            "allowInvalidRecipients": "false",
            "encoding": "ucs2",
            "campaign_name": "prova",
            "max_fragments": 7,
            "truncate": "true",
        }

    @pytest.mark.parametrize(
        "recipient, expected",
        [(None, []), ("+393331234567", ["+393331234567"]), (["+39333", "+39334"], ["+39333", "+39334"])],
        ids=["none", "single", "list"],
    )
    def test_send_sms_recipient_normalized(self, skebby, recipient, expected):
        with patch(GATEWAY + ".requests.post", return_value=response(201, "{}")) as post:
            skebby.sms_send.send_sms(SkebbyMessageType.TI, "Ciao", recipient)
        assert json.loads(post.call_args.kwargs["data"])["recipient"] == expected

    def test_send_sms_optional_fields(self, skebby):
        with patch(GATEWAY + ".requests.post", return_value=response(201, "{}")) as post:
            skebby.sms_send.send_sms(
                SkebbyMessageType.SI,
                "Ciao",
                [],
                sender=None,
                scheduled_delivery_time="20261116120000",
                scheduled_delivery_timezone="Europe/Rome",
                id_landing="L1",
                richsms_url="https://example.com",
                max_fragments=None,
                truncate=None,
            )
        payload = json.loads(post.call_args.kwargs["data"])
        assert "sender" not in payload
        assert "max_fragments" not in payload
        assert "truncate" not in payload
        assert payload["scheduled_delivery_time"] == "20261116120000"
        assert payload["scheduled_delivery_timezone"] == "Europe/Rome"
        assert payload["id_landing"] == "L1"
        assert payload["richsms_url"] == "https://example.com"

    def test_send_parametric_sms_payload(self, skebby):
        recipients = {"+393331234567": {"nome": "Mario"}}
        with patch(GATEWAY + ".requests.post", return_value=response(201, '{"result": "OK"}')) as post:
            result = skebby.sms_send.send_parametric_sms(
                SkebbyMessageType.GP,
                "Ciao ${nome}",
                recipients,
                scheduled_delivery_time="20261116120000",
                scheduled_delivery_timezone="Europe/Rome",
                order_id="ORD2",
                id_landing="L1",
                campaign_name="prova",
                richsms_url="https://example.com",
                richsms_mode="DIRECT_URL",
            )
        assert result == {"result": "OK"}
        args, kwargs = post.call_args
        assert args == (URL + "paramsms",)
        payload = json.loads(kwargs["data"])
        assert payload["message_type"] == "GP"
        assert payload["recipients"] == recipients
        assert payload["order_id"] == "ORD2"
        assert payload["richsms_mode"] == "DIRECT_URL"
        assert payload["scheduled_delivery_timezone"] == "Europe/Rome"

    def test_send_parametric_sms_without_recipients(self, skebby):
        with patch(GATEWAY + ".requests.post", return_value=response(201, "{}")) as post:
            skebby.sms_send.send_parametric_sms(SkebbyMessageType.GP, "Ciao", None, sender=None, truncate=None)
        payload = json.loads(post.call_args.kwargs["data"])
        assert payload["recipients"] == {}
        assert "sender" not in payload
        assert "truncate" not in payload

    def test_get_sms_state(self, skebby):
        state = {"recipient_number": 1, "result": "OK", "recipients": []}
        with patch(GATEWAY + ".requests.get", return_value=response(200, json.dumps(state))) as get:
            assert skebby.sms_send.get_sms_state("ORD1") == state
        get.assert_called_once_with(URL + "sms/ORD1", headers=skebby.authentication.headers)

    @pytest.mark.parametrize("method", ["send_sms", "send_parametric_sms"])
    def test_send_error_raises(self, skebby, method):
        with patch(GATEWAY + ".requests.post", return_value=response(400, "bad request")):
            with pytest.raises(SkebbyException, match="400"):
                getattr(skebby.sms_send, method)(SkebbyMessageType.GP, "Ciao", None)

    def test_get_sms_state_error_raises(self, skebby):
        with patch(GATEWAY + ".requests.get", return_value=response(404, "not found")):
            with pytest.raises(SkebbyException, match="404"):
                skebby.sms_send.get_sms_state("ORD1")


class TestSmsHistory:
    def test_get_sent_sms_history(self, skebby):
        with patch(GATEWAY + ".requests.get", return_value=response(200, '{"total": 0}')) as get:
            assert skebby.sms_history.get_sent_sms_history("20260101000000") == {"total": 0}
        get.assert_called_once_with(
            URL + "smshistory",
            params={"from": "20260101000000", "to": "now", "pageNumber": 1, "pageSize": 10},
            headers=skebby.authentication.headers,
        )

    def test_get_sent_sms_history_timezone(self, skebby):
        with patch(GATEWAY + ".requests.get", return_value=response(200, "{}")) as get:
            skebby.sms_history.get_sent_sms_history("20260101000000", timezone="Europe/Rome", page_size=50)
        params = get.call_args.kwargs["params"]
        assert params["timezone"] == "Europe/Rome"
        assert params["pageSize"] == 50

    def test_get_sent_sms_to_recipient(self, skebby):
        with patch(GATEWAY + ".requests.get", return_value=response(200, '{"total": 1}')) as get:
            result = skebby.sms_history.get_sent_sms_to_recipient(
                "+393331234567", "20260101000000", timezone="Europe/Rome"
            )
        assert result == {"total": 1}
        args, kwargs = get.call_args
        assert args == (URL + "rcptHistory",)
        assert kwargs["params"] == {
            "recipient": "+393331234567",
            "from": "20260101000000",
            "to": "now",
            "pageNumber": 1,
            "pageSize": 10,
            "timezone": "Europe/Rome",
        }

    def test_get_sent_rich_sms_statistics(self, skebby):
        with patch(GATEWAY + ".requests.get", return_value=response(200, '{"summary": {}}')) as get:
            assert skebby.sms_history.get_sent_rich_sms_statistics("ORD1") == {"summary": {}}
        get.assert_called_once_with(
            URL + "smsrich/statistics", params={"order_id": "ORD1"}, headers=skebby.authentication.headers
        )

    @pytest.mark.parametrize(
        "call",
        [
            lambda client: client.sms_history.get_sent_sms_history("20260101000000"),
            lambda client: client.sms_history.get_sent_sms_to_recipient("+39333", "20260101000000"),
            lambda client: client.sms_history.get_sent_rich_sms_statistics("ORD1"),
        ],
        ids=["history", "recipient", "rich_statistics"],
    )
    def test_http_error_raises(self, skebby, call):
        with patch(GATEWAY + ".requests.get", return_value=response(500, "error")):
            with pytest.raises(SkebbyException, match="500"):
                call(skebby)


class TestNotImplemented:
    @pytest.mark.parametrize(
        "section, method",
        [
            ("contacts", "add_multiple_contacts"),
            ("contacts", "get_contact"),
            ("contacts", "get_all_contacts"),
            ("contacts", "get_contact_custom_fields"),
            ("contacts", "add_contact_to_blacklist"),
            ("contacts", "add_multiple_contacts_to_blacklist"),
            ("contacts", "add_phone_number_to_blacklist"),
            ("contacts_groups", "create_contacts_group"),
            ("contacts_groups", "modify_existing_contacts_group"),
            ("contacts_groups", "delete_contacts_group"),
            ("contacts_groups", "list_contact_group"),
            ("contacts_groups", "add_contact_to_group"),
            ("contacts_groups", "remove_contact_from_group"),
            ("tpoa", "create_alias"),
            ("tpoa", "get_aliases"),
            ("tpoa", "get_alias"),
            ("tpoa", "remove_alias"),
            ("sms_send", "send_sms_to_group"),
            ("sms_send", "delete_scheduled_message"),
            ("sms_send", "delete_all_scheduled_messages"),
            ("sms_blacklist", "add_phone_number_to_blacklist"),
            ("sms_blacklist", "add_multiple_numbers_to_blacklist"),
            ("sms_blacklist", "retrieve_phone_numbers_in_blacklist"),
            ("received_sms", "get_new_received_messages"),
            ("received_sms", "get_received_messages"),
            ("received_sms", "get_received_messages_after_specified_message"),
            ("received_sms", "get_mo_received_messages"),
            ("landing_pages", "list_published_landing_pages"),
            ("subaccounts", "list_subaccounts"),
            ("subaccounts", "create_subaccount"),
            ("subaccounts", "edit_subaccount"),
            ("subaccounts", "change_subaccount_password"),
            ("subaccounts", "get_subaccount"),
            ("subaccounts", "get_subaccount_available_credits"),
            ("subaccounts", "get_subaccount_purchases"),
            ("subaccounts", "create_subaccount_purchase"),
            ("subaccounts", "delete_subaccount_purchase"),
            ("two_factor_authentication", "request_2fa_pin"),
            ("two_factor_authentication", "verify_2fa_pin"),
        ],
    )
    def test_raises(self, skebby, section, method):
        with pytest.raises(NotImplementedError):
            getattr(getattr(skebby, section), method)()


class TestClient:
    def test_sections_share_the_authentication(self):
        client = Skebby()
        sections = [
            client.user,
            client.contacts,
            client.contacts_groups,
            client.tpoa,
            client.sms_send,
            client.sms_history,
            client.sms_blacklist,
            client.received_sms,
            client.landing_pages,
            client.subaccounts,
            client.two_factor_authentication,
        ]
        assert all(section._authentication is client.authentication for section in sections)
