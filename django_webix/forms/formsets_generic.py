from django.contrib.contenttypes.forms import BaseGenericInlineFormSet
from django.core.exceptions import ValidationError
from django.forms.formsets import INITIAL_FORM_COUNT, MAX_NUM_FORM_COUNT, MIN_NUM_FORM_COUNT, TOTAL_FORM_COUNT
from django.utils.functional import cached_property
from django.utils.text import capfirst
from django.utils.translation import gettext_lazy as _
from django_webix.forms import WebixModelForm
from django_webix.forms.formsets import WebixManagementForm
from extra_views.generic import GenericInlineFormSetFactory


class BaseGenericWebixInlineFormSet(BaseGenericInlineFormSet):
    def __init__(self, **kwargs):
        self.parent_model = kwargs.pop("parent_model", None)
        self.request = kwargs.pop("request", None)
        self.container_id = kwargs.pop("container_id", None)
        self.auto_position = kwargs.pop("auto_position", True)
        self.has_add_permission = kwargs.pop("has_add_permission", None)
        self.has_change_permission = kwargs.pop("has_change_permission", None)
        self.has_delete_permission = kwargs.pop("has_delete_permission", None)
        self.accordion_collapsed = kwargs.pop("accordion_collapsed", False)
        self.name = kwargs.pop("name", None)
        self.saved_choices_cache = {}
        super().__init__(**kwargs)

    def get_form_kwargs(self, index: int) -> dict:
        _form_kwargs = super().get_form_kwargs(index)
        _form_kwargs.update(
            {
                "request": self.request,
                "parent_model": self.parent_model,
                "inline_id": index,
                "has_add_permission": self.has_add_permission,
                "has_change_permission": self.has_change_permission,
                "has_delete_permission": self.has_delete_permission,
                # one query per relation for the saved values of all the rows
                "saved_choices_cache": self.saved_choices_cache,
            }
        )
        return _form_kwargs

    def get_rules(self) -> dict:
        """Returns a dict with the inline fields rules"""

        result = {}
        for form in self.initial_forms:
            result.update(form.get_rules())
        return result

    def get_rules_template(self) -> dict:
        """Returns the rules template"""

        rules_old = self.form(**{"request": self.request}).get_rules() or {}
        #        rules_old.pop(self.fk.name, None)  # Remove fk rule
        rules_new = {}
        for key in rules_old:
            rules_new["{}-__prefix__-{}".format(self.prefix, key)] = rules_old[key]
        return rules_new

    def get_name(self) -> str:
        if self.name is not None:
            return self.name
        elif self.model is not None:
            return capfirst(self.model._meta.verbose_name_plural)
        return ""  # pragma: no cover

    @cached_property
    def management_form(self) -> WebixManagementForm:
        """Returns the ManagementForm instance for this FormSet."""

        if self.is_bound:
            form = WebixManagementForm(self.data, auto_id=self.auto_id, prefix=self.prefix)
            if not form.is_valid():
                raise ValidationError(
                    _("ManagementForm data is missing or has been tampered with"),
                    code="missing_management_form",
                )
        else:
            form = WebixManagementForm(
                auto_id=self.auto_id,
                prefix=self.prefix,
                initial={
                    TOTAL_FORM_COUNT: self.total_form_count(),
                    INITIAL_FORM_COUNT: self.initial_form_count(),
                    MIN_NUM_FORM_COUNT: self.min_num,
                    MAX_NUM_FORM_COUNT: self.max_num,
                },
            )
        return form

    def webix_id(self) -> str:
        return "{}-group".format(self.prefix)

    def get_container_id(self) -> str:
        if self.container_id is not None:
            return self.container_id
        else:
            return self.webix_id() + "-container"  # default


class WebixGenericInlineFormSet(GenericInlineFormSetFactory):
    template_name = None

    formset_kwargs = None  # its mutable!!! so not set to {}
    factory_kwargs = None  # its mutable!!! so not set to {}
    form_kwargs = None  # its mutable!!! so not set to []
    initial = None  # its mutable!!! so not set to []

    def __init__(self, parent_model, request, instance, view_kwargs=None, view=None, initial=None):
        if self.formset_kwargs is None:
            self.formset_kwargs = {}
        if self.factory_kwargs is None:
            self.factory_kwargs = {}
        if self.form_kwargs is None:
            self.form_kwargs = {}
        if self.initial is None:
            self.initial = []
        super().__init__(parent_model, request, instance, view_kwargs, view)

        # Set initial (for copy purpose)
        if initial is not None:
            self.initial = initial

    def get_form_class(self) -> type:
        if self.form_class is None:
            self.form_class = WebixModelForm
        return super().get_form_class()

    def get_formset_class(self) -> type[BaseGenericWebixInlineFormSet]:
        if hasattr(self, "custom_formset_class"):
            self.formset_class = self.custom_formset_class
        else:
            self.formset_class = BaseGenericWebixInlineFormSet
        self.formset_class = type(
            str("WebixInlineFormSet"), (self.formset_class,), {"template_name": self.template_name}
        )
        return super().get_formset_class()

    def get_formset_kwargs(self) -> dict:
        # allow override the default queryset ny self.get_queryset()
        if self.object is not None and self.object.pk is not None:
            if hasattr(self, "get_queryset") and callable(self.get_queryset):
                self.formset_kwargs["queryset"] = self.get_queryset()

        _formset_kwargs = super().get_formset_kwargs()
        _formset_kwargs.update(
            {
                "parent_model": self.model,
                "has_add_permission": self.has_add_permission(),
                "has_delete_permission": self.has_delete_permission(),
                "has_change_permission": self.has_change_permission(),
                "request": self.request,
                "container_id": getattr(self, "container_id", None),
                "auto_position": getattr(self, "auto_position", True),
                "accordion_collapsed": getattr(self, "accordion_collapsed", False),
                "initial": self.initial,
                "name": getattr(self, "name", None),
            }
        )
        return _formset_kwargs

    def get_factory_kwargs(self) -> dict:

        _factory_kwargs = super().get_factory_kwargs()
        if self.has_add_permission():
            extra_forms = _factory_kwargs.get("extra", 3)
            min_num_forms = _factory_kwargs.get("min_num", 0)
        else:
            extra_forms = 0
            min_num_forms = 0
        # FIX for initial data values (list of dict and not instances)
        _factory_kwargs.update(
            {
                "extra": extra_forms,
                "min_num": min_num_forms,
            }
        )
        # FIX for CUSTOM factory_kwargs !
        if len(self.initial) > _factory_kwargs["extra"] + _factory_kwargs["min_num"]:
            _factory_kwargs.update({"extra": len(self.initial) - _factory_kwargs["min_num"]})
        return _factory_kwargs

    def has_add_permission(self) -> bool:
        return True

    def has_change_permission(self) -> bool:
        return True

    def has_delete_permission(self) -> bool:
        return True


class WebixGenericStackedInlineFormSet(WebixGenericInlineFormSet):
    template_name = "django_webix/include/edit_inline/stacked.js"
    style = "stacked"

    def __init__(self, parent_model, request, instance, view_kwargs=None, view=None, initial=None):
        super().__init__(parent_model, request, instance, view_kwargs, view, initial)
        self.form_class = type(str("WebixGenericStackedModelForm"), (self.form_class,), {"style": self.style})


class WebixGenericTabularInlineFormSet(WebixGenericInlineFormSet):
    template_name = "django_webix/include/edit_inline/tabular.js"
    style = "tabular"

    def __init__(self, parent_model, request, instance, view_kwargs=None, view=None, initial=None):
        super().__init__(parent_model, request, instance, view_kwargs, view, initial)
        self.form_class = type(str("WebixGenericTabularModelForm"), (self.form_class,), {"style": self.style})
