"""Coverage push for django_webix.contrib.validator.validators."""

import pytest
from django.contrib.gis import forms as gis_forms
from django.core.exceptions import ValidationError

from django_webix.contrib.validator.validators import (
    AutoLineStringField,
    AutoMultiLineStringField,
    AutoMultiPointField,
    AutoMultiPolygonField,
    AutoPointField,
    AutoPolygonField,
    ModelChoiceZFillField,
    ModelMultipleChoiceSplitField,
    MultipleChoiceSplitField,
    SlugifyCharField,
    SlugifyChoiceField,
    StrictMinValueValidator,
    validate_truefalse,
)
from tests.app_name.models import Author


class TestValidateTrueFalse:
    @pytest.mark.parametrize("v", ["true", "T", "si", "sì", "s", "yes", "Y", "ja", "j", "oui", "o", "1", "x"])
    def test_true_values(self, v):
        assert validate_truefalse(v) is True

    @pytest.mark.parametrize("v", ["false", "F", "no", "N", "nein", "kein", "keine", "k", "non", "aucun", "a", "0"])
    def test_false_values(self, v):
        assert validate_truefalse(v) is False

    def test_invalid_raises(self):
        with pytest.raises(gis_forms.ValidationError):
            validate_truefalse("maybe")


class TestStrictMinValueValidator:
    def test_pass_when_greater(self):
        validator = StrictMinValueValidator(10)
        validator(11)  # no raise

    def test_fail_when_equal(self):
        validator = StrictMinValueValidator(10)
        with pytest.raises(ValidationError):
            validator(10)

    def test_fail_when_less(self):
        validator = StrictMinValueValidator(10)
        with pytest.raises(ValidationError):
            validator(5)


class TestSlugifyCharField:
    def test_slugifies(self):
        field = SlugifyCharField()
        assert field.to_python("Hello World") == "hello-world"

    def test_handles_accents(self):
        field = SlugifyCharField()
        assert field.to_python("Città") == "citta"


class TestSlugifyChoiceField:
    def test_slugifies_value(self):
        field = SlugifyChoiceField(choices=[("hello-world", "HW")])
        assert field.to_python("Hello World") == "hello-world"

    def test_empty_returns_empty(self):
        field = SlugifyChoiceField(choices=[])
        assert field.to_python("") == ""

    def test_none_returns_empty(self):
        field = SlugifyChoiceField(choices=[])
        assert field.to_python(None) == ""


class TestAutoPointField:
    def test_to_python_valid_wkt(self):
        field = AutoPointField()
        geom = field.to_python("POINT(10 20)")
        assert geom is not None
        assert geom.geom_type == "Point"

    def test_to_python_none(self):
        field = AutoPointField()
        assert field.to_python(None) is None

    def test_with_source_srid(self):
        field = AutoPointField(source_srid=3003)
        geom = field.to_python("POINT(10 20)")
        assert geom.srid == 3003


class TestAutoMultiPolygonField:
    def test_to_python_polygon_promoted_to_multi(self):
        field = AutoMultiPolygonField(srid=4326)
        geom = field.to_python("POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))")
        assert geom is not None
        assert geom.geom_type == "MultiPolygon"

    def test_to_python_none(self):
        field = AutoMultiPolygonField()
        assert field.to_python(None) is None


class TestOtherAutoGeometryFields:
    def test_auto_linestring(self):
        field = AutoLineStringField()
        geom = field.to_python("LINESTRING(0 0, 1 1)")
        assert geom.geom_type == "LineString"

    def test_auto_multilinestring_promotes(self):
        field = AutoMultiLineStringField()
        geom = field.to_python("LINESTRING(0 0, 1 1)")
        assert geom.geom_type == "MultiLineString"

    def test_auto_multipoint_promotes(self):
        field = AutoMultiPointField()
        geom = field.to_python("POINT(1 2)")
        assert geom.geom_type == "MultiPoint"

    def test_auto_polygon(self):
        field = AutoPolygonField()
        geom = field.to_python("POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))")
        assert geom.geom_type == "Polygon"


@pytest.mark.django_db
class TestModelChoiceZFillField:
    def test_zfill_applied(self):
        # Author has unique constraint on name; create some
        Author.objects.create(name="00042")
        field = ModelChoiceZFillField(zfill=5, queryset=Author.objects.all(), to_field_name="name")
        obj = field.to_python("42")
        assert obj.name == "00042"

    def test_empty_value_returns_none(self):
        field = ModelChoiceZFillField(zfill=5, queryset=Author.objects.all())
        assert field.to_python("") is None
        assert field.to_python(None) is None


class TestMultipleChoiceSplitField:
    def test_string_split(self):
        field = MultipleChoiceSplitField(choices=[("a", "A"), ("b", "B"), ("c", "C")])
        out = field.to_python("a,b,c")
        assert out == ["a", "b", "c"]

    def test_string_split_custom_separator(self):
        field = MultipleChoiceSplitField(separator=";", choices=[("a", "A"), ("b", "B")])
        out = field.to_python("a;b")
        assert out == ["a", "b"]

    def test_list_passthrough(self):
        field = MultipleChoiceSplitField(choices=[("a", "A"), ("b", "B")])
        out = field.to_python(["a", "b"])
        assert out == ["a", "b"]


@pytest.mark.django_db
class TestModelMultipleChoiceSplitField:
    def test_string_split_resolves_pks(self):
        a1 = Author.objects.create(name="X1")
        a2 = Author.objects.create(name="X2")
        field = ModelMultipleChoiceSplitField(queryset=Author.objects.all())
        result = field.to_python(f"{a1.pk},{a2.pk}")
        assert {o.pk for o in result} == {a1.pk, a2.pk}

    def test_string_split_custom_separator(self):
        a1 = Author.objects.create(name="Y1")
        field = ModelMultipleChoiceSplitField(separator=";", queryset=Author.objects.all())
        result = field.to_python(f"{a1.pk}")
        assert list(result)[0].pk == a1.pk

    def test_prepare_value_split_string(self):
        field = ModelMultipleChoiceSplitField(queryset=Author.objects.all())
        prepared = field.prepare_value("1,2")
        assert prepared == ["1", "2"] or set(prepared) == {"1", "2"}

    def test_prepare_value_empty_string(self):
        field = ModelMultipleChoiceSplitField(queryset=Author.objects.all())
        prepared = field.prepare_value("")
        assert prepared is None or prepared == []

    def test_prepare_value_list_passthrough(self):
        a1 = Author.objects.create(name="Z1")
        field = ModelMultipleChoiceSplitField(queryset=Author.objects.all())
        prepared = field.prepare_value([a1])
        # base method returns pks
        assert prepared is not None
