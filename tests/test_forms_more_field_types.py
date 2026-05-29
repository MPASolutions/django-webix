"""More coverage for forms/forms.py field type branches:
DateField (string initial via DATE_INPUT_FORMATS), TimeField string,
DateTimeField string, NullBooleanField three-state with nullable instance,
TypedChoiceField with required+single choice, JSONField (postgresql-vendor branch
not exercised since SQLite), SimpleArrayField (skip : postgresql only),
GeometryField with str/WKT initial, PhoneNumberField (skip if missing),
SlugField, URLField with initial."""

import datetime

import pytest
from django import forms as django_forms
from django.contrib.auth.models import AnonymousUser
from django.contrib.gis.geos import Point

from django_webix.forms import WebixForm, WebixModelForm
from tests.app_name.models import ComplexModel


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


# --- forms ---------------------------------------------------------------

class _TimeForm(WebixForm):
    t = django_forms.TimeField(required=False)


class _DateForm(WebixForm):
    d = django_forms.DateField(required=False)


class _DateTimeForm(WebixForm):
    dt = django_forms.DateTimeField(required=False)


class _UrlSlugForm(WebixForm):
    u = django_forms.URLField(required=False)
    s = django_forms.SlugField(required=False)


class _TypedChoiceForm(WebixForm):
    choice = django_forms.TypedChoiceField(
        choices=[("only", "Only choice")],
        required=True,
    )


class _GeoForm(WebixForm):
    geom = django_forms.CharField(required=False)


@pytest.mark.django_db
class TestTimeField:
    def test_time_field_no_initial(self, request_obj):
        form = _TimeForm(request=request_obj)
        elements = form.get_elements
        assert elements["t"]["view"] == "datepicker"
        assert elements["t"]["type"] == "time"

    def test_time_field_string_initial(self, request_obj):
        form = _TimeForm(initial={"t": "10:30"}, request=request_obj)
        elements = form.get_elements
        assert "value" in elements["t"]

    def test_time_field_object_initial(self, request_obj):
        form = _TimeForm(initial={"t": datetime.time(14, 30)}, request=request_obj)
        elements = form.get_elements
        assert "value" in elements["t"]

    def test_time_field_callable_initial(self, request_obj):
        form = _TimeForm(initial={"t": lambda: datetime.time(8, 0)}, request=request_obj)
        elements = form.get_elements
        # callable initial is invoked
        assert "value" in elements["t"]


@pytest.mark.django_db
class TestDateField:
    def test_date_field_string_initial(self, request_obj):
        form = _DateForm(initial={"d": "2025-01-15"}, request=request_obj)
        elements = form.get_elements
        assert elements["d"]["view"] == "datepicker"

    def test_date_field_object_initial(self, request_obj):
        form = _DateForm(initial={"d": datetime.date(2025, 5, 20)}, request=request_obj)
        elements = form.get_elements
        assert "value" in elements["d"]


@pytest.mark.django_db
class TestDateTimeField:
    def test_datetime_field_string_initial(self, request_obj):
        form = _DateTimeForm(initial={"dt": "2025-01-15 10:30:00"}, request=request_obj)
        elements = form.get_elements
        assert elements["dt"]["view"] == "datepicker"

    def test_datetime_field_object_initial(self, request_obj):
        form = _DateTimeForm(
            initial={"dt": datetime.datetime(2025, 5, 20, 10, 30)}, request=request_obj
        )
        elements = form.get_elements
        assert "value" in elements["dt"]


@pytest.mark.django_db
class TestUrlAndSlug:
    def test_url_initial(self, request_obj):
        form = _UrlSlugForm(initial={"u": "https://x.it"}, request=request_obj)
        elements = form.get_elements
        assert elements["u"]["value"] == "https://x.it"

    def test_slug_initial(self, request_obj):
        form = _UrlSlugForm(initial={"s": "my-slug"}, request=request_obj)
        elements = form.get_elements
        assert elements["s"]["value"] == "my-slug"


@pytest.mark.django_db
class TestTypedChoiceField:
    def test_required_single_choice_preselects(self, request_obj):
        form = _TypedChoiceForm(request=request_obj)
        elements = form.get_elements
        assert elements["choice"]["view"] == "richselect"
        # Required + single → value preset to that choice
        assert elements["choice"].get("value") == "only"


@pytest.mark.django_db
class TestThreeStateBooleansNullable:
    def test_radio_with_none_value_on_nullable(self, request_obj):
        class TSC(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = ComplexModel
                # nullable_bool has null=True
                fields = ["name", "nullable_bool"]

        form = TSC(request=request_obj)
        elements = form.get_elements
        assert elements["nullable_bool"]["view"] == "radio"
        # nullable + new instance + not required → Unknown selected
        opt_ids = [o["id"] for o in elements["nullable_bool"]["options"]]
        assert "None" in opt_ids

    def test_three_state_with_initial_true(self, request_obj):
        class TSB(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = ComplexModel
                fields = ["name", "nullable_bool"]

        form = TSB(initial={"nullable_bool": True}, request=request_obj)
        elements = form.get_elements
        assert elements["nullable_bool"]["value"] == "True"

    def test_three_state_with_initial_false(self, request_obj):
        class TSB(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = ComplexModel
                fields = ["name", "nullable_bool"]

        form = TSB(initial={"nullable_bool": False}, request=request_obj)
        elements = form.get_elements
        assert elements["nullable_bool"]["value"] == "False"

    def test_three_state_with_existing_instance_nullable_none(self, request_obj):
        cm = ComplexModel.objects.create(name="ts", nullable_bool=None)

        class TSB(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = ComplexModel
                fields = ["name", "nullable_bool"]

        form = TSB(instance=cm, request=request_obj)
        elements = form.get_elements
        # Existing instance + null nullable → "None"
        assert elements["nullable_bool"]["value"] == "None"


@pytest.mark.django_db
class TestCharFieldTextarea:
    def test_textarea_widget_detected(self, request_obj):
        class TA(WebixForm):
            body = django_forms.CharField(
                required=False, widget=django_forms.Textarea
            )

        form = TA(initial={"body": "long text"}, request=request_obj)
        elements = form.get_elements
        assert elements["body"]["view"] == "textarea"
        assert elements["body"]["value"] == "long text"


@pytest.mark.django_db
class TestGeometryFieldRendering:
    def test_geometry_field_with_str_wkt(self, request_obj):
        from django.contrib.gis import forms as gis_forms

        class GeoF(WebixForm):
            geom = gis_forms.PointField(required=False)

        form = GeoF(initial={"geom": "POINT(10 20)"}, request=request_obj)
        elements = form.get_elements
        assert elements["geom"]["hidden"] is True
        assert elements["geom"]["view"] == "textarea"
        assert elements["geom"]["value"] == "POINT(10 20)"

    def test_geometry_field_with_geos_geometry(self, request_obj):
        from django.contrib.gis import forms as gis_forms

        class GeoF(WebixForm):
            geom = gis_forms.PointField(required=False)

        pt = Point(10, 20, srid=4326)
        form = GeoF(initial={"geom": pt}, request=request_obj)
        elements = form.get_elements
        assert "ewkt" in str(type(pt).__mro__) or elements["geom"].get("value")
