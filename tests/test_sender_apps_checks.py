"""Tests for the checks of django_webix.contrib.sender.apps.SenderConfig on the WEBIX_SENDER setting: the missing
keys are refused with ImproperlyConfigured, the default functions of the known methods are filled in.

Every test works on a new SenderConfig with its own CONF, the configuration of the installed app is not touched."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.utils import translation
from django_webix.contrib import sender
from django_webix.contrib.sender.apps import SenderConfig

BASE = "django_webix.contrib.sender.send_methods"


def email_config(user):
    """callable email config used by the tests."""
    return {"from_email": "noreply@test.local"}


def user_cost(self, send_method, context=None):
    """user cost function used by the tests."""
    return 7


def app_config(conf):
    config = SenderConfig("django_webix.contrib.sender", sender)
    config.CONF = conf
    return config


def method(name, **kwargs):
    return {"method": name, "verbose_name": name, "show_in_list": True, "show_in_chat": False, **kwargs}


@pytest.fixture(autouse=True)
def english():
    with translation.override("en"):
        yield


@pytest.fixture
def user_get_cost():
    User = get_user_model()
    get_cost = User.get_cost
    yield
    User.get_cost = get_cost


class TestSendMethodsCheck:
    @pytest.mark.parametrize("key", ["method", "verbose_name", "show_in_list", "show_in_chat"])
    def test_common_key_is_required(self, key):
        send_method = method("storage")
        del send_method[key]
        with pytest.raises(ImproperlyConfigured, match=f"`{key}` is not configured in send method"):
            app_config({"send_methods": [send_method]}).send_methods_check()

    @pytest.mark.parametrize(
        "send_method",
        [
            method("email", config={"from_email": "noreply@test.local"}),
            method("skebby", config={}),
            method("storage"),
        ],
    )
    def test_known_method_gets_the_default_functions(self, send_method):
        name = send_method["method"]
        app_config({"send_methods": [send_method]}).send_methods_check()
        assert send_method["function"] == f"{BASE}.{name}.send"
        assert send_method["recipients_clean"] == f"{BASE}.{name}.recipients_clean"
        assert send_method["presend_check"] == f"{BASE}.{name}.presend_check"
        assert send_method["attachments_format"] == f"{BASE}.{name}.attachments_format"

    @pytest.mark.parametrize(
        "given, missing",
        [
            ({}, "function"),
            ({"function": f"{BASE}.storage.send"}, "recipients_clean"),
            (
                {"function": f"{BASE}.storage.send", "recipients_clean": f"{BASE}.storage.recipients_clean"},
                "presend_check",
            ),
            (
                {
                    "function": f"{BASE}.storage.send",
                    "recipients_clean": f"{BASE}.storage.recipients_clean",
                    "presend_check": f"{BASE}.storage.presend_check",
                },
                "attachments_format",
            ),
        ],
    )
    def test_unknown_method_needs_every_function(self, given, missing):
        with pytest.raises(ImproperlyConfigured, match=f"`{missing}` is not configured in send method"):
            app_config({"send_methods": [method("fax", **given)]}).send_methods_check()

    def test_unknown_method_with_every_function_is_accepted(self):
        send_method = method(
            "fax",
            function=f"{BASE}.storage.send",
            recipients_clean=f"{BASE}.storage.recipients_clean",
            presend_check=f"{BASE}.storage.presend_check",
            attachments_format=f"{BASE}.storage.attachments_format",
        )
        app_config({"send_methods": [send_method]}).send_methods_check()
        assert send_method["function"] == f"{BASE}.storage.send"

    def test_function_must_be_importable(self):
        with pytest.raises(ImportError):
            app_config(
                {"send_methods": [method("storage", function=f"{BASE}.storage.non_esiste")]}
            ).send_methods_check()

    def test_method_used_twice_is_refused(self):
        with pytest.raises(ImproperlyConfigured, match="`storage` method is used 2 times instead of 1"):
            app_config({"send_methods": [method("storage"), method("storage")]}).send_methods_check()

    @pytest.mark.parametrize("send_method", [method("email"), method("email", config={"host": "smtp"})])
    def test_email_needs_from_email(self, send_method):
        with pytest.raises(ImproperlyConfigured, match="Email `config` is not configured"):
            app_config({"send_methods": [send_method]}).send_methods_check()

    def test_email_config_can_be_a_callable_path(self):
        send_method = method("email", config="tests.test_sender_apps_checks.email_config")
        app_config({"send_methods": [send_method]}).send_methods_check()
        assert send_method["function"] == f"{BASE}.email.send"

    def test_config_of_another_type_is_refused(self):
        with pytest.raises(ImproperlyConfigured, match="Config must be a dict instance or importable string"):
            app_config({"send_methods": [method("email", config=["noreply@test.local"])]}).send_methods_check()

    def test_skebby_needs_config(self):
        with pytest.raises(ImproperlyConfigured, match="Skebby `config` is not configured"):
            app_config({"send_methods": [method("skebby")]}).send_methods_check()


class TestInitialSendMethodsCheck:
    def test_method_is_required(self):
        with pytest.raises(ImproperlyConfigured, match="`method` is not configured in initial send method"):
            app_config({"initial_send_methods": [{}]}).initial_send_methods_check()

    def test_known_methods_get_the_default_function(self):
        initial = [{"method": name} for name in ("email", "skebby", "storage")]
        app_config({"initial_send_methods": initial}).initial_send_methods_check()
        assert [i["function"] for i in initial] == [
            f"{BASE}.email.send",
            f"{BASE}.skebby.send",
            f"{BASE}.storage.send",
        ]

    def test_unknown_method_needs_the_function(self):
        with pytest.raises(ImproperlyConfigured, match="`function` is not configured in send method"):
            app_config({"initial_send_methods": [{"method": "fax"}]}).initial_send_methods_check()

    def test_given_function_is_kept(self):
        initial = [{"method": "fax", "function": f"{BASE}.storage.send"}]
        app_config({"initial_send_methods": initial}).initial_send_methods_check()
        assert initial[0]["function"] == f"{BASE}.storage.send"


class TestRecipientsCheck:
    @pytest.mark.parametrize(
        "conf, message",
        [
            ({}, "`recipients` is not configured in your settings"),
            ({"recipients": {}}, "`recipients` must be a list"),
            ({"recipients": [{"datatable_fields": []}]}, "You have to define a `model` as string"),
            ({"recipients": [{"model": 1, "datatable_fields": []}]}, "You have to define a `model` as string"),
            ({"recipients": [{"model": "dwsender.Customer"}]}, "You have to define a `datatable_fields` as list"),
            (
                {"recipients": [{"model": "dwsender.Customer", "datatable_fields": "name"}]},
                "You have to define a `datatable_fields` as list",
            ),
        ],
    )
    def test_wrong_recipients_are_refused(self, conf, message):
        with pytest.raises(ImproperlyConfigured, match=message):
            app_config(conf).recipients_check()

    def test_unknown_model_is_refused(self):
        conf = {"recipients": [{"model": "dwsender.NonEsiste", "datatable_fields": []}]}
        with pytest.raises(NotImplementedError, match="Recipient model `dwsender.NonEsiste` is not valid"):
            app_config(conf).recipients_check()

    def test_valid_recipients_are_accepted(self):
        conf = {"recipients": [{"model": "dwsender.Customer", "datatable_fields": ["name"]}]}
        assert app_config(conf).recipients_check() is None


class TestOtherChecks:
    def test_groups_can_send_must_be_a_list(self):
        with pytest.raises(ImproperlyConfigured, match="`groups_can_send` value must be a list"):
            app_config({"groups_can_send": "admin"}).groups_can_send_check()
        assert app_config({"groups_can_send": ["admin"]}).groups_can_send_check() is None

    def test_extra_must_be_a_dict(self):
        with pytest.raises(ImproperlyConfigured, match="`extra` value must be a dict"):
            app_config({"extra": []}).extra_check()

    def test_missing_setting_stops_the_start(self, settings):
        del settings.WEBIX_SENDER
        with pytest.raises(ImproperlyConfigured, match="`WEBIX_SENDER` is not configured"):
            app_config(None).ready()

    def test_default_user_cost(self, user_get_cost):
        from django_webix.contrib.sender.send_methods import get_default_user_cost

        app_config({}).set_user_cost()
        assert get_user_model().get_cost is get_default_user_cost

    def test_user_cost_from_the_setting(self, user_get_cost):
        app_config({"USER_COST": "tests.test_sender_apps_checks.user_cost"}).set_user_cost()
        assert get_user_model().get_cost is user_cost
