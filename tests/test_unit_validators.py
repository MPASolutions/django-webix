"""Pure unit tests for django_webix.contrib.validator.validators.

No DB access, no fixtures: exercises form-field and validator behavior in
isolation. These run in well under 100ms each.
"""

import pytest
from django import forms

from django_webix.contrib.validator.validators import (
    SlugifyCharField,
    SlugifyChoiceField,
    StrictMinValueValidator,
    validate_truefalse,
)


@pytest.mark.parametrize("value", ["true", "T", "yes", "y", "si", "1", "x", "JA"])
def test_validate_truefalse_accepts_truthy(value):
    assert validate_truefalse(value) is True


@pytest.mark.parametrize("value", ["false", "F", "no", "n", "0", "NEIN", "non"])
def test_validate_truefalse_accepts_falsy(value):
    assert validate_truefalse(value) is False


@pytest.mark.parametrize("value", ["maybe", "tbd", "", "2"])
def test_validate_truefalse_rejects_unknown(value):
    with pytest.raises(forms.ValidationError):
        validate_truefalse(value)


def test_strict_min_value_validator_blocks_equal():
    v = StrictMinValueValidator(10)
    with pytest.raises(forms.ValidationError):
        v(10)


def test_strict_min_value_validator_blocks_smaller():
    v = StrictMinValueValidator(10)
    with pytest.raises(forms.ValidationError):
        v(9)


def test_strict_min_value_validator_accepts_greater():
    v = StrictMinValueValidator(10)
    v(11)  # no exception


def test_slugify_char_field_slugifies():
    f = SlugifyCharField()
    assert f.to_python("Ciao Mondo!") == "ciao-mondo"
    assert f.to_python("Le città invisibili") == "le-citta-invisibili"


def test_slugify_choice_field_empty_returns_empty():
    f = SlugifyChoiceField(choices=[("a", "A"), ("b", "B")])
    assert f.to_python("") == ""
    assert f.to_python(None) == ""


def test_slugify_choice_field_slugifies_value():
    f = SlugifyChoiceField(choices=[("a", "A")])
    assert f.to_python("Hello World") == "hello-world"
