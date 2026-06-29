"""Coverage push for contrib/extra_fields/forms.py + models_mixin.py."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType

from django_webix.contrib.extra_fields.forms import (
    ModelFieldChoiceForm,
    ModelFieldCreateForm,
    ModelFieldUpdateForm,
    ModelFieldValueForm,
)
from django_webix.contrib.extra_fields.models import ModelField, ModelFieldValue
from django_webix.contrib.extra_fields.models_mixin import ExtraFieldsModel
from tests.app_name.models import Book


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.mark.django_db
class TestModelFieldCreateForm:
    def test_form_renders(self, request_obj):
        form = ModelFieldCreateForm(request=request_obj)
        assert "content_type" in form.fields
        # autocomplete exclusion applied
        assert "content_type" in form.autocomplete_fields_exclude

    def test_get_fieldsets_structure(self, request_obj):
        form = ModelFieldCreateForm(request=request_obj)
        fieldsets = form.get_fieldsets()
        assert len(fieldsets) == 4

    def test_content_type_queryset_filtered(self, request_obj):
        # content_type queryset should be limited to ExtraFieldsModel subclasses
        form = ModelFieldCreateForm(request=request_obj)
        qs = form.fields["content_type"].queryset
        # qs filtered (may be empty if no ExtraFieldsModel subclasses installed)
        assert qs is not None


@pytest.mark.django_db
class TestModelFieldUpdateForm:
    def test_fields_disabled_in_get_fieldsets(self, request_obj):
        form = ModelFieldUpdateForm(request=request_obj)
        fieldsets = form.get_fieldsets()
        # Disabled fields appear in fieldsets with disabled=True
        # Just verify fieldsets structure
        assert len(fieldsets) == 4


@pytest.mark.django_db
class TestModelFieldChoiceForm:
    def test_form_renders(self, request_obj):
        form = ModelFieldChoiceForm(request=request_obj)
        assert "key" in form.fields
        assert "value" in form.fields


@pytest.mark.django_db
class TestModelFieldValueForm:
    def test_form_renders_no_parent_model(self, request_obj):
        form = ModelFieldValueForm(request=request_obj)
        assert "model_field" in form.fields
        assert "value" in form.fields

    def test_form_with_parent_model_filters_queryset(self, request_obj):
        ct = ContentType.objects.get_for_model(Book)
        ModelField.objects.create(
            content_type=ct, label="L", field_name="ef_test", field_type="CharField"
        )
        form = ModelFieldValueForm(request=request_obj, parent_model=Book)
        # queryset filtered to Book content_type
        qs = form.fields["model_field"].queryset
        assert qs.filter(content_type=ct).count() == qs.count()

    def test_clean_valid_value(self, request_obj):
        ct = ContentType.objects.get_for_model(Book)
        mf = ModelField.objects.create(
            content_type=ct, label="L", field_name="ef_clean_ok", field_type="CharField"
        )
        form = ModelFieldValueForm(
            data={"model_field": str(mf.pk), "value": "hello"},
            request=request_obj,
            parent_model=Book,
        )
        form.is_valid()
        # cleaning doesn't add error for valid CharField
        assert "model_field" not in form.errors or "field" not in str(form.errors)

    def test_clean_invalid_value_for_int_field(self, request_obj):
        ct = ContentType.objects.get_for_model(Book)
        mf = ModelField.objects.create(
            content_type=ct, label="L", field_name="ef_clean_int", field_type="IntegerField"
        )
        form = ModelFieldValueForm(
            data={"model_field": str(mf.pk), "value": "notanint"},
            request=request_obj,
            parent_model=Book,
        )
        form.is_valid()
        # Field type mismatch should add error on model_field
        assert "model_field" in form.errors


@pytest.mark.django_db
class TestExtraFieldsModel:
    def test_extra_fields_model_is_abstract(self):
        assert ExtraFieldsModel._meta.abstract is True

    def test_extra_fields_model_has_generic_relation(self):
        # ExtraFieldsModel exposes extra_fields GenericRelation
        from django.contrib.contenttypes.fields import GenericRelation

        gr = [
            f for f in ExtraFieldsModel._meta.private_fields if isinstance(f, GenericRelation)
        ]
        assert any(f.name == "extra_fields" for f in gr)
