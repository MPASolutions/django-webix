import copy
import re
import uuid
from collections.abc import Callable
from datetime import timedelta

from django import forms
from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ImproperlyConfigured, PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, models, router, transaction
from django.db.models import QuerySet
from django.forms.formsets import all_valid
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, QueryDict
from django.shortcuts import get_object_or_404, render
from django.utils import formats, timezone
from django.utils.choices import flatten_choices
from django.utils.datastructures import MultiValueDict
from django.utils.translation import gettext as _, ngettext
from django.views.generic import View
from django_webix.forms.files import get_file_states, get_removed_files, iter_forms
from django_webix.views.generic.base import WebixBaseMixin, WebixPermissionsMixin, WebixTemplateView, WebixUrlMixin
from django_webix.views.generic.create_update import WebixCreateView, WebixUpdateView

# File of a run with kept files that marks its last request for django_webix_wizard_clean_files: it is written again
# only when older than SESSION_COOKIE_AGE / RUN_ACTIVITY_REFRESH, so not every request writes to the storage
RUN_ACTIVITY_FILE = "activity"
RUN_ACTIVITY_REFRESH = 10


class WebixWizardStep:
    """
    One step of a wizard: a form with its model and inlines, opened as a page of its own.

    The wizard creates the steps at every request and passes itself to them: a step reads the records of the
    steps before it from `self.wizard.objects` and the root from `self.wizard.root`.
    """

    id = None  # [a-z0-9_], unique in the wizard: it goes in the url and in the Webix ids
    name = None
    help = None
    model = None
    form_class = None
    inlines = []
    template_name = None
    template_style = None
    label_next = None
    skippable = False  # the user can skip the step: its Skip button, <prefix>wizard_skip() of a page
    skip_button = True  # with skippable, the Skip button next to Next
    label_skip = None
    # steps before this one whose changes ask to check it again: {"step_id": ["field", "inline_prefix"]}, or
    # ["step_id"] for any change of the step
    depends_on = None

    def __init__(self, wizard: "WebixWizardView") -> None:
        """The step reads the wizard of the request: root, records of the steps, session"""
        self.wizard = wizard
        self.done = None

    def has_form(self) -> bool:
        """The step is a form: it is saved and it counts to reach the steps after it"""
        return True

    def get_name(self) -> str:
        """Title of the step in the steps bar"""
        if self.name is not None:
            return self.name
        return self.id

    def get_help(self) -> str | None:
        """Help line under the steps bar"""
        return self.help

    def get_label_next(self) -> str | None:
        """Text of the Next button of the step"""
        return self.label_next

    def get_label_skip(self) -> str:
        """Text of the Skip button of the step"""
        return self.label_skip or _("Skip")

    def get_object(self) -> models.Model | None:
        """Record edited by the step, None to create it: by default the root when the step is on its model"""
        if self.model is not None and self.model == self.wizard.model:
            return self.wizard.root
        return None

    def is_root(self) -> bool:
        """
        The step works on the record of the root: in update its record is the root, in creation it is a step on the
        model of the wizard without a record. A step on the model of the root whose get_object() returns another record
        is written on that record, like a step on another model
        """
        if not self.has_form() or self.model is None or self.model != self.wizard.model:
            return False
        obj = self.wizard.objects.get(self.id)
        if self.wizard.root is None or self.wizard.root.pk is None:
            return obj is None
        return obj is not None and obj.pk == self.wizard.root.pk

    def is_reachable(self) -> bool:
        """
        The user can open the step: by default when no step before it is still to fill (is_to_fill())
        """
        for step in self.wizard.get_steps():
            if step.id == self.id:
                return True
            if step.is_to_fill():
                return False
        return True

    def is_to_fill(self) -> bool:
        """
        The step asks to be filled: a form not done that the user can fill. A read only step, a step the user
        cannot save (a missing permission) and a skipped step never block the steps after them nor Finish
        """
        if not self.has_form() or self.is_readonly() or self.is_skipped() or self.is_done():
            return False
        return self.wizard.has_save_permission(self.wizard.get_step_view_instance(self))

    def is_hidden(self) -> bool:
        """The step is not in the bar and cannot be opened"""
        return False

    def is_skipped(self) -> bool:
        """
        The user skipped the step, with its Skip button or with <prefix>wizard_skip() of a page: it does not block the
        steps after it and Finish neither validates nor writes it. By default the skips live in the session: override
        it to decide from the data of the steps before, which lasts beyond the session
        """
        return self.id in self.wizard.skipped

    def is_done(self) -> bool:
        """
        By default: its data is kept in the session (and it is not read only now), or its record exists with every
        required field of the step filled. The record of a step on the root exists as soon as the first step on the
        root is saved: the required fields tell whether this step was filled too. A step with other rules (optional
        fields, inlines) overrides it.
        """
        # the data kept for a step that became read only, or that the user can no longer save, is not shown nor written
        if self.wizard.get_kept_step(self.id) is not None and self.wizard.has_step_save_permission(self):
            return True
        obj = self.wizard.objects.get(self.id)
        if obj is None or obj.pk is None:
            return False
        if self.done is None:
            self.done = self.wizard.has_required_values(self)
        return self.done

    def is_readonly(self) -> bool:
        """The step is shown with its fields disabled and nothing is saved"""
        return False

    def get_depends_on(self) -> dict:
        """
        Steps before this one whose changes ask to check it again, by id: the names of the fields and inline prefixes
        that count, None when any change counts
        """
        if self.depends_on is None:
            return {}
        if isinstance(self.depends_on, dict):
            return self.depends_on
        return {step_id: None for step_id in self.depends_on}

    def on_dependency_changed(self, step_id: str, fields: list[str]) -> None:
        """
        A step this one depends on changed the fields listed, and this step is already filled: by default it is to
        check until the user confirms it with Next or Finish
        """
        self.wizard.add_to_check(self.id, step_id)

    def get_changed_dependencies(self) -> list[str]:
        """
        Ids of the steps changed since this step was filled, while the user has not confirmed it. A step that Finish
        does not write (read only, skipped, a step the user can no longer save) has nothing to check
        """
        if not self.has_form() or self.is_readonly() or self.is_skipped():
            return []
        changed = self.wizard.to_check.get(self.id, [])
        if len(changed) > 0 and not self.wizard.has_step_save_permission(self):
            return []
        return changed

    def get_initial(self) -> dict:
        """Initial values of the form when the step creates its record"""
        return {}

    def get_form_kwargs(self) -> dict:
        """Extra kwargs for the form of the step"""
        return {}

    def prepare_instance(self, instance: models.Model) -> None:
        """
        Before the validation of the form: set on its record what Model.clean() reads and the form does not have
        (instance.order = self.wizard.root). At Finish of a creation the root is not written yet: self.wizard.root
        is None while the steps on other models are validated
        """
        return None

    def pre_forms_valid(
        self,
        view: WebixCreateView | WebixUpdateView,
        form: forms.BaseForm,
        inlines: list,
    ) -> None:
        """Before the save: link the record to the records of the steps before (form.instance.order = ...)"""
        return None


class WebixWizardTemplateStep(WebixWizardStep):
    """Step without a form: a read only page drawn by content_template_name"""

    content_template_name = None
    template_name = "django_webix/generic/wizard_template.js"

    def has_form(self) -> bool:
        """A page without a form: nothing to save, it never blocks the steps after it"""
        return False

    def get_object(self) -> models.Model | None:
        """No record: the page only shows"""
        return None

    def is_done(self) -> bool:
        """A page without a form is never done: the bar marks only the saved steps"""
        return False

    def get_context_data(self) -> dict:
        """Context of the content template"""
        return {}


class WebixWizardSummaryStep(WebixWizardTemplateStep):
    """Optional last step: the values of the steps before, as labels and readable values"""

    content_template_name = "django_webix/include/wizard_summary.js"

    def get_context_data(self) -> dict:
        """The summary of the steps for the content template"""
        context = super().get_context_data()
        context.update({"summary": self.get_summary()})
        return context

    def get_summary(self) -> list[dict]:
        """One section per form step: name, id of the step, rows of label and value, one table per inline"""
        summary = []
        for step in self.wizard.get_steps():
            if step.has_form() and step.is_skipped():
                summary.append({"id": step.id, "name": step.get_name(), "rows": [], "tables": [], "skipped": True})
                continue
            if not step.has_form() or not step.is_done():
                continue
            view = self.wizard.get_step_view_instance(step)
            if not view.has_view_permission(self.wizard.request, obj=view.object):
                continue
            form = view.get_form()
            rows = []
            for name, field in form.fields.items():
                if isinstance(field.widget, (forms.HiddenInput, forms.PasswordInput)):
                    continue
                rows.append({"label": field.label or name, "value": self.get_summary_value(form, name)})
            tables = []
            for formset in view.construct_inlines():
                tables.append(self.get_summary_table(formset))
            summary.append({"id": step.id, "name": step.get_name(), "rows": rows, "tables": tables})
        return summary

    def get_summary_table(self, formset: forms.BaseFormSet) -> dict:
        """
        Labels and readable values of the rows of an inline that are or will be saved: every row with its values and
        the tables of its nested inlines, titled with its record as text
        """
        excluded = ["id", "DELETE"]
        if getattr(formset, "fk", None) is not None:
            excluded.append(formset.fk.name)
        # a tabular row shows its ordering field as the drag handle, not as a value
        if getattr(formset, "sortable_field", None) and getattr(formset.empty_form, "style", None) == "tabular":
            excluded.append(formset.sortable_field)
        columns = []
        for name, field in formset.empty_form.fields.items():
            if name in excluded:
                continue
            if isinstance(field.widget, (forms.HiddenInput, forms.PasswordInput)):
                continue
            columns.append({"name": name, "label": field.label or name})
        rows = []
        for form in formset.forms:
            if formset.is_bound:
                if not form.is_valid() or form.cleaned_data.get("DELETE"):
                    continue
                if form.instance.pk is None and not form.has_changed():
                    continue
            elif form.instance.pk is None:
                continue
            tables = []
            for nested_formset in getattr(form, "nested", ()):
                tables.append(self.get_summary_table(nested_formset))
            # the record as text titles only the tables of the nested inlines: __str__ can read a relation not set yet
            rows.append(
                {
                    "values": [self.get_summary_value(form, column["name"]) for column in columns],
                    "label": str(form.instance) if tables else "",
                    "tables": tables,
                }
            )
        name = formset.prefix
        if hasattr(formset, "get_name"):
            name = formset.get_name()
        return {"name": name, "columns": columns, "rows": rows}

    def get_summary_value(self, form: forms.BaseForm, name: str) -> str:
        """Readable value of a field: label of a choice, str of a record, Yes or No, localized date and number"""
        field = form.fields[name]
        if isinstance(field, forms.FileField):
            # the file the save leaves: the kept ones, the saved one, none when removed
            effective = get_file_states(form)[name].get_effective()
            if effective is None:
                return ""
            if effective[0] == "kept":
                return ", ".join(kept["name"] for kept in get_file_states(form)[name].kept)
            return str(get_file_states(form)[name].get_saved_name())
        if form.is_bound and form.is_valid():
            value = form.cleaned_data.get(name)
        else:
            value = form[name].value()
        if value is None or value == "" or value == []:
            if isinstance(field, forms.BooleanField) and not isinstance(field, forms.NullBooleanField):
                return _("No")
            return ""
        if isinstance(field, forms.ModelMultipleChoiceField):
            if not isinstance(value, QuerySet):
                value = field.queryset.filter(**{f"{field.to_field_name or 'pk'}__in": value})
            return ", ".join(str(i) for i in value)
        if isinstance(field, forms.ModelChoiceField):
            if not isinstance(value, models.Model):
                value = field.queryset.filter(**{field.to_field_name or "pk": value}).first()
            return "" if value is None else str(value)
        if isinstance(field, (forms.BooleanField, forms.NullBooleanField)):
            if value in (True, "True", "true", "on", "2"):
                return _("Yes")
            return _("No")
        if isinstance(field, forms.ChoiceField):
            choices = dict(flatten_choices(field.choices))
            if isinstance(value, (list, tuple)):
                return ", ".join(str(choices.get(i, i)) for i in value)
            return str(choices.get(value, choices.get(str(value), value)))
        return str(formats.localize(value, use_l10n=True))


class WebixWizardStepViewMixin:
    """
    Behaviour of the create or update view of a step: urls, permissions, save and success url of the wizard.

    `WebixWizardView.get_step_view` puts it in front of `WebixCreateView` or `WebixUpdateView` with the model, the
    form and the inlines of the step.
    """

    wizard = None
    step = None

    enable_button_save_addanother = False

    def get_object(self, queryset: QuerySet | None = None) -> models.Model:
        """
        Record of the step: it comes only from the step, never from the url. A step on the root works on a copy: a
        POST that does not validate leaves its values on the record of the form, and the root must stay as it is in
        the database for is_done() of the steps bar
        """
        obj = self.wizard.objects[self.step.id]
        if obj is not None and self.step.is_root():
            return copy.copy(obj)
        return obj

    def get_queryset(self) -> QuerySet:
        """
        The records of the root are the ones the wizard can open. The records of the other models come only from
        get_object() of the step: none from the request (pk_copy of the create view)
        """
        if self.step.is_root():
            return self.wizard.get_queryset()
        return self.model._default_manager.none()

    def get_container_id(self, request: HttpRequest) -> str:
        """Container of the wizard (and of its admin)"""
        return self.wizard.get_container_id(request)

    def get_overlay_container_id(self, request: HttpRequest) -> str:
        """Overlay container of the wizard (and of its admin)"""
        return self.wizard.get_overlay_container_id(request)

    def get_remove_disabled_buttons(self, request: HttpRequest) -> bool:
        """Disabled buttons hidden or shown as the wizard (and its admin) says"""
        return self.wizard.get_remove_disabled_buttons(request)

    def get_initial(self) -> dict:
        """Initial values of the view, and of the step when it creates its record: never over a saved value"""
        initial = super().get_initial()
        if self.object is None or self.object.pk is None:
            initial.update(self.step.get_initial())
        return initial

    def get_form_kwargs(self) -> dict:
        """Kwargs of the view and of the step"""
        kwargs = super().get_form_kwargs()
        kwargs.update(self.step.get_form_kwargs())
        return kwargs

    def is_step_readonly(self) -> bool:
        """The step on screen cannot be sent: read only, or the user cannot save it"""
        return self.step.is_readonly() or not self.wizard.has_save_permission(view=self)

    def get_form(self, form_class: type | None = None) -> forms.BaseForm:
        """Form of the step on its prepared record, with every field disabled when the step cannot be sent"""
        form = super().get_form(form_class)
        self.step.prepare_instance(form.instance)
        if self.is_step_readonly():
            for field in form.fields.values():
                field.disabled = True
        self.wizard.set_kept_files(self.step, [form])
        return form

    def construct_inlines(self) -> list:
        """Inlines of the step, whose rows know the files kept for the step"""
        inlines = super().construct_inlines()
        self.wizard.set_kept_files(self.step, list(iter_forms(None, inlines)))
        return inlines

    def get_inlines(self) -> list:
        """
        Inlines of the step. When the step cannot be sent they are drawn as the inlines without permissions: rows read
        only, no Add, no delete
        """
        inlines = super().get_inlines()
        if not self.is_step_readonly():
            return inlines
        readonly_inlines = []
        for inline in inlines:
            readonly_inlines.append(
                type(
                    inline.__name__,
                    (inline,),
                    {
                        "has_add_permission": lambda inline_self: False,
                        "has_change_permission": lambda inline_self: False,
                        "has_delete_permission": lambda inline_self: False,
                    },
                )
            )
        return readonly_inlines

    # A step on the root follows the permissions of the wizard (and of its admin), the others the permissions of
    # their model
    def has_view_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        """View permission of the wizard on the root, of the model on the other records"""
        if self.step.is_root():
            return self.wizard.has_view_permission(request, obj=obj)
        return super().has_view_permission(request, obj)

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Nothing is added on a read only step"""
        if self.step.is_readonly():
            return False
        if self.step.is_root():
            return self.wizard.has_add_permission(request)
        return super().has_add_permission(request)

    def has_change_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        """Nothing is changed on a read only step: its POST receives PermissionDenied"""
        if self.step.is_readonly():
            return False
        if self.step.is_root():
            return self.wizard.has_change_permission(request, obj=obj)
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        """Delete removes the root: permission of the wizard on the root"""
        return self.wizard.has_delete_permission(request, obj=self.wizard.root)

    def get_url_create(self) -> str | None:
        """The step saves on the url of the wizard"""
        return self.wizard.get_step_url(self.step.id)

    def get_url_update(self, obj: models.Model | None = None) -> str | None:
        """The step saves and reloads on the url of the wizard"""
        return self.wizard.get_step_url(self.step.id)

    def get_url_list(self) -> str | None:
        """List of the roots"""
        return self.wizard.get_url_list()

    def get_url_delete(self, obj: models.Model | None = None) -> str | None:
        """Delete removes the whole wizard: only on the first step with a form on the root"""
        if self.wizard.get_step_delete() is not self.step:
            return None
        return self.wizard.get_url_delete(obj=self.wizard.root)

    def get_view_prefix(self) -> str:
        """Same prefix on every step, so the steps bar and its functions keep their ids"""
        return self.wizard.get_view_prefix()

    def get_success_url(self, next_step: str | None = None) -> str | None:
        """After the save: the end of the wizard, the step chosen by _step_next, the list or the same step"""
        step_next = self.request.POST.get("_step_next")
        if step_next == "_finish":
            return self.wizard.get_success_url()
        if step_next and self.wizard.get_step(step_next) is not None:
            return self.wizard.get_step_url(self.wizard.get_step_forward(step_next))
        if next_step is None and self.request.GET.get("_gotolist") is not None:
            return super().get_success_url(next_step=next_step)
        return self.wizard.get_step_url(self.step.id)

    def pre_forms_valid(self, form: forms.BaseForm | None = None, inlines: list | None = None, **kwargs) -> None:
        """The step links its record to the records of the steps before"""
        super().pre_forms_valid(form=form, inlines=inlines, **kwargs)
        self.step.pre_forms_valid(self, form, inlines)
        # the storage is not part of the transaction: the files saved by Finish are removed if it rolls back
        self.wizard.new_files += self.get_new_files(form, inlines)

    def post_forms_valid(self, form: forms.BaseForm | None = None, inlines: list | None = None, **kwargs) -> None:
        """
        The saved record is the record of the step, and the root when the step creates it: the first step on the root,
        not the first step of the bar, which can be a page without a form
        """
        super().post_forms_valid(form=form, inlines=inlines, **kwargs)
        # is_root() reads the record of the step: it is asked before the saved record replaces it
        if self.wizard.root is None and self.step.is_root():
            self.wizard.root = self.object
        self.wizard.objects[self.step.id] = self.object
        # saving at the end the changes are measured when the step is kept, not when Finish writes it
        if self.wizard.save_each_step:
            self.wizard.notify_dependents(self.step, self.get_changed_fields(form, inlines))

    def get_changed_fields(self, form: forms.BaseForm, inlines: list) -> list[str]:
        """
        Fields of the form and prefixes of the inlines changed by the user. Saving at the end a step kept before is
        compared with its kept data, field by field with the rule of Django (Field.has_changed); otherwise with its
        record, as changed_data does
        """
        kept_step = self.wizard.get_kept_step(self.step.id)
        states = get_file_states(form)
        if kept_step is None:
            # a file field changes when the file the save leaves differs from the saved one
            fields = [name for name in form.changed_data if name not in states]
            fields.extend(name for name, state in states.items() if state.has_changed())
            for formset in inlines:
                if formset.has_changed() or any(self.has_changed_files(row) for row in formset.forms):
                    fields.append(formset.prefix)
            return fields
        kept = QueryDict("", mutable=True)
        for key, values in kept_step["data"].items():
            kept.setlist(key, values)
        fields = []
        for name, field in form.fields.items():
            # a file field changes when the file the save leaves differs from the one kept before
            if name in states:
                if states[name].has_changed(states[name].get_kept_state(kept_step)):
                    fields.append(name)
                continue
            sent = field.widget.value_from_datadict(kept, MultiValueDict(), form.add_prefix(name))
            # the kept value as the form cleans it: a value no longer valid is compared as it was sent
            try:
                value = field.clean(sent)
            except ValidationError:
                value = sent
            if field.has_changed(value, form[name].data):
                fields.append(name)
        for formset in inlines:
            changed = self.has_changed_rows(formset, kept)
            if changed or any(self.has_changed_files(row, kept_step) for row in formset.forms):
                fields.append(formset.prefix)
        return fields

    def has_changed_rows(self, formset: forms.BaseFormSet, kept: QueryDict) -> bool:
        """
        The data of the rows of an inline differs from the kept data. The files and their delete toggles are compared
        by their state, not here; a new row left empty, which would not be saved, is not a change
        """
        excluded = [formset.management_form.add_prefix(name) for name in formset.management_form.fields]
        for row in iter_forms(None, [formset]):
            for state in get_file_states(row).values():
                excluded += [state.html_name, f"{state.html_name}_clean"]
        sent = self.get_prefix_data(self.request.POST, formset.prefix)
        before = self.get_prefix_data(kept, formset.prefix)
        for key in excluded:
            sent.pop(key, None)
            before.pop(key, None)
        for row in formset.forms:
            row_sent = self.get_prefix_data(sent, row.prefix)
            row_before = self.get_prefix_data(before, row.prefix)
            for key in row_sent:
                sent.pop(key)
            for key in row_before:
                before.pop(key)
            if row_sent == row_before:
                continue
            if row.instance.pk is None and not row.has_changed() and len(row_before) == 0:
                continue
            return True
        # what is not of a row (the empty row of the page) and the rows kept that the page no longer sends
        return sent != before

    def get_prefix_data(self, data: QueryDict | dict, prefix: str) -> dict:
        """Values of the data whose keys start with the prefix of an inline or of a row"""
        values = {}
        for key, key_values in data.lists() if isinstance(data, QueryDict) else data.items():
            if key.startswith(f"{prefix}-"):
                values[key] = key_values
        return values

    def is_confirm(self) -> bool:
        """The user moves on with Next or Finish: the only moves that confirm a step to check, Back does not"""
        return self.request.POST.get("_step_forward") is not None or self.request.POST.get("_step_next") == "_finish"

    def get_new_files(self, form: forms.BaseForm, inlines: list) -> list[tuple]:
        """File fields of the record and of the inline rows that receive a file not saved yet"""
        new_files = []
        for instance in self.wizard.get_instances(form, inlines):
            for field in instance._meta.fields:
                if not isinstance(field, models.FileField):
                    continue
                field_file = getattr(instance, field.name)
                if field_file and not field_file._committed:
                    new_files.append((instance, field.name))
        return new_files

    def forms_invalid(self, form: forms.BaseForm, inlines: list, **kwargs) -> HttpResponse:
        """The server refused the values sent: the page marks them as changed, so the next click sends them again"""
        if not self.wizard.showing_kept:
            self.wizard.refused = True
        return super().forms_invalid(form, inlines, **kwargs)

    def has_changed(self, form: forms.BaseForm, inlines: list) -> bool:
        """The user changed the form or one of its inlines, a saved file removed included"""
        # the file fields change by their state, the other fields as Django says
        states = get_file_states(form)
        if any(name not in states for name in form.changed_data) or self.has_changed_files(form):
            return True
        for formset in inlines:
            if formset.has_changed():
                return True
            for inline_form in formset.forms:
                if self.has_changed_files(inline_form):
                    return True
        return False

    def has_changed_files(self, form: forms.BaseForm, kept_step: dict | None = None) -> bool:
        """
        A file field of the form, or of a nested row of it, leaves another file than its record, or than the step kept
        before: changed_data does not see a file removed. A new row left empty, which would not be saved, changes
        nothing with the delete toggle of its default file
        """
        if form.instance.pk is not None or form.has_changed():
            for state in get_file_states(form).values():
                before = state.get_kept_state(kept_step) if kept_step is not None else None
                if state.has_changed(before):
                    return True
        for nested_formset in getattr(form, "nested", []):
            for nested_form in nested_formset.forms:
                if self.has_changed_files(nested_form, kept_step):
                    return True
        return False

    def forms_valid(self, form: forms.BaseForm, inlines: list, **kwargs) -> HttpResponse:
        """
        Valid step: kept in the session when the wizard saves at the end, saved only if changed otherwise.
        The data kept in the session is shown again, never saved, when the step is only opened.
        """
        if self.wizard.add_missing_file_errors(self.step, form, inlines):
            return self.forms_invalid(form=form, inlines=inlines, **kwargs)
        if self.wizard.showing_kept:
            return self.render_to_response(self.get_context_data(form=form, inlines=inlines))
        if not self.wizard.save_each_step:
            # the warnings are shown when the step is validated by Next, as the save of the generic views does
            if self.request.POST.get("warnings_enabled"):
                warnings = self.get_warnings(form, inlines, **kwargs)
                if len(warnings) > 0:
                    return render(
                        self.request,
                        self.template_warnings_name,
                        {
                            "warnings": self.prepare_warnings(form, inlines, warnings),
                            "form": form,
                            "inlines": inlines,
                        },
                    )
            # the changes are measured on the data kept before, which keep_step replaces
            changed = self.get_changed_fields(form, inlines)
            self.wizard.keep_step(self.step, self.request, form, inlines)
            self.wizard.unskip_step(self.step.id)
            self.wizard.notify_dependents(self.step, changed)
            if self.is_confirm():
                self.wizard.confirm_step(self.step.id)
            if self.request.POST.get("_step_next") == "_finish":
                return self.wizard.save_steps()
            return HttpResponseRedirect(self.get_success_url())
        # Next on a step not changed by the user: nothing to write, the step is still validated
        if self.object is not None and self.object.pk is not None and not self.has_changed(form, inlines):
            response = HttpResponseRedirect(self.get_success_url())
        else:
            response = super().forms_valid(form, inlines, **kwargs)
        # the warnings and the errors of the save answer with the page of the step: only a saved step is unskipped
        if isinstance(response, HttpResponseRedirect):
            self.wizard.unskip_step(self.step.id)
            if self.is_confirm():
                self.wizard.confirm_step(self.step.id)
        # Finish: the step is saved as Next does, then the work on all the steps. The warnings and the errors of the
        # save answer with the page of the step
        if self.request.POST.get("_step_next") == "_finish" and isinstance(response, HttpResponseRedirect):
            return self.wizard.finish_saved_steps({self.step.id: (form, inlines)})
        return response

    def get_context_data(self, **kwargs) -> dict:
        """Steps bar and buttons of the wizard, and the context the wizard (or its admin) adds to every step"""
        context = super().get_context_data(**kwargs)
        wizard = self.wizard.get_context_data_wizard()
        # a step the user cannot save is only navigated: its POST would receive PermissionDenied. Its save buttons
        # say which permission is missing: the one of the wizard on the root, or the one of the step on its record. A
        # step read only by its rule misses no permission
        if not self.wizard.has_save_permission(view=self):
            wizard["step"]["readonly"] = True
            if not self.wizard.has_post_permission():
                wizard["info_no_save_permission"] = wizard["info_no_post_permission"]
            elif self.step.is_readonly():
                wizard["info_no_save_permission"] = [_("This step is read only")]
            elif self.object is None or self.object.pk is None:
                wizard["info_no_save_permission"] = self.get_info_no_add_permission(False, self.request)
            else:
                wizard["info_no_save_permission"] = self.get_info_no_change_permission(
                    False, self.request, obj=self.object
                )
        # where Save goes: the page records it in the address bar, the answer of the save does not say it
        wizard["url_gotolist"] = super().get_success_url()
        context.update({"webix_wizard": wizard})
        context.update(self.wizard.get_step_extra_context(view=self))
        return context


class WebixWizardTemplateStepView(WebixTemplateView):
    """Page of a step without a form: Finish on it saves the kept steps or goes where the wizard ends"""

    content_type = "application/javascript"
    wizard = None
    step = None

    def get_template_names(self) -> list[str]:
        """Template of the page of the step"""
        return [self.step.template_name]

    def get_container_id(self, request: HttpRequest) -> str:
        """Container of the wizard (and of its admin)"""
        return self.wizard.get_container_id(request)

    def get_overlay_container_id(self, request: HttpRequest) -> str:
        """Overlay container of the wizard (and of its admin)"""
        return self.wizard.get_overlay_container_id(request)

    def get_context_data(self, **kwargs) -> dict:
        """Context of the step, steps bar and the values the title bar reads"""
        context = super().get_context_data(**kwargs)
        context.update(self.step.get_context_data())
        url_step = self.wizard.get_step_url(self.step.id)
        context.update(
            {
                "webix_wizard": self.wizard.get_context_data_wizard(),
                "content_template_name": self.step.content_template_name,
                "model": self.wizard.model,
                "object": self.wizard.root,
                "url_list": self.wizard.get_url_list(),
                "view_prefix": self.wizard.get_view_prefix(),
                # the reload of the title bar, as on the steps with a form
                "is_enable_button_reload": True,
                "url_create": url_step,
                "url_update": url_step,
            }
        )
        context.update(self.wizard.get_step_extra_context(view=self))
        return context


class WebixWizardView(WebixBaseMixin, WebixPermissionsMixin, WebixUrlMixin, View):
    """
    Steps of forms in sequence: each request opens one step, as a create or update page of its model.

    The url is the one of the root, the record of the first step on its model: `create` before it exists,
    `<pk>/update` after.
    `?_step=<id>` chooses the step, `_step_next` in the POST the step to open after the save.
    By default (`save_each_step = False`) the steps are kept in the session and written together by Finish, so nothing
    is written until every step is filled; with `save_each_step = True` every Next saves its step.
    """

    model = None
    steps = []
    save_each_step = False
    label_finish = None
    label_save = None
    step_label = "number_name"  # what the steps bar shows of a step: "number_name", "number" or "name"
    success_url = None
    file_storage = default_storage

    # methods of the wizard that the views of the steps on the root call: the admin puts its own on the wizard
    root_step_hooks = [
        "get_failure_add_related_objects",
        "get_failure_change_related_objects",
        "get_failure_delete_related_objects",
        "get_failure_view_related_objects",
        "get_info_no_add_permission",
        "get_info_no_change_permission",
        "get_info_no_delete_permission",
        "get_info_no_view_permission",
        "get_layers",
    ]

    def get_queryset(self) -> QuerySet:
        """Roots the user can open: the projects filter it as the list does"""
        return self.model._default_manager.all()

    def get_steps(self) -> list[WebixWizardStep]:
        """Visible steps of this request, in order: one instance per class of steps"""
        return self.wizard_steps

    def get_step(self, step_id: str) -> WebixWizardStep | None:
        """Step by id among the visible steps"""
        for step in self.wizard_steps:
            if step.id == step_id:
                return step
        return None

    def get_step_initial(self) -> str:
        """Step opened without _step: by default the first reachable step not done, else the summary or the last one"""
        for step in self.wizard_steps:
            if step.is_to_fill() and step.is_reachable():
                return step.id
        for step in self.wizard_steps:
            if isinstance(step, WebixWizardSummaryStep):
                return step.id
        return self.wizard_steps[-1].id

    def get_step_delete(self) -> WebixWizardStep | None:
        """Step with the Delete button of the root: the first step with a form on the root"""
        for step in self.wizard_steps:
            if step.has_form() and step.is_root():
                return step
        return None

    def has_post_permission(self) -> bool:
        """
        The user can send the run: the add permission on a new root, the change permission on a saved root, as the
        wizard checks on every POST (a step, Finish)
        """
        if self.root is None:
            return self.has_add_permission(request=self.request)
        return self.has_change_permission(request=self.request, obj=self.root)

    def has_save_permission(self, view: WebixCreateView | WebixUpdateView) -> bool:
        """
        The user can send the step on screen: the permissions the wizard checks on every POST, then the add or change
        permission the view of the step checks on its record (False on a read only step)
        """
        if not self.has_post_permission():
            return False
        if view.object is None or view.object.pk is None:
            return view.has_add_permission(request=self.request)
        return view.has_change_permission(request=self.request, obj=view.object)

    def has_step_save_permission(self, step: WebixWizardStep) -> bool:
        """
        The user can save the step on its record as it is in the database (False on a read only step). A kept step he
        can no longer save (a permission lost after Next) is shown from the database and Finish does not write it, as
        a read only step
        """
        if step.is_readonly():
            return False
        # asked for every kept step whenever the bar is drawn: once per record of the step and root
        obj = self.objects.get(step.id)
        root = self.root.pk if self.root is not None else None
        key = (step.id, obj.pk if obj is not None else None, root)
        if key not in self.step_save_permissions:
            view = self.get_step_view(step)()
            view.setup(self.request, **self.kwargs)
            view.object = view.get_object()
            self.step_save_permissions[key] = self.has_save_permission(view)
        return self.step_save_permissions[key]

    def get_notice(self) -> str | None:
        """
        Notice shown by the page of the step: the errors of post_finish_valid when no form can show them, or why the
        server opened this step instead of the one asked
        """
        if self.finish_error is not None:
            return self.finish_error
        if self.request.GET.get("_notice") == "discarded":
            names = []
            for step_id in self.request.GET.get("_discarded", "").split(","):
                step = self.get_step(step_id)
                if step is not None:
                    names.append(str(step.get_name()))
            # ids of steps no longer there name nothing
            if len(names) == 0:
                return None
            notice = _("These steps can no longer be saved and their kept values were discarded: %(steps)s")
            return notice % {"steps": ", ".join(names)}
        notices = {
            "unavailable": _("This step is not available yet"),
            "changed": _("This wizard was changed in another tab: the step shows the values kept there"),
        }
        return notices.get(self.request.GET.get("_notice"))

    def get_step_url(self, step_id: str) -> str:
        """Url of the wizard on a step: update of the root with ?_step=, create before the root exists"""
        if self.root is not None and self.root.pk is not None:
            url = self.get_url_update(obj=self.root)
        else:
            url = self.get_url_create()
        if url is None:
            raise ImproperlyConfigured("The wizard needs the urls of create and update of its model")
        url += "&" if "?" in url else "?"
        url += f"_step={step_id}"
        if not self.save_each_step:
            url += f"&_run={self.run}"
        return url

    def get_success_url(self) -> str:
        """Where Finish goes: by default the list, as Save"""
        if self.success_url is not None:
            return self.success_url
        url = self.get_url_list()
        if url is None:
            return self.get_step_url(self.wizard_steps[-1].id)
        return url + ("&" if "?" in url else "?") + "full_state"

    def get_step_label(self) -> str:
        """What the steps bar shows of each step: its number and name, only the number or only the name"""
        if self.step_label in ["number_name", "number", "name"]:
            return self.step_label
        raise ImproperlyConfigured("The step_label of the wizard can only be 'number_name', 'number' or 'name'")

    def get_view_prefix(self) -> str:
        """Prefix of the Webix ids and of the JS functions of the wizard"""
        return f"{self.model._meta.app_label}_{self.model._meta.model_name}_wizard_"

    def get_step_view(self, step: WebixWizardStep) -> type:
        """Create or update view of the step, built with type() from the generic views"""
        if not step.has_form():
            return type(
                f"{step.__class__.__name__}View",
                (WebixWizardTemplateStepView,),
                {"wizard": self, "step": step, "model": self.model},
            )
        obj = self.objects.get(step.id)
        base = WebixCreateView if obj is None or obj.pk is None else WebixUpdateView
        attrs = {
            "wizard": self,
            "step": step,
            "model": step.model,
            "form_class": step.form_class,
            "inlines": step.inlines,
            "template_style": step.template_style,
            "check_permissions": self.check_permissions,
        }
        if step.template_name is not None:
            attrs["template_name"] = step.template_name
        if step.is_root():
            # the steps on the root use the hooks of the wizard, which in the admin are the ones of the admin
            for name in self.root_step_hooks:
                attrs[name] = self.get_root_step_hook(name)
            if hasattr(self, "qxs_layers"):
                attrs["qxs_layers"] = self.qxs_layers
        return type(f"{step.__class__.__name__}View", (WebixWizardStepViewMixin, base), attrs)

    def has_required_values(self, step: WebixWizardStep) -> bool:
        """The record of the step has a value in every required field of the form of the step"""
        view = self.get_step_view(step)()
        view.setup(self.request, **self.kwargs)
        view.object = self.objects[step.id]
        kwargs = view.get_form_kwargs()
        # the record as it is in the database, never the data of the request
        kwargs.pop("data", None)
        kwargs.pop("files", None)
        kwargs.pop("initial", None)
        form = view.get_form_class()(**kwargs)
        for name, field in form.fields.items():
            if not field.required or field.disabled:
                continue
            # Django accepts every value of a NullBooleanField, and a required BooleanField only when it is True
            if isinstance(field, forms.NullBooleanField):
                continue
            if isinstance(field, forms.BooleanField):
                if not field.to_python(form[name].value()):
                    return False
            elif form[name].value() in field.empty_values:
                return False
        return True

    def get_root_step_hook(self, name: str) -> Callable:
        """Method for the view of a step on the root that calls the same method of the wizard"""
        wizard_method = getattr(self, name)

        def hook(view: WebixCreateView | WebixUpdateView, *args, **kwargs) -> object:
            """The method of the wizard, called for the view of the step"""
            return wizard_method(*args, **kwargs)

        return hook

    def get_step_extra_context(self, view: WebixCreateView | WebixUpdateView) -> dict:
        """Context added to the page of every step: the admin adds its extra context here"""
        return {}

    def get_step_view_instance(self, step: WebixWizardStep) -> WebixCreateView | WebixUpdateView:
        """View of a step with a form ready to build its form, on the kept data when there is any"""
        view = self.get_step_view(step)()
        view.setup(self.get_step_request(step, self.request), **self.kwargs)
        view.object = view.get_object()
        return view

    # ########## Save at the end ##########

    def get_session_key(self) -> str:
        """Key of this run in the session: class and model of the wizard (every admin wizard has the same class), id
        of the run"""
        model = f"{self.model._meta.app_label}.{self.model._meta.model_name}"
        return f"{self.__class__.__module__}.{self.__class__.__qualname__}.{model}:{self.run}"

    def get_skipped_key(self) -> str | None:
        """
        Key of the skipped steps and of the steps to check in the session: the run saving at the end, the root saving
        at every step (none before the root exists: a skip there lasts for its request)
        """
        if not self.save_each_step:
            return self.get_session_key()
        if self.root is None or self.root.pk is None:
            return None
        model = f"{self.model._meta.app_label}.{self.model._meta.model_name}"
        return f"{self.__class__.__module__}.{self.__class__.__qualname__}.{model}:{self.root.pk}"

    def get_skippable_ids(self) -> list[str]:
        """Ids of the steps the user can skip: the steps with a form that declare skippable"""
        ids = []
        for step_class in self.steps:
            if step_class.skippable and not issubclass(step_class, WebixWizardTemplateStep):
                ids.append(step_class.id)
        return ids

    def get_kept_skipped(self, request: HttpRequest) -> list[str]:
        """Steps skipped by the user, as the session keeps them: a step no longer skippable is asked again"""
        key = self.get_skipped_key()
        if key is None:
            return []
        ids = self.get_skippable_ids()
        skipped = []
        for step_id in request.session.get("django_webix_wizard_skipped", {}).get(key, []):
            if step_id in ids:
                skipped.append(step_id)
        return skipped

    def read_skipped(self, request: HttpRequest) -> list[str]:
        """
        Steps skipped by the user: the ones of the session, changed by _skip and _unskip of a POST (ids separated by
        commas). Only the steps with a form that declare skippable can be skipped: a POST cannot pass over the others
        """
        skipped = self.get_kept_skipped(request)
        if request.method != "POST":
            return skipped
        ids = self.get_skippable_ids()
        for step_id in request.POST.get("_skip", "").split(","):
            if step_id in ids and step_id not in skipped:
                skipped.append(step_id)
        for step_id in request.POST.get("_unskip", "").split(","):
            if step_id in skipped:
                skipped.remove(step_id)
        return skipped

    def unskip_step(self, step_id: str) -> None:
        """A skipped step that the user filled is asked again"""
        if step_id in self.skipped:
            self.skipped.remove(step_id)

    def keep_skipped(self, request: HttpRequest) -> None:
        """The skipped steps in the session, under the key of the run or of the root saved by this request"""
        key = self.get_skipped_key()
        if key is None:
            return
        sessions = request.session.setdefault("django_webix_wizard_skipped", {})
        if sessions.get(key, []) == self.skipped:
            return
        if len(self.skipped) > 0:
            sessions[key] = self.skipped
        else:
            sessions.pop(key, None)
        request.session.modified = True

    def get_kept_to_check(self, request: HttpRequest) -> dict:
        """Steps to check as the session keeps them: by id of the step, the ids of the steps that changed"""
        key = self.get_skipped_key()
        if key is None:
            return {}
        return copy.deepcopy(request.session.get("django_webix_wizard_to_check", {}).get(key, {}))

    def add_to_check(self, step_id: str, changed_step_id: str) -> None:
        """The step is to check because the step changed_step_id changed"""
        changed = self.to_check.setdefault(step_id, [])
        if changed_step_id not in changed:
            changed.append(changed_step_id)

    def confirm_step(self, step_id: str) -> None:
        """The user confirmed the step with Next or Finish: it is no longer to check"""
        self.to_check.pop(step_id, None)

    def notify_dependents(self, step: WebixWizardStep, fields: list[str]) -> None:
        """
        The step was kept or saved with the fields listed changed: on_dependency_changed() of every visible step that
        depends on them and is already filled. A step skipped or read only is not asked: Finish does not write it
        """
        if len(fields) == 0:
            return
        for dependent in self.wizard_steps:
            depends_on = dependent.get_depends_on()
            if step.id not in depends_on:
                continue
            changed = fields
            if depends_on[step.id] is not None:
                changed = [name for name in fields if name in depends_on[step.id]]
            if len(changed) == 0:
                continue
            if (
                not dependent.has_form()
                or dependent.is_readonly()
                or dependent.is_skipped()
                or not dependent.is_done()
            ):
                continue
            dependent.on_dependency_changed(step.id, changed)

    def keep_to_check(self, request: HttpRequest) -> None:
        """The steps to check in the session, under the key of the skipped steps"""
        key = self.get_skipped_key()
        if key is None:
            return
        sessions = request.session.setdefault("django_webix_wizard_to_check", {})
        if sessions.get(key, {}) == self.to_check:
            return
        if len(self.to_check) > 0:
            sessions[key] = self.to_check
        else:
            sessions.pop(key, None)
        request.session.modified = True

    def get_step_to_check(self) -> WebixWizardStep | None:
        """The first step changed by a step before it and not confirmed: Finish opens it instead of writing"""
        for step in self.wizard_steps:
            if len(step.get_changed_dependencies()) > 0:
                return step
        return None

    def get_step_forward(self, step_id: str) -> str:
        """
        Step opened after a POST that moves forward (_step_forward): a skipped step leaves its place to the first step
        after it that is not skipped, or the last step
        """
        step = self.get_step(step_id)
        if self.request.POST.get("_step_forward") is None or step is None or not step.is_skipped():
            return step_id
        index = self.wizard_steps.index(step)
        for following in self.wizard_steps[index + 1 :]:
            if not following.is_skipped():
                return following.id
        return self.wizard_steps[-1].id

    def get_kept(self) -> dict:
        """Steps kept in the session by this run of the wizard"""
        return self.request.session.get("django_webix_wizard", {}).get(self.get_session_key(), {})

    def get_version(self) -> int:
        """Number of the steps kept by this run: the page sends it back, so a page older than the last kept step is
        refused"""
        return self.request.session.get("django_webix_wizard_version", {}).get(self.get_session_key(), 0)

    def is_old_page(self, request: HttpRequest) -> bool:
        """
        The POST comes from a page of the run opened before another tab kept a step of the same run: saving it would
        overwrite what the other tab kept. A POST without the version (not sent by a page of the wizard), or of a run
        no longer in the session, is accepted: the steps it needs are not there and the wizard says so
        """
        if self.save_each_step or request.method != "POST":
            return False
        # a run no longer in the session (Finish done in another tab, a new login) has nothing to overwrite
        if self.get_session_key() not in request.session.get("django_webix_wizard_version", {}):
            return False
        version = request.POST.get("_version")
        return version is not None and version != str(self.get_version())

    def refresh_run_activity(self) -> None:
        """
        A run with kept files marks its last request in its folder of the storage: a session that slides with every
        request outlives the newest kept file, and django_webix_wizard_clean_files must not delete a run still in use.
        A storage without the time of its files (NotImplementedError) is not refreshed
        """
        has_files = False
        for kept_step in self.get_kept().values():
            if kept_step["files"]:
                has_files = True
        if not has_files:
            return
        path = f"django_webix_wizard/{self.run}/{RUN_ACTIVITY_FILE}"
        limit = timezone.now() - timedelta(seconds=settings.SESSION_COOKIE_AGE // RUN_ACTIVITY_REFRESH)
        try:
            exists = self.file_storage.exists(path)
            if exists and self.file_storage.get_modified_time(path) > limit:
                return
        except NotImplementedError:
            # a storage that cannot tell the time of a file is not refreshed: the command measures the newest file
            return
        if exists:
            self.file_storage.delete(path)
        self.file_storage.save(path, ContentFile(b""))

    def get_kept_step(self, step_id: str) -> dict | None:
        """Data and files kept for a step, None when the step is not kept"""
        if self.save_each_step:
            return None
        return self.get_kept().get(step_id)

    def keep_step(
        self,
        step: WebixWizardStep,
        request: HttpRequest,
        form: forms.BaseForm,
        inlines: list,
    ) -> None:
        """
        Keeps the POST of a valid step in the session and its files in the storage of the wizard. The file fields are
        kept as their state says (FileState), never as sent: a file chosen replaces the kept ones, the delete toggle
        is kept only where it removes a file, and a kept file removed stays aside until Finish, so releasing the
        toggle gives it back
        """
        kept_step = self.get_kept_step(step.id) or {"files": {}}
        states = {}
        for bound_form in iter_forms(form, inlines):
            for state in get_file_states(bound_form).values():
                states[state.html_name] = state
        data = {}
        for key, values in request.POST.lists():
            if key in ("csrfmiddlewaretoken", "_step", "_step_next", "_run", "_version", "warnings_enabled"):
                continue
            if key in states or (key.endswith("_clean") and key[: -len("_clean")] in states):
                continue
            data[key] = values
        kept_files = dict(kept_step["files"])
        # the kept files read again by this request are closed before they are deleted
        self.close_opened_files()
        for html_name, state in states.items():
            if state.empties():
                data[f"{html_name}_clean"] = ["1"]
            if len(state.chosen) == 0:
                continue
            for old in kept_files.get(html_name, []):
                self.file_storage.delete(old["path"])
            kept_files[html_name] = []
            for file in state.chosen:
                path = self.file_storage.save(f"django_webix_wizard/{self.run}/{uuid.uuid4().hex}", file)
                kept_files[html_name].append(
                    {"path": path, "name": file.name, "content_type": file.content_type, "size": file.size}
                )
        sessions = request.session.setdefault("django_webix_wizard", {})
        sessions.setdefault(self.get_session_key(), {})[step.id] = {"data": data, "files": kept_files}
        versions = request.session.setdefault("django_webix_wizard_version", {})
        versions[self.get_session_key()] = self.get_version() + 1
        request.session.modified = True

    def get_kept_files(self, step: WebixWizardStep) -> MultiValueDict:
        """Files of a kept step read again from the storage, as if the user had just uploaded them"""
        files = MultiValueDict()
        self.missing_files[step.id] = []
        for name, kept_files in self.get_kept_step(step.id)["files"].items():
            for kept_file in kept_files:
                if not self.file_storage.exists(kept_file["path"]):
                    self.missing_files[step.id].append(name)
                    continue
                file = self.file_storage.open(kept_file["path"])
                self.opened_files.append(file)
                uploaded = UploadedFile(
                    file=file,
                    name=kept_file["name"],
                    content_type=kept_file["content_type"],
                    size=kept_file["size"],
                )
                # the state of the field tells a kept file from a file chosen now
                uploaded.dw_kept = kept_file
                files.appendlist(name, uploaded)
        return files

    def get_step_files(self, step: WebixWizardStep, request: HttpRequest) -> MultiValueDict:
        """
        The files the form of a kept step is bound to: the kept files, replaced on their field by the files of the
        request. It only lets the form validate and save them: which file the save leaves is said by the state of the
        field (FileState), which reads the kept files from the session
        """
        files = self.get_kept_files(step)
        for name, uploaded in request.FILES.lists():
            files.setlist(name, uploaded)
        return files

    def set_kept_files(self, step: WebixWizardStep, step_forms: list[forms.BaseForm]) -> None:
        """
        The files kept for the step, from the session, given to its form and its rows (form.kept_files): a step that
        became read only, or that the user can no longer save, is shown from the database
        """
        kept_step = self.get_kept_step(step.id)
        if kept_step is None or not self.has_step_save_permission(step):
            return
        for step_form in step_forms:
            step_form.kept_files = kept_step["files"]

    def get_step_request(self, step: WebixWizardStep, request: HttpRequest) -> HttpRequest:
        """
        The request itself, or a POST copy carrying the kept data and files of the step (as SEND_INITIAL_DATA does). A
        step that became read only, or that the user can no longer save, is shown from the database
        """
        kept_step = self.get_kept_step(step.id)
        if kept_step is None or not step.has_form() or not self.has_step_save_permission(step):
            return request
        step_request = copy.copy(request)
        post = QueryDict("", mutable=True)
        for key, values in kept_step["data"].items():
            post.setlist(key, values)
        post["_step"] = step.id
        step_request.method = "POST"
        step_request.POST = post
        step_request._files = self.get_kept_files(step)
        return step_request

    def get_step_missing(self) -> WebixWizardStep | None:
        """The first step that Finish still needs (is_to_fill())"""
        for step in self.wizard_steps:
            if step.is_to_fill():
                return step
        return None

    def save_steps(self) -> HttpResponse:
        """
        Finish: every kept step is validated again on its kept data, then all of them are written in one transaction.
        While a step does not validate nothing is written and the first step with errors opens with them
        """
        # the values a step can no longer write are never lost in silence: Finish stops once and says so
        discarded = self.discard_kept_steps()
        if len(discarded) > 0:
            to_check = self.get_step_to_check()
            step = to_check if to_check is not None else discarded[0]
            ids = ",".join(discarded_step.id for discarded_step in discarded)
            return HttpResponseRedirect(self.get_step_url(step.id) + f"&_notice=discarded&_discarded={ids}")
        missing = self.get_step_missing()
        if missing is not None:
            return HttpResponseRedirect(self.get_step_url(missing.id) + "&_notice=unavailable")
        to_check = self.get_step_to_check()
        if to_check is not None:
            return HttpResponseRedirect(self.get_step_url(to_check.id))
        kept = self.get_kept()
        # the steps on the root fill one record: a copy, so the root of the wizard keeps the values of the database
        root = copy.copy(self.root) if self.root is not None else self.model()
        steps_forms = []
        for step in self.wizard_steps:
            if step.has_form() and step.id in kept and not step.is_skipped() and self.has_step_save_permission(step):
                steps_forms.append(self.get_step_forms(step, root))
        root_forms = [step_forms for step_forms in steps_forms if step_forms[0].is_root()]
        # a creation needs its root: the steps on the root cannot be all skipped
        if (self.root is None or self.root.pk is None) and len(root_forms) == 0:
            for step in self.wizard_steps:
                if step.has_form() and step.is_root():
                    return HttpResponseRedirect(self.get_step_url(step.id) + "&_notice=unavailable")
        self.validate_root(root_forms)
        invalid = []
        for step_forms in steps_forms:
            if not step_forms[2].is_valid() or not all_valid(step_forms[3]):
                invalid.append(step_forms)
        if len(invalid) > 0:
            if len(invalid) > 1:
                names = ", ".join(str(step_forms[0].get_name()) for step_forms in invalid[1:])
                invalid[0][2].add_error(None, _("Also to check before Finish: %(steps)s") % {"steps": names})
            # the steps bar shows them to check, not done
            self.failed_steps = [step_forms[0].id for step_forms in invalid]
            return self.render_failed_step(invalid[0])
        return self.write_steps(steps_forms, root_forms, kept)

    def discard_kept_steps(self) -> list[WebixWizardStep]:
        """
        Kept steps that Finish cannot write (read only now, or a permission lost after Next): their kept data and files
        are discarded, and the steps that depend on what they changed become to check. The steps returned had changed
        values, which are lost
        """
        kept = self.get_kept()
        discarded = []
        for step in self.wizard_steps:
            if not step.has_form() or step.id not in kept or step.is_skipped() or self.has_step_save_permission(step):
                continue
            fields = self.get_kept_changed_fields(step)
            self.close_opened_files()
            for kept_files in kept[step.id]["files"].values():
                for kept_file in kept_files:
                    self.file_storage.delete(kept_file["path"])
            kept.pop(step.id)
            self.request.session.modified = True
            if len(fields) > 0:
                self.notify_dependents(step, fields)
                discarded.append(step)
        return discarded

    def get_kept_changed_fields(self, step: WebixWizardStep) -> list[str]:
        """
        Fields of the form of a kept step whose kept value differs from its record, as changed_data does, its saved
        files removed and its kept files; every field of a step that creates its record. An inline counts as changed
        whenever the step is kept
        """
        kept_step = self.get_kept_step(step.id)
        data = QueryDict("", mutable=True)
        for key, values in kept_step["data"].items():
            data.setlist(key, values)
        view = self.get_step_view(step)()
        view.setup(self.request, **self.kwargs)
        view.object = view.get_object()
        kwargs = view.get_form_kwargs()
        kwargs.update({"data": data, "files": self.get_kept_files(step)})
        form = view.get_form_class()(**kwargs)
        form.kept_files = kept_step["files"]
        # a step that creates its record loses it whole
        if view.object is None or view.object.pk is None:
            fields = list(form.fields)
        else:
            # a file field: the file the save leaves differs from the saved one
            states = get_file_states(form)
            fields = [name for name in form.changed_data if name not in states]
            fields.extend(name for name, state in states.items() if state.has_changed())
        for key in kept_step["data"]:
            if key.endswith("-TOTAL_FORMS"):
                fields.append(key[: -len("-TOTAL_FORMS")])
        return fields

    def get_step_forms(self, step: WebixWizardStep, root: models.Model) -> tuple:
        """
        Step, view, form and inlines of a kept step, bound to its kept data and validated. The view of the step only
        builds the form and the inlines, it is never dispatched. The steps on the root fill the same record in the
        order of the bar: a rule of a form or of an inline reads the values of the steps on the root before it
        """
        view = self.get_step_view(step)()
        view.setup(self.get_step_request(step, self.request), **self.kwargs)
        obj = self.objects.get(step.id)
        if step.is_root():
            view.object = root
        else:
            view.object = copy.copy(obj)
        # the permissions the create or update view of the step checks in its dispatch, on the record as it is in the
        # database: the root has already the values of the steps before
        if obj is None or obj.pk is None:
            if not view.has_add_permission(request=view.request):
                raise PermissionDenied(_("Add permission is not allowed"))
        elif not view.has_change_permission(request=view.request, obj=obj):
            raise PermissionDenied(_("Change permission is not allowed"))
        form = view.get_form()
        if form.is_valid():
            view.object = form.save(commit=False)
        inlines = view.construct_inlines()
        all_valid(inlines)
        self.add_missing_file_errors(step, form, inlines)
        return step, view, form, inlines

    def validate_root(self, root_forms: list[tuple]) -> None:
        """
        What the save checks beyond the forms on the record of the root, once every step on the root is valid: the
        pre_forms_valid of the steps, then the unique fields with the values of all of them. An error goes to the
        first step with its field, a ValidationError of pre_forms_valid to its step
        """
        for step, view, form, inlines in root_forms:
            if not form.is_valid() or not all_valid(inlines):
                return
        for step, view, form, inlines in root_forms:
            try:
                step.pre_forms_valid(view, form, inlines)
            except ValidationError as error:
                form.add_error(None, error.messages)
                return
        if len(root_forms) == 0:
            return
        step, view, form, inlines = root_forms[-1]
        try:
            view.validate_unique_together(form=form, inlines=inlines)
        except ValidationError as error:
            errors = error.error_dict if hasattr(error, "error_dict") else {NON_FIELD_ERRORS: error.error_list}
            for name, field_errors in errors.items():
                target = root_forms[0][2]
                for step, view, form, inlines in root_forms:
                    if name in form.fields:
                        target = form
                        break
                target.add_error(name if name in target.fields else None, field_errors)

    def write_steps(self, steps_forms: list[tuple], root_forms: list[tuple], kept: dict) -> HttpResponse:
        """
        Writes the validated steps in one transaction: the record of the root, then the other steps in order. An error
        found only while writing (a constraint of the database, a rule that needs the saved root) rolls everything
        back, removes the files already saved and opens the step that was being written; an error of
        post_finish_valid shows on the page of Finish. Any other exception (a lost connection too) does the same
        cleanup and goes up
        """
        root = self.root
        objects = dict(self.objects)
        # records born in this Finish: after a rollback they are records to create again
        adding = []
        for step, view, form, inlines in steps_forms:
            for instance in self.get_instances(form, inlines):
                if instance._state.adding:
                    adding.append(instance)
        paths = []
        for kept_step in kept.values():
            for kept_files in kept_step["files"].values():
                for kept_file in kept_files:
                    paths.append(kept_file["path"])
        using = router.db_for_write(self.model)
        written = False
        finishing = False
        error = None
        try:
            with transaction.atomic(using=using):
                self.write_root(root_forms)
                for step_forms in steps_forms:
                    if not step_forms[0].is_root():
                        self.write_step(*step_forms)
                finishing = True
                self.post_finish_valid(self.get_finish_forms(steps_forms))
                # an error of the storage after the commit must not undo a Finish already written
                transaction.on_commit(lambda: self.delete_files(paths), using=using, robust=True)
            written = True
        except ValidationError as validation_error:
            error = validation_error.messages
        except IntegrityError:
            # a constraint the forms cannot check (rows of two steps on the same root) stops Finish too
            error = _("Finish stopped on this step: its values conflict with the data already saved")
        finally:
            if not written:
                # the storage is not part of the transaction
                for instance, name in self.new_files:
                    field_file = getattr(instance, name)
                    if field_file and field_file._committed:
                        field_file.storage.delete(field_file.name)
                for instance in adding:
                    instance.pk = None
                    instance._state.adding = True
                self.root = root
                self.objects = objects
        if not written:
            # an error of post_finish_valid is not of a step: the page where Finish was pressed says it
            if finishing:
                return self.render_finish_error(error)
            failed = steps_forms[0]
            for step_forms in steps_forms:
                if step_forms[0] is self.step:
                    failed = step_forms
            failed[2].add_error(None, error)
            return self.render_failed_step(failed)
        self.request.session.get("django_webix_wizard", {}).pop(self.get_session_key(), None)
        self.request.session.get("django_webix_wizard_version", {}).pop(self.get_session_key(), None)
        self.request.session.get("django_webix_wizard_skipped", {}).pop(self.get_session_key(), None)
        self.request.session.get("django_webix_wizard_to_check", {}).pop(self.get_session_key(), None)
        self.skipped = []
        self.to_check = {}
        self.request.session.modified = True
        return HttpResponseRedirect(self.get_success_url())

    def write_root(self, root_forms: list[tuple]) -> None:
        """
        The record of the root saved once with the fields of every step on the root, as the last of them: one pre
        save, pre inline save and post save sequence and one log entry with the changed fields of all of them, then
        the many to many and the inlines of every step. A saved record that no step changed is not written
        """
        if len(root_forms) == 0:
            return
        step, view, form, inlines = root_forms[-1]
        changed = view.object._state.adding
        for root_step, root_view, root_form, root_inlines in root_forms:
            if root_view.has_changed(root_form, root_inlines):
                changed = True
        if not changed:
            return
        all_inlines = []
        changed_data = []
        for root_step, root_view, root_form, root_inlines in root_forms:
            all_inlines += root_inlines
            changed_data += [name for name in root_form.changed_data if name not in changed_data]
            changed_data += [name for name in get_removed_files(root_form) if name not in changed_data]
            self.new_files += root_view.get_new_files(root_form, root_inlines)
            # a file the user asked to remove: form_save does it only for the form that saves the record
            for name in get_removed_files(root_form):
                setattr(root_form.instance, name, None)
        form.__dict__["changed_data"] = changed_data
        self.step = step
        # only the signal of the generic view: the pre_forms_valid of the steps ran with the validation
        super(WebixWizardStepViewMixin, view).pre_forms_valid(form=form, inlines=all_inlines)
        view.form_save(form)
        view.post_form_save(form=form, inlines=all_inlines)
        for root_step, root_view, root_form, root_inlines in root_forms:
            self.step = root_step
            if root_form is not form:
                root_form.save_m2m()
            root_view.inlines_save(root_inlines)
            self.objects[root_step.id] = view.object
        self.step = step
        self.root = view.object
        view.post_forms_valid(form=form, inlines=all_inlines)

    def write_step(
        self,
        step: WebixWizardStep,
        view: WebixCreateView | WebixUpdateView,
        form: forms.BaseForm,
        inlines: list,
    ) -> None:
        """
        A step on another model, saved as the generic views do: pre_forms_valid of the step links it to the saved
        root. A saved record that the step did not change is not written
        """
        self.step = step
        if not form.instance._state.adding and not view.has_changed(form, inlines):
            return
        view.pre_forms_valid(form=form, inlines=inlines)
        view.validate_unique_together(form=form, inlines=inlines)
        view.form_save(form)
        view.post_form_save(form=form, inlines=inlines)
        view.inlines_save(inlines)
        view.post_forms_valid(form=form, inlines=inlines)

    def post_finish_valid(self, forms: dict) -> None:
        """
        Finish, once the steps are written: the place of the work that needs all of them (records of other models, a
        notification with transaction.on_commit). forms holds by id of the step the form and the inlines sent with
        Finish, validated; the records are in self.root and self.objects. A ValidationError undoes this work, and
        saving at the end the steps too, and shows its messages on the page
        """

    def get_finish_forms(self, steps_forms: list[tuple]) -> dict:
        """Form and inlines of the steps sent with Finish, by id of the step"""
        forms = {}
        for step, view, form, inlines in steps_forms:
            forms[step.id] = (form, inlines)
        return forms

    def finish_saved_steps(self, forms: dict) -> HttpResponse:
        """
        Finish of a wizard that saves at every step: the steps are already saved, post_finish_valid runs in its own
        transaction and an error of it leaves them saved. Finish with a step still to fill opens that step
        """
        missing = self.get_step_missing()
        if missing is not None:
            return HttpResponseRedirect(self.get_step_url(missing.id) + "&_notice=unavailable")
        to_check = self.get_step_to_check()
        if to_check is not None:
            return HttpResponseRedirect(self.get_step_url(to_check.id))
        try:
            with transaction.atomic(using=router.db_for_write(self.model)):
                self.post_finish_valid(forms)
        except ValidationError as error:
            return self.render_finish_error(error.messages)
        return HttpResponseRedirect(self.get_success_url())

    def render_finish_error(self, error: list | str) -> HttpResponse:
        """The page of the step on screen, read again from the database, with the errors of Finish as its notice"""
        if isinstance(error, list):
            error = " ".join(str(message) for message in error)
        self.finish_error = error
        request = copy.copy(self.request)
        request.method = "GET"
        request.POST = QueryDict()
        request._files = MultiValueDict()
        # the steps read the request of the wizard too (the summary builds their forms from it)
        self.request = request
        return self.dispatch_step(request, *self.args, **self.kwargs)

    def render_failed_step(self, step_forms: tuple) -> HttpResponse:
        """
        The step that stopped Finish, on its kept data with all its errors. The wizard has the records it had before
        Finish, so the page does not point to a root that was not written; the page knows its values were refused,
        so the next click sends them again
        """
        step, view, form, inlines = step_forms
        self.step = step
        self.refused = True
        if step.id not in self.failed_steps:
            self.failed_steps.append(step.id)
        view.object = view.get_object()
        return view.render_to_response(view.get_context_data(form=form, inlines=inlines))

    def get_instances(self, form: forms.BaseForm, inlines: list) -> list[models.Model]:
        """Record of the form and records of the rows of its inlines, with the rows of their nested inlines"""
        instances = [form.instance]
        for formset in inlines:
            for inline_form in formset.forms:
                instances += self.get_instances(inline_form, getattr(inline_form, "nested", ()))
        return instances

    def add_missing_file_errors(self, step: WebixWizardStep, form: forms.BaseForm, inlines: list) -> bool:
        """
        An error on every field whose kept file is no longer in the storage: True when there is one. A field whose
        delete toggle is on, or that receives a new file, no longer needs it
        """
        replaced = []
        for bound_form in iter_forms(form, inlines):
            for state in get_file_states(bound_form).values():
                if state.removed or len(state.chosen) > 0:
                    replaced.append(state.html_name)
        missing = [name for name in self.missing_files.get(step.id, []) if name not in replaced]
        for name in missing:
            form.add_error(
                name if name in form.fields else None, _("The file is no longer available, upload it again")
            )
        return len(missing) > 0

    def delete_files(self, paths: list[str]) -> None:
        """Temporary files of a finished run and its activity file, closed first: some systems do not delete an open
        file"""
        self.close_opened_files()
        for path in paths:
            self.file_storage.delete(path)
        self.file_storage.delete(f"django_webix_wizard/{self.run}/{RUN_ACTIVITY_FILE}")

    def close_opened_files(self) -> None:
        """Closes the kept files opened from the storage by this request"""
        for file in self.opened_files:
            file.close()

    # ########## Request ##########

    def check_configuration(self) -> None:
        """Ids of the steps, steps they depend on and session backend able to keep the steps"""
        ids = []
        for step_class in self.steps:
            if step_class.id is None or not re.fullmatch(r"[a-z0-9][a-z0-9_]*", step_class.id):
                raise ImproperlyConfigured(f"The id of the wizard step {step_class.__name__} must match [a-z0-9_]")
            if step_class.id in ids:
                raise ImproperlyConfigured(f"The id {step_class.id} is used by more than one wizard step")
            for step_id in step_class.depends_on or []:
                if step_id not in ids:
                    raise ImproperlyConfigured(
                        f"The wizard step {step_class.id} depends on {step_id}, which is not a step before it"
                    )
            ids.append(step_class.id)
        if not self.save_each_step and settings.SESSION_ENGINE == "django.contrib.sessions.backends.signed_cookies":
            raise ImproperlyConfigured("A wizard that saves at the end cannot keep its steps in a cookie session")

    def get_context_data_wizard(self) -> dict:
        """Steps bar and buttons of the page"""
        steps = []
        # the number counts only the visible steps: a hidden step leaves no gap
        for number, step in enumerate(self.wizard_steps, start=1):
            skipped = step.has_form() and step.is_skipped()
            to_check = len(step.get_changed_dependencies()) > 0
            if skipped:
                tooltip = _("Step %(number)s: %(name)s (skipped)") % {"number": number, "name": step.get_name()}
            elif to_check:
                tooltip = _("Step %(number)s: %(name)s (to check)") % {"number": number, "name": step.get_name()}
            else:
                tooltip = _("Step %(number)s: %(name)s") % {"number": number, "name": step.get_name()}
            steps.append(
                {
                    "id": step.id,
                    "number": number,
                    "name": step.get_name(),
                    "tooltip": tooltip,
                    # a step that stopped Finish is to check, even with its data kept
                    "done": step.is_done() and step.id not in self.failed_steps and not skipped and not to_check,
                    "failed": step.id in self.failed_steps,
                    "skipped": skipped,
                    "to_check": to_check,
                    "reachable": step.is_reachable(),
                }
            )
        has_post_permission = self.has_post_permission()
        if self.root is None:
            info_no_post_permission = self.get_info_no_add_permission(has_post_permission, self.request)
        else:
            info_no_post_permission = self.get_info_no_change_permission(
                has_post_permission, self.request, obj=self.root
            )
        index = self.wizard_steps.index(self.step)
        # Back and Next pass over the skipped steps: the bar still opens them
        previous_step = None
        for step in reversed(self.wizard_steps[:index]):
            if not step.is_skipped():
                previous_step = step
                break
        next_step = None
        for step in self.wizard_steps[index + 1 :]:
            if not step.is_skipped():
                next_step = step
                break
        return {
            "prefix": self.get_view_prefix(),
            "steps": steps,
            "step_label": self.get_step_label(),
            "step": {
                "id": self.step.id,
                "help": self.step.get_help(),
                "has_form": self.step.has_form(),
                "done": self.step.is_done(),
                "readonly": self.step.is_readonly(),
                "is_delete": self.step is self.get_step_delete(),
                "label_next": self.step.get_label_next(),
                # saving at every step a skip before the root exists lasts for its request only: no button
                "skip_button": self.step.skippable and self.step.skip_button and self.get_skipped_key() is not None,
                "skipped": self.step.has_form() and self.step.is_skipped(),
                "label_skip": self.step.get_label_skip(),
                "to_check": len(self.step.get_changed_dependencies()) > 0,
            },
            "to_check_notice": self.get_to_check_notice(next_step),
            "previous_ids": [step.id for step in self.wizard_steps[:index]],
            "previous_step": previous_step.id if previous_step is not None else None,
            "next_step": next_step.id if next_step is not None else None,
            "label_finish": self.label_finish or _("Finish"),
            "label_save": self.label_save or _("Save"),
            "save_each_step": self.save_each_step,
            # saving at every step Finish only leaves the wizard, saving at the end it writes the run
            "has_finish_permission": self.save_each_step or has_post_permission,
            "has_post_permission": has_post_permission,
            "info_no_post_permission": info_no_post_permission,
            "remove_disabled_buttons": self.get_remove_disabled_buttons(request=self.request),
            "refused": self.refused,
            "url_finish": self.get_success_url(),
            "url_step": self.get_step_url(self.step.id),
            "version": self.get_version(),
            "notice": self.get_notice(),
            # the title bar of every step shows the root, as the steps on the root do
            "model": self.model,
            "root": self.root,
            "layers": self.get_layers(),
            "pk_field_name": self.model._meta.pk.name,
        }

    def get_to_check_notice(self, next_step: WebixWizardStep | None) -> str | None:
        """Why the step on screen is to check and the button that confirms it, None when it is not to check"""
        changed = self.step.get_changed_dependencies()
        if len(changed) == 0:
            return None
        names = []
        for step_id in changed:
            # a changed step hidden since then is named by its id
            step = self.get_step(step_id)
            names.append(str(step.get_name()) if step is not None else step_id)
        if next_step is not None:
            button = self.step.get_label_next() or _("Next")
        else:
            button = self.label_finish or _("Finish")
        return ngettext(
            "The step %(steps)s changed: check this step and press %(button)s",
            "The steps %(steps)s changed: check this step and press %(button)s",
            len(names),
        ) % {"steps": ", ".join(names), "button": button}

    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Root and permissions, records of the steps in order, then the view of the step of the request"""
        self.check_configuration()
        self.root = None
        if kwargs.get("pk") is not None:
            self.root = get_object_or_404(self.get_queryset(), pk=kwargs["pk"])
        if request.method == "GET":
            if not self.has_view_permission(request=request, obj=self.root):
                raise PermissionDenied(_("View permission is not allowed"))
        elif self.root is None and not self.has_add_permission(request=request):
            raise PermissionDenied(_("Add permission is not allowed"))
        elif self.root is not None and not self.has_change_permission(request=request, obj=self.root):
            raise PermissionDenied(_("Change permission is not allowed"))

        self.run = request.POST.get("_run", request.GET.get("_run", ""))
        if not re.fullmatch(r"[0-9a-f]{32}", self.run):
            self.run = uuid.uuid4().hex
        self.showing_kept = False
        self.refused = False
        self.finish_error = None
        self.step = None
        self.skipped = self.read_skipped(request)
        self.to_check = self.get_kept_to_check(request)
        self.failed_steps = []
        self.missing_files = {}
        self.step_save_permissions = {}
        self.opened_files = []
        self.new_files = []
        if not self.save_each_step:
            self.refresh_run_activity()
        try:
            response = self.dispatch_step(request, *args, **kwargs)
            if request.method == "POST":
                self.keep_skipped(request)
                self.keep_to_check(request)
            return response
        finally:
            self.close_opened_files()

    def dispatch_step(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Records of the steps in order, then the view of the step of the request"""

        # Records of the steps in order: every step can read the ones before it
        self.objects = {}
        self.wizard_steps = []
        for step_class in self.steps:
            step = step_class(self)
            self.objects[step.id] = step.get_object()
            if not step.is_hidden():
                self.wizard_steps.append(step)

        step_id = request.POST.get("_step", request.GET.get("_step"))

        # A page older than the last kept step of the run: nothing is kept nor written, the step opens again
        if self.is_old_page(request):
            self.skipped = self.get_kept_skipped(request)
            if self.get_step(step_id) is None:
                step_id = self.get_step_initial()
            return HttpResponseRedirect(self.get_step_url(step_id) + "&_notice=changed")

        # The skips of a page with nothing else to send (Skip, a page without a form): the step asked opens
        if request.method == "POST" and request.POST.get("_skip_only") is not None:
            step_id = request.POST.get("_step_next")
            if self.get_step(step_id) is None:
                step_id = self.get_step_initial()
            return HttpResponseRedirect(self.get_step_url(self.get_step_forward(step_id)))

        # Finish from a page with nothing to send: the kept steps are written
        if request.method == "POST" and request.POST.get("_finish") is not None:
            if self.save_each_step:
                return self.finish_saved_steps({})
            return self.save_steps()

        self.step = self.get_step(step_id) if step_id else None
        if self.step is None or not self.step.is_reachable():
            if request.method == "POST":
                return HttpResponseRedirect(self.get_step_url(self.get_step_initial()) + "&_notice=unavailable")
            self.step = self.get_step(self.get_step_initial())

        step_request = request
        kept_step = self.get_kept_step(self.step.id)
        if kept_step is not None and self.step.has_form() and self.has_step_save_permission(self.step):
            if request.method == "GET":
                self.showing_kept = True
                step_request = self.get_step_request(self.step, request)
            elif kept_step["files"]:
                step_request = copy.copy(request)
                step_request._files = self.get_step_files(self.step, request)
        return self.get_step_view(self.step).as_view()(step_request, *args, **kwargs)
