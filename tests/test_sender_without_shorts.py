"""The sender in a project that does not mount django_webix.contrib.sender.urls_shorts: the short links of the
attachments are optional, the attachments are reached by the url of their file."""

import pytest
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.urls import include, path, reverse
from django_webix.contrib.sender.models import MessageAttachment

urlpatterns = [
    path("django-webix/", include("django_webix.urls")),
    path("dwsender/", include("django_webix.contrib.sender.urls")),
]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    """The files of the attachments in a folder of the test"""
    settings.MEDIA_ROOT = tmp_path


def test_sender_window_opens(client):
    """The window to write a message opens"""
    client.force_login(User.objects.create_superuser("sender-admin", "admin@b.it", "x"))
    assert client.get(reverse("dwsender.sender_window")).status_code == 200


def test_attachment_link_is_the_file_url():
    """Without the short link the message carries the url of the file"""
    attachment = MessageAttachment()
    attachment.file.save("a.txt", ContentFile(b"data"))
    assert attachment.get_short_url() == attachment.file.url
    assert MessageAttachment.get_lenght_short_url() == 0
