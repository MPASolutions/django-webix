from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.extra_fields.models_mixin import ExtraFieldsModel
from django_webix.contrib.sender.models import DjangoWebixSender


# [start-member]
class Member(ExtraFieldsModel, DjangoWebixSender):
    """A member of the library: extra fields added from the admin, recipient of the messages of the sender"""

    name = models.CharField(_("name"), max_length=200)
    email = models.EmailField(_("email"), blank=True, default="")
    phone = models.CharField(_("phone"), max_length=32, blank=True, default="")
    city = models.CharField(_("city"), max_length=100, blank=True, default="")
    joined = models.DateField(_("joined"), blank=True, null=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("member")
        verbose_name_plural = _("members")

    def __str__(self) -> str:
        return self.name

    @property
    def get_email(self) -> str:
        """Address of the mails"""
        return self.email

    @property
    def get_sms(self) -> str:
        """Number of the text messages"""
        return self.phone

    @staticmethod
    def get_email_fieldpath() -> str:
        """The field of the address, for the queries of the sender"""
        return "email"

    @staticmethod
    def get_sms_fieldpath() -> str:
        """The field of the number, for the queries of the sender"""
        return "phone"

    @classmethod
    def get_filters_viewers(cls, user: AbstractBaseUser, *args, **kwargs) -> Q:
        """Every member is visible to who can send"""
        return Q()

    @classmethod
    def get_representation(cls) -> F:
        """How a recipient is named in the messages sent"""
        return F("name")


# [end-member]
