from django.urls import path
from django_webix.contrib.sender.views import DownloadAttachment

urlpatterns = [path("dl/<uuid:uuid>", DownloadAttachment.as_view(), name="dwsender.attachment_download")]
