"""Tests for the sender pipeline: typology, sent message, recipient, attachment."""

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile

from tests.app_name.models import Author


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()


@pytest.fixture
def typology(db):
    from django_webix.contrib.sender.models import MessageTypology

    return MessageTypology.objects.create(typology="Notification")


@pytest.fixture
def user(db):
    return User.objects.create_user("sender-test", password="x")


@pytest.fixture
def author(db):
    return Author.objects.create(name="Italo Calvino")


@pytest.mark.django_db
def test_message_typology_create(typology):
    assert typology.pk is not None
    assert str(typology) == "Notification"


@pytest.mark.django_db
def test_message_typology_unique():
    from django_webix.contrib.sender.models import MessageTypology

    MessageTypology.objects.create(typology="Unique typology")
    with pytest.raises(Exception):
        MessageTypology.objects.create(typology="Unique typology")


@pytest.mark.django_db
def test_message_typology_autocomplete_search_fields():
    from django_webix.contrib.sender.models import MessageTypology

    fields = MessageTypology.autocomplete_search_fields()
    assert fields == ("typology__icontains",)


@pytest.mark.django_db
def test_message_typologies_group_create(typology):
    from django_webix.contrib.sender.models import MessageTypologiesGroup

    group = MessageTypologiesGroup.objects.create(
        group_typologies="Notifications", icon="fas fa-bell"
    )
    group.message_typologies.add(typology)
    assert group.message_typologies.count() == 1
    assert group.icon == "fas fa-bell"


@pytest.mark.django_db
def test_message_sent_create_with_typology(typology, user):
    from django_webix.contrib.sender.models import MessageSent

    msg = MessageSent.objects.create(
        typology=typology,
        send_method="email",
        subject="Test subject",
        body="Test body",
        user=user,
        sender="noreply@test.local",
    )
    assert msg.pk is not None
    assert msg.status == "sent"
    assert msg.cost == 0
    assert msg.invoiced is False
    assert "email" in str(msg)


@pytest.mark.django_db
def test_message_sent_with_attachment(typology, user):
    from django_webix.contrib.sender.models import MessageAttachment, MessageSent

    att = MessageAttachment.objects.create(file=SimpleUploadedFile("a.pdf", b"%PDF-1.4"))
    msg = MessageSent.objects.create(typology=typology, send_method="email", user=user)
    msg.attachments.add(att)
    assert msg.attachments.count() == 1


@pytest.mark.django_db
def test_message_recipient_create(typology, user, author):
    from django_webix.contrib.sender.models import MessageRecipient, MessageSent

    msg = MessageSent.objects.create(typology=typology, send_method="email", user=user)
    ct = ContentType.objects.get_for_model(Author)
    recipient = MessageRecipient.objects.create(
        message_sent=msg,
        content_type=ct,
        object_id=author.pk,
        recipient_address="italo@example.com",
    )
    assert recipient.pk is not None
    assert recipient.message_sent == msg


@pytest.mark.django_db
def test_django_email_locmem_backend_works():
    from django.core.mail import send_mail

    mail.outbox = []  # reset
    sent = send_mail(
        subject="Hello",
        message="Body",
        from_email="noreply@test.local",
        recipient_list=["recipient@example.com"],
    )
    assert sent == 1
    assert len(mail.outbox) == 1
    assert mail.outbox[0].subject == "Hello"
    assert mail.outbox[0].to == ["recipient@example.com"]


@pytest.mark.django_db
def test_message_attachment_str_returns_filename():
    from django_webix.contrib.sender.models import MessageAttachment

    att = MessageAttachment.objects.create(
        file=SimpleUploadedFile("test_message.pdf", b"%PDF-1.4")
    )
    assert "test_message.pdf" in str(att)


@pytest.mark.django_db
def test_message_attachment_get_url(media_tmp):
    from django_webix.contrib.sender.models import MessageAttachment

    att = MessageAttachment.objects.create(
        file=SimpleUploadedFile("url_test.txt", b"hello")
    )
    url = att.get_url()
    assert url
    assert "url_test.txt" in url


@pytest.mark.django_db
def test_message_user_read_create(user, typology):
    from django_webix.contrib.sender.models import MessageSent, MessageUserRead

    msg = MessageSent.objects.create(
        typology=typology, send_method="email", user=user, read_required=True
    )
    read = MessageUserRead.objects.create(message_sent=msg, user=user)
    assert read.pk is not None
    assert read.message_sent == msg
    assert read.user == user
