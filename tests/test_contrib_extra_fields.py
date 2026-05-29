"""Functional tests for django_webix.contrib.extra_fields."""

import pytest
from django.contrib.contenttypes.models import ContentType

from tests.app_name.models import Book


@pytest.mark.django_db
def test_modelfield_create_for_book():
    """Create a custom ExtraField definition attached to Book content type."""
    from django_webix.contrib.extra_fields.models import ModelField

    ct = ContentType.objects.get_for_model(Book)
    mf = ModelField.objects.create(
        content_type=ct,
        label="Edition notes",
        field_name="edition_notes",
    )
    assert mf.pk is not None
    assert mf.content_type == ct
    assert mf.label == "Edition notes"


@pytest.mark.django_db
def test_modelfield_for_unrelated_ct():
    """Allow creating ExtraField metadata even if target model is not an
    ExtraFieldsModel subclass (lib does not validate at create time)."""
    from django_webix.contrib.extra_fields.models import ModelField

    ct = ContentType.objects.get_for_model(Book)
    ModelField.objects.create(content_type=ct, label="Note", field_name="note_field")
    assert ModelField.objects.filter(content_type=ct).count() == 1
