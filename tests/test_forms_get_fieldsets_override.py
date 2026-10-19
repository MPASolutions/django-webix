"""as_webix() with the get_fieldsets() redefinitions of the projects."""

import json

import pytest
from django.contrib.auth.models import User
from django_webix.forms import WebixModelForm
from tests.app_name.models import ComplexModel


@pytest.fixture
def request_with_user(rf, db):
    """A request with an authenticated user, as the forms expect."""
    req = rf.get("/")
    req.user = User.objects.create_user("override-form-user", password="x")
    return req


class FieldsetsWithoutArguments(WebixModelForm):
    """A project form that redefines get_fieldsets() without arguments."""

    class Meta:
        model = ComplexModel
        fields = ["name", "decimal_value"]

    def get_fieldsets(self):
        """The layout written field by field, as the projects do."""
        fs = self.get_elements
        return [{"rows": [fs["name"], fs["decimal_value"]]}]


@pytest.mark.django_db
def test_a_redefinition_without_arguments_still_renders(request_with_user):
    """The layout of the project comes out, without the TypeError on fs."""
    form = FieldsetsWithoutArguments(request=request_with_user)
    rendered = json.loads("[" + form.as_webix() + "]")
    assert [el["name"] for el in rendered[0]["rows"]] == ["name", "decimal_value"]


@pytest.mark.django_db
def test_the_elements_given_still_reach_the_base_get_fieldsets(request_with_user):
    """With elements already built, the base get_fieldsets() uses them."""

    class F(WebixModelForm):
        """A form that keeps the base get_fieldsets()."""

        class Meta:
            model = ComplexModel
            fields = ["name"]

    form = F(request=request_with_user)
    elements = form.get_elements
    elements["name"]["label"] = "built once"
    assert "built once" in form.as_webix(elements)
