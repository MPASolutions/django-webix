"""Tests for the Django admin of django_webix.contrib.sender: the list of the sent messages with the recipients counted
by status and the send method split into method and function, the read only inlines of the change page."""

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django_webix.contrib.sender.models import MessageRecipient, MessageSent

pytestmark = pytest.mark.django_db


@pytest.fixture
def superuser():
    return User.objects.create_superuser(username="dj-admin-su", password="x", email="su@x.it")


@pytest.fixture
def su_client(client, superuser):
    client.force_login(superuser)
    return client


@pytest.fixture
def message(superuser):
    message_sent = MessageSent.objects.create(
        send_method="email.django_webix.contrib.sender.send_methods.email.send", subject="Avviso", user=superuser
    )
    user_type = ContentType.objects.get_for_model(User)
    statuses = {"success": 5, "failed": 1, "unknown": 2, "invalid": 3, "duplicate": 4}
    for status in [s for s, count in statuses.items() for _ in range(count)]:
        MessageRecipient.objects.create(
            message_sent=message_sent,
            content_type=user_type,
            object_id=superuser.pk,
            recipient_address="su@x.it",
            status=status,
        )
    return message_sent


class TestMessageSentAdmin:
    def test_recipients_are_counted_by_status(self, su_client, message):
        response = su_client.get("/admin/dwsender/messagesent/")
        assert response.status_code == 200
        changelist = response.context["cl"]
        row = changelist.result_list.get()
        model_admin = changelist.model_admin
        assert [
            model_admin.recipients_count(row),
            model_admin.recipients_success(row),
            model_admin.recipients_failed(row),
            model_admin.recipients_unknown(row),
            model_admin.recipients_invalid(row),
            model_admin.recipients_duplicate(row),
        ] == [15, 5, 1, 2, 3, 4]
        assert model_admin._method(row) == "email"
        assert model_admin._function(row) == "django_webix.contrib.sender.send_methods.email.send"
        assert '<td class="field-_method">email</td>' in response.content.decode()

    def test_list_is_sorted_by_a_count(self, su_client, message, superuser):
        other = MessageSent.objects.create(send_method="email.x", subject="Vuoto", user=superuser)
        columns = su_client.get("/admin/dwsender/messagesent/").context["cl"].list_display
        position = list(columns).index("recipients_count")
        response = su_client.get(f"/admin/dwsender/messagesent/?o={position}")
        assert [m.pk for m in response.context["cl"].result_list] == [other.pk, message.pk]
        response = su_client.get(f"/admin/dwsender/messagesent/?o=-{position}")
        assert [m.pk for m in response.context["cl"].result_list] == [message.pk, other.pk]

    def test_inlines_of_the_change_page_are_read_only(self, su_client, message):
        response = su_client.get(f"/admin/dwsender/messagesent/{message.pk}/change/")
        assert response.status_code == 200
        recipients, reads = response.context["inline_admin_formsets"]
        assert recipients.has_add_permission is False
        assert recipients.has_delete_permission is False
        assert reads.has_add_permission is False
        assert reads.has_delete_permission is False
        assert len(recipients.formset.forms) == 15
