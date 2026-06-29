"""Coverage push for django_webix.contrib.sender.utils.

Focus: user_can_send branches, get_config_from_settings,
get_messages_read_required filtering. send_mixin requires DjangoWebixSender
subclass recipients : config in testproject points at auth.User which is
not such a subclass, so send_mixin happy paths are out of reach without
adding a custom recipient model. We exercise the early-exit branches that
are reachable."""

from unittest.mock import MagicMock, patch

import pytest
from django.contrib.auth.models import AnonymousUser, Group, User

from django_webix.contrib.sender import utils as sender_utils
from django_webix.contrib.sender.utils import (
    get_config_from_settings,
    send_mixin,
    user_can_send,
)


@pytest.mark.django_db
class TestUserCanSend:
    def test_anonymous_user_false(self):
        assert user_can_send(AnonymousUser()) is False

    def test_authenticated_user_default_true(self):
        u = User.objects.create_user(username="u1", password="x")
        assert user_can_send(u) is True

    def test_webix_sender_can_send_callable(self):
        u = User.objects.create_user(username="u2", password="x")
        u.webix_sender_can_send = lambda: True
        assert user_can_send(u) is True

    def test_webix_sender_can_send_callable_false(self):
        u = User.objects.create_user(username="u3", password="x")
        u.webix_sender_can_send = lambda: False
        assert user_can_send(u) is False

    def test_webix_sender_can_send_attribute_true(self):
        u = User.objects.create_user(username="u4", password="x")
        u.webix_sender_can_send = True
        assert user_can_send(u) is True

    def test_webix_sender_can_send_attribute_false(self):
        u = User.objects.create_user(username="u5", password="x")
        u.webix_sender_can_send = False
        assert user_can_send(u) is False

    def test_groups_can_send_user_not_in_group_false(self):
        u = User.objects.create_user(username="u6", password="x")
        with patch.object(sender_utils, "CONF", {"groups_can_send": ["senders"]}):
            assert user_can_send(u) is False

    def test_groups_can_send_user_in_group_true(self):
        u = User.objects.create_user(username="u7", password="x")
        g = Group.objects.create(name="senders")
        u.groups.add(g)
        with patch.object(sender_utils, "CONF", {"groups_can_send": ["senders"]}):
            assert user_can_send(u) is True


class TestGetConfigFromSettings:
    def test_returns_dict_for_email(self):
        cfg = get_config_from_settings("email")
        assert cfg == {"from_email": "noreply@test.local"}

    def test_returns_none_for_unknown_method(self):
        assert get_config_from_settings("nonexistent") is None

    def test_config_via_dotted_path_string(self, settings):
        # patch send_methods to use a dotted path for config
        new_config = {
            "send_methods": [
                {
                    "method": "custom",
                    "function": "f",
                    "config": "django_webix.contrib.sender.utils.user_can_send",
                    "show_in_list": True,
                    "show_in_chat": False,
                }
            ],
        }
        settings.WEBIX_SENDER = new_config
        # import_string + call(request) → user_can_send(MagicMock()) returns True/False
        request = MagicMock()
        request.user = AnonymousUser()
        result = get_config_from_settings("custom", request=request)
        # user_can_send(AnonymousUser) → False
        assert result is False


@pytest.mark.django_db
class TestSendMixinEarlyExits:
    def test_invalid_send_method_returns_400(self):
        """send_method with method+function not in CONF['send_methods'] → 400."""
        result, code = send_mixin(
            send_method="nonexistent.fn",
            typology=None,
            subject="s",
            body="b",
            recipients={},  # empty recipients dict → no instance lookup
            presend=None,
        )
        assert code == 400
        assert "status" in result

    def test_recipients_not_subclass_raises(self):
        """auth.User is not DjangoWebixSender subclass → Exception."""
        # provide a real recipient model that isn't sender subclass
        with pytest.raises(Exception, match="not subclass"):
            send_mixin(
                send_method="email.django_webix.contrib.sender.send_methods.email.send_utils.send",
                typology=None,
                subject="s",
                body="b",
                recipients={"auth.User": [1]},
                presend=None,
            )
