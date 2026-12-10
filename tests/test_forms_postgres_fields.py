"""get_elements on JSONField, on the PostgreSQL only SimpleArrayField and on PhoneNumberField,
both on the first rendering and on the rendering after a submit with errors."""

import datetime

import pytest
from django import forms
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django_webix.forms import WebixForm

pytestmark = pytest.mark.django_db

requires_postgres = pytest.mark.skipif(
    connection.vendor != "postgresql", reason="the SimpleArrayField branch runs on PostgreSQL only"
)


@pytest.fixture
def request_obj(rf):
    request = rf.get("/")
    request.user = AnonymousUser()
    return request


def array_form():
    from django.contrib.postgres.forms import SimpleArrayField

    class Form(WebixForm):
        suggest_width = 300
        data = forms.JSONField(required=False)
        dates = SimpleArrayField(forms.DateField(), required=False)
        kinds = SimpleArrayField(forms.TypedChoiceField(choices=[("a", "A"), ("b", "B")]), required=False)
        words = SimpleArrayField(forms.CharField(), required=False)
        must = forms.IntegerField()

    return Form


def submitted(form_class, request_obj, **data):
    """A form sent back with an error on `must`, as the views render it again."""
    form = form_class(data={"must": "", **data}, request=request_obj)
    assert not form.is_valid()
    return form.get_elements


def json_form():
    """A JSONField without the PostgreSQL only fields: it runs on every database backend"""

    class Form(WebixForm):
        data = forms.JSONField(required=False)
        must = forms.IntegerField()

    return Form


class TestJSONField:
    """The JSONField is written as JSON text on every database backend."""

    def test_initial_is_written_as_json_in_a_textarea(self, request_obj):
        element = json_form()(initial={"data": {"a": 1}}, request=request_obj).get_elements["data"]
        assert (element["view"], element["value"]) == ("textarea", '{"a": 1}')

    def test_list_initial_is_written_as_json(self, request_obj):
        """A list is JSON text too: the page would show its items separated by commas"""
        assert json_form()(initial={"data": [1, 2]}, request=request_obj).get_elements["data"]["value"] == "[1, 2]"

    def test_valid_json_sent_back_is_kept(self, request_obj):
        assert submitted(json_form(), request_obj, data='{"a": 1}')["data"]["value"] == '{"a": 1}'

    def test_empty_json_sent_back_has_no_value(self, request_obj):
        assert "value" not in submitted(json_form(), request_obj, data="")["data"]

    def test_invalid_json_sent_back_is_shown_as_typed(self, request_obj):
        assert submitted(json_form(), request_obj, data="{bad")["data"]["value"] == "{bad"


@requires_postgres
class TestSimpleArrayField:
    def test_dates_initial(self, request_obj):
        dates = [datetime.date(2025, 1, 2), datetime.date(2025, 3, 4)]
        element = array_form()(initial={"dates": dates}, request=request_obj).get_elements["dates"]
        assert element["view"] == "datepicker"
        assert element["value"] == element["orig_value"] == "2025-01-02, 2025-03-04"

    def test_dates_sent_back_are_kept(self, request_obj):
        element = submitted(array_form(), request_obj, dates="2025-01-02,2025-03-04")["dates"]
        assert element["value"] == element["orig_value"] == "2025-01-02,2025-03-04"

    def test_choices_become_a_multicombo(self, request_obj):
        element = array_form()(initial={"kinds": ["a", "b"]}, request=request_obj).get_elements["kinds"]
        assert element["view"] == "multicombo"
        assert element["value"] == "a,b"
        assert [c["id"] for c in element["suggest"]["body"]["data"] if c["id"] in ("a", "b")] == ["a", "b"]
        assert (element["suggest"]["fitMaster"], element["suggest"]["width"]) == (False, 300)

    def test_choices_sent_back_are_kept(self, request_obj):
        assert submitted(array_form(), request_obj, kinds="a,b")["kinds"]["value"] == "a,b"

    def test_other_base_field_keeps_the_initial(self, request_obj):
        element = array_form()(initial={"words": ["x", "y"]}, request=request_obj).get_elements["words"]
        assert element["value"] == ["x", "y"]
        assert submitted(array_form(), request_obj, words="x,y")["words"]["value"] == "x,y"


class TestPhoneNumberField:
    @pytest.fixture
    def form_class(self):
        phonenumber_field = pytest.importorskip("phonenumber_field.formfields")

        class Form(WebixForm):
            phone = phonenumber_field.PhoneNumberField(required=False, region="IT")
            must = forms.IntegerField()

        return Form

    def test_initial_number_in_e164(self, form_class, request_obj):
        from phonenumber_field.phonenumber import PhoneNumber

        initial = {"phone": PhoneNumber.from_string("+39 06 1234567")}
        assert form_class(initial=initial, request=request_obj).get_elements["phone"]["value"] == "+39061234567"

    def test_number_sent_back_is_kept(self, form_class, request_obj):
        assert submitted(form_class, request_obj, phone="+39 06 1234567")["phone"]["value"] == "+39 06 1234567"
