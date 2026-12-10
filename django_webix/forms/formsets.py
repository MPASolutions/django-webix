from django.core.exceptions import ImproperlyConfigured
from django.forms import BaseForm, BaseFormSet, BaseInlineFormSet
from django.forms.formsets import (
    INITIAL_FORM_COUNT,
    MAX_NUM_FORM_COUNT,
    MIN_NUM_FORM_COUNT,
    TOTAL_FORM_COUNT,
    ManagementForm,
)
from django.utils.functional import cached_property
from django.utils.text import capfirst
from django_webix.forms import WebixForm, WebixModelForm
from extra_views import InlineFormSetFactory


class WebixManagementForm(WebixForm, ManagementForm):
    """
    ``ManagementForm`` of Django drawn as webix elements: it keeps track of how many form instances are displayed on
    the page. Fields and cleaning of missing or tampered counts come from Django
    """


class InlinePermissionsFormSetMixin:
    """
    Permissions of the inline applied on the server as well: the page hides the commands, a POST built by hand must
    not get what they would do. A permission None is granted
    """

    def total_form_count(self) -> int:
        """Without Add only the saved rows are built: rows added by hand are neither validated nor saved"""
        total_form_count = super().total_form_count()
        if self.is_bound and self.has_add_permission is False:
            return min(total_form_count, self.initial_form_count())
        return total_form_count

    def _should_delete_form(self, form: BaseForm) -> bool:
        """Without Delete a saved row is never deleted. A new row marked for deletion is still dropped"""
        if self.has_delete_permission is False and form.instance.pk is not None:
            return False
        return super()._should_delete_form(form)

    def save_existing_objects(self, commit: bool = True) -> list:
        """Without Change the saved rows are not written, even with the same values: only the deletions are done"""
        if self.has_change_permission is not False:
            return super().save_existing_objects(commit=commit)
        self.changed_objects = []
        self.deleted_objects = []
        for form in self.initial_forms:
            if form.instance.pk is not None and form in self.deleted_forms:
                self.deleted_objects.append(form.instance)
                self.delete_existing(form.instance, commit=commit)
        return []


class NestedInlinesFormSetMixin:
    """
    Inlines inside the rows of an inline formset: every form gets in ``form.nested`` the formsets of its own inlines,
    bound to the row instance, with the prefix ``<row prefix>-<nested prefix>``. Two levels at most.
    """

    #: Placeholder of the row index in the empty form. The nested rows use another one: the page replaces every
    #: ``__prefix__`` of a cloned row, the placeholder of its nested rows must survive.
    empty_placeholder = "__prefix__"

    def __init__(self, **kwargs) -> None:
        """Takes the options of the nested inlines given by the factory"""
        self.nested_inlines = kwargs.pop("nested_inlines", [])
        self.nested_position = kwargs.pop("nested_position", "inline")
        self.accordion_multi = kwargs.pop("accordion_multi", None)
        self.view_kwargs = kwargs.pop("view_kwargs", None)
        self.view = kwargs.pop("view", None)
        self.nested = kwargs.pop("nested", False)
        if self.nested:
            self.empty_placeholder = "__nested_prefix__"
        # One open panel per level when there are two levels
        if self.accordion_multi is None:
            self.accordion_multi = not self.nested_inlines and not self.nested
        super().__init__(**kwargs)

    def _construct_form(self, i: int, **kwargs) -> BaseForm:
        """Form of a row with the formsets of its nested inlines"""
        form = super()._construct_form(i, **kwargs)
        form.nested = self.get_nested_formsets(form)
        return form

    @cached_property
    def empty_form(self) -> BaseForm:
        """Empty form of Django with the placeholder of this level, and its nested formsets"""
        form_kwargs = {
            **self.get_form_kwargs(None),
            "auto_id": self.auto_id,
            "prefix": self.add_prefix(self.empty_placeholder),
            "empty_permitted": True,
            "use_required_attribute": False,
            "renderer": self.form_renderer,
        }
        form = self.form(**form_kwargs)
        self.add_fields(form, None)
        form.nested = self.get_nested_formsets(form, empty=True)
        return form

    def is_nested_editable(self, form: BaseForm) -> bool:
        """The nested rows can be written when the row can: a new row with Add, a saved row with Change"""
        if form.instance.pk is None:
            return self.has_add_permission is not False
        return self.has_change_permission is not False

    def get_nested_formsets(self, form: BaseForm, empty: bool = False) -> list[BaseFormSet]:
        """Formsets of the nested inlines of a row, bound to its instance"""
        nested_formsets = []
        for inline_class in self.nested_inlines:
            if not self.is_nested_editable(form):
                inline_class = type(
                    inline_class.__name__,
                    (inline_class,),
                    {
                        "has_add_permission": lambda inline_self: False,
                        "has_change_permission": lambda inline_self: False,
                        "has_delete_permission": lambda inline_self: False,
                    },
                )
            inline = inline_class(self.model, self.request, form.instance, self.view_kwargs, self.view)
            formset_class = inline.get_formset()
            kwargs = inline.get_formset_kwargs()
            kwargs["prefix"] = f"{form.prefix}-{kwargs['prefix'] or formset_class.get_default_prefix()}"
            kwargs["nested"] = True
            # The container of every row is its own
            kwargs["container_id"] = None
            # The nested rows read the data of the rows, wherever it comes from (POST, data kept by a wizard).
            # The empty row has none: a bound formset would miss its management form
            kwargs.pop("data", None)
            kwargs.pop("files", None)
            if self.is_bound and not empty:
                kwargs["data"] = self.data
                kwargs["files"] = self.files
            formset = formset_class(**kwargs)
            formset.model = inline.inline_model
            nested_formsets.append(formset)
        return nested_formsets

    def get_rows_to_save(self) -> list[BaseForm]:
        """Rows kept by the formset: not deleted"""
        rows = []
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            rows.append(form)
        return rows

    def is_valid(self) -> bool:
        """
        Invalid when the nested rows of a row kept are invalid. Every nested formset is checked, for all the errors at
        once
        """
        valid = super().is_valid()
        for form in self.get_rows_to_save():
            for nested_formset in form.nested:
                valid = nested_formset.is_valid() and valid
        return valid

    def save(self, commit: bool = True) -> list:
        """Saves the rows, then their nested rows"""
        saved = super().save(commit=commit)
        if commit:
            self.save_nested()
        return saved

    def save_nested(self) -> None:
        """Saves the nested rows of the rows saved, after them. Those of a deleted row go with it (cascade)"""
        inline_files_clean = getattr(self.view, "inline_files_clean", None)
        for form in self.get_rows_to_save():
            if form.instance.pk is None:
                continue
            for nested_formset in form.nested:
                if inline_files_clean is not None:
                    inline_files_clean(nested_formset)
                nested_formset.save()

    def get_nested_rules(self) -> dict:
        """Rules of the nested rows of the saved rows"""
        result = {}
        for form in self.initial_forms:
            for nested_formset in form.nested:
                result.update(nested_formset.get_rules())
        return result

    def get_nested_rules_template(self) -> dict:
        """Rules template of the nested rows of the empty row"""
        result = {}
        for nested_formset in self.empty_form.nested:
            result.update(nested_formset.get_rules_template())
        return result


class NestedInlinesFactoryMixin:
    """Inlines inside the rows of an inline: the options and the checks of the factory"""

    #: Inlines of every row. A nested inline cannot have inlines of its own.
    inlines = []
    #: Where the nested rows are drawn: "inline" inside the row, "window" in a window opened from the row.
    #: None is "window" for tabular rows, which have no room for a block, "inline" for stacked rows.
    nested_position = None
    #: Stacked rows: more than one open panel at a time. None is True without nested inlines, False with them.
    accordion_multi = None

    def get_nested_position(self) -> str:
        """Position of the nested rows: the declared one, otherwise the one that fits the style of the rows"""
        if self.nested_position is not None:
            return self.nested_position
        if getattr(self, "style", None) == "tabular":
            return "window"
        return "inline"

    def get_nested_formset_kwargs(self) -> dict:
        """Kwargs of the formset for its nested inlines"""
        nested_position = self.get_nested_position()
        if nested_position not in ("inline", "window"):
            raise ImproperlyConfigured(
                f"{self.__class__.__name__}.nested_position must be 'inline' or 'window', not {nested_position!r}"
            )
        if self.inlines and getattr(self, "style", None) == "tabular" and nested_position == "inline":
            raise ImproperlyConfigured(
                f"{self.__class__.__name__} is tabular: its inlines need nested_position = 'window'"
            )
        for inline_class in self.inlines:
            if getattr(inline_class, "inlines", None):
                raise ImproperlyConfigured(
                    f"{inline_class.__name__} is nested in {self.__class__.__name__}: it cannot have inlines"
                )
        return {
            "nested_inlines": self.inlines,
            "nested_position": nested_position,
            "accordion_multi": self.accordion_multi,
            "view_kwargs": self.kwargs,
            "view": self.view,
        }


class BaseWebixInlineFormSet(InlinePermissionsFormSetMixin, NestedInlinesFormSetMixin, BaseInlineFormSet):
    """Inline formset drawn by Webix"""

    def __init__(self, **kwargs):
        self.parent_model = kwargs.pop("parent_model", None)
        self.request = kwargs.pop("request", None)
        self.container_id = kwargs.pop("container_id", None)
        self.auto_position = kwargs.pop("auto_position", True)
        self.accordion_collapsed = kwargs.pop("accordion_collapsed", False)
        self.sortable_field = kwargs.pop("sortable_field", None)
        self.panel_fields = kwargs.pop("panel_fields", ())
        self.rows_per_page = kwargs.pop("rows_per_page", None)
        self.has_add_permission = kwargs.pop("has_add_permission", None)
        self.has_change_permission = kwargs.pop("has_change_permission", None)
        self.has_delete_permission = kwargs.pop("has_delete_permission", None)
        self.name = kwargs.pop("name", None)
        self.saved_choices_cache = {}
        super().__init__(**kwargs)

    def get_form_kwargs(self, index: int) -> dict:
        _form_kwargs = super().get_form_kwargs(index)
        _form_kwargs.update(
            {
                "parent_model": self.parent_model,
                "request": self.request,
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
        result.update(self.get_nested_rules())
        return result

    def get_rules_template(self) -> dict:
        """Returns the rules template"""

        rules_old = self.form(**{"request": self.request}).get_rules() or {}
        rules_old.pop(self.fk.name, None)  # Remove fk rule
        rules_new = {}
        for key in rules_old:
            rules_new["{}-__prefix__-{}".format(self.prefix, key)] = rules_old[key]
        rules_new.update(self.get_nested_rules_template())
        return rules_new

    def get_name(self) -> str:
        if self.name is not None:
            return self.name
        elif self.model is not None:
            return capfirst(self.model._meta.verbose_name_plural)
        return ""  # pragma: no cover

    def get_rows_count(self) -> int:
        """
        Rows of the inline with data, for the badge of its tab: the saved rows and the new rows with initial data, or,
        on a form sent back with its errors, the saved rows and the new rows filled, without the rows marked for
        deletion
        """
        if not self.is_bound:
            extra_forms = self.total_form_count() - self.initial_form_count()
            return self.initial_form_count() + min(len(self.initial_extra or []), extra_forms)
        count = 0
        for index, form in enumerate(self.forms):
            if "DELETE" in form.fields and form["DELETE"].value():
                continue
            if index < self.initial_form_count() or form.has_changed():
                count += 1
        return count

    @cached_property
    def management_form(self) -> WebixManagementForm:
        """Returns the ManagementForm instance for this FormSet."""

        if self.is_bound:
            form = WebixManagementForm(self.data, auto_id=self.auto_id, prefix=self.prefix)
            # Missing or tampered data: full_clean() of the formset reports it among its errors, as in Django
            form.full_clean()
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


class WebixInlineFormSet(NestedInlinesFactoryMixin, InlineFormSetFactory):
    """Inline of a Webix form: builds its formset for the view"""

    template_name = None
    formset_kwargs = None  # its mutable!!! so not set to {}
    factory_kwargs = None  # its mutable!!! so not set to {}
    form_kwargs = None  # its mutable!!! so not set to []
    initial = None  # its mutable!!! so not set to []

    form_class_name = None
    style = None

    #: Name of the field that keeps the position of a row. When set, the rows can
    #: be dragged into place, the field itself stops being shown, and the drop
    #: rewrites it on every row. Only the tabular inline honours it.
    sortable_field: str | None = None
    #: Fields to move out of the row and into a panel that opens on a button. They
    #: stay inside the form, so they keep being posted while out of sight.
    panel_fields: list[str] | tuple[str, ...] = ()
    #: How many rows to show at a time. Every row is still built and still posted:
    #: this only decides how many are on screen together. None shows them all.
    rows_per_page: int | None = None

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
        form_class = super().get_form_class()
        # The handle and the panel button are declared by get_elements, because the
        # tabular header is built from the same elements: adding them anywhere else
        # would leave the headings shifted against the cells underneath.
        form_class = type(
            self.form_class_name,
            (form_class,),
            {
                "style": self.style,
                "sortable_field": self.sortable_field,
                "panel_fields": self.panel_fields,
            },
        )
        return form_class

    def get_formset_class(self) -> type[BaseWebixInlineFormSet]:
        if hasattr(self, "custom_formset_class"):
            self.formset_class = self.custom_formset_class
        else:
            self.formset_class = BaseWebixInlineFormSet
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
                "sortable_field": self.sortable_field,
                "panel_fields": self.panel_fields,
                "rows_per_page": self.rows_per_page,
                "initial": self.initial,
                "name": getattr(self, "name", None),
                **self.get_nested_formset_kwargs(),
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


class WebixStackedInlineFormSet(WebixInlineFormSet):
    template_name = "django_webix/include/edit_inline/stacked.js"
    style = "stacked"
    form_class_name = "WebixStackedModelForm"


class WebixTabularInlineFormSet(WebixInlineFormSet):
    template_name = "django_webix/include/edit_inline/tabular.js"
    style = "tabular"
    form_class_name = "WebixTabularModelForm"
