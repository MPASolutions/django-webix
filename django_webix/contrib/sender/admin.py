from typing import TYPE_CHECKING

from django.conf import settings
from django.contrib import admin
from django.db.models import Case, Count, IntegerField, QuerySet, Sum, When
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.sender.models import MessageRecipient, MessageSent, MessageTypology, MessageUserRead

CONF = getattr(settings, "WEBIX_SENDER", None)

if CONF is not None and any(
    _recipients["model"] == "django_webix.contrib.sender.Customer" for _recipients in CONF["recipients"]
):
    from django_webix.contrib.sender.models import Customer, CustomerTypology

    admin.site.register(Customer)
    admin.site.register(CustomerTypology)

if CONF is not None and any(
    _recipients["model"] == "django_webix.contrib.sender.ExternalSubject" for _recipients in CONF["recipients"]
):
    from django_webix.contrib.sender.models import ExternalSubject, ExternalSubjectTypology

    admin.site.register(ExternalSubject)
    admin.site.register(ExternalSubjectTypology)

if CONF is not None and CONF["attachments"]["model"] == "dwsender.MessageAttachment":
    from django_webix.contrib.sender.models import MessageAttachment

if TYPE_CHECKING:
    admin.site.register(MessageAttachment)

admin.site.register(MessageTypology)


class ReadOnlyInlineMixin:
    """Mixin that disables add and delete on inline admin forms."""

    def has_add_permission(self, request: HttpRequest, obj: "MessageSent | None" = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: "MessageSent | None" = None) -> bool:
        return False


class MessageRecipientInline(ReadOnlyInlineMixin, admin.TabularInline):
    _fields = [
        "recipient",
        "recipient_address",
        "sent_number",
        "status",
        "is_sender",
        "extra",
        "extra_json",
        "creation_date",
        "modification_date",
    ]

    model = MessageRecipient
    extra = 0
    fields = _fields
    readonly_fields = _fields


class MessageUserReadInline(ReadOnlyInlineMixin, admin.TabularInline):
    _fields = ["user"]

    model = MessageUserRead
    extra = 0
    fields = _fields
    readonly_fields = _fields


@admin.register(MessageSent)
class MessageSentAdmin(admin.ModelAdmin):
    _fields = [
        "send_method",
        "subject",
        "body",
        "status",
        "cost",
        "invoiced",
        "user",
        "sender",
        "extra",
        "attachments",
        "creation_date",
        "modification_date",
        "typology",
    ]
    # if CONF is not None and CONF['typology_model']['enabled']:
    # _fields.append('typology')

    inlines = [MessageRecipientInline, MessageUserReadInline]
    list_display = (
        "id",
        "_method",
        "_function",
        "subject",
        "body",
        "cost",
        "recipients_count",
        "recipients_success",
        "recipients_failed",
        "recipients_unknown",
        "recipients_invalid",
        "recipients_duplicate",
        "status",
        "invoiced",
        "user",
        "sender",
        "creation_date",
        "modification_date",
    )
    fields = _fields
    readonly_fields = _fields

    search_fields = ("send_method", "user", "sender", "subject", "body")
    list_filter = ("send_method", "user", "cost", "invoiced", "sender", "status", "creation_date", "modification_date")

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        qs = super(MessageSentAdmin, self).get_queryset(request)
        return qs.annotate(
            recipients_count=Count("messagerecipient"),
            recipients_success=Sum(
                Case(When(messagerecipient__status="success", then=1), default=0, output_field=IntegerField())
            ),
            recipients_failed=Sum(
                Case(When(messagerecipient__status="failed", then=1), default=0, output_field=IntegerField())
            ),
            recipients_unknown=Sum(
                Case(When(messagerecipient__status="unknown", then=1), default=0, output_field=IntegerField())
            ),
            recipients_invalid=Sum(
                Case(When(messagerecipient__status="invalid", then=1), default=0, output_field=IntegerField())
            ),
            recipients_duplicate=Sum(
                Case(When(messagerecipient__status="duplicate", then=1), default=0, output_field=IntegerField())
            ),
        )

    def recipients_count(self, obj: MessageSent) -> int:
        return obj.recipients_count

    recipients_count.short_description = _("Total recipients")
    recipients_count.admin_order_field = "recipients_count"

    def recipients_success(self, obj: MessageSent) -> int:
        return obj.recipients_success

    recipients_success.short_description = _("Success recipients")
    recipients_success.admin_order_field = "recipients_success"

    def recipients_failed(self, obj: MessageSent) -> int:
        return obj.recipients_failed

    recipients_failed.short_description = _("Failed recipients")
    recipients_failed.admin_order_field = "recipients_failed"

    def recipients_unknown(self, obj: MessageSent) -> int:
        return obj.recipients_unknown

    recipients_unknown.short_description = _("Unknown recipients")
    recipients_unknown.admin_order_field = "recipients_unknown"

    def recipients_invalid(self, obj: MessageSent) -> int:
        return obj.recipients_invalid

    recipients_invalid.short_description = _("Invalid recipients")
    recipients_invalid.admin_order_field = "recipients_invalid"

    def recipients_duplicate(self, obj: MessageSent) -> int:
        return obj.recipients_duplicate

    recipients_duplicate.short_description = _("Duplicate recipients")
    recipients_duplicate.admin_order_field = "recipients_duplicate"

    def _method(self, obj: MessageSent) -> str:
        method, function = obj.send_method.split(".", 1)
        return method

    _method.short_description = _("Method")

    def _function(self, obj: MessageSent) -> str:
        method, function = obj.send_method.split(".", 1)
        return function

    _function.short_description = _("Function")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: MessageSent | None = None) -> bool:
        return False
