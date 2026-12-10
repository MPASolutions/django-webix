import sys

from django.apps import AppConfig
from django.conf import settings
from django.core.cache import cache
from django.db import models, router
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.backends.signals import connection_created
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.extra_fields.fields import NotDbColumnField


class ExtraFieldsConfig(AppConfig):
    default_auto_field = "django.db.models.AutoField"
    name = "django_webix.contrib.extra_fields"
    label = "dwextra_fields"
    verbose_name = _("Django Webix Extra Fields")

    def ready(self):
        """The extra fields are read at the first connection: no query while the applications load"""
        connection_created.connect(self.contribute_extra_fields, dispatch_uid="dwextra_fields_contribute")

    def add_extra_field(
        self,
        model: type[models.Model],
        field_name: str,
        field_type: str,
        label: str,
        related_to: type[models.Model] | None,
    ) -> None:
        """Adds an extra field to the model, once: a field already there is kept"""
        if any(field.name == field_name for field in model._meta.private_fields):
            return
        field_class = getattr(models, field_type)

        class CustomNotDbColumnField(NotDbColumnField, field_class):
            """The field of the model type, without a column in the table of the model"""

        if field_type != "ForeignKey":
            _field = CustomNotDbColumnField(blank=True, null=True, verbose_name=label)
        else:
            _field = CustomNotDbColumnField(related_to, blank=True, null=True, verbose_name=label)
        # private_only=True prevent migrations not required
        _field.contribute_to_class(model, field_name, private_only=True)

    def contribute_extra_fields(
        self,
        sender: type[BaseDatabaseWrapper],
        connection: BaseDatabaseWrapper,
        **kwargs,
    ) -> None:
        """Adds the extra fields defined in the database to their models, at the first connection of the process"""
        from django_webix.contrib.extra_fields.models import ModelField

        if connection.alias != router.db_for_read(ModelField):
            return
        connection_created.disconnect(dispatch_uid="dwextra_fields_contribute")
        if "makemigrations" in sys.argv or any("migrate" in arg for arg in sys.argv):
            return
        if "dwextra_fields_modelfield" not in connection.introspection.table_names():
            return

        # cache mode
        if getattr(settings, "WEBIX_EXTRA_FIELDS_ENABLE_CACHE", False):
            from django.contrib.contenttypes.models import ContentType
            from django_webix.contrib.extra_fields.utils_cache import set_cache_extra_fields

            # set cache only one time
            set_cache_extra_fields(force=False)

            # use cache
            extra_fields = cache.get("django_webix_extra_fields", {})
            for content_type_id, fields_config in extra_fields.items():
                _model = ContentType.objects.get(id=content_type_id).model_class()
                for field_config in fields_config:
                    related_to = None
                    if field_config["field_type"] == "ForeignKey":
                        related_to = ContentType.objects.get(id=field_config["related_to"]).model_class()
                    self.add_extra_field(
                        _model,
                        field_config["field_name"],
                        field_config["field_type"],
                        field_config["label"],
                        related_to,
                    )

        # database mode
        else:
            for mf in ModelField.objects.all():
                related_to = mf.related_to.model_class() if mf.field_type == "ForeignKey" else None
                self.add_extra_field(mf.content_type.model_class(), mf.field_name, mf.field_type, mf.label, related_to)
