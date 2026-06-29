"""Tests for django_webix.contrib.validator.utils.ImportValidator."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django_webix.contrib.validator.utils import ImportValidator, ValidationError

from tests.app_name.models import Author


def test_validation_error_is_exception_subclass():
    assert issubclass(ValidationError, Exception)


@pytest.mark.django_db
def test_import_validator_init_with_model():
    """Construct an ImportValidator with a Django Model as template."""
    csv_buf = io.BytesIO(b"name,birth_year\nCalvino,1923\nLevi,1919\n")
    csv_file = SimpleUploadedFile("authors.csv", csv_buf.read(), content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name", "birth_year"],
        check_mimetype=False,
    )
    assert validator is not None
    assert validator.form_class is not None
    assert validator.fixpos is False
    assert validator.errors is None


@pytest.mark.django_db
def test_import_validator_state_initialized():
    """Initial state: filter_cols, constants_fields, extra_options are empty dicts."""
    csv_file = SimpleUploadedFile("x.csv", b"a,b\n1,2\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
    )
    assert validator.filter_cols == {}
    assert validator.constants_fields == {}
    assert validator.extra_options == {}
    assert validator.is_initialized is False


@pytest.mark.django_db
def test_import_validator_reads_header_kwarg():
    """header kwarg passes through to pandas read_csv/read_excel."""
    csv_file = SimpleUploadedFile("x.csv", b"a,b\n1,2\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
        header=0,
        skiprows=0,
    )
    assert validator.header == 0
    assert validator.skiprows == 0


@pytest.mark.django_db
def test_import_validator_with_form_template():
    """Template can also be a Form class (not only a Model)."""
    from django import forms

    class TestForm(forms.Form):
        name = forms.CharField()
        year = forms.IntegerField()

    csv_file = SimpleUploadedFile("x.csv", b"name,year\nA,1\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=TestForm,
        check_mimetype=False,
    )
    assert validator.form_class is TestForm


@pytest.mark.django_db
def test_import_validator_pass_warning_flag():
    csv_file = SimpleUploadedFile("x.csv", b"name\nA\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
        pass_warning=True,
    )
    assert validator.pass_warning is True


@pytest.mark.django_db
def test_import_validator_label_as_colname_default():
    csv_file = SimpleUploadedFile("x.csv", b"name\nA\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
    )
    assert validator.label_as_colname is True
    assert validator.initial_as_default is True


@pytest.mark.django_db
def test_import_validator_subclass_append_out_importable():
    from django_webix.contrib.validator.utils import ImportValidatorAppendOut

    assert issubclass(ImportValidatorAppendOut, ImportValidator)
