from django.apps import apps
from django.contrib.admin.utils import construct_change_message
from django.core.exceptions import ImproperlyConfigured, PermissionDenied, ValidationError
from django.db.models import Model, QuerySet
from django.forms import BaseForm, model_to_dict
from django.forms.formsets import BaseFormSet
from django.forms.models import ModelForm, _get_foreign_key, fields_for_model
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, QueryDict
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext as _
from django_webix.forms import WebixModelForm
from django_webix.forms.files import get_file_states, get_removed_files, iter_forms
from django_webix.views.generic.base import WebixBaseMixin, WebixPermissionsMixin, WebixUrlMixin
from django_webix.views.generic.signals import (
    django_webix_view_post_save,
    django_webix_view_pre_inline_save,
    django_webix_view_pre_save,
)
from extra_views import CreateWithInlinesView, UpdateWithInlinesView


class WebixCreateUpdateMixin:
    """
    A mixin for handling create and update operations in Django Webix views.

    This mixin provides functionality for managing forms, inlines, warnings, and permissions
    for create and update operations. It supports customizable buttons, error handling,
    and logging.

    Attributes:
        logs_enable (bool): Whether to enable logging. Defaults to `True`.
        model (Model, optional): The Django model associated with the view.
        request (HttpRequest, optional): The HTTP request object.
        errors_on_popup (bool): Whether to display errors in a popup. Defaults to `False`.
        enable_button_save_continue (bool): Whether to enable the "Save and Continue" button. Defaults to `True`.
        enable_button_save_addanother (bool): Whether to enable the "Save and Add Another" button. Defaults to `True`.
        enable_button_save_gotolist (bool): Whether to enable the "Save and Go to List" button. Defaults to `True`.
        enable_button_reload (bool): Whether to enable the "Reload" button. Defaults to `True`.
        template_style (str, optional): The style of the template. Options: 'standard', 'tabs', 'monotabs'.
        default_id_tabbar (str, optional): The default ID for the tab bar.
        template_warnings_name (str): Template name for displaying warnings ['django_webix/include/form_warnings.js']
    """

    logs_enable = True

    model = None
    request = None

    errors_on_popup = False

    enable_button_save_continue = True
    enable_button_save_addanother = True
    enable_button_save_gotolist = True
    enable_button_reload = True

    # Label of the save and continue button: where the next step is known, saying it on the
    # button spares the user guessing where they land.
    label_button_save_continue = None

    template_style = None
    default_id_tabbar = None

    template_warnings_name = "django_webix/include/form_warnings.js"

    def has_warning_clean(self, request: HttpRequest) -> bool:
        form_class = self.get_form_class()
        return hasattr(form_class, "warnings_clean")

    def get_warnings(self, form: WebixModelForm, inlines: list, **kwargs) -> list[tuple]:
        warnings = []
        if hasattr(form, "warnings_clean"):
            warnings += form.warnings_clean()
        for _form in inlines:
            if hasattr(_form, "warnings_clean"):
                warnings += _form.warnings_clean()
        return warnings

    def get_form_class(self) -> type:
        """Return the form class to use."""

        form_class = super().get_form_class()

        # Transform ModelForm into WebixModelForm
        if not isinstance(form_class, WebixModelForm) and issubclass(form_class, ModelForm):
            if self.model is not None:
                # If a model has been explicitly provided, use it
                model = self.model
            elif getattr(self, "object", None) is not None:
                # If this view is operating on a single object, use
                # the class of that object
                model = self.object.__class__
            else:
                # Try to get a queryset and extract the model class
                # from that
                model = self.get_queryset().model

            form_class.__bases__ = (WebixModelForm,)
            form_class = type(str(model.__name__ + "Form"), (form_class,), {})

        return form_class

    def get_default_id_tabbar(self) -> str | None:
        return self.default_id_tabbar

    def get_template_style(self) -> str:
        _template_style = None
        if self.template_style is None:
            _template_style = "standard"
        elif self.template_style in ["standard", "tabs", "monotabs"]:
            _template_style = self.template_style
        else:
            raise ImproperlyConfigured(
                _(
                    "Template style is improperly configured"
                    " only options are 'standard' or 'tabs' (standard by default)."
                )
            )
        return _template_style

    def is_errors_on_popup(self, request: HttpRequest) -> bool:
        return self.errors_on_popup

    def is_enable_button_save_continue(self, request: HttpRequest) -> bool:
        if self.get_success_url(next_step="_continue") is None:
            return False
        return self.enable_button_save_continue

    def is_enable_button_save_addanother(self, request: HttpRequest) -> bool:
        if self.get_success_url(next_step="_addanother") is None:
            return False
        return self.enable_button_save_addanother

    def is_enable_button_save_gotolist(self, request: HttpRequest) -> bool:
        return self.enable_button_save_gotolist

    def is_enable_button_reload(self, request: HttpRequest) -> bool:
        return self.enable_button_reload

    def get_label_button_save_continue(self, request: HttpRequest) -> str | None:
        return self.label_button_save_continue

    def get_success_url(self, next_step: str | None = None) -> str | None:
        """
        Retrieves the success URL based on the next step.

        Args:
            next_step (str, optional): The next step after form submission.
                Options: '_addanother', '_continue'.

        Returns:
            str: The success URL.
        """
        if self.success_url is not None:
            url = self.success_url

        elif (
            (self.request.GET.get("_addanother", None) is not None or next_step == "_addanother")
            and self.enable_button_save_addanother
            and self.get_url_create() is not None
        ):
            url = self.get_url_create()

        elif (
            (self.request.GET.get("_continue", None) is not None or next_step == "_continue")
            and self.enable_button_save_continue
            and self.get_url_update(obj=self.object) is not None
        ):
            url = self.get_url_update(obj=self.object)

        elif self.get_url_list() is not None and self.is_enable_button_save_gotolist(request=self.request):  # default
            url = self.get_url_list()
            if "?" in url:
                url += "&full_state"
            else:
                url += "?full_state"
        else:
            url = None  # default

        return url

    def get_context_data_webix_create_update(self, request: HttpRequest, obj: Model | None = None, **kwargs) -> dict:
        return {
            "response_datatype": "script",
            "has_warning_clean": self.has_warning_clean(request=self.request),
            # buttons for saving
            "is_enable_button_save_continue": self.is_enable_button_save_continue(request=self.request),
            "label_button_save_continue": self.get_label_button_save_continue(request=self.request),
            "is_enable_button_save_addanother": self.is_enable_button_save_addanother(request=self.request),
            "is_enable_button_save_gotolist": self.is_enable_button_save_gotolist(request=self.request),
            "is_enable_button_reload": self.is_enable_button_reload(request=self.request),
            # Template style
            "is_errors_on_popup": self.is_errors_on_popup(request=self.request),
            "template_style": self.get_template_style(),
            "default_id_tabbar": self.get_default_id_tabbar(),
        }

    def construct_change_message(self, form: BaseForm | None, inlines: list | None, add: bool) -> list[dict]:
        """
        Message of the log entry, as the Django admin writes it: the changed fields of the form and the rows added,
        changed or deleted by the saved inlines and by their nested inlines. Translated when it is read
        """
        if form is None:
            return []
        formsets = []
        for formset in inlines or []:
            formsets.append(formset)
            for row in formset.forms:
                formsets += getattr(row, "nested", [])
        # new_objects exists once the formset is saved: the nested rows of a deleted or empty row are not
        formsets = [formset for formset in formsets if hasattr(formset, "new_objects")]
        change_message = []
        for message in construct_change_message(form, formsets, add):
            # A row changed only through its nested rows: they say what changed
            if "changed" in message and len(message["changed"]["fields"]) == 0:
                continue
            change_message.append(message)
        return change_message

    def form_save(self, form: WebixModelForm):
        obj = form.instance
        if obj is not None:
            for name in get_removed_files(form):
                setattr(obj, name, None)

        self.object = form.save()
        return None

    def inline_files_clean(self, formset: BaseFormSet) -> None:
        """Empties the file fields of the rows that the page asked to clear"""
        for inline in formset:
            # Skip rows that formset.save() would delete or that failed
            # validation: calling inline.save() on them raises ValueError
            # ("data didn't validate") and breaks the whole request.
            # A row can be invalid yet keep the formset valid when it is
            # flagged for deletion (Django excludes deleted rows from
            # formset validity).
            if formset.can_delete and formset._should_delete_form(inline):
                continue
            if inline.errors:
                continue
            # A saved row without Change is not written, not even to clear its files
            if getattr(formset, "has_change_permission", None) is False and inline.instance.pk is not None:
                continue
            # A new row left empty is not created by formset.save(): the trash of its default file does not create it
            if inline.instance.pk is None and not inline.has_changed():
                continue
            obj = inline.instance
            if obj is not None:
                for name in get_removed_files(inline):
                    setattr(obj, name, None)
                    inline.save()

    def inlines_save(self, inlines):
        for formset in inlines:
            self.inline_files_clean(formset)
            formset.save()
        return None

    def prepare_warnings(self, form: WebixModelForm, inlines: list, warnings: list[tuple]) -> list[dict]:
        _warnings_template = []
        for w in warnings:
            label = w[0]
            if label in form.fields:
                label = form.fields[label].label
            _warnings_template.append(
                {
                    "label": label,
                    "message": w[1],
                }
            )
        return _warnings_template

    def validate_unique_together(
        self, form: BaseForm | None = None, inlines: list | None = None, exclude: set | None = None, **kwargs
    ) -> None:
        """
        Unique fields and constraints of the model on the record to save, also on the fields that the form leaves
        out and pre_forms_valid fills: a violation is an error of the form instead of an error of the database
        """
        if form is not None:
            form.instance.validate_unique(exclude=exclude)
            form.instance.validate_constraints(exclude=exclude)

    def forms_valid(self, form, inlines, **kwargs) -> HttpResponse:
        # warnings
        if self.request.POST.get("warnings_enabled"):
            warnings = self.get_warnings(form, inlines, **kwargs)
            if len(warnings) > 0:
                warnings_template = self.prepare_warnings(form, inlines, warnings)
                return render(
                    self.request,
                    self.template_warnings_name,
                    {
                        "warnings": warnings_template,
                        "form": form,
                        "inlines": inlines,
                    },
                )
        # pre forms valid
        self.pre_forms_valid(form=form, inlines=inlines, **kwargs)
        # validate unique together
        try:
            self.validate_unique_together(form=form, inlines=inlines, **kwargs)
        except ValidationError as e:
            # the messages only: the errors of the constraints are a dictionary, and str() would show it as such
            form.add_error(None, e.messages)
            return self.forms_invalid(form=form, inlines=inlines, **kwargs)
        # form save
        exception_response = self.form_save(form)
        if exception_response is not None:
            return exception_response
        # post form save
        self.post_form_save(form=form, inlines=inlines, **kwargs)
        # inlines save
        # noinspection PyNoneFunctionAssignment
        exception_response = self.inlines_save(inlines)
        if exception_response is not None:
            return exception_response
        # post forms valid
        self.post_forms_valid(form=form, inlines=inlines, **kwargs)

        return self.response_valid(success_url=self.get_success_url(), **kwargs)

    def response_valid(self, success_url: str | None = None, **kwargs) -> HttpResponseRedirect:
        return HttpResponseRedirect(success_url)

    def response_invalid(
        self, form: WebixModelForm | None = None, inlines: list | None = None, **kwargs
    ) -> HttpResponse:
        return self.render_to_response(self.get_context_data(form=form, inlines=inlines))

    def forms_invalid(self, form: WebixModelForm, inlines: list, **kwargs) -> HttpResponse:
        """The page drawn again cannot hold the files chosen: their fields say to choose them again"""
        for bound_form in iter_forms(form, inlines):
            if not hasattr(bound_form, "cleaned_data"):
                continue
            for name, state in get_file_states(bound_form).items():
                if len(state.chosen) > 0:
                    bound_form.add_error(name, _("Choose the file again: it was not kept because of the errors"))
        return self.response_invalid(form=form, inlines=inlines, **kwargs)


class WebixCreateView(
    WebixCreateUpdateMixin, WebixBaseMixin, WebixPermissionsMixin, WebixUrlMixin, CreateWithInlinesView
):
    """
    A view for creating a new object with Webix.

    This view extends `WebixCreateUpdateMixin`, `WebixBaseMixin`, `WebixPermissionsMixin`,
    `WebixUrlMixin`, and `CreateWithInlinesView` to provide functionality for creating new objects
    with support for inlines, permissions, and URLs.
    """

    template_name = "django_webix/generic/create.js"
    model_copy_fields = None
    inlines_copy_fields = None
    send_initial_data = None

    def construct_inlines(self) -> list:
        """
        Returns the inline formset instances
        """
        inline_formsets = []
        initial_inlines = self.get_initial_inlines()
        for inline_class in self.get_inlines():
            kwargs = self.kwargs
            initial = initial_inlines.get(inline_class, None)
            inline_instance = inline_class(self.model, self.request, self.object, kwargs, self, initial)
            inline_formset = inline_instance.construct_formset()
            inline_formsets.append(inline_formset)
        return inline_formsets

    def get_form_kwargs(self) -> dict:
        kwargs = super().get_form_kwargs()
        kwargs.update(
            {
                "request": self.request,
                "has_add_permission": self.has_add_permission,
                "has_change_permission": self.has_change_permission,
                "has_delete_permission": self.has_delete_permission,
            }
        )
        if (qxs_layers := getattr(self, "qxs_layers", None)) is not None:
            kwargs.update({"qxs_layers": qxs_layers})
        return kwargs

    def get_model_copy_fields(self) -> list[str]:
        if self.model_copy_fields is None:
            form_class = self.get_form_class()
            _model_copy_fields = form_class._meta.fields
            if _model_copy_fields is None:  # __all__ option
                opts = form_class._meta
                _model_copy_fields = list(
                    fields_for_model(
                        opts.model,
                        opts.fields,
                        opts.exclude,
                        opts.widgets,
                        getattr(opts, "formfield_callback", None),
                        opts.localized_fields,
                        opts.labels,
                        opts.help_texts,
                        opts.error_messages,
                        opts.field_classes,
                        # limit_choices_to will be applied during ModelForm.__init__().
                        apply_limit_choices_to=False,
                    ).keys()
                )
        else:
            _model_copy_fields = self.model_copy_fields
        return _model_copy_fields

    def get_inlines_copy_fields(self) -> dict[type, list[str]]:

        # init
        _inlines_copy_fields = {}
        if self.inlines_copy_fields is None:
            for inline in self.get_inlines():
                _inlines_copy_fields.update({inline: None})
        else:
            _inlines_copy_fields = self.inlines_copy_fields

        full_inlines_copy_fields = {}
        # set fields for each inlines
        for inline, fields in _inlines_copy_fields.items():
            if fields is None:
                fields = []
            if hasattr(inline, "form_class") and inline.form_class is not None:
                full_inlines_copy_fields.update({inline: list(inline.form_class.base_fields.keys())})
            elif hasattr(inline, "fields"):
                full_inlines_copy_fields.update({inline: list(inline.fields)})
            else:
                raise Exception("Not identified fields for copying")

        return full_inlines_copy_fields

    def get_initial(self) -> dict:
        initial = {}
        # main option: send pk_copy for copy instance field values
        if self.request.GET.get("pk_copy", None) is not None:
            object_to_copy = get_object_or_404(self.get_queryset(), pk=self.request.GET["pk_copy"])
            fields_to_copy = self.get_model_copy_fields()
            if self.model._meta.pk.name in fields_to_copy:
                fields_to_copy.remove(self.model._meta.pk.name)
            initial.update(model_to_dict(object_to_copy, fields=fields_to_copy))
        # secondary option: send SEND_INITIAL_DATA on (header or GET or POST) and POST initial data
        elif self.send_initial_data is not None:
            initial.update(self.send_initial_data)

        return initial

    def get_initial_inlines(self) -> dict:
        initial_inlines = {}
        if self.request.GET.get("pk_copy", None) is not None:
            object_to_copy = get_object_or_404(self.get_queryset(), pk=self.request.GET["pk_copy"])
            for inline, inline_copy_fields in self.get_inlines_copy_fields().items():
                fields_to_copy = inline_copy_fields
                if inline.model._meta.pk.name in fields_to_copy:
                    fields_to_copy.remove(self.model._meta.pk.name)
                datas = []
                fk_name = None
                if (
                    getattr(inline, "factory_kwargs", None) is not None
                    and inline.factory_kwargs.get("fk_name") is not None
                ):
                    fk_name = inline.factory_kwargs.get("fk_name")
                try:
                    fk = _get_foreign_key(self.model, inline.model, fk_name=fk_name)
                except ValueError:  # bad FK... ex dynamic fk by dwextra_fields.ModelFieldValue
                    pass
                else:
                    for obj in inline.model._default_manager.filter(**{fk.name: object_to_copy}):
                        datas.append(model_to_dict(obj, fields=fields_to_copy))
                initial_inlines.update({inline: datas})
        return initial_inlines

    def dispatch(self, *args, **kwargs) -> HttpResponse:
        self.object = None

        # BYPASS POST for initial data
        if (
            self.request.META.get("HTTP_SEND_INITIAL_DATA")
            or self.request.POST.get("SEND_INITIAL_DATA")
            or self.request.GET.get("SEND_INITIAL_DATA")
        ):
            if self.request.method == "POST":
                self.send_initial_data = self.request.POST.dict()
                # switch to GET request
                self.request.method = "GET"
                self.request.POST = QueryDict("", mutable=True)
            elif self.request.method == "GET":
                self.send_initial_data = self.request.GET.dict()

        if self.request.method == "GET":
            if not self.has_view_permission(request=self.request):
                raise PermissionDenied(_("View permission is not allowed"))
        else:
            if not self.has_add_permission(request=self.request):
                raise PermissionDenied(_("Add permission is not allowed"))
        return super().dispatch(*args, **kwargs)

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context.update(self.get_context_data_webix_permissions(request=self.request))
        context.update(self.get_context_data_webix_url(request=self.request))
        context.update(self.get_context_data_webix_base(request=self.request))
        context.update(self.get_context_data_webix_create_update(request=self.request))
        return context

    def pre_forms_valid(self, form=None, inlines=None, **kwargs):
        """
        Before all data saving
        """
        django_webix_view_pre_save.send(sender=self, instance=None, created=True, form=form, inlines=inlines)

    def post_form_save(self, form=None, inlines=None, **kwargs):
        """
        After form save and before inlines save
        """
        django_webix_view_pre_inline_save.send(
            sender=self, instance=self.object, created=True, form=form, inlines=inlines
        )

    def post_forms_valid(self, form=None, inlines=None, **kwargs):
        """
        After all data saved
        """
        django_webix_view_post_save.send(sender=self, instance=self.object, created=True, form=form, inlines=inlines)
        # LOG
        if (
            self.logs_enable is True
            and not self.request.user.is_anonymous
            and apps.is_installed("django.contrib.admin")
        ):
            from django.contrib.admin.models import ADDITION, LogEntry

            LogEntry.objects.log_actions(
                user_id=self.request.user.pk,
                queryset=[self.object],
                action_flag=ADDITION,
                change_message=self.construct_change_message(form=form, inlines=inlines, add=True),
                single_object=True,
            )


class WebixUpdateView(
    WebixCreateUpdateMixin, WebixBaseMixin, WebixPermissionsMixin, WebixUrlMixin, UpdateWithInlinesView
):
    """
    A view for updating an existing object with Webix.

    This view extends `WebixCreateUpdateMixin`, `WebixBaseMixin`, `WebixPermissionsMixin`,
    `WebixUrlMixin`, and `UpdateWithInlinesView` to provide functionality for updating existing objects
    with support for inlines, permissions, and URLs.
    """

    template_name = "django_webix/generic/update.js"

    def get_form_kwargs(self) -> dict:
        kwargs = super().get_form_kwargs()
        kwargs.update(
            {
                "request": self.request,
                "has_add_permission": self.has_add_permission,
                "has_change_permission": self.has_change_permission,
                "has_delete_permission": self.has_delete_permission,
            }
        )
        if (qxs_layers := getattr(self, "qxs_layers", None)) is not None:
            kwargs.update({"qxs_layers": qxs_layers})
        return kwargs

    def get_object(self, queryset: QuerySet | None = None) -> Model:
        if getattr(self, "object", None) is not None:
            return self.object
        return super().get_object(queryset=queryset)

    def dispatch(self, *args, **kwargs) -> HttpResponse:
        self.object = self.get_object()
        if self.request.method == "GET":
            if not self.has_view_permission(request=self.request, obj=self.object):
                raise PermissionDenied(_("View permission is not allowed"))
        else:
            if not self.has_change_permission(request=self.request, obj=self.object):
                raise PermissionDenied(_("Change permission is not allowed"))
        return super().dispatch(*args, **kwargs)

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context.update(self.get_context_data_webix_permissions(request=self.request, obj=self.object))
        context.update(self.get_context_data_webix_create_update(request=self.request, obj=self.object))
        context.update(self.get_context_data_webix_url(request=self.request, obj=self.object))
        context.update(self.get_context_data_webix_base(request=self.request))
        return context

    def pre_forms_valid(self, form=None, inlines=None, **kwargs):
        """
        Before all data saving
        """
        django_webix_view_pre_save.send(sender=self, instance=self.object, created=False, form=form, inlines=inlines)

    def post_form_save(self, form=None, inlines=None, **kwargs):
        """
        After form save and before inlines save
        """

        django_webix_view_pre_inline_save.send(
            sender=self, instance=self.object, created=False, form=form, inlines=inlines
        )

    def post_forms_valid(self, form=None, inlines=None, **kwargs):

        django_webix_view_post_save.send(sender=self, instance=self.object, created=False, form=form, inlines=inlines)

        if (
            self.logs_enable is True
            and not self.request.user.is_anonymous
            and apps.is_installed("django.contrib.admin")
        ):
            from django.contrib.admin.models import CHANGE, LogEntry

            LogEntry.objects.log_actions(
                user_id=self.request.user.pk,
                queryset=[self.object],
                action_flag=CHANGE,
                change_message=self.construct_change_message(form=form, inlines=inlines, add=False),
                single_object=True,
            )
