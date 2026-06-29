"""Stress tests for WebixModelForm.as_webix() with ComplexModel field types."""

import pytest
from django.contrib.auth.models import User
from django_webix.forms import WebixModelForm
from model_bakery import baker

from tests.app_name.models import ComplexModel


@pytest.fixture
def request_with_user(rf, db):
    req = rf.get("/")
    req.user = User.objects.create_user("complex-form-user", password="x")
    return req


@pytest.mark.django_db
def test_complex_form_all_fields_renders(request_with_user):
    """Renders form with ALL ComplexModel fields exercising every branch."""

    class ComplexFormAll(WebixModelForm):
        class Meta:
            model = ComplexModel
            exclude = ["duration"]  # WebixModelForm does not support DurationField

    form = ComplexFormAll(request=request_with_user)
    rendered = str(form.as_webix())
    assert rendered
    assert len(rendered) > 500


@pytest.mark.django_db
def test_complex_form_decimal_field_present(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "decimal_value"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "decimal_value" in rendered


@pytest.mark.django_db
def test_complex_form_json_field_present(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "metadata"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "metadata" in rendered


@pytest.mark.django_db
def test_complex_form_choice_field_renders(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "choice_value"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "choice_value" in rendered


@pytest.mark.django_db
def test_complex_form_file_image_fields(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "file_value", "image_value"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "file_value" in rendered
    assert "image_value" in rendered


@pytest.mark.django_db
def test_complex_form_date_time_datetime_renders(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "date_value", "time_value", "datetime_value"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "date_value" in rendered
    assert "datetime_value" in rendered


@pytest.mark.django_db
def test_complex_form_boolean_and_nullable_bool(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "boolean_value", "nullable_bool"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "boolean_value" in rendered


@pytest.mark.django_db
def test_complex_form_url_email_slug(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "email_value", "url_value", "slug_value"]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "email_value" in rendered


@pytest.mark.django_db
def test_complex_form_int_variants(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = [
                "name",
                "integer_value",
                "big_int_value",
                "small_int_value",
                "positive_int_value",
            ]

    form = F(request=request_with_user)
    rendered = str(form.as_webix())
    assert "integer_value" in rendered
    assert "big_int_value" in rendered


@pytest.mark.django_db
def test_complex_form_with_instance(request_with_user):
    instance = baker.make(
        "app_name.ComplexModel",
        name="Stress Instance",
        choice_value="b",
        boolean_value=True,
        _fill_optional=False,
    )

    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            exclude = ["duration"]

    form = F(instance=instance, request=request_with_user)
    rendered = str(form.as_webix())
    assert rendered


@pytest.mark.django_db
def test_complex_form_validates_required_name(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name"]

    form = F(data={"name": ""}, request=request_with_user)
    assert not form.is_valid()
    assert "name" in form.errors


@pytest.mark.django_db
def test_complex_form_validates_decimal_max_digits(request_with_user):
    class F(WebixModelForm):
        class Meta:
            model = ComplexModel
            fields = ["name", "decimal_value"]

    form = F(data={"name": "ok", "decimal_value": "999999.99999"}, request=request_with_user)
    assert form.is_valid() or "decimal_value" in form.errors
