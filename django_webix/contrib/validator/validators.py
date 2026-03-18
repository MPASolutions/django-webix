from typing import TYPE_CHECKING

from django.contrib.gis import forms
from django.core.validators import BaseValidator
from django.db import models
from django.utils.encoding import force_str
from django.utils.module_loading import import_string
from django.utils.text import slugify
from django.utils.translation import gettext as _

if TYPE_CHECKING:
    from django.contrib.gis.geos import GEOSGeometry
    from django.db.models import QuerySet


def validate_truefalse(value: str) -> bool:
    true_vals = ["true", "t", "si", "sì", "s", "yes", "y", "ja", "j", "oui", "o", "1", "x"]
    false_vals = ["false", "f", "no", "n", "nein", "kein", "keine", "k", "non", "aucun", "a", "0"]

    norm_val = str(value).lower()
    if norm_val in true_vals:
        return True
    elif norm_val in false_vals:
        return False
    else:
        raise forms.ValidationError(
            _("%(value)s is not a boolean value"),
            params={"value": value},
        )


class StrictMinValueValidator(BaseValidator):
    message = _("Ensure this value is strictly greater than %(limit_value)s.")
    code = "min_value"

    def compare(self, a: int | float, b: int | float) -> bool:
        return a <= b


class SlugifyCharField(forms.CharField):
    def to_python(self, value: str | None) -> str:
        return slugify(value)


class SlugifyChoiceField(forms.ChoiceField):
    def to_python(self, value: str | None) -> str:
        """
        Returns a Unicode object.
        """
        if value in self.empty_values:
            return ""
        return slugify(force_str(value))


class AutoMultiGeometryField(forms.GeometryField):

    def __init__(self, *, source_srid: int | None = None, **kwargs):
        """

        :param source_srid: optional parameter defined in importer form field to define/overwrite the source data srid
        :param kwargs:

        Example:
        geo = AutoMultiPolygonField(required=True, label='WKT', srid=settings.SRS, source_srid=3003)
        """
        self.source_srid = source_srid
        super().__init__(**kwargs)

    def to_python(self, value: str | None) -> "GEOSGeometry | None":
        geom = super().to_python(value)

        if geom is not None:
            if self.source_srid is not None:
                geom.srid = self.source_srid

            if "MULTI" + str(geom.geom_type).upper() == self.geom_type:
                geom = import_string("django.contrib.gis.geos.Multi" + geom.geom_type)(geom, srid=geom.srid)

        return geom


class AutoPointField(AutoMultiGeometryField):
    geom_type = "POINT"


class AutoMultiPointField(AutoMultiGeometryField):
    geom_type = "MULTIPOINT"


class AutoLineStringField(AutoMultiGeometryField):
    geom_type = "LINESTRING"


class AutoMultiLineStringField(AutoMultiGeometryField):
    geom_type = "MULTILINESTRING"


class AutoPolygonField(AutoMultiGeometryField):
    geom_type = "POLYGON"


class AutoMultiPolygonField(AutoMultiGeometryField):
    geom_type = "MULTIPOLYGON"


class ModelChoiceZFillField(forms.ModelChoiceField):
    def __init__(self, zfill: int = 0, *args, **kwargs):
        self.zfill = zfill
        super().__init__(*args, **kwargs)

    def to_python(self, value: str | None) -> models.Model | None:
        if not value:
            return
        return super().to_python(str(value).zfill(self.zfill))


class MultipleChoiceSplitField(forms.MultipleChoiceField):

    def __init__(self, separator: str = ",", *args, **kwargs):
        self.separator = separator
        super().__init__(*args, **kwargs)

    def to_python(self, value: str | list[str] | None) -> list[str]:
        if isinstance(value, str):
            value = value.split(self.separator)

        return super().to_python(value)


class ModelMultipleChoiceSplitField(forms.ModelMultipleChoiceField):

    def __init__(self, separator: str = ",", *args, **kwargs):
        self.separator = separator
        super().__init__(*args, **kwargs)

    def to_python(self, value: str | list[str] | None) -> "QuerySet":
        if isinstance(value, str):
            value = value.split(self.separator)

        return super().to_python(value)

    def prepare_value(self, value: str | list[str] | None) -> list[str] | None:
        if isinstance(value, str):
            if value == "":
                value = None
            else:
                value = value.split(self.separator)
        return super().prepare_value(value)
