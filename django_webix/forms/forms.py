import copy
import datetime
import sys
from collections import OrderedDict, defaultdict
from json import dumps, loads
from uuid import uuid4

import django
from django import forms
from django.apps import apps
from django.conf import settings
from django.core.exceptions import EmptyResultSet, FieldDoesNotExist, ImproperlyConfigured
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection, models
from django.forms.fields import JSONField
from django.forms.forms import DeclarativeFieldsMetaclass
from django.forms.formsets import DELETION_FIELD_NAME
from django.forms.models import ModelFormMetaclass
from django.forms.utils import ErrorList
from django.http import QueryDict
from django.urls import reverse
from django.utils import formats
from django.utils.datastructures import MultiValueDict
from django.utils.encoding import force_str
from django.utils.http import urlencode
from django.utils.text import capfirst
from django.utils.timezone import is_naive, make_naive
from django.utils.translation import gettext_lazy as _
from django_webix.forms.files import get_file_states
from django_webix.utils.escape import escape_webix
from django_webix.utils.layers import get_layers

try:
    from sorl.thumbnail import get_thumbnail
except ImportError:
    get_thumbnail = None

try:
    from phonenumber_field.formfields import PhoneNumberField
except ImportError:
    PhoneNumberField = None

try:
    from django.contrib.postgres.forms import SimpleArrayField
except ImportError:
    SimpleArrayField = None

try:
    from django.contrib.gis.geos import GEOSGeometry
except ImportError:
    GEOSGeometry = object

try:
    from django.contrib.gis.forms import (  # noqa: F401
        GeometryField,
        LineStringField,
        MultiLineStringField,
        MultiPolygonField,
        PointField,
        PolygonField,
    )
except ImportError:
    GeometryField = None
    PointField = None


class BaseWebixMixin:

    warnings = []

    three_state_booleans: bool | list[str] | tuple[str, ...] = False
    form_fix_height = None
    min_count_suggest = 100
    style = "stacked"
    label_width = 300
    label_width_mobile = 120
    suggest_width = None  # options : int | None for width as parent
    label_align = "left"
    help_text_template = "&nbsp;<i style='font-size:14px;' class='webix_icon far fa-info-circle'></i>"
    # Set by the inline that owns this form, never on the form itself: see
    # WebixInlineFormSet.sortable_field and WebixInlineFormSet.panel_fields.
    sortable_field: str | None = None
    panel_fields: list[str] | tuple[str, ...] = ()
    # Width of the drag handle, matched by the header so the columns stay aligned.
    handle_width = 24

    class Meta:
        localized_fields = "__all__"  # to use comma as separator in i18n

    def get_label_width(self) -> int:
        if self.request is not None and hasattr(self.request, "user_agent") and self.request.user_agent.is_mobile:
            return self.label_width_mobile
        return self.label_width

    def get_suggest_width(self) -> int | None:
        return self.suggest_width

    def get_label_align(self) -> str:
        return self.label_align

    def get_fields_data_with_prefix(
        self, data: QueryDict | MultiValueDict | None = None
    ) -> QueryDict | MultiValueDict | None:
        readonly_fields = self.get_readonly_fields()
        if data is not None:
            # A plain dict has no setlist/getlist: a list value is kept as the values of its key
            if not isinstance(data, MultiValueDict):
                data = MultiValueDict({k: v if isinstance(v, list) else [v] for k, v in data.items()})
            qdict = data.copy()
            for name, field in copy.deepcopy(self.base_fields).items():
                key = self.add_prefix(name)
                if key in data and name not in readonly_fields:
                    if isinstance(field, (forms.models.ModelMultipleChoiceField, forms.MultipleChoiceField)):
                        # A multiple field reaches us in two shapes. Webix packs every
                        # selection into one comma separated value, while a plain multiple
                        # select, an API client or a mobile form repeat the key instead.
                        # QueryDict is a MultiValueDict, and reading data[key] on it would
                        # keep the last repeated value only, dropping the rest in silence.
                        if isinstance(data, MultiValueDict):
                            values = data.getlist(key)
                        elif isinstance(data[key], list):
                            values = data[key]
                        else:
                            values = [data[key]]
                        # QueryDict.update() with a list stores the whole list as one value
                        values = [val for item in values for val in (item if isinstance(item, list) else [item])]
                        if len(values) == 1:
                            values = str(values[0]).split(",")
                        temp_list = [val for val in values if val != ""]
                        qdict.setlist(key, temp_list)
                    else:
                        val = data[key]
                        qdict.update({key: val if val not in ["null"] else None})
            data = qdict
        return data

    def set_readonly_fields(self):
        # Replace field if it is in readonly_fields list
        for readonly_field in self.get_readonly_fields():
            try:
                _field = self._meta.model._meta.get_field(readonly_field)
            except FieldDoesNotExist:
                _field = None
            else:
                del self.fields[readonly_field]

                if (
                    isinstance(_field, django.db.models.fields.DateTimeField)
                    or isinstance(_field, django.forms.fields.DateTimeField)
                    or isinstance(_field, django.forms.fields.DateTimeInput)
                ):
                    # TODO: it can be improved
                    self.fields[readonly_field] = forms.CharField(
                        label=capfirst(_field.verbose_name.strip()), required=False
                    )
                    if (
                        hasattr(self, "instance")
                        and self.instance.pk is not None
                        and getattr(self.instance, readonly_field)
                    ):
                        _value = getattr(self.instance, readonly_field)
                        if not is_naive(_value):
                            _value = make_naive(_value)
                        value = "{}".format(_value.strftime("%d/%m/%Y %H:%M"))
                    else:
                        value = ""
                elif isinstance(_field, django.db.models.fields.DateField) or isinstance(
                    _field, django.forms.fields.DateField
                ):
                    # TODO: it can be improved
                    self.fields[readonly_field] = forms.CharField(
                        label=capfirst(_field.verbose_name.strip()), required=False
                    )
                    if (
                        hasattr(self, "instance")
                        and self.instance.pk is not None
                        and getattr(self.instance, readonly_field)
                    ):
                        value = "{}".format(getattr(self.instance, readonly_field).strftime("%d/%m/%Y"))
                    else:
                        value = ""
                elif isinstance(_field, django.db.models.fields.BooleanField) or isinstance(
                    _field, django.forms.fields.CheckboxInput
                ):
                    # TODO: it can be improved
                    self.fields[readonly_field] = forms.BooleanField(
                        label=capfirst(_field.verbose_name.strip()), required=False
                    )
                    if hasattr(self, "instance") and self.instance.pk is not None:
                        value = getattr(self.instance, readonly_field) or None
                    else:
                        value = None
                elif isinstance(_field, models.ManyToManyField):
                    # A m2m attribute is a manager: its str() is "app.Model.field_name", so the
                    # generic branch below would display that instead of the related records.
                    self.fields[readonly_field] = forms.CharField(
                        label=capfirst(_field.verbose_name.strip()), required=False
                    )
                    if hasattr(self, "instance") and self.instance.pk is not None:
                        value = ", ".join(
                            "{}".format(record) for record in getattr(self.instance, readonly_field).all()
                        )
                    else:
                        value = ""
                else:
                    self.fields[readonly_field] = forms.CharField(
                        label=capfirst(_field.verbose_name.strip()), required=False
                    )
                    if hasattr(self, "instance") and self.instance.pk is not None:
                        value = (
                            "{}".format(getattr(self.instance, readonly_field))
                            if getattr(self.instance, readonly_field) is not None
                            else ""
                        )
                        # A field with choices stores the code: show the label the user picked
                        if _field.choices and getattr(self.instance, readonly_field) is not None:
                            value = "{}".format(getattr(self.instance, "get_{}_display".format(readonly_field))())
                    else:
                        value = ""

                self.fields[readonly_field].initial = value
                self.initial[readonly_field] = value

    def webix_extra_clean(self, cleaned_data: dict[str, str]) -> dict[str, str]:
        # the delete toggle on a required file field empties it: refused as any required field left empty
        for name, state in get_file_states(self).items():
            if state.empties() and self.fields[name].required:
                self.add_error(name, self.fields[name].error_messages["required"])
        for key, value in cleaned_data.items():
            if isinstance(value, str):
                cleaned_data[key] = value.strip()
        for _readonly_field in self.get_readonly_fields():
            cleaned_data.pop(_readonly_field, None)
        # Server-side validation for three-state required fields.
        # Check raw submitted data: "" means no selection, "True"/"False"/"None" are valid answers.
        for field_name in getattr(self, "_three_state_required_fields", set()):
            if not self.fields.get(field_name):
                continue
            raw_value = self.data.get(self.add_prefix(field_name), "") if self.data else ""
            if raw_value == "":
                self.add_error(field_name, _("This field is required."))
        # Convert three-state radio values to proper Python types for model validation.
        # Raw radio values are strings ("True"/"False"/"None"/""), the model expects bool/None.
        for name, (has_null, _req, _ch) in getattr(self, "_three_state_fields_info", {}).items():
            if name not in cleaned_data:
                continue
            raw_value = self.data.get(self.add_prefix(name), "") if self.data else ""
            cleaned_data[name] = self._coerce_three_state_value(raw_value, has_null)
        return cleaned_data

    def _is_three_state_field(self, name: str, field: forms.Field) -> bool:
        """Check if a field should be rendered as a three-state radio."""
        if not self.three_state_booleans:
            return False
        if self.add_prefix(name).endswith("-DELETE"):
            return False
        if isinstance(self.three_state_booleans, (list, tuple)) and name not in self.three_state_booleans:
            return False
        # Direct boolean form field
        if isinstance(field, (forms.BooleanField, forms.NullBooleanField)):
            return True
        # TypedChoiceField from BooleanField model field (when model has choices)
        model = self.get_model()
        if model is not None:
            try:
                model_field = model._meta.get_field(name)
                if isinstance(model_field, models.BooleanField):
                    return True
            except FieldDoesNotExist:
                pass
        return False

    def _get_three_state_model_field_info(self, name: str, field: forms.Field) -> tuple:
        """Get (has_null, is_required, choices) for a three-state boolean field.

        Returns:
            tuple: (has_null: bool, is_required: bool, choices: list | None)
                choices is a list of (value, label) tuples from the model field, or None.
        """
        has_null = isinstance(field, forms.NullBooleanField)
        is_required = field.required
        choices = None
        model = self.get_model()
        if model is not None:
            try:
                model_field = model._meta.get_field(name)
                if isinstance(model_field, models.BooleanField):
                    has_null = model_field.null
                    is_required = not model_field.blank
                    if model_field.choices:
                        choices = list(model_field.choices)
            except FieldDoesNotExist:
                pass
        return has_null, is_required, choices

    @staticmethod
    def _coerce_three_state_value(value: object, has_null: bool) -> bool | None:
        """Convert a raw three-state radio value to Python bool/None."""
        if value is True or (isinstance(value, str) and value.lower() == "true"):
            return True
        if value is False or (isinstance(value, str) and value.lower() == "false"):
            return False
        return None if has_null else False

    def _setup_three_state_booleans(self) -> None:
        """Replace three-state BooleanFields with CharField to bypass Django's form validation.

        Caches field info in _three_state_fields_info for use by webix_extra_clean,
        get_elements, and _post_clean without repeated model lookups.
        """
        self._three_state_required_fields = set()
        self._three_state_fields_info = {}  # {name: (has_null, is_required, choices)}
        if not self.three_state_booleans:
            return
        for name, field in self.fields.items():
            if not self._is_three_state_field(name, field):
                continue
            has_null, is_required, choices = self._get_three_state_model_field_info(name, field)
            self._three_state_fields_info[name] = (has_null, is_required, choices)
            if is_required:
                self._three_state_required_fields.add(name)
            # Replace with CharField(required=False) to bypass all form-level bool/choice
            # validation. webix_extra_clean handles type conversion to Python bool/None.
            self.fields[name] = forms.CharField(
                required=False,
                label=field.label,
                help_text=field.help_text,
            )

    def get_readonly_fields(self) -> list[str]:
        """Returns a list of readonly fields"""
        if self.has_change_permission is False:
            readonly_fields = []
            for field_name in self.base_fields.keys():
                if not field_name.endswith("_block"):
                    readonly_fields.append(field_name)
            return readonly_fields
        else:
            return self.readonly_fields

    def _add_null_choice(self, choices: list[dict]) -> list[dict]:
        return [option for option in choices if option["id"] not in ["", None]]

    def _get_choice_record(self, name: str, field: forms.Field, value: str) -> models.Model | None:
        """
        Resolve the record a combo value points to, or None when the value has to be
        reported as a validation error instead.

        The record already saved on the instance is always found, because
        :meth:`_add_saved_choices` puts it back in the queryset before rendering. On a
        submitted form the value comes from ``self.data``, exactly like the initial
        computed in :meth:`get_elements`: a value outside the queryset is then ordinary
        user input to reject, so the field error has to reach the user instead of the
        render breaking on it. Everywhere else the value comes from the caller (an
        initial that is not the saved value) and a missing record means inconsistent
        data. Left uncaught, DoesNotExist reaches template rendering, where Django
        silences it (ObjectDoesNotExist.silent_variable_failure) and renders the whole
        element as an empty string. The field then vanishes from the page with a 200
        response, its value is dropped on submit and the inline JS stops on the first
        missing element, freezing the rest of the form. Fail loudly instead.
        """
        try:
            return field.queryset.get(**{field.to_field_name or "pk": value})
        except field.queryset.model.DoesNotExist as e:
            if hasattr(self, "cleaned_data"):
                return None
            raise ValueError(
                "{message} Field '{field_name}' has value {value!r}, outside the queryset of "
                "{model_label} (lookup on '{lookup}').".format(
                    message=e,
                    field_name=name,
                    value=value,
                    model_label=field.queryset.model._meta.label,
                    lookup=field.to_field_name or "pk",
                )
            )

    def _add_saved_choices(self) -> None:
        """
        Put back in the queryset of each relation the records already saved on the instance.

        A saved record can fall outside the queryset over time (limit_choices_to on a flag
        switched off, a queryset narrowed to the current tenant or group), yet it is still
        what the instance points to: the form has to show it and accept it back unchanged.
        It is read with _base_manager, so a filtering default manager does not hide it, and
        joined with pk__in, so a queryset with joins on multi valued relations does not
        repeat it. Called before rendering and before validation, when the queryset is
        final: subclasses narrow it in their __init__ after BaseWebixModelForm.__init__.
        The values returned by :meth:`get_saved_choices_excluded` stay out.
        """
        for name, values in getattr(self, "_saved_choices", {}).items():
            field = self.fields.get(name)
            if not isinstance(field, forms.models.ModelChoiceField):
                continue
            excluded = self.get_saved_choices_excluded(name)
            if excluded:
                values = [value for value in values if value not in excluded]
            # already done on this queryset: a queryset assigned later is a new object
            if field.queryset is self._saved_choices_querysets.get(name):
                continue
            lookup = field.to_field_name or "pk"
            present = self._get_saved_choices_present(name, field, lookup, values)
            missing = [value for value in values if value not in present]
            if missing:
                queryset = field.queryset.model._base_manager.filter(
                    models.Q(pk__in=field.queryset.values("pk")) | models.Q(**{lookup + "__in": missing})
                )
                if field.queryset.query.order_by:
                    queryset = queryset.order_by(*field.queryset.query.order_by)
                elif not field.queryset.query.default_ordering:
                    queryset = queryset.order_by()
                field.queryset = queryset
                self._saved_choices_added.add(name)
            else:
                self._saved_choices_added.discard(name)
            self._saved_choices_querysets[name] = field.queryset

    def get_saved_choices_excluded(self, name: str) -> set:
        """
        Saved values of a relation that :meth:`_add_saved_choices` must not put back.

        For a subclass that leaves a value out of the choices on purpose, for example one
        always applied and added back by its own clean: put back, it would show up again
        among the choices. The values use the lookup of the field (``to_field_name`` or pk).
        """
        return set()

    def _get_saved_choices_present(
        self, name: str, field: forms.models.ModelChoiceField, lookup: str, values: list
    ) -> set:
        """
        The saved values of a relation that its queryset already contains.

        The rows of a formset share ``saved_choices_cache``: the values saved on every row
        are checked with one query per queryset, not one query per row. A value not checked
        yet (a form built after the first check) costs a query of its own.
        """
        if self._saved_choices_cache is None:
            return set(field.queryset.filter(**{lookup + "__in": values}).values_list(lookup, flat=True))
        try:
            sql, params = field.queryset.query.get_compiler(field.queryset.db).as_sql()
        except EmptyResultSet:
            return set()
        checked, present = self._saved_choices_cache.setdefault(
            ("present", name, lookup, sql, repr(params)), (set(), set())
        )
        unchecked = (self._saved_choices_cache.get(("values", name), set()) | set(values)) - checked
        if unchecked:
            present.update(field.queryset.filter(**{lookup + "__in": unchecked}).values_list(lookup, flat=True))
            checked.update(unchecked)
        return present & set(values)

    def _model_choice_label(self, name: str, field: forms.models.ModelChoiceField, value: str) -> dict | None:
        """
        The ``{"id", "value"}`` label of a ModelChoiceField's current selection, or None
        when the value has to be reported as a field error instead.

        A last resort: it queries the same table the caller has usually already read.
        """
        record = self._get_choice_record(name, field, value)
        if record is None:
            return None
        return {
            "id": "{}".format(getattr(record, field.to_field_name or "pk")),
            "value": "{}".format(record),
        }

    def _get_url_suggest(
        self,
        app_label: str,
        model_name: str,
        to_field_name: str | None = None,
        limit_choices_to: dict[str, str] | None = None,
    ) -> str:
        """Returns the url to autocomplete model choice field"""

        url = "{url}?app_label={app_label}&model_name={model_name}"
        if to_field_name:
            url += "&to_field={to_field}"
        if limit_choices_to is not None and limit_choices_to != {}:
            from django.contrib.admin.widgets import url_params_from_lookup_dict

            dict_limit_choices_to = url_params_from_lookup_dict(limit_choices_to)
            url += "&query_string=" + urlencode(dict_limit_choices_to).replace("&", ":")

        return url.format(
            url=reverse("webix_autocomplete_lookup"),
            model_name=model_name,
            app_label=app_label,
            to_field=to_field_name,
        )

    def get_model(self) -> type[models.Model] | None:
        if hasattr(self.Meta, "model"):
            return self.Meta.model
        else:
            return None

    @property
    def webix_id(self) -> str:
        """Returns the form id"""
        model = self.get_model()
        if model is not None:
            return "{app_label}.{model_name}".format(
                app_label=model._meta.app_label, model_name=model._meta.model_name
            )
        return self.__class__.__name__

    def get_rules(self) -> dict:
        """Returns the form rules"""

        rules = defaultdict(list)
        three_state_required = getattr(self, "_three_state_required_fields", set())
        for name, field in self.fields.items():
            if field.required and (not isinstance(field, forms.FileField) or field.initial is not None):
                rules[self.add_prefix(name)].append({"rule": "isNotEmpty"})
            elif name in three_state_required:
                rules[self.add_prefix(name)].append({"rule": "isNotEmpty"})
            if isinstance(field, forms.EmailField):
                rules[self.add_prefix(name)].append({"rule": "isEmail"})
            elif isinstance(field, forms.FloatField):
                rules[self.add_prefix(name)].append({"rule": "isNumber", "min": -sys.maxsize, "max": sys.maxsize})
            elif isinstance(field, forms.DecimalField):
                rules[self.add_prefix(name)].append({"rule": "isNumber", "min": -sys.maxsize, "max": sys.maxsize})
            elif isinstance(field, forms.IntegerField):
                rules[self.add_prefix(name)].append({"rule": "isInteger", "min": -sys.maxsize, "max": sys.maxsize})
            elif isinstance(field, forms.CharField) and (
                SimpleArrayField is not None and not isinstance(field, SimpleArrayField)
            ):
                rules[self.add_prefix(name)].append({"rule": "isString", "min": 0, "max": field.max_length})
        return dict(rules)

    @property
    def get_elements(self) -> OrderedDict[str, dict]:
        """Return an OrderedDict with all form fields in Webix format"""

        self._add_saved_choices()
        elements = OrderedDict()
        three_state_required = getattr(self, "_three_state_required_fields", set())
        for name, field in self.fields.items():
            _pass = False
            _json_invalid = False
            # The setup replaces the three state fields with a CharField: what it recorded still counts
            is_three_state = name in getattr(self, "_three_state_fields_info", {}) or self._is_three_state_field(
                name, field
            )
            label = capfirst(force_str(field.label).strip())
            el = {
                "view": "text",
                "label": label,
                # the tabular inlines empty the label: the validation errors still name the field
                "field_label": label,
                "name": self.add_prefix(name),
                "id": self[name].auto_id,
                "labelWidth": self.get_label_width(),
                "labelAlign": self.get_label_align(),
                "django_type_field": str(type(field).__name__),
            }

            if field.required or name in three_state_required:
                el["label"] = label = "<strong>{}</strong>".format(label)
                # el['required'] = True  # FIXME: problems with inlines

            if hasattr(field, "help_text") and field.help_text is not None and field.help_text != "":
                el["tooltip"] = {"template": "{}".format(field.help_text)}
                el["label"] = el["label"] + self.help_text_template

            if name in self.get_readonly_fields() or field.disabled:
                el.update(
                    {
                        "disabled": True,
                    }
                )

            # Get initial value: a read only field shows its record, never the data sent
            if name in self.get_readonly_fields():
                initial = self.initial.get(name, field.initial)
            elif hasattr(self, "cleaned_data"):
                if isinstance(field, (forms.models.ModelMultipleChoiceField, forms.MultipleChoiceField)):
                    initial = self.data.getlist(self.add_prefix(name), field.initial)
                elif isinstance(field, JSONField):
                    initial = self.data.get(self.add_prefix(name), None)
                    if initial is not None and initial != "":
                        try:
                            initial = loads(initial)
                        except Exception:  # if not valid do nothing
                            _json_invalid = True
                    else:
                        initial = field.initial
                elif isinstance(field, forms.FileField):
                    # a file field shows its state (get_file_states): a name sent with the data is never shown
                    initial = self.initial.get(name, field.initial)
                else:
                    initial = self.data.get(self.add_prefix(name), field.initial)
            else:
                initial = self.initial.get(name, field.initial)
            # Resolve a callable initial (e.g. a model field default) as BoundField.initial does:
            # the branches below expect a value and would otherwise render the function itself.
            if callable(initial):
                initial = initial()

            # if Field is pk into inline form
            model = self.get_model()
            if model and model._meta.pk.name == name:
                el.update({"view": "text"})
                if initial is not None:
                    el.update({"value": initial})
            # EmailField
            elif isinstance(field, forms.EmailField):
                el.update({"view": "text"})
                if initial is not None:
                    el.update({"value": initial})
            # FloatField
            elif isinstance(field, forms.FloatField):
                if initial is not None:
                    el.update({"value": "{}".format(formats.localize(initial, use_l10n=True))})
            # DecimalField
            elif isinstance(field, forms.DecimalField):
                if initial is not None:
                    el.update({"value": "{}".format(formats.localize(initial, use_l10n=True))})
            # IntegerField
            elif isinstance(field, forms.IntegerField):
                el.update({"view": "text"})
                if initial is not None and initial not in ["", None]:
                    el.update({"value": "{}".format(initial)})
            # TimeField
            elif isinstance(field, forms.TimeField):
                el.update({"view": "datepicker", "type": "time", "stringResult": True, "editable": True})
                if initial is not None:
                    if isinstance(initial, str):
                        if "7.0.0" <= settings.WEBIX_VERSION < "8.0.0":
                            el.update(
                                {
                                    "value": "2020-01-01 {}".format(initial)
                                    .replace("-", ",")
                                    .replace(" ", ",")
                                    .replace(":", ",")
                                }
                            )
                        else:
                            el.update(
                                {"value": "{}".format(initial).replace("-", ",").replace(" ", ",").replace(":", ",")}
                            )
                    elif callable(initial):
                        _value = initial()
                        if not is_naive(_value):
                            _value = make_naive(_value)
                        if "7.0.0" <= settings.WEBIX_VERSION < "8.0.0":
                            el.update({"value": "2020-01-01 {}".format(_value.strftime("%H,%M"))})
                        else:
                            el.update({"value": "{}".format(_value.strftime("%H,%M"))})
                    else:
                        if not is_naive(initial):
                            initial = make_naive(initial)
                        if "7.0.0" <= settings.WEBIX_VERSION < "8.0.0":
                            el.update({"value": "2020-01-01 {}".format(initial.strftime("%H,%M"))})
                        else:
                            el.update({"value": "{}".format(initial.strftime("%H,%M"))})
            # DateField
            elif isinstance(field, forms.DateField):
                # no format: the day is shown in the language of the user and sent in the Webix parse format
                el.update({"view": "datepicker", "stringResult": True, "editable": True})
                if initial not in [None, ""]:
                    if isinstance(initial, str):
                        for DATE_INPUT_FORMAT in settings.DATE_INPUT_FORMATS:
                            try:
                                initial = datetime.datetime.strptime(initial, DATE_INPUT_FORMAT).date()
                            except ValueError:
                                pass
                            else:
                                break
                    if callable(initial):
                        # noinspection PyCallingNonCallable
                        initial = initial()
                    if isinstance(initial, str):
                        el.update({"value": "{}".format(initial)})
                    else:
                        el.update({"value": "{}".format(initial.strftime("%Y,%m,%d"))})
            # DateTimeField
            elif isinstance(field, forms.DateTimeField):
                el.update(
                    {
                        "view": "datepicker",
                        "stringResult": True,
                        "timepicker": True,
                        "editable": True,
                    }
                )
                if initial not in [None, ""]:
                    if isinstance(initial, str):
                        for DATETIME_INPUT_FORMAT in settings.DATETIME_INPUT_FORMATS:
                            try:
                                initial = datetime.datetime.strptime(initial, DATETIME_INPUT_FORMAT)
                            except ValueError:
                                pass
                            else:
                                break
                    if callable(initial):
                        # noinspection PyCallingNonCallable
                        initial = initial()
                    # Skip aware/naive conversion when the model default was a
                    # raw string that no DATETIME_INPUT_FORMAT could parse:
                    # is_naive() on str raises AttributeError. Mirror the
                    # defensive branch already present in DateField above.
                    if not isinstance(initial, str):
                        if not is_naive(initial):
                            initial = make_naive(initial)
                    if isinstance(initial, str):
                        el.update({"value": "{}".format(initial)})
                    else:
                        el.update({"value": "{}".format(initial.strftime("%Y,%m,%d,%H,%M"))})
            # BooleanField NullBooleanField
            elif isinstance(field, forms.NullBooleanField) or isinstance(field, forms.BooleanField) or is_three_state:
                if is_three_state:
                    has_null, is_required, model_choices = getattr(self, "_three_state_fields_info", {}).get(
                        name
                    ) or self._get_three_state_model_field_info(name, field)
                    if model_choices:
                        _options = []
                        for choice_value, choice_label in model_choices:
                            if choice_value is True or (
                                isinstance(choice_value, str) and choice_value.lower() == "true"
                            ):
                                _options.append({"id": "True", "value": str(choice_label)})
                            elif choice_value is False or (
                                isinstance(choice_value, str) and choice_value.lower() == "false"
                            ):
                                _options.append({"id": "False", "value": str(choice_label)})
                            elif (
                                choice_value is None
                                or choice_value == ""
                                or (isinstance(choice_value, str) and choice_value.lower() == "none")
                            ):
                                _options.append({"id": "None", "value": str(choice_label)})
                    else:
                        _options = [
                            {"id": "True", "value": str(_("Yes"))},
                            {"id": "False", "value": str(_("No"))},
                        ]
                        if has_null:
                            _options.append({"id": "None", "value": str(_("Unknown"))})
                    el.update(
                        {
                            "view": "radio",
                            "options": _options,
                        }
                    )
                    if initial is True or (isinstance(initial, str) and initial.lower() == "true"):
                        el.update({"value": "True"})
                    elif initial is False or (isinstance(initial, str) and initial.lower() == "false"):
                        el.update({"value": "False"})
                    elif isinstance(initial, str) and initial.lower() == "none":
                        # String "None" from POST data (re-render after save/validation error)
                        el.update({"value": "None"})
                    elif initial is None and has_null:
                        # Python None on a nullable field: check if editing an existing instance
                        has_instance = hasattr(self, "instance") and self.instance and self.instance.pk
                        if has_instance:
                            el.update({"value": "None"})
                        elif not is_required:
                            # blank=True: pre-select default (Unknown for nullable)
                            el.update({"value": "None"})
                        else:
                            el.update({"value": ""})
                    elif initial is None and not is_required:
                        # blank=True, null=False: pre-select False as default
                        el.update({"value": "False"})
                    else:
                        el.update({"value": ""})
                else:
                    el.update({"view": "checkbox", "checkValue": "2", "uncheckValue": ""})
                    if initial is not None:
                        if (
                            (isinstance(initial, bool) and initial)
                            or (isinstance(initial, str) and initial.lower() == "true")
                            or (isinstance(initial, str) and initial == "2")
                            or (isinstance(initial, int) and initial == 2)
                        ):
                            el.update({"value": "2"})
            # URLField
            elif isinstance(field, forms.URLField):
                # el.update({'view':''})
                if initial is not None:
                    el.update({"value": initial})
            # SlugField
            elif isinstance(field, forms.SlugField):
                # el.update({'view':''})
                if initial is not None:
                    el.update({"value": initial})
            # Image
            elif "image" in str(type(field)).lower():
                # the saved file or the kept ones, never a name sent with the data
                state = get_file_states(self)[name]
                shown = ", ".join(state.get_names())
                saved_url = state.get_saved_url()
                if initial is not None:
                    el.update({"value": None})
                el.update(
                    {
                        "view": "uploader",
                        "autosend": False,
                        "multiple": False,
                        "width": 150,
                        "height": 50,
                        "label": _("Upload new image") if not shown else _("Change image"),
                        "labelAlign": self.get_label_align(),
                        "on": {
                            "onAfterFileAdd": (
                                "(function (data) {{ "
                                "var file = data.file; "
                                "var reader = new FileReader(); "
                                "reader.onload = function(event) { "
                                " if (data.file.type.search('image')>=0) { "
                                "  $$('block_preview_" + self[name].auto_id + "').setHTML("
                                "'<img style=\"height: 100px; width: 170px;\" src=\"'+event.target.result+'\">');"
                                " } else {"
                                "  $$('block_preview_" + self[name].auto_id + "').setHTML(data.file.name); "
                                " }"
                                "}; "
                                "reader.readAsDataURL(file);"
                                # the new image replaces the one removed with the trash: the trash goes off
                                "if ($$('" + self[name].auto_id + "_clean').getValue() == 1) { "
                                " $$('" + self[name].auto_id + "_clean').setValue(0); "
                                " delete_attachment('block_"
                                + self[name].auto_id
                                + "', '"
                                + self[name].auto_id
                                + "_clean'); "
                                "}"
                                "}} )"
                            )
                        },
                    }
                )
                # a removal sent before (the page drawn again on its data, a kept step) is drawn with the trash on
                removed = state.removed
                delete_hidden = shown == ""
                # only the saved file has an address, and a thumbnail when it is in its storage: a file kept by the
                # wizard shows its name, its storage is not public
                download = "window.open('{}','_blank') ".format(saved_url) if saved_url is not None else ""
                thumbnail_file = state.get_thumbnail_file() if saved_url is not None and get_thumbnail else None
                if saved_url is not None and get_thumbnail is None:
                    _template_file = f'<img src="{saved_url}" style="height: 150px; width: 100px;" >'
                elif thumbnail_file is not None:
                    img_small = get_thumbnail(thumbnail_file, "150x100", quality=85)
                    img_big = get_thumbnail(thumbnail_file, "500x400", quality=85)
                    key = uuid4().hex
                    _template_file = "<img src=\"{}\"  onclick=\"image_modal('{}',{},{},'{}')\">".format(
                        img_small.url, img_big.url, 500, 400, str(key)
                    )
                else:
                    _template_file = escape_webix(shown)

                elements.update(
                    {
                        "{}_block".format(self[name].html_name): {
                            "id": "block_" + self[name].auto_id,
                            "css": "deleted-inline" if removed else "",
                            "label": label,  # used for tabular inline header
                            "cols": [
                                {
                                    "name_label": name,
                                    "id_label": "label_" + name,
                                    "id": "block_label_" + self[name].auto_id,
                                    "borderless": True,
                                    "template": label,
                                    "labelVisibility": {"tabular": False},
                                    "height": 30,
                                    "width": self.get_label_width(),
                                    # careful: labelAlign does not work here because this is a template, not an input
                                    "css": {
                                        "background-color": "transparent !important",
                                        "text-align": self.get_label_align(),
                                        # the template pads its text 5px, the label of an input 2px: same start
                                        "text-indent": "-3px",
                                    },
                                },
                                {
                                    "name_label": name,
                                    "id_label": "preview_" + self[name].auto_id,
                                    "id": "block_preview_" + self[name].auto_id,
                                    "borderless": True,
                                    "view": "template",
                                    "template": _template_file,
                                    "height": 100,
                                    "width": 170,
                                },
                                {
                                    "id": self[name].auto_id + "_button_block",
                                    "width": 150,
                                    "height": 100,
                                    "rows": [
                                        el,
                                        {
                                            "cols": [
                                                {},  # template for add porpuse into inline tabular
                                                {
                                                    "id": self[name].auto_id + "_download",
                                                    "view": "button",
                                                    "type": "icon",
                                                    "icon": "fas fa-download",
                                                    "tooltip": escape_webix(shown),
                                                    "width": 75,
                                                    "height": 50,
                                                    "css": "webix_primary",
                                                    "hidden": delete_hidden,
                                                    "on": {"onItemClick": "(function (id, e) { " + download + "})"},
                                                },
                                                {
                                                    "id": self[name].auto_id + "_clean",
                                                    "name": self.add_prefix(name) + "_clean",
                                                    "view": "toggle",
                                                    "type": "icon",
                                                    "offIcon": "fas fa-trash-alt",
                                                    "onIcon": "fas fa-trash-alt",
                                                    "offLabel": "",
                                                    "onLabel": _("Deleted"),
                                                    "tooltip": escape_webix(shown),
                                                    "width": 75,
                                                    "height": 50,
                                                    "css": "webix_danger",
                                                    "hidden": delete_hidden,
                                                    "value": 1 if removed else 0,
                                                    "disabled": el.get("disabled", False),
                                                    "click": "delete_attachment('block_{}', '{}_clean')".format(
                                                        self[name].auto_id, self[name].auto_id
                                                    ),
                                                },
                                            ]
                                        },
                                    ],
                                },
                                {"borderless": True, "template": "", "height": 30},
                            ],
                        }
                    }
                )
                _pass = True
            # FileField
            elif isinstance(field, forms.FileField):
                # the saved file or the kept ones, never a name sent with the data
                state = get_file_states(self)[name]
                shown = ", ".join(state.get_names())
                saved_url = state.get_saved_url()
                if initial is not None:
                    el.update({"value": None})
                el.update(
                    {
                        "view": "uploader",
                        "autosend": False,
                        "multiple": False,
                        "directory": False,
                        "width": 150,
                        "heigth": 40,
                        "label": _("Upload file") if not shown else _("Change file"),
                        "on": {
                            "onAfterFileAdd": (
                                """
                            (function(data) {{
                                var id = "{0}";
                                // the file name is text: webix compiles the tooltip and writes the block as HTML.
                                // One pass, so the "#" of an entity is not replaced again
                                var file_name = String(data.file.name).replace(/[&<>"'`#{{]/g, function (c) {{
                                    return "&#" + c.charCodeAt(0) + ";";
                                }});
                                $$(id + "_download").define("tooltip", file_name);
                                $$(id + "_download").refresh();
                                $$(id + "_download").detachEvent("onItemClick");
                                if (!$$(id + "_download").isVisible()) {{
                                    $$(id + "_download").show();
                                    $$(id + "_clean").show();
                                }}
                                // the new file replaces the one removed with the trash: the trash goes off
                                if ($$(id + "_clean").getValue() == 1) {{
                                    $$(id + "_clean").setValue(0);
                                    delete_attachment("block_" + id, id + "_clean");
                                }}
                                if ($$("block_name_" + id) != undefined) {{
                                    $$("block_name_" + id).setHTML(file_name);
                                }}
                            }});
                            """.format(
                                    self[name].auto_id
                                )
                            )
                        },
                    }
                )
                if isinstance(field.widget, forms.widgets.FileInput):
                    directory = field.widget.attrs.get("directory", False)
                    multiple = field.widget.attrs.get("multiple", False)

                    el.update(
                        {
                            "multiple": field.widget.attrs.get("multiple", False),
                            "directory": field.widget.attrs.get("directory", False),
                        }
                    )

                    if directory:
                        el.update({"label": _("Upload folder") if not shown else _("Change folder")})
                    elif multiple and not directory:
                        el.update({"label": _("Upload files") if not shown else _("Change files")})

                # a removal sent before (the page drawn again on its data, a kept step) is drawn with the trash on
                removed = state.removed
                delete_hidden = shown == ""
                # only the saved file has an address: a file kept by the wizard has none before Finish
                download = "window.open('{}','_blank') ".format(saved_url) if saved_url is not None else ""

                _data = {
                    "id": "block_" + self[name].auto_id,
                    "css": "deleted-inline" if removed else "",
                    "label": label,  # used for tabular inline header
                    "cols": [
                        {
                            "height": 80,
                            "width": self.get_label_width(),
                            "labelVisibility": {"tabular": False},
                            "rows": [
                                {
                                    "name_label": name,
                                    "id_label": name,
                                    "id": "block_label_" + self[name].auto_id,
                                    "borderless": True,
                                    "template": label,
                                    "height": 40,
                                    # attention labelAlign here not works because input is not a template
                                    "css": {
                                        "background-color": "transparent !important",
                                        "text-align": self.get_label_align(),
                                        # the template pads its text 5px, the label of an input 2px: same start
                                        "text-indent": "-3px",
                                    },
                                },
                                {
                                    "name_label": name,
                                    "id_label": name,
                                    "id": "block_name_" + self[name].auto_id,
                                    "borderless": True,
                                    "view": "template",
                                    "template": escape_webix(shown),
                                    "height": 40,
                                    # attention labelAlign here not works because input is not a template
                                    "css": {
                                        "background-color": "transparent !important",
                                        "color": "blue",
                                        "text-align": self.get_label_align(),
                                    },
                                },
                            ],
                        },
                        {
                            "height": 80,
                            "rows": [
                                el,
                                {
                                    "height": 40,
                                    "cols": [
                                        {
                                            "id": self[name].auto_id + "_download",
                                            "name_label": name,
                                            "id_label": name,
                                            "borderless": True,
                                            "view": "button",
                                            "type": "icon",
                                            "icon": "fas fa-download",
                                            "tooltip": escape_webix(shown),
                                            "css": "webix_primary",
                                            "hidden": delete_hidden,
                                            "width": 75,
                                            "height": 40,
                                            "on": {"onItemClick": "(function (id, e) { " + download + "})"},
                                        },
                                        {
                                            "id": self[name].auto_id + "_clean",
                                            "name": self.add_prefix(name) + "_clean",
                                            "view": "toggle",
                                            "type": "icon",
                                            "offIcon": "fas fa-trash-alt",
                                            "onIcon": "fas fa-trash-alt",
                                            "offLabel": "",
                                            "onLabel": _("Deleted"),
                                            "tooltip": escape_webix(shown),
                                            "width": 75,
                                            "height": 40,
                                            "css": "webix_danger",
                                            "hidden": delete_hidden,
                                            "value": 1 if removed else 0,
                                            "disabled": el.get("disabled", False),
                                            "click": "delete_attachment('block_{}', '{}_clean')".format(
                                                self[name].auto_id, self[name].auto_id
                                            ),
                                        },
                                    ],
                                },
                            ],
                        },
                        {"borderless": True, "template": "", "height": 30},
                    ],
                }
                elements.update({"{}_block".format(self[name].html_name): _data})

                _pass = True
            # FilePathFied
            elif isinstance(field, forms.FilePathField):
                # el.update({'view':''})
                if initial is not None:
                    el.update({"value": initial})
            # ModelMultipleChoiceField
            elif type(field) is forms.models.ModelMultipleChoiceField:
                if settings.WEBIX_LICENSE != "PRO":
                    raise ImproperlyConfigured(_("MultipleChoiceField is available only with PRO webix license"))
                if initial is not None:
                    # SEND_INITIAL_DATA passes M2M values as a raw query-string value
                    # (e.g. "[1,2]" json or "1,2"): normalize to a list of ids, otherwise
                    # the join below would iterate over the characters of the string.
                    if isinstance(initial, str):
                        try:
                            parsed = loads(initial)
                            initial = parsed if isinstance(parsed, (list, tuple)) else [parsed]
                        except (ValueError, TypeError):
                            initial = [v for v in initial.split(",") if v != ""]
                    el.update(
                        {
                            "value": ",".join(
                                [
                                    (
                                        str(getattr(i, field.to_field_name or "pk"))
                                        if isinstance(i, models.Model)
                                        else str(i)
                                    )
                                    for i in initial
                                ]
                            )
                        }
                    )

                if name not in self.autocomplete_fields and name not in self.autocomplete_fields_exclude:
                    count = field.queryset.only(field.queryset.model._meta.pk.name).count()
                    if count > self.min_count_suggest:
                        self.autocomplete_fields.append(name)

                # autocomplete url
                if name in self.autocomplete_fields and name not in self.autocomplete_fields_urls:
                    self.autocomplete_fields_urls.update(
                        {
                            name: self._get_url_suggest(
                                field.queryset.model._meta.app_label,
                                field.queryset.model._meta.model_name,
                                field.to_field_name,
                                field.get_limit_choices_to(),
                            )
                        }
                    )

                # autocomplete field
                if name in self.autocomplete_fields:
                    el.update(
                        {
                            "view": "multicombo",
                            "placeholder": _("Write and select"),
                            "suggest": {
                                "id": el["id"] + "__suggest",
                                "view": "checksuggest",
                                "selectAll": True,
                                "keyPressTimeout": 400,
                                "body": {"data": [], "dataFeed": self.autocomplete_fields_urls[name]},
                            },
                        }
                    )
                    if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                        el["suggest"]["fitMaster"] = False
                        el["suggest"]["width"] = self.get_suggest_width()

                    _vals = []
                    if "value" in el:
                        _vals = el["value"].split(",")
                    for _val in [i for i in _vals if i != "".strip()]:
                        record = self._get_choice_record(name, field, _val)
                        if record is None:
                            continue
                        el["suggest"]["body"]["data"].append(
                            {
                                "id": "{}".format(getattr(record, field.to_field_name or "pk")),
                                "value": "{}".format(record),
                            }
                        )

                # regular field without autocomplete
                else:
                    el.update(
                        {
                            "view": "multicombo",
                            "placeholder": _("Write and select"),
                            "suggest": {
                                "id": el["id"] + "__suggest",
                                "view": "checksuggest",
                                "selectAll": True,
                                "keyPressTimeout": 400,
                                "body": {
                                    "data": self._add_null_choice(
                                        [
                                            {
                                                "id": "{}".format(getattr(i, field.to_field_name or "pk")),
                                                "value": "{}".format(i),
                                            }
                                            for i in field.queryset
                                        ]
                                    )
                                },
                            },
                        }
                    )
                    if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                        el["suggest"]["fitMaster"] = False
                        el["suggest"]["width"] = self.get_suggest_width()

                    # Default if is required and there are only one option
                    if callable(field.choices):
                        _choices = list(field.choices())
                    else:
                        _choices = list(field.choices)
                    if field.required and initial is None and len(_choices) == 1:
                        el.update({"value": "{}".format(_choices[0][0])})
            # ModelChoiceField
            elif isinstance(field, forms.models.ModelChoiceField):
                has_initial = initial not in [None, ""]
                # Taken from whatever source already holds it: the instance itself,
                # or the choices a non-autocomplete field just built. The query is the
                # last resort, not the default.
                initial_label = None
                initial_label_resolved = False
                if has_initial:
                    el.update(
                        {
                            "value": (
                                str(getattr(initial, field.to_field_name or "pk"))
                                if isinstance(initial, models.Model)
                                else str(initial)
                            )
                        }
                    )
                    if isinstance(initial, models.Model):
                        initial_label = {
                            "id": "{}".format(getattr(initial, field.to_field_name or "pk")),
                            "value": "{}".format(initial),
                        }
                        initial_label_resolved = True

                if name not in self.autocomplete_fields and name not in self.autocomplete_fields_exclude:
                    count = field.queryset.only(field.queryset.model._meta.pk.name).count()
                    if count > self.min_count_suggest:
                        self.autocomplete_fields.append(name)

                # autocomplete url
                if name in self.autocomplete_fields and name not in self.autocomplete_fields_urls:
                    self.autocomplete_fields_urls.update(
                        {
                            name: self._get_url_suggest(
                                field.queryset.model._meta.app_label,
                                field.queryset.model._meta.model_name,
                                field.to_field_name,
                                field.get_limit_choices_to(),
                            )
                        }
                    )

                if name in self.autocomplete_fields:
                    el.update(
                        {
                            "view": "combo",
                            "placeholder": _("Write and select"),
                            "suggest": {
                                "id": el["id"] + "__suggest",
                                "view": "suggest",
                                "keyPressTimeout": 400,
                                "body": {"data": [], "dataFeed": self.autocomplete_fields_urls[name]},
                            },
                        }
                    )
                    if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                        el["suggest"]["fitMaster"] = False
                        el["suggest"]["width"] = self.get_suggest_width()

                    if "value" in el and el["value"] != "":  # and int(el['value']) > 0:
                        if not initial_label_resolved:
                            initial_label = self._model_choice_label(name, field, el["value"])
                            initial_label_resolved = True
                        if initial_label is not None:
                            el["suggest"]["body"]["data"] = [initial_label]
                else:
                    if hasattr(field, "choices") and field.choices and len(field.choices) > 0:
                        choices = [{"id": str(_choice[0]), "value": str(_choice[1])} for _choice in field.choices]
                    else:
                        choices = [
                            {"id": "{}".format(getattr(i, field.to_field_name or "pk")), "value": "{}".format(i)}
                            for i in field.queryset
                        ]
                    if has_initial and not initial_label_resolved:
                        # The dropdown fetched the whole table above, so the label is
                        # very likely in there. Absent when a filter excludes that row,
                        # and the query below is then the only way to read it.
                        initial_label = next((c for c in choices if c["id"] == el["value"]), None)
                        initial_label_resolved = initial_label is not None
                    choices = self._add_null_choice(choices)
                    if not field.required:
                        choices.insert(0, {"id": "", "value": "------", "$empty": True})
                    count = len(choices)

                    # regular field without autocomplete
                    if count <= 6:
                        el.update(
                            {
                                "view": "richselect",
                                "placeholder": _("Click and select"),
                                "suggest": {
                                    "id": el["id"] + "__suggest",
                                    "view": "suggest",
                                    "keyPressTimeout": 400,
                                    "body": {
                                        "data": choices,
                                    },
                                },
                            }
                        )
                        if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                            el["suggest"]["fitMaster"] = False
                            el["suggest"]["width"] = self.get_suggest_width()

                        # Default if is required and there are only one option
                        if field.required and initial is None and count == 1:
                            # TODO careful, to review: it can cause problems on inlines
                            el.update(
                                {"value": "{}".format(getattr(field.queryset.first(), field.to_field_name or "pk"))}
                            )
                    else:
                        el.update(
                            {
                                "view": "combo",
                                "placeholder": _("Write and select"),
                                "suggest": {
                                    "id": el["id"] + "__suggest",
                                    "view": "suggest",
                                    "keyPressTimeout": 400,
                                    "body": {
                                        "data": choices,
                                    },
                                },
                            }
                        )
                        if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                            el["suggest"]["fitMaster"] = False
                            el["suggest"]["width"] = self.get_suggest_width()

                if has_initial:
                    # add initial value with text for another purpose
                    if not initial_label_resolved:
                        initial_label = self._model_choice_label(name, field, el["value"])
                        initial_label_resolved = True
                    if initial_label is not None:
                        el["initial"] = initial_label

            # TypedChoiceField ChoiceField
            elif isinstance(field, forms.TypedChoiceField) or isinstance(field, forms.ChoiceField):
                choices = self._add_null_choice(
                    [{"id": "{}".format(key), "value": "{}".format(value)} for key, value in field._choices]
                )
                if not field.required:
                    choices.insert(0, {"id": "", "value": "------", "$empty": True})
                el.update(
                    {
                        "view": "richselect",
                        "placeholder": _("Click and select"),
                        "suggest": {
                            "id": el["id"] + "__suggest",
                            "view": "suggest",
                            "keyPressTimeout": 400,
                            "body": {
                                "data": choices,
                            },
                        },
                    }
                )
                if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                    el["suggest"]["fitMaster"] = False
                    el["suggest"]["width"] = self.get_suggest_width()

                if initial is not None:
                    el.update({"value": initial})
                # Default if is required and there are only one option
                if callable(field.choices):
                    _choices = list(field.choices())
                else:
                    _choices = list(field.choices)
                if field.required and initial is None and len(_choices) == 1:
                    el.update({"value": "{}".format(_choices[0][0])})
            # JSONField
            elif isinstance(field, JSONField):
                if isinstance(field.widget, forms.widgets.Textarea):
                    el.update({"view": "textarea"})
                if initial is not None:
                    _value = initial
                    if callable(initial):
                        _value = initial()
                    # Invalid JSON sent back is shown as typed: dumps would wrap it in quotes at every submit
                    el.update({"value": _value if _json_invalid else dumps(_value)})
            # SimpleArrayField (postgresql)
            elif (
                connection.vendor == "postgresql"
                and SimpleArrayField is not None
                and isinstance(field, SimpleArrayField)
            ):
                if hasattr(field, "base_field") and isinstance(field.base_field, forms.fields.DateField):
                    el.update(
                        {
                            "view": "datepicker",
                            "multiselect": "touch",
                            # "format": "%d/%m/%Y",
                            "stringResult": True,
                        }
                    )
                    if initial is not None:
                        if isinstance(initial, list):
                            el.update(
                                {
                                    "value": ", ".join([i.strftime("%Y-%m-%d") for i in initial]),
                                    "orig_value": ", ".join([i.strftime("%Y-%m-%d") for i in initial]),
                                }
                            )
                        elif isinstance(initial, str):
                            # dates sent back by a form with errors: shown as the field sent them
                            el.update({"value": initial, "orig_value": initial})
                elif (
                    hasattr(field, "base_field")
                    and isinstance(field.base_field, forms.fields.TypedChoiceField)
                    and hasattr(field.base_field, "choices")
                ):
                    if callable(field.base_field.choices):
                        _choices = list(field.base_field.choices())
                    else:
                        _choices = list(field.base_field.choices)

                    el.update(
                        {
                            "view": "multicombo",
                            "placeholder": _("Write and select"),
                            "suggest": {
                                "id": el["id"] + "__suggest",
                                "view": "checksuggest",
                                "selectAll": True,
                                "keyPressTimeout": 400,
                                "body": {
                                    "data": self._add_null_choice(
                                        [{"id": "{}".format(k), "value": "{}".format(v)} for k, v in _choices]
                                    )
                                },
                            },
                        }
                    )
                    if self.get_suggest_width() is not None and isinstance(self.get_suggest_width(), int):
                        el["suggest"]["fitMaster"] = False
                        el["suggest"]["width"] = self.get_suggest_width()

                    if initial is not None:
                        el.update(
                            {
                                "value": (
                                    ",".join([str(i.pk) if isinstance(i, models.Model) else str(i) for i in initial])
                                    if isinstance(initial, list)
                                    else initial
                                )
                            }
                        )

                elif initial is not None:
                    el.update({"value": initial})
            # phonenumber_field PhoneNumberField
            elif PhoneNumberField is not None and isinstance(field, PhoneNumberField):
                if initial is not None and hasattr(initial, "as_e164"):
                    el.update({"value": initial.as_e164})
                elif isinstance(initial, str):
                    # number sent back by a form with errors or given as text
                    el.update({"value": initial})
            # CharField
            elif isinstance(field, forms.CharField):
                if isinstance(field.widget, forms.widgets.Textarea):
                    el.update({"view": "textarea"})
                if initial is not None:
                    el.update({"value": initial})
            # GeoFields
            elif GeometryField is not None and isinstance(field, GeometryField):
                el.update({"hidden": True, "view": "textarea"})
                if initial is not None:
                    if issubclass(GEOSGeometry, django.contrib.gis.geos.GEOSGeometry) and isinstance(
                        initial, GEOSGeometry
                    ):
                        el.update({"value": initial.ewkt})
                    elif type(initial) is str:
                        el.update({"value": str(initial)})
                    else:
                        raise Exception(_("Initial value {} for geo field {} is not supported").format(initial, field))

                if apps.is_installed("django_webix_leaflet"):
                    if hasattr(self, "instance") and self.instance.pk is not None:
                        object_pk = self.instance.pk
                    else:
                        object_pk = None

                    model = self.get_model()
                    if model is not None:
                        if hasattr(self, "get_layers"):
                            # the WebixModelForm can define its own get_layers
                            layers = self.get_layers(name)  # name is geo field name
                        else:
                            # otherwise the generic get_layers, since the form does not know the definition of the view
                            layers = get_layers(model, getattr(self, "qxs_layers", None))
                        if getattr(self.instance, name, None) is None:
                            _mode = "draw"
                        else:
                            _mode = "edit"
                    else:
                        layers = []
                        _mode = "draw"

                    _row_1 = [
                        {
                            "id": self[name].auto_id + "_layer",
                            "name": self.add_prefix(name) + "_layer",
                            "label": label,
                            "labelWidth": self.get_label_width(),
                            "labelAlign": self.get_label_align(),
                            "labelVisibility": {"tabular": False},
                            "view": "select",
                            "options": [{"id": _layer["qxsname"], "value": _layer["layername"]} for _layer in layers],
                        },
                        {
                            "id": self[name].auto_id + "_editbtn",
                            "name": self.add_prefix(name) + "_editbtn",
                            "view": "button",
                            "value": _("Edit"),
                            "width": 70,
                            "on": {
                                "onItemClick": "(function (id, e) {{ whenWebgisReady(function (map) {{ map.goToWebgisPk($$('{layer_selector}').getValue(),'{pk_field_name}', {object_pk}, '{mode}', '{field_name}') }}) }})".format(  # noqa: E501
                                    layer_selector=self[name].auto_id + "_layer",
                                    pk_field_name=model._meta.pk.name,
                                    object_pk="'{}'".format(object_pk) if object_pk is not None else "undefined",
                                    mode=_mode,
                                    field_name=self[name].auto_id,
                                )
                            },
                        },
                        # {
                        #     "id": self[name].auto_id + '_cp',
                        #     "name": self.add_prefix(name) + '_cp',
                        #     'borderless': True,
                        #     "view": "template",
                        #     'template': '<div title="{}">
                        #   <i style="cursor:pointer" class="webix_icon far fa-copy"></i></div>'.format(_('Copy wkt')),
                        #     'width': 40,
                        #     "on": {
                        #         "onItemClick": "(function (id, e) {{
                        #         navigator.clipboard.writeText($$('{geo_field}').getValue()); }})".format(
                        #             geo_field=self[name].auto_id
                        #         )
                        #     },
                        # },
                        # {
                        #     "id": self[name].auto_id + '_rm',
                        #     "name": self.add_prefix(name) + '_rm',
                        #     'borderless': True,
                        #     "view": "template",
                        #     'template': '<div title="{}">
                        #     <i style="cursor:pointer" class="webix_icon far fa-trash-alt"></i>
                        #     </div>'.format(_('Empty geometry')),
                        #     'width': 40,
                        #     "on": {
                        #         "onItemClick": "(function (id, e) {{ $$('{geo_field}').setValue(''); }})".format(
                        #             geo_field=self[name].auto_id
                        #         )
                        #     }
                        # },
                        el,
                    ]
                    # _row_2 = []
                    # if PointField is not None and isinstance(field, PointField):# point
                    #     _row_2 = [
                    #         {
                    #             'width': self.get_label_width()
                    #         },
                    #         {
                    #             'id': self[name].auto_id + '_srid',
                    #             'name': self.add_prefix(name) + '_srid',
                    #             'label': 'SRID',
                    #             "view": "text",
                    #             "labelWidth": 40,
                    #             "width": 100,
                    #             "on": {
                    #                 "onChange": "(function (newv, oldv) {{
                    #                 update_geo_ewkt_point('{geo_field_selector}'); }})".format(
                    #                     geo_field_selector=self[name].auto_id,
                    #                 )
                    #             }
                    #         },
                    #         {
                    #             "id": self[name].auto_id + '_long',
                    #             "name": self.add_prefix(name) + '_long',
                    #             "label": "Long.",
                    #             "view": "text",
                    #             "labelWidth": 16,
                    #             "width": 140,
                    #             "on": {
                    #                 "onChange": "(function (newv, oldv) {{
                    #                 update_geo_ewkt_point('{geo_field_selector}'); }})".format(
                    #                     geo_field_selector=self[name].auto_id,
                    #                 )
                    #             }
                    #         },
                    #         {
                    #             "id": self[name].auto_id + '_lat',
                    #             "name": self.add_prefix(name) + '_lat',
                    #             "label": "Lat.",
                    #             "view": "text",
                    #             "labelWidth": 16,
                    #             "width": 140,
                    #             "on": {
                    #                 "onChange": "(function (newv, oldv) {{
                    #                 update_geo_ewkt_point('{geo_field_selector}'); }})".format(
                    #                     geo_field_selector=self[name].auto_id,
                    #                 )
                    #             }
                    #         },
                    #     {}
                    #     ]
                    # elif (LineStringField is not None and isinstance(field, LineStringField)) or \
                    #     (MultiLineStringField is not None and isinstance(field, MultiLineStringField)):
                    #     _row_2 = [
                    #         {
                    #             'width': self.get_label_width()
                    #         },
                    #         {
                    #             'id': self[name].auto_id + '_elements',
                    #             'name': self.add_prefix(name) + '_elements',
                    #             'label': _('N.elements'),
                    #             "view": "text",
                    #             "labelWidth": 40,
                    #             "width": 100
                    #         },
                    #         {
                    #             'id': self[name].auto_id + '_area',
                    #             'name': self.add_prefix(name) + '_area',
                    #             'label': _('Area'),
                    #             "view": "text",
                    #             "labelWidth": 40,
                    #             "width": 100
                    #         },
                    #         {
                    #             'id': self[name].auto_id + '_perimeter',
                    #             'name': self.add_prefix(name) + '_perimeter',
                    #             'label': _('Perimeter'),
                    #             "view": "text",
                    #             "labelWidth": 40,
                    #             "width": 100
                    #         },
                    #         {}
                    #     ]
                    # elif (PolygonField is not None and isinstance(field, PolygonField)) or \
                    #     (MultiPolygonField is not None and isinstance(field, MultiPolygonField)):
                    #     _row_2 = [
                    #         {
                    #             'width': self.get_label_width()
                    #         },
                    #         {
                    #             'id': self[name].auto_id + '_lenght',
                    #             'name': self.add_prefix(name) + '_lenght',
                    #             'label': _('Lenght'),
                    #             "view": "text",
                    #             "labelWidth": 40,
                    #             "width": 100
                    #         },
                    #         {}
                    #     ]
                    elements.update(
                        {
                            "{}_block".format(self[name].html_name): {
                                "id": "block_" + self[name].auto_id,
                                "label": label,  # used for tabular inline header
                                "rows": [
                                    {"cols": _row_1},
                                    #     {'cols': _row_2},
                                ],
                            }
                        }
                    )

            # InlineForeignKey
            elif isinstance(field, forms.models.InlineForeignKeyField):
                pass
            # Field not supported
            else:
                raise Exception(_("Type of field {} not supported").format(field))

            # Widget RadioSelect
            if isinstance(field.widget, forms.RadioSelect):
                _choices = field.choices if hasattr(field, "choices") else field.widget.choices
                if callable(_choices):
                    _choices = _choices()

                el.update({"view": "radio", "options": [{"id": key, "value": value} for key, value in list(_choices)]})
                if initial is not None:
                    el.update({"value": initial})
                # Default if is required and there are only one option
                if field.required and initial is None and len(list(_choices)) == 1:
                    el.update({"value": "{}".format(_choices[0][0])})

            # Widget RadioSelect
            if isinstance(field.widget, forms.PasswordInput):
                el.update({"type": "password", "view": "search", "icon": "fas fa-eye"})

            # Widget Hidden Fields
            if isinstance(field.widget, forms.HiddenInput):
                el.update({"hidden": True})

            # Delete checkbox hidden
            if self.add_prefix(name).endswith("-DELETE"):
                el.update({"hidden": True})
                elements.update(
                    {
                        "{}-icon".format(self.add_prefix(name)): {
                            "view": "button",
                            "type": "icon",
                            "icon": "far fa-trash-alt",
                            "align": "center",
                            "width": 28,
                            "hidden": not (
                                self.has_delete_permission is not None and self.has_delete_permission is True
                            ),
                            "id": "{}-icon".format(self.add_prefix(name)),
                        }
                    }
                )

            # A widget gets the last word: the chain above decides by field type, and
            # a type cannot know that this text is a colour. Deep copied because the
            # declaration lives on the widget class, shared by every form. Only name
            # and id are refused, being the two keys Django and Webix identify the
            # field by; a whitelist would have to follow every widget of every project.
            webix_element = getattr(field.widget, "webix_element", None)
            if webix_element:
                reserved_keys = {"name", "id"} & set(webix_element)
                if reserved_keys:
                    raise ImproperlyConfigured(
                        _(
                            "webix_element of {widget} cannot override {keys}: they identify "
                            "the field for Django and Webix and are not for a widget to set."
                        ).format(widget=type(field.widget).__name__, keys=", ".join(sorted(reserved_keys)))
                    )
                el.update(copy.deepcopy(webix_element))

            if not _pass:
                elements.update({self.add_prefix(name): el})

        return self._decorate_row_elements(elements)

    def panel_row_id(self) -> str:
        """Id of the hidden row that holds the fields moved out of sight."""
        return "{}-panel".format(self.add_prefix("row"))

    def row_handle_id(self) -> str:
        """Id of the grip the row is dragged by."""
        return "{}-handle".format(self.add_prefix("row"))

    def row_panel_toggle_id(self) -> str:
        """Id of the button that opens the panel of this row."""
        return "{}-panel-toggle".format(self.add_prefix("row"))

    def row_nested_id(self) -> str:
        """Prefix of the button and of the window of the nested rows of this row."""
        return "{}-nested".format(self.add_prefix("row"))

    def row_add_label(self) -> str:
        """
        Label of the Add button of the inline of this row, with the name of the row: the Add of the nested rows and
        the one of their rows are one above the other.
        """
        model = getattr(getattr(self, "_meta", None), "model", None)
        if model is None:
            return _("Add")
        return _("Add {name}").format(name=model._meta.verbose_name)

    def get_nested_names(self) -> dict:
        """
        Prefixes and names of the nested inlines of this row: the page counts their rows again with them, when a
        nested row is added or deleted and when the window is closed.
        """
        nested = getattr(self, "nested", ())
        return {
            "nested_prefixes": [nested_formset.prefix for nested_formset in nested],
            "nested_names": [escape_webix(nested_formset.get_name()) for nested_formset in nested],
        }

    def as_webix_nested_names(self) -> str:
        """``get_nested_names`` as keys of a Webix js object."""
        return dumps(self.get_nested_names(), cls=DjangoJSONEncoder)[1:-1]

    def nested_count_label(self) -> str:
        """Rows of every nested inline of this row, as the page writes them: "2 Paragraphs, 1 Notes"."""
        names = self.get_nested_names()["nested_names"]
        return ", ".join(
            "{} {}".format(nested_formset.get_rows_count(), name) for nested_formset, name in zip(self.nested, names)
        )

    def get_nested_button(self) -> dict:
        """The button that opens the window of the nested rows, with their number."""
        nested_names = self.get_nested_names()
        return {
            "view": "button",
            "id": "{}-button".format(self.row_nested_id()),
            "value": "<i class='fas fa-pen'></i> {}".format(self.nested_count_label()),
            "header": ", ".join(nested_names["nested_names"]),
            "width": 160,
            "click": "dw_nested_window_open('{}')".format(self.row_nested_id()),
            **nested_names,
        }

    def as_webix_nested_button(self) -> str:
        """Webix js format of the button of the nested rows, for a stacked row that has no columns."""
        return dumps(self.get_nested_button(), cls=DjangoJSONEncoder)

    def _panel_element_names(self, elements: OrderedDict[str, dict]) -> set[str]:
        """
        Which keys of ``elements`` the inline asked to move into the panel.

        A file is not there under its own name but as a block, so both shapes of the
        key are looked for: otherwise it would silently stay in the row.
        """
        wanted = set()
        for name in self.panel_fields or ():
            html_name = self.add_prefix(name)
            wanted.update({html_name, "{}_block".format(html_name)})
        return wanted & set(elements)

    def _decorate_row_elements(self, elements: OrderedDict[str, dict]) -> OrderedDict[str, dict]:
        """
        Add what an inline row needs on top of its fields: a handle in front, a button
        at the end. Declared here and not in the template because the tabular header is
        built from these very elements, and one added there would shift every heading.
        """
        if self.style != "tabular":
            # A stacked row is neither dragged nor split into a panel: the handle and the button would only narrow
            # it, as the delete icon did, and the ordering field stays a field the user writes
            return elements
        panel_names = self._panel_element_names(elements)
        for field_name in panel_names:
            # Read by the template, which renders these apart from the row, and
            # by the header, which leaves them out. Webix ignores what it does
            # not know, so the flag is harmless once it reaches the page.
            elements[field_name]["in_panel"] = True

        if self.sortable_field:
            ordering_name = self.add_prefix(self.sortable_field)
            if ordering_name not in elements:
                # A handle with nothing behind it drags in silence: dw_renumber_rows
                # looks up this very name client-side and, not finding it, writes the
                # new position nowhere. Failing here means the mistake shows up the
                # moment the inline is built, not on the next page reload.
                raise ImproperlyConfigured(
                    _(
                        "sortable_field '{field}' of {form} is not a field of the form: the "
                        "drag handle would move rows without ever writing where they landed."
                    ).format(field=self.sortable_field, form=type(self).__name__)
                )
            # Dragging is the way to set it, so the number itself is noise. It
            # keeps travelling with the form: hidden is not absent.
            elements[ordering_name]["hidden"] = True
            handle_id = self.row_handle_id()
            handle = OrderedDict(
                {
                    handle_id: {
                        "view": "template",
                        "template": "<span class='webix_icon fas fa-grip-vertical'></span>",
                        "borderless": True,
                        "width": self.handle_width,
                        "css": "dw_drag_handle",
                        "id": handle_id,
                    }
                }
            )
            handle.update(elements)
            elements = handle

        if panel_names:
            toggle_id = self.row_panel_toggle_id()
            elements.update(
                {
                    toggle_id: {
                        "view": "button",
                        "type": "icon",
                        "icon": "fas fa-ellipsis-h",
                        "align": "center",
                        "width": 28,
                        "id": toggle_id,
                        "click": "dw_toggle_panel('{}')".format(self.panel_row_id()),
                    }
                }
            )

        if getattr(self, "nested", ()) and self.style == "tabular":
            # A tabular row has no room for its nested rows: the server allows them only in a window, opened by a
            # column of the row before the delete icon
            button = self.get_nested_button()
            decorated = OrderedDict()
            for name, el in elements.items():
                if name.endswith("-DELETE-icon"):
                    decorated[button["id"]] = button
                decorated[name] = el
            if button["id"] not in decorated:
                decorated[button["id"]] = button
            elements = decorated
        return elements

    def get_panel_elements(self, elements: OrderedDict[str, dict] | None = None) -> OrderedDict[str, dict]:
        """
        The fields the inline moved into the panel, in the order they were declared.

        Elements are taken as an argument because building them costs a query per
        choice field per row: a caller that already has them must not pay twice.
        """
        elements = self.get_elements if elements is None else elements
        return OrderedDict((name, el) for name, el in elements.items() if el.get("in_panel"))

    def as_webix_panel(self, elements: OrderedDict[str, dict] | None = None) -> str:
        """Webix js format of the panel fields, rendered apart from the row."""
        panel = self.get_panel_elements(elements)
        return dumps(list(panel.values()), cls=DjangoJSONEncoder)[1:-1]

    def as_webix_row_and_panel(self) -> dict[str, str]:
        """
        Row and panel rendered from a single ``get_elements`` build.

        Two separate template lookups would rebuild the elements twice per row, and
        with them every choice query. This builds once and hands both the same.
        """
        elements = self.get_elements
        return {"row": self.as_webix(elements), "panel": self.as_webix_panel(elements)}

    @property
    def get_tabular_fields_header(self) -> OrderedDict[str, dict]:
        """Returns the header for the tabular inlines as webix js format"""

        fields_header = OrderedDict()
        # for name, f in self.fields.items():
        for field_name, f in self.get_elements.items():

            _field_header = None

            # A field moved into the panel is not a column of the row, so it must
            # not take a heading either: the headings are matched to the cells by
            # position, and one extra here shifts every one that follows.
            if f.get("in_panel"):
                continue

            if "hidden" not in f or "hidden" in f and not f["hidden"]:

                _field_header = {}

                if field_name.endswith("-DELETE") or field_name.endswith("-DELETE-icon"):
                    _field_header = {"header": "", "width": 28}
                elif field_name in (self.row_handle_id(), self.row_panel_toggle_id()):
                    # Neither is a field, and neither carries a label: without an
                    # explicit empty heading Webix prints the column id instead.
                    _field_header = {"header": "", "width": f.get("width", 28)}
                else:
                    if "width" in f:
                        _field_header.update({"width": f["width"]})
                    else:
                        _field_header.update({"fillspace": True})

                if "header" in f:
                    if not isinstance(f["header"], list):
                        f["header"] = [f["header"]]
                    _field_header.update({"header": f["header"]})
                elif "label" in f:
                    _field_header.update({"header": force_str(f["label"])})

                if (
                    _field_header is not None
                    and "header" in _field_header
                    and isinstance(_field_header["header"], str)
                    and _field_header["header"].endswith(self.help_text_template)
                ):
                    _field_header["header"] = _field_header["header"].removesuffix(self.help_text_template)

                if _field_header is not None:
                    _field_header.update({"id": "id_header_{}".format(field_name)})
                    fields_header.update({field_name: _field_header})

        return fields_header

    @property
    def get_tabular_header(self) -> str:
        """Returns the header for the tabular inlines as webix js format"""
        return dumps(
            {
                "id": self.add_prefix("datatable"),
                "view": "datatable",
                "scroll": "false",
                "autoheight": "false",
                "data": [],
                "columns": list(self.get_tabular_fields_header.values()),
            },
            cls=DjangoJSONEncoder,
        )

    def as_webix(self, elements: OrderedDict[str, dict] | None = None) -> str:
        """
        Webix js format form structure.

        Accepts already built elements for the same reason as ``get_panel_elements``:
        a caller building both the row and the panel of one inline row must not
        pay for ``get_elements`` twice.

        Without elements the call stays ``get_fieldsets()``: the forms of the projects
        redefine it without arguments, and passing ``fs`` would break them.
        """
        if elements is None:
            return dumps(list(self.get_fieldsets()), cls=DjangoJSONEncoder)[1:-1]
        return dumps(list(self.get_fieldsets(fs=elements)), cls=DjangoJSONEncoder)[1:-1]

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Returns a dict with all the fields"""

        def _hide_elements(el: dict, visibility_key: str):
            if "labelVisibility" in el and not el["labelVisibility"].get(visibility_key, True):
                if "label" in el:
                    el["label"] = ""
                    el["labelWidth"] = 0
                elif "template" in el:
                    # foto and file block use bare template as label
                    el["template"] = ""
                    el["width"] = 0
                elif "cols" in el:
                    el["cols"] = []
                    el["width"] = 0
                elif "rows" in el:
                    el["rows"] = []
                    el["width"] = 0
                else:
                    raise Exception(
                        "Django-webix form block labelVisibility configured in element "
                        "without label or template to hide"
                    )
            elif "cols" in el:
                for col in el["cols"]:
                    _hide_elements(col, visibility_key)
            elif "rows" in el:
                for row in el["rows"]:
                    _hide_elements(row, visibility_key)

        if "fs" in kwargs and kwargs["fs"] is not None:
            fs = kwargs["fs"]
        else:
            fs = self.get_elements

        if self.style == "tabular":
            # Built on copies, not on fs itself: fs can be elements the caller is
            # about to hand to as_webix_panel too, and that call still needs the
            # real labels this loop clears for the row.
            row = []
            for field in fs:
                el = copy.deepcopy(fs[field])
                el["label"] = ""
                el["labelWidth"] = 0
                if field.endswith("_block"):
                    _hide_elements(el, self.style)
                # The panel fields are rendered by the template in a row of their
                # own, inside the same form, so they keep being posted while
                # staying out of the columns. as_webix_panel is where they come back.
                if not el.get("in_panel"):
                    row.append(el)
            return row

        # Every element is a line of its own, and Webix caps the width of a
        # column of lines at its narrowest one: the delete icon, 28 pixels wide,
        # would narrow the panel and the page around it. A spacer before it lets
        # the line stretch and keeps the icon on the right. Hidden, it takes no
        # room and stays as it is.
        rows = []
        for field, el in fs.items():
            if field.endswith("-DELETE-icon") and not el.get("hidden"):
                el = {"cols": [{}, el]}
            rows.append(el)
        return rows


class BaseWebixForm(forms.BaseForm, BaseWebixMixin):

    def __init__(
        self,
        data=None,
        files=None,
        auto_id="id_%s",
        prefix=None,
        initial=None,
        error_class=ErrorList,
        label_suffix=None,
        empty_permitted=False,
        field_order=None,
        use_required_attribute=None,
        renderer=None,
        request=None,
        inline_id=None,
        has_add_permission=None,
        has_change_permission=None,
        has_delete_permission=None,
        parent_model=None,
        **kwparams,
    ):

        # Set default parameter
        self.readonly_fields = []
        self.autocomplete_fields = []
        self.autocomplete_fields_exclude = []
        self.autocomplete_fields_urls = {}

        # Set request
        self.request = request
        self.parent_model = parent_model
        self.has_add_permission = has_add_permission
        self.has_change_permission = has_change_permission
        self.has_delete_permission = has_delete_permission

        # Set inline id
        self.inline_id = inline_id

        # Set form prefix
        if prefix is not None:
            self.prefix = prefix

        # Update field names with prefix
        data = self.get_fields_data_with_prefix(data)

        if getattr(self, "qxs_layers", None) is None and "qxs_layers" in kwparams:
            self.qxs_layers = kwparams.get("qxs_layers")

        super().__init__(
            data,
            files,
            auto_id,
            prefix,
            initial,
            error_class,
            label_suffix,
            empty_permitted,
            field_order,
            use_required_attribute,
            renderer,
        )

        if not hasattr(self, "fields_orig"):
            self.fields_orig = copy.deepcopy(self.fields)
        for field in self.fields:
            if hasattr(self.fields[field], "queryset") and hasattr(
                self.fields_orig[field].queryset.model.objects, "get_filter"
            ):
                self.fields[field].queryset = self.fields_orig[field].queryset.filter(
                    self.fields_orig[field].queryset.model.objects.get_filter()
                )

        # Set localization fields (always on since Django 5.0, which removed USE_L10N)
        for field in self.fields:
            self.fields[field].localize = True
            self.fields[field].widget.is_localized = True
            if isinstance(self.fields[field], forms.DateField):
                # the datepicker sends the day in the Webix parse format, the same in every language
                self.fields[field].input_formats = [*self.fields[field].input_formats, "%Y-%m-%d %H:%M:%S"]

        # TODO: check if it works with all field types on create and update action
        self.set_readonly_fields()

        # Setup three-state booleans (must be after super().__init__ and set_readonly_fields)
        self._setup_three_state_booleans()

    def clean(self) -> dict:
        cleaned_data = super().clean()
        cleaned_data = self.webix_extra_clean(cleaned_data)
        return cleaned_data


class BaseWebixModelForm(forms.BaseModelForm, BaseWebixMixin):

    def __init__(
        self,
        data=None,
        files=None,
        auto_id="id_%s",
        prefix=None,
        initial=None,
        error_class=ErrorList,
        label_suffix=None,
        empty_permitted=False,
        instance=None,
        use_required_attribute=None,
        renderer=None,
        request=None,
        inline_id=None,
        has_add_permission=None,
        has_change_permission=None,
        has_delete_permission=None,
        parent_model=None,
        **kwargs,
    ):

        # Set default
        self.readonly_fields = []
        self.autocomplete_fields = []
        self.autocomplete_fields_exclude = []
        self.autocomplete_fields_urls = {}

        # Set request
        self.request = request
        self.parent_model = parent_model
        self.has_add_permission = has_add_permission
        self.has_change_permission = has_change_permission
        self.has_delete_permission = has_delete_permission

        # Set inline id
        self.inline_id = inline_id

        # Set form prefix
        if prefix is not None:
            self.prefix = prefix

        # Update field names with prefix
        data = self.get_fields_data_with_prefix(data)

        if getattr(self, "qxs_layers", None) is None and "qxs_layers" in kwargs:
            self.qxs_layers = kwargs.get("qxs_layers")

        super().__init__(
            data,
            files,
            auto_id,
            prefix,
            initial,
            error_class,
            label_suffix,
            empty_permitted,
            instance,
            use_required_attribute,
            renderer,
        )

        if not hasattr(self, "fields_orig"):
            self.fields_orig = copy.deepcopy(self.fields)
        for field in self.fields:
            if hasattr(self.fields[field], "queryset") and hasattr(
                self.fields_orig[field].queryset.model.objects, "get_filter"
            ):
                self.fields[field].queryset = self.fields_orig[field].queryset.filter(
                    self.fields_orig[field].queryset.model.objects.get_filter()
                )

        # Set localization fields (always on since Django 5.0, which removed USE_L10N)
        for field in self.fields:
            self.fields[field].localize = True
            self.fields[field].widget.is_localized = True
            if isinstance(self.fields[field], forms.DateField):
                # the datepicker sends the day in the Webix parse format, the same in every language
                self.fields[field].input_formats = [*self.fields[field].input_formats, "%Y-%m-%d %H:%M:%S"]

        # TODO: check if it works with all field types on create and update action
        self.set_readonly_fields()

        # Setup three-state booleans (must be after super().__init__ and set_readonly_fields)
        self._setup_three_state_booleans()

        # Relations saved on the instance, put back in the querysets by _add_saved_choices
        self._saved_choices = self._get_saved_choices()
        self._saved_choices_querysets = {}
        self._saved_choices_added = set()
        # Shared by the rows of a formset, see _get_saved_choices_present
        self._saved_choices_cache = kwargs.get("saved_choices_cache")
        if self._saved_choices_cache is not None:
            for name, values in self._saved_choices.items():
                self._saved_choices_cache.setdefault(("values", name), set()).update(values)

    def _get_saved_choices(self) -> dict[str, list]:
        """
        Values of the relations saved on the instance, by field name.

        Read here because validation overwrites the instance with the submitted data
        (construct_instance), and read without the default managers: a many to many row
        hidden by a filtering manager is still saved on the instance.
        """
        saved_choices = {}
        # not only pk is None: a new instance can carry a default pk
        if self.instance._state.adding:
            return saved_choices
        for name, field in self.fields.items():
            if not isinstance(field, forms.models.ModelChoiceField):
                continue
            try:
                model_field = self.instance._meta.get_field(name)
            except FieldDoesNotExist:
                continue
            if isinstance(model_field, models.ForeignKey):
                value = getattr(self.instance, model_field.attname)
                if value is not None:
                    saved_choices[name] = [value]
            elif isinstance(model_field, models.ManyToManyField):
                through = model_field.remote_field.through
                saved_choices[name] = list(
                    through._base_manager.filter(**{model_field.m2m_field_name(): self.instance}).values_list(
                        model_field.m2m_reverse_field_name(), flat=True
                    )
                )
        return saved_choices

    def full_clean(self) -> None:
        """Validate against the final querysets, with the saved records put back."""
        self._add_saved_choices()
        super().full_clean()

    def clean(self) -> dict:
        cleaned_data = super().clean()
        cleaned_data = self.webix_extra_clean(cleaned_data)
        return cleaned_data

    def _post_clean(self):
        """
        Ensure three-state boolean values are Python bool/None before model validation.

        A saved record put back by _add_saved_choices and left unchanged is excluded from
        the model field checks only: ForeignKey.validate applies limit_choices_to again and
        would reject it. Constraints and unique checks still run on it.
        """
        for name, (has_null, _req, _ch) in getattr(self, "_three_state_fields_info", {}).items():
            if name in self.cleaned_data and isinstance(self.cleaned_data[name], str):
                self.cleaned_data[name] = self._coerce_three_state_value(self.cleaned_data[name], has_null)
        unchanged = set()
        for name in self._saved_choices_added:
            record = self.cleaned_data.get(name)
            if isinstance(record, models.Model) and (
                getattr(record, self.fields[name].to_field_name or "pk") in self._saved_choices[name]
            ):
                unchanged.add(name)
        if not unchanged:
            super()._post_clean()
            return
        instance_clean_fields = self.instance.clean_fields

        def clean_fields(exclude: set[str] | None = None) -> None:
            """Model field checks of the instance, without the unchanged saved records."""
            instance_clean_fields(exclude=set(exclude or ()) | unchanged)

        self.instance.clean_fields = clean_fields
        try:
            super()._post_clean()
        finally:
            del self.instance.clean_fields

    def get_name(self) -> str:
        model = self.get_model()
        return capfirst(model._meta.verbose_name.strip())


class WebixForm(BaseWebixForm, metaclass=DeclarativeFieldsMetaclass):
    """Form rendered as Webix elements, with its fields declared on the class"""


class WebixModelForm(BaseWebixModelForm, metaclass=ModelFormMetaclass):
    """Model form rendered as Webix elements, with its fields taken from Meta"""

    def has_changed(self) -> bool:
        """
        Changed also when only its nested rows are: a new row with only them filled is validated and saved.
        A new nested row trashed before saving is not a change: an empty new row holding only it stays empty.
        """
        if super().has_changed():
            return True
        for nested_formset in getattr(self, "nested", ()):
            for i, form in enumerate(nested_formset.forms):
                # Read from the posted data: has_changed runs before cleaning, cleaned_data is not there yet
                if (
                    i >= nested_formset.initial_form_count()
                    and nested_formset.can_delete
                    and form[DELETION_FIELD_NAME].data
                ):
                    continue
                if form.has_changed():
                    return True
        return False
