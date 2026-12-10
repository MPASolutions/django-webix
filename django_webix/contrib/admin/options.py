import copy
from collections.abc import Callable
from functools import wraps
from typing import TYPE_CHECKING

from django import forms

if TYPE_CHECKING:
    from django_webix.contrib.admin.sites import AdminWebixSite
from django.apps import apps
from django.conf import settings
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured, PermissionDenied
from django.db import models
from django.db.models import Case, Field, QuerySet, When
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import URLPattern, path
from django.utils.decorators import method_decorator
from django.utils.html import escapejs
from django.utils.text import capfirst
from django.utils.translation import gettext as _
from django.views.generic import View
from django_webix.utils.decorators import script_login_required
from django_webix.utils.layers import get_layers
from django_webix.views.generic.base import WebixPermissionsBaseMixin
from django_webix.views.generic.wizard import WebixWizardView


class FieldDisplayConfig:
    """Configuration result for a field's list display settings."""

    __slots__ = (
        "editor",
        "filter_type",
        "filter_option",
        "format_type",
        "column_template",
        "extra_filter_options",
    )

    def __init__(
        self,
        editor: str = "",
        filter_type: str = "icontains",
        filter_option: str | None = None,
        format_type: str | None = None,
        column_template: str = "",
        extra_filter_options: str = "",
    ):
        self.editor = editor
        self.filter_type = filter_type
        self.filter_option = filter_option
        self.format_type = format_type
        self.column_template = column_template
        self.extra_filter_options = extra_filter_options


def _handle_boolean_field(
    field_name: str,
    model_field: Field,
    admin: "ModelWebixAdmin",
) -> FieldDisplayConfig:
    return FieldDisplayConfig(
        editor='editor:"select",collection: {}_options'.format(field_name),
        filter_type="",
        filter_option="serverSelectFilter" if admin.enable_json_loading else "selectFilter",
        extra_filter_options=(
            "options:[{id: 'True', value: '" + _("Yes") + "'}, {id: 'False', value: '" + _("No") + "'}] "
        ),
        column_template="template:custom_checkbox_yesnonone",
    )


def _handle_datetime_field(
    field_name: str,
    model_field: Field,
    admin: "ModelWebixAdmin",
) -> FieldDisplayConfig:
    return FieldDisplayConfig(
        editor='editor:"datetime"',
        filter_type="range",
        filter_option="serverDateRangeFilter" if admin.enable_json_loading else "dateRangeFilter",
        format_type="webix.i18n.fullDateFormatStr",
        column_template=(
            "template:function(obj){{"
            "if (obj.{field_name}===null) {{"
            'return ""'
            "}} else {{"
            "return this.format(new Date(obj.{field_name})) "
            "}} "
            "}}"
        ).format(field_name=field_name),
    )


def _handle_date_field(
    field_name: str,
    model_field: Field,
    admin: "ModelWebixAdmin",
) -> FieldDisplayConfig:
    return FieldDisplayConfig(
        editor='editor:"date"',
        filter_type="range",
        filter_option="serverDateRangeFilter" if admin.enable_json_loading else "dateRangeFilter",
        format_type="webix.i18n.dateFormatStr",
    )


# Registry mapping model field types to their handler functions.
# Order matters: DateTimeField must come before DateField (subclass check).
FIELD_DISPLAY_HANDLERS: list[tuple[type, Callable[..., FieldDisplayConfig]]] = [
    (models.BooleanField, _handle_boolean_field),
    (models.DateTimeField, _handle_datetime_field),
    (models.DateField, _handle_date_field),
]


class ModelWebixAdminPermissionsMixin(WebixPermissionsBaseMixin):
    """
    A mixin for handling permissions in Django Webix admin views.

    This mixin extends `WebixPermissionsBaseMixin` to provide permission checks
    for Django admin views. It delegates permission checks to the parent class
    if a view is provided, otherwise it uses its own methods.
    """

    def has_add_permission(self, view, request: HttpRequest) -> bool:
        if view is not None:
            return super(view.__class__, view).has_add_permission(request)
        else:
            return self._has_add_permission(request)

    def has_change_permission(self, view, request: HttpRequest, obj: models.Model | None = None) -> bool:
        if view is not None:
            return super(view.__class__, view).has_change_permission(request, obj)
        else:
            return self._has_change_permission(request, obj)

    def has_delete_permission(self, view, request: HttpRequest, obj: models.Model | None = None) -> bool:
        if view is not None:
            return super(view.__class__, view).has_delete_permission(request, obj)
        else:
            return self._has_delete_permission(request, obj)

    def has_view_permission(self, view, request: HttpRequest, obj: models.Model | None = None) -> bool:
        if view is not None:
            return super(view.__class__, view).has_view_permission(request, obj)
        else:
            return self._has_view_permission(request, obj)

    def get_info_no_add_permission(self, view, has_permission: bool, request: HttpRequest) -> str | None:
        if view is not None:
            return super(view.__class__, view).get_info_no_add_permission(has_permission, request)
        else:
            return self._get_info_no_add_permission(has_permission, request)

    def get_info_no_change_permission(
        self, view, has_permission: bool, request: HttpRequest, obj: models.Model | None = None
    ) -> str | None:
        if view is not None:
            return super(view.__class__, view).get_info_no_change_permission(has_permission, request, obj)
        else:
            return self._get_info_no_change_permission(has_permission, request, obj)

    def get_info_no_delete_permission(
        self, view, has_permission: bool, request: HttpRequest, obj: models.Model | None = None
    ) -> str | None:
        if view is not None:
            return super(view.__class__, view).get_info_no_delete_permission(has_permission, request, obj)
        else:
            return self._get_info_no_delete_permission(has_permission, request, obj)

    def get_info_no_view_permission(
        self, view, has_permission: bool, request: HttpRequest, obj: models.Model | None = None
    ) -> str | None:
        if view is not None:
            return super(view.__class__, view).get_info_no_view_permission(has_permission, request, obj)
        else:
            return self._get_info_no_view_permission(has_permission, request, obj)


class ModelWebixAdmin(ModelWebixAdminPermissionsMixin):
    """
    The main class for configuring Django Webix admin views.

    This class extends `ModelWebixAdminPermissionsMixin` and provides a comprehensive
    configuration for Django Webix admin views, including settings for templates,
    permissions, buttons, and URLs.
    """

    # WEBIX VIEWS (for fully override)
    create_view = None  #: Custom view for creating objects: a wizard gets the urls and permissions of the admin.
    update_view = None  #: Custom view for updating objects: a wizard gets the urls and permissions of the admin.
    delete_view = None  #: Custom view for deleting objects.
    list_view = None  #: Custom view for listing objects.

    # JS TEMPLATES
    add_form_template = None  #: Custom template for the add form.
    change_form_template = None  #: Custom template for the change form.
    change_list_template = None  #: Custom template for the list view.
    delete_template = None  #: Custom template for the delete view.

    # CREATE AND UPDATE SETTINGS
    enable_button_save_continue = True  #: Enable the "Save and Continue" button.
    enable_button_save_addanother = True  #: Enable the "Save and Add Another" button.
    enable_button_save_gotolist = True  #: Enable the "Save and Go to List" button.
    enable_button_save_continue_create = None  #: Override for the "Save and Continue" button in create view.
    enable_button_save_addanother_create = None  #: Override for the "Save and Add Another" button in create view.
    enable_button_save_gotolist_create = None  #: Override for the "Save and Go to List" button in create view.
    enable_button_save_continue_update = None  #: Override for the "Save and Continue" button in update view.
    enable_button_save_addanother_update = None  #: Override for the "Save and Add Another" button in update view.
    enable_button_save_gotolist_update = None  #: Override for the "Save and Go to List" button in update view.
    label_button_save_continue_create = None  #: Label for the "Save and Continue" button in create view.
    label_button_save_continue_update = None  #: Label for the "Save and Continue" button in update view.

    # DJANGO WEBIX FORM: OPTION 1
    autocomplete_fields = []  #: List of fields to enable autocomplete.
    readonly_fields = []  #: List of fields to mark as read-only.
    fields = None  #: List of fields to include in the form.
    exclude = None  #: List of fields to exclude from the form.

    # DJANGO WEBIX FORM: OPTION 2
    form = None  #: Custom form for all views.
    form_create = None  #: Custom form for the create view.
    form_update = None  #: Custom form for the update view.
    form_mobile = None  #: Custom form for mobile devices.
    form_create_mobile = None  #: Custom form for the create view on mobile devices.
    form_update_mobile = None  #: Custom form for the update view on mobile devices.
    template_form_style = None  #: Style of the form template.
    label_width = None  #: Width of the label.
    suggest_width = None  #: Width of the suggest dropdown.
    label_align = "left"  #: Alignment of the label.
    inlines = []  #: List of inline formsets.
    errors_on_popup = False  #: Display errors in a popup.

    # LIST SETTINGS
    ordering = None  #: Default ordering for the list view.
    actions = []  #: List of actions available in the list view.
    list_display = []  #: List of fields to display in the list view.
    list_display_mobile = []  #: List of fields to display in the list view on mobile devices.
    list_display_header = {}  #: Custom headers for the list view.
    extra_header = {}  #: Extra header configurations.
    list_editable = []  #: List of fields that are editable in the list view.
    list_editable_mode = "field"  #: Mode for editing fields in the list view.
    list_lookup_paths = []  #: Paths the client can filter and sort on besides the columns.
    enable_json_loading = True  #: Enable JSON loading for the list view.
    paginate_count_default = 100  #: Default number of items per page.
    pk_field = None  #: Primary key field for the model.
    title = None  #: Title for the list view.
    enable_column_copy = True  #: Enable the copy column feature.
    model_copy_fields = None  #: Fields to copy when creating a new object.
    inlines_copy_fields = None  #: Fields to copy for inlines when creating a new object.
    enable_column_delete = True  #: Enable the delete column feature.
    column_delete_hidden_field = None  #: Row field that hides the delete command where it is true.
    enable_row_click = True  #: Enable row click actions.
    type_row_click = "single"  #: Type of row click action.
    enable_actions = True  #: Enable actions in the list view.
    remove_disabled_buttons = False  #: Remove disabled buttons from the UI.
    enable_column_webgis = True  #: Enable WebGIS column features.

    # QUERYSET OPTIMIZATION
    list_select_related = []  #: FK/OneToOne fields to select_related in list queryset.
    list_prefetch_related = []  #: M2M/reverse FK fields to prefetch_related in list queryset.

    # permission custom
    only_superuser = False  #: Show the menu entry to superusers only.
    only_superuser_views = False  #: Restrict every view of the admin to superusers only.

    def __init__(self, model: type[models.Model], admin_site: "AdminWebixSite"):
        """
        Initializes the `ModelWebixAdmin` class.

        Args:
            model (Model): The Django model associated with the admin.
            admin_site (AdminSite): The admin site instance.
        """
        self.model = model
        self.opts = model._meta
        self.admin_site = admin_site
        super().__init__()

    def __str__(self) -> str:
        _str = "%s.%s" % (self.model._meta.app_label, self.__class__.__name__)
        if self.get_prefix() is not None:
            _str += ".%s" % self.get_prefix()
        return _str

    def get_inlines(self, view, object: models.Model, request: HttpRequest) -> list:
        """
        Retrieves the inline formsets for the view.

        Args:
            view (View): The view instance.
            object (Model): The model instance.
            request (HttpRequest): The HTTP request object.

        Returns:
            list: A list of inline formsets.
        """
        _inlines = copy.deepcopy(self.inlines)
        if apps.is_installed("django_webix.contrib.extra_fields"):
            from django_webix.contrib.extra_fields.models_mixin import ExtraFieldsModel

            if issubclass(self.model, ExtraFieldsModel):
                from django_webix.contrib.extra_fields.dwadmin_inline_utils import (
                    ModelFieldValueInline,
                    has_model_fields,
                )

                if has_model_fields(self.model):
                    _inlines.append(ModelFieldValueInline)
        return _inlines

    def is_enable_button_save_continue(self, view, request: HttpRequest) -> bool:
        return super(view.__class__, view).is_enable_button_save_continue(request)

    def is_enable_button_save_addanother(self, view, request: HttpRequest) -> bool:
        return super(view.__class__, view).is_enable_button_save_addanother(request)

    def is_enable_button_save_gotolist(self, view, request: HttpRequest) -> bool:
        return super(view.__class__, view).is_enable_button_save_gotolist(request)

    def is_enable_row_click(self, request: HttpRequest) -> bool:
        return self.enable_row_click

    def get_extra_context(self, view=None, request: HttpRequest | None = None) -> dict:
        return {}

    def get_label_width(self) -> int | None:
        return getattr(self, "label_width", None)

    def get_label_align(self) -> str | None:
        return getattr(self, "label_align", None)

    def get_suggest_width(self) -> int | None:
        return getattr(self, "suggest_width", None)

    def get_prefix(self) -> str | None:
        return getattr(self, "prefix", None)

    def get_model_copy_fields(self) -> list[str]:
        if self.model_copy_fields is not None:
            return self.model_copy_fields
        else:
            return self.get_form_fields()

    def get_template_form_style(self) -> str | None:
        return self.template_form_style

    def get_url_pattern_list(self) -> str:
        info = self.model._meta.app_label, self.model._meta.model_name
        pattern = "%s.%s.list" % info
        if self.get_prefix() not in ["", None]:
            pattern += ".%s" % self.get_prefix()
        return pattern

    def get_url_pattern_create(self) -> str:
        info = self.model._meta.app_label, self.model._meta.model_name
        pattern = "%s.%s.create" % info
        if self.get_prefix() not in ["", None]:
            pattern += ".%s" % self.get_prefix()
        return pattern

    def get_url_pattern_update(self) -> str:
        info = self.model._meta.app_label, self.model._meta.model_name
        pattern = "%s.%s.update" % info
        if self.get_prefix() not in ["", None]:
            pattern += ".%s" % self.get_prefix()
        return pattern

    def get_url_pattern_delete(self) -> str:
        info = self.model._meta.app_label, self.model._meta.model_name
        pattern = "%s.%s.delete" % info
        if self.get_prefix() not in ["", None]:
            pattern += ".%s" % self.get_prefix()
        return pattern

    def get_model_perms(self, request: HttpRequest) -> dict[str, bool]:
        """
        Retrieves a dictionary of all permissions for this model.

        Args:
            request (HttpRequest): The HTTP request object.

        Returns:
            dict: A dictionary with keys `add`, `change`, `delete`, and `view` mapping to the respective permissions.
        """
        return {
            "add": self.has_add_permission(view=None, request=request),
            "change": self.has_change_permission(view=None, request=request),
            "delete": self.has_delete_permission(view=None, request=request),
            "view": self.has_view_permission(view=None, request=request),
        }

    def has_module_permission(self, request: HttpRequest) -> bool:
        if self.only_superuser:
            if request.user.is_superuser:
                return True
            return False
        return super().has_module_permission(request)

    def has_only_superuser_views_permission(self, request: HttpRequest) -> bool:
        """
        Checks the `only_superuser_views` restriction: when it is set, only a superuser passes.

        The generated views call it before every permission check and `urls` applies it to every
        URL of the admin, custom views and extra URLs of `get_urls` included.
        """
        return not self.only_superuser_views or request.user.is_superuser

    def get_field_traverse(self, path: str) -> Field | str:
        """
        Traverses the model fields based on the provided path.

        Args:
            path (str): The path to traverse.

        Returns:
            Field: The field at the end of the path.
        """
        _next = self.model
        for j, key in enumerate(path.split("__")):
            if j == 0:
                try:
                    _next = _next._meta.get_field(key)
                except FieldDoesNotExist:
                    # VIEW MANAGE BY HERSELF
                    return key
            elif hasattr(_next, "related_model"):
                _next = _next.related_model._meta.get_field(key)
            else:
                raise Exception("TODO?")
        return _next

    def create_list_display(
        self,
        list_display: list[str | tuple[str, str]],
        view=None,
        request: HttpRequest | None = None,
        defaults: dict[str, str] | None = None,
    ) -> list[dict]:
        """
        Creates a list of fields to display in the list view.

        Args:
            list_display (list): The list of fields to display.
            view (View, optional): The ListView instance.
            request (HttpRequest, optional): The HTTP request object.
            defaults (dict, optional): Default configurations for the fields.

        Returns:
            list: A list of dictionaries containing the configurations for each field.
        """
        if defaults is None:
            defaults = {}
        _fields = []
        for j, field_name in enumerate(list_display):
            if field_name in self.list_display_header:
                _fields.append(self.list_display_header[field_name])  # NEW OVERRIDE HEADER MODALITY
            else:
                if type(field_name) in [list, set, tuple]:
                    field_pk = field_name[0]
                    field_name = field_name[1]
                else:
                    field_pk = None
                model_field = self.get_field_traverse(field_name)
                filter_type = "icontains"
                format_type = None
                extra_filter_options = ""
                filter_option = "serverFilter" if self.enable_json_loading else "textFilter"
                column_template = ""
                editor = ""
                extra_header = ""
                if "width" in defaults:
                    width_adapt = defaults["width"]
                else:
                    width_adapt = "fillspace:true, minWidth:150" if j == 0 else 'adjust:"all"'
                sort_option = "server" if self.enable_json_loading else "string"
                click_action = None
                footer = None
                if type(model_field) is str:
                    header_title = model_field
                else:
                    # if boolean then custom choices
                    header_title = capfirst(model_field.verbose_name)

                # Apply field-type-specific display config from handler registry
                _handled = False
                for _field_type, _handler in FIELD_DISPLAY_HANDLERS:
                    if issubclass(type(model_field), _field_type):
                        _config = _handler(field_name, model_field, self)
                        editor = _config.editor
                        filter_type = _config.filter_type
                        if _config.filter_option is not None:
                            filter_option = _config.filter_option
                        format_type = _config.format_type
                        column_template = _config.column_template
                        extra_filter_options = _config.extra_filter_options
                        _handled = True
                        break

                if not _handled and "__" in field_name:
                    try:
                        _first_field = self.model._meta.get_field(field_name.split("__")[0])
                    except FieldDoesNotExist:
                        pass
                    else:
                        if type(_first_field) is models.ForeignKey:
                            filter_type = "iexact"
                            editor = 'editor:"select", collection:{}_options'.format(field_name)
                            filter_option = "serverRichSelectFilter" if self.enable_json_loading else "selectFilter"
                            extra_filter_options = (
                                "options:{}_options ".format(field_name) if self.enable_json_loading else ""
                            )
                # if choices... the same of FK
                else:
                    editor = 'editor:"text"'
                    try:
                        _first_field = self.model._meta.get_field(field_name)
                    except FieldDoesNotExist:
                        pass
                    else:
                        if (
                            hasattr(_first_field, "choices") and _first_field.choices is not None
                        ) or self.extra_header.setdefault(field_name, {}).get("choice", False):
                            editor = 'editor:"select"'
                            extra_header = "collection: {}_options ".format(field_name)
                            filter_type = "iexact"
                            filter_option = "serverRichSelectFilter" if self.enable_json_loading else "selectFilter"
                            extra_filter_options = (
                                "options: {}_options ".format(field_name) if self.enable_json_loading else ""
                            )

                if (
                    issubclass(type(model_field), models.FloatField)
                    or issubclass(type(model_field), models.DecimalField)
                    or issubclass(type(model_field), models.IntegerField)
                ):
                    if extra_header != "":
                        extra_header += ","
                    extra_header += " css:{'text-align':'right'}"
                    filter_type = "numbercompare"

                if field_name in self.extra_header:  # TO BE REMOVED IN FUTURE
                    conf_header = self.extra_header.get(field_name, {})
                    if "header_title" in conf_header:
                        header_title = conf_header.get("header_title", "")
                    if "extra" in conf_header:
                        extra_header = conf_header.get("extra", "")
                    if "width_adapt" in conf_header:
                        width_adapt = conf_header.get("width_adapt", "")
                    if "filter_option" in conf_header:
                        filter_option = conf_header.get("filter_option", "")
                    if "filter_type" in conf_header:
                        filter_type = conf_header.get("filter_type", "")
                    if "click_action" in conf_header:
                        click_action = conf_header.get("click_action", "")
                    if "column_template" in conf_header:
                        column_template = conf_header.get("column_template", "")
                    if "extra_filter_options" in conf_header:
                        extra_filter_options = conf_header.get("extra_filter_options", "")
                    if "footer" in conf_header:
                        footer = conf_header.get("footer", None)
                if field_name not in self.get_list_editable(view=view, request=request):
                    editor = ""

                if "extra_header" in defaults:
                    if extra_header != "":
                        extra_header += ","
                    extra_header += defaults["extra_header"]

                # Escape string values for safe JS interpolation
                _escaped_header = escapejs(str(header_title))

                field_list = {
                    "field_type": type(model_field),
                    "field_name": field_name,
                    "datalist_column": """{{id: "{field_name}",
                header: [{{text:{header_icon}+"{header_title}"}}, {{content: "{filter}" {extra_filter_options}}}],
                {width_adapt},
                adjustBatch: {adjust_batch},
                sort: "{sort_option}",
                {format_type}
                serverFilterType: "{filter_type}",
                {column_template}
                {editor}
                {extra_header} }}""".format(
                        field_name=field_name,
                        header_icon="editheadericon" if editor != "" else '""',
                        header_title=_escaped_header,
                        filter=filter_option,
                        format_type=" format: " + format_type + ", " if format_type is not None else "",
                        extra_filter_options=(
                            extra_filter_options if extra_filter_options == "" else " , " + extra_filter_options
                        ),
                        width_adapt=width_adapt,
                        adjust_batch=self.paginate_count_default,
                        sort_option=sort_option,
                        filter_type=filter_type,
                        column_template=column_template if column_template == "" else column_template + ", ",
                        editor=editor if editor == "" else editor + ", ",
                        extra_header=extra_header,
                    ),
                }
                if field_pk is not None:
                    field_list.update({"field_pk": field_pk})
                if footer is not None:
                    field_list.update({"footer": footer})
                if click_action is not None:
                    field_list["click_action"] = click_action
                _fields.append(field_list)
        return _fields

    def get_list_editable(self, view=None, request: HttpRequest | None = None) -> list[str]:
        return self.list_editable

    def get_list_display_extra_fields(self, view=None, request: HttpRequest | None = None) -> list[dict]:
        _model_list_display = []
        if apps.is_installed("django_webix.contrib.extra_fields"):
            from django_webix.contrib.extra_fields.models_mixin import ExtraFieldsModel

            if issubclass(self.model, ExtraFieldsModel):
                if getattr(settings, "WEBIX_EXTRA_FIELDS_ENABLE_CACHE", False):

                    from django.contrib.contenttypes.models import ContentType
                    from django.core.cache import cache
                    from django_webix.contrib.extra_fields.models import ModelField

                    content_type_pk = ContentType.objects.get_for_model(self.model).pk
                    cached_fields = cache.get("django_webix_extra_fields", {})
                    field_configs = cached_fields.get(content_type_pk) if cached_fields else None
                    if field_configs is not None:
                        model_fields_names = []
                        for field_config in field_configs:
                            model_fields_names.append(field_config["field_name"])

                        _model_list_display += self.create_list_display(
                            sorted(model_fields_names),
                            view=view,
                            request=request,
                            defaults={"width": 'adjust:"all"', "extra_header": "hidden:true"},
                        )
                else:

                    from django.contrib.contenttypes.models import ContentType
                    from django_webix.contrib.extra_fields.models import ModelField

                    content_type_pk = ContentType.objects.get_for_model(self.model).pk
                    model_fields_names = (
                        ModelField.objects.filter(content_type_id=content_type_pk)
                        .annotate(
                            has_choice=Case(
                                When(modelfieldchoice__isnull=False, then=1),
                                default=0,
                                output_field=models.BooleanField(),
                            )
                        )
                        .values_list("field_name", "has_choice")
                        .distinct()
                        .order_by("field_name")
                    )
                    _model_list_display += self.create_list_display(
                        model_fields_names.values_list("field_name", flat=True),
                        view=view,
                        request=request,
                        defaults={"width": 'adjust:"all"', "extra_header": "hidden:true"},
                    )
        return _model_list_display

    def get_list_display(self, view=None, request: HttpRequest | None = None) -> list[dict | str]:
        if request is not None and request.user_agent.is_mobile and len(self.list_display_mobile) > 0:
            _list_display = self.list_display_mobile
        else:
            _list_display = self.list_display

        if _list_display == [] or type(_list_display[0]) is str:
            _model_list_display = self.create_list_display(_list_display, view=view, request=request)
        else:
            _model_list_display = list(_list_display)

        # extra_fields columns
        _model_list_display.extend(self.get_list_display_extra_fields(view=view, request=request))

        return _model_list_display

    def get_queryset(self, view=None, request: HttpRequest | None = None) -> QuerySet:
        """
        Retrieves the queryset for the list view.

        Args:
            view (View, optional): The view instance.
            request (HttpRequest, optional): The HTTP request object.

        Returns:
            QuerySet: The queryset for the list view.
        """
        qs = self.model._default_manager.all()
        if self.list_select_related:
            qs = qs.select_related(*self.list_select_related)
        if self.list_prefetch_related:
            qs = qs.prefetch_related(*self.list_prefetch_related)
        return qs

    def get_form_fields(self) -> list[str]:
        """
        Retrieves the fields to include in the form.

        Returns:
            list: A list of fields to include in the form.
        """
        _fields = []
        for _field in self.model._meta.fields + self.model._meta.many_to_many:
            if (
                type(_field) is not models.AutoField
                and (self.exclude is None or _field.name not in self.exclude)
                and _field.editable is True
            ):
                if self.fields is not None and len(self.fields) > 0:
                    if _field.name in self.fields:
                        _fields.append(_field.name)
                else:
                    _fields.append(_field.name)
        return _fields

    # ---- View factory helpers ----

    def _build_dispatch_attrs(self, has_history_redirect: bool = True) -> dict:
        """Build dispatch method attrs, delegating to admin.dispatch if defined."""
        _admin = self
        attrs: dict = {}

        if hasattr(_admin, "dispatch"):

            def dispatch(self, *args, **kwargs) -> HttpResponse:
                kwargs.update({"view": self})
                if has_history_redirect and hasattr(settings, "WEBIX_HISTORY_ENABLE"):
                    try:
                        return _admin.dispatch(*args, **kwargs)
                    except Http404:
                        # no list to go back to: the object is out of the queryset, keep the 404
                        url_list = self.get_url_list()
                        if url_list is None:
                            raise
                        return HttpResponseRedirect(url_list)
                else:
                    return _admin.dispatch(*args, **kwargs)

            attrs["dispatch"] = dispatch
        elif has_history_redirect:

            def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
                if hasattr(settings, "WEBIX_HISTORY_ENABLE"):
                    try:
                        return super(self.__class__, self).dispatch(request, *args, **kwargs)
                    except Http404:
                        # no list to go back to: the object is out of the queryset, keep the 404
                        url_list = self.get_url_list()
                        if url_list is None:
                            raise
                        return HttpResponseRedirect(url_list)
                else:
                    return super(self.__class__, self).dispatch(request, *args, **kwargs)

            attrs["dispatch"] = dispatch

        return attrs

    def _build_common_view_attrs(self) -> dict:
        """Build attributes shared by all admin views (Create, Update, Delete, List)."""
        _admin = self
        attrs: dict = {}

        # Prefix and URL patterns
        attrs["admin_prefix"] = _admin.get_prefix()

        def get_view_prefix(self) -> str:
            if self.admin_prefix is not None:
                return "{}_{}_{}_".format(self.admin_prefix, self.model._meta.app_label, self.model._meta.model_name)
            else:
                return "{}_{}_".format(self.model._meta.app_label, self.model._meta.model_name)

        attrs["get_view_prefix"] = get_view_prefix

        attrs["url_pattern_list"] = "{}:{}".format(_admin.admin_site.urls_namespace, _admin.get_url_pattern_list())
        attrs["url_pattern_create"] = "{}:{}".format(_admin.admin_site.urls_namespace, _admin.get_url_pattern_create())
        attrs["url_pattern_update"] = "{}:{}".format(_admin.admin_site.urls_namespace, _admin.get_url_pattern_update())
        attrs["url_pattern_delete"] = "{}:{}".format(_admin.admin_site.urls_namespace, _admin.get_url_pattern_delete())

        attrs["model"] = _admin.model

        # Permissions
        attrs["add_permission"] = _admin.add_permission
        attrs["change_permission"] = _admin.change_permission
        attrs["delete_permission"] = _admin.delete_permission
        attrs["view_permission"] = _admin.view_permission
        attrs["view_or_change_permission"] = _admin.view_or_change_permission
        attrs["module_permission"] = _admin.module_permission

        def has_add_permission(self, request: HttpRequest) -> bool:
            if not _admin.has_only_superuser_views_permission(request):
                return False
            return _admin.has_add_permission(view=self, request=request)

        def has_change_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
            if not _admin.has_only_superuser_views_permission(request):
                return False
            return _admin.has_change_permission(view=self, request=request, obj=obj)

        def has_delete_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
            if not _admin.has_only_superuser_views_permission(request):
                return False
            return _admin.has_delete_permission(view=self, request=request, obj=obj)

        def has_view_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
            if not _admin.has_only_superuser_views_permission(request):
                return False
            return _admin.has_view_permission(view=self, request=request, obj=obj)

        attrs["has_add_permission"] = has_add_permission
        attrs["has_change_permission"] = has_change_permission
        attrs["has_delete_permission"] = has_delete_permission
        attrs["has_view_permission"] = has_view_permission

        attrs["get_failure_add_related_objects"] = _admin.get_failure_add_related_objects
        attrs["get_failure_change_related_objects"] = _admin.get_failure_change_related_objects
        attrs["get_failure_delete_related_objects"] = _admin.get_failure_delete_related_objects
        attrs["get_failure_view_related_objects"] = _admin.get_failure_view_related_objects

        def get_info_no_add_permission(self, has_permission: bool, request: HttpRequest) -> str | None:
            return _admin.get_info_no_add_permission(self, has_permission, request)

        def get_info_no_change_permission(
            self, has_permission: bool, request: HttpRequest, obj: models.Model | None = None
        ) -> str | None:
            return _admin.get_info_no_change_permission(self, has_permission, request, obj=obj)

        def get_info_no_delete_permission(
            self, has_permission: bool, request: HttpRequest, obj: models.Model | None = None
        ) -> str | None:
            return _admin.get_info_no_delete_permission(self, has_permission, request, obj=obj)

        def get_info_no_view_permission(
            self, has_permission: bool, request: HttpRequest, obj: models.Model | None = None
        ) -> str | None:
            return _admin.get_info_no_view_permission(self, has_permission, request, obj=obj)

        attrs["get_info_no_add_permission"] = get_info_no_add_permission
        attrs["get_info_no_change_permission"] = get_info_no_change_permission
        attrs["get_info_no_delete_permission"] = get_info_no_delete_permission
        attrs["get_info_no_view_permission"] = get_info_no_view_permission

        attrs["remove_disabled_buttons"] = _admin.remove_disabled_buttons
        attrs["get_layers"] = _admin.get_layers
        if hasattr(_admin, "qxs_layers"):
            attrs["qxs_layers"] = _admin.qxs_layers

        # Queryset and context
        def get_queryset(self) -> QuerySet:
            return _admin.get_queryset(view=self, request=self.request)

        attrs["get_queryset"] = get_queryset

        def get_context_data(self, **kwargs) -> dict:
            context = super(self.__class__, self).get_context_data(**kwargs)
            context["urls_namespace"] = _admin.admin_site.urls_namespace
            context.update(_admin.get_extra_context(view=self, request=self.request))
            return context

        attrs["get_context_data"] = get_context_data

        return attrs

    def _build_url_override_attrs(self) -> dict:
        """Build conditional URL override methods."""
        _admin = self
        attrs: dict = {}

        if hasattr(_admin, "get_container_id"):

            def get_container_id(self, request: HttpRequest) -> str:
                return _admin.get_container_id(view=self, request=request)

            attrs["get_container_id"] = get_container_id

        if hasattr(_admin, "get_url_create_kwargs"):

            def get_url_create_kwargs(self) -> str:
                return _admin.get_url_create_kwargs(view=self)

            attrs["get_url_create_kwargs"] = get_url_create_kwargs

        if hasattr(_admin, "get_url_create"):

            def get_url_create(self) -> str:
                return _admin.get_url_create(view=self)

            attrs["get_url_create"] = get_url_create

        if hasattr(_admin, "get_url_update"):

            def get_url_update(self, obj: models.Model | None = None) -> str:
                return _admin.get_url_update(view=self, obj=obj)

            attrs["get_url_update"] = get_url_update

        if hasattr(_admin, "get_url_delete"):

            def get_url_delete(self, obj: models.Model | None = None) -> str:
                return _admin.get_url_delete(view=self, obj=obj)

            attrs["get_url_delete"] = get_url_delete

        if hasattr(_admin, "get_url_list"):

            def get_url_list(self) -> str:
                return _admin.get_url_list(view=self)

            attrs["get_url_list"] = get_url_list

        if hasattr(_admin, "get_success_url"):

            def get_success_url(self, next_step: str | None = None) -> str:
                return _admin.get_success_url(view=self, next_step=next_step)

            attrs["get_success_url"] = get_success_url

        if hasattr(_admin, "response_valid"):

            def response_valid(self, view=None, success_url: str | None = None, **kwargs) -> HttpResponse:
                return _admin.response_valid(view=self, success_url=success_url, **kwargs)

            attrs["response_valid"] = response_valid

        return attrs

    def _build_form_view_attrs(self, view_type: str) -> dict:
        """Build attributes specific to Create/Update views.

        Args:
            view_type: Either 'create' or 'update'.
        """
        _admin = self
        attrs: dict = {}

        def get_form_class(self) -> type:
            return _admin.get_form_class(view=self)

        attrs["get_form_class"] = get_form_class
        attrs["template_style"] = _admin.get_template_form_style()
        attrs["inlines"] = _admin.inlines

        def is_enable_button_save_continue(self, request: HttpRequest) -> bool:
            return _admin.is_enable_button_save_continue(view=self, request=request)

        def is_enable_button_save_addanother(self, request: HttpRequest) -> bool:
            return _admin.is_enable_button_save_addanother(view=self, request=request)

        def is_enable_button_save_gotolist(self, request: HttpRequest) -> bool:
            return _admin.is_enable_button_save_gotolist(view=self, request=request)

        attrs["is_enable_button_save_continue"] = is_enable_button_save_continue
        attrs["is_enable_button_save_addanother"] = is_enable_button_save_addanother
        attrs["is_enable_button_save_gotolist"] = is_enable_button_save_gotolist

        attrs["errors_on_popup"] = _admin.errors_on_popup
        attrs["model_copy_fields"] = _admin.get_model_copy_fields()

        # Button enable settings (create vs update specific)
        if view_type == "create":
            attrs["enable_button_save_continue"] = (
                _admin.enable_button_save_continue_create
                if _admin.enable_button_save_continue_create is not None
                else _admin.enable_button_save_continue
            )
            attrs["enable_button_save_addanother"] = (
                _admin.enable_button_save_addanother_create
                if _admin.enable_button_save_addanother_create is not None
                else _admin.enable_button_save_addanother
            )
            attrs["enable_button_save_gotolist"] = (
                _admin.enable_button_save_gotolist_create
                if _admin.enable_button_save_gotolist_create is not None
                else _admin.enable_button_save_gotolist
            )
            attrs["label_button_save_continue"] = _admin.label_button_save_continue_create
        else:
            attrs["enable_button_save_continue"] = (
                _admin.enable_button_save_continue_update
                if _admin.enable_button_save_continue_update is not None
                else _admin.enable_button_save_continue
            )
            attrs["enable_button_save_addanother"] = (
                _admin.enable_button_save_addanother_update
                if _admin.enable_button_save_addanother_update is not None
                else _admin.enable_button_save_addanother
            )
            attrs["enable_button_save_gotolist"] = (
                _admin.enable_button_save_gotolist_update
                if _admin.enable_button_save_gotolist_update is not None
                else _admin.enable_button_save_gotolist
            )
            attrs["label_button_save_continue"] = _admin.label_button_save_continue_update

        # Conditional form hooks
        for method_name in (
            "get_form",
            "get_form_kwargs",
            "forms_valid",
            "pre_forms_valid",
            "post_form_save",
            "post_forms_valid",
            "inlines_save",
            "get_initial",
            "get_inlines",
        ):
            if hasattr(_admin, method_name):
                _method = getattr(_admin, method_name)
                if method_name == "get_form":

                    def _make_get_form(m: Callable) -> Callable:
                        def get_form(self, form_class: type | None = None) -> type:
                            return m(view=self, form_class=form_class)

                        return get_form

                    attrs[method_name] = _make_get_form(_method)
                elif method_name == "get_form_kwargs":

                    def _make_get_form_kwargs(m: Callable) -> Callable:
                        def get_form_kwargs(self) -> dict:
                            return m(view=self)

                        return get_form_kwargs

                    attrs[method_name] = _make_get_form_kwargs(_method)
                elif method_name in ("forms_valid", "pre_forms_valid", "post_form_save", "post_forms_valid"):

                    def _make_form_hook(m: Callable) -> Callable:
                        def form_hook(self, form: "forms.BaseForm", inlines: list, **kwargs) -> HttpResponse | None:
                            return m(view=self, form=form, inlines=inlines, **kwargs)

                        return form_hook

                    attrs[method_name] = _make_form_hook(_method)
                elif method_name == "inlines_save":

                    def _make_inlines_save(m: Callable) -> Callable:
                        def inlines_save(self, inlines: list):
                            return m(view=self, inlines=inlines)

                        return inlines_save

                    attrs[method_name] = _make_inlines_save(_method)
                elif method_name == "get_initial":

                    def _make_get_initial(m: Callable) -> Callable:
                        def get_initial(self) -> dict:
                            return m(view=self)

                        return get_initial

                    attrs[method_name] = _make_get_initial(_method)
                elif method_name == "get_inlines":

                    def _make_get_inlines(m: Callable) -> Callable:
                        def get_inlines(self) -> list:
                            return m(view=self, object=self.object, request=self.request)

                        return get_inlines

                    attrs[method_name] = _make_get_inlines(_method)

        return attrs

    def get_form_class(self, view=None) -> type:
        from django_webix.views import WebixCreateView, WebixUpdateView

        _is_mobile = view is not None and view.request is not None and view.request.user_agent.is_mobile
        _admin = self
        if self.form:
            if _is_mobile and self.form_mobile is not None:
                return self.form_mobile
            else:
                return self.form
        elif issubclass(type(view), WebixCreateView) and self.form_create is not None:
            if _is_mobile and self.form_create_mobile is not None:
                return self.form_create_mobile
            else:
                return self.form_create
        elif issubclass(type(view), WebixUpdateView) and self.form_update is not None:
            if _is_mobile and self.form_update_mobile is not None:
                return self.form_update_mobile
            else:
                return self.form_update
        else:
            from django_webix.forms import WebixModelForm

            class WebixAdminCreateUpdateForm(WebixModelForm):

                class Meta:
                    localized_fields = "__all__"
                    model = _admin.model
                    fields = _admin.get_form_fields()

                def __init__(self, *args, **kwargs):
                    super().__init__(*args, **kwargs)
                    self.readonly_fields = _admin.readonly_fields
                    self.autocomplete_fields = _admin.autocomplete_fields
                    if _admin.get_label_width() is not None:
                        self.label_width = _admin.get_label_width()
                    if _admin.get_label_align() is not None:
                        self.label_align = _admin.get_label_align()
                    if _admin.get_suggest_width() is not None:
                        self.suggest_width = _admin.get_suggest_width()
                    if (qxs_layers := getattr(_admin, "qxs_layers", None)) is not None:
                        self.qxs_layers = qxs_layers

            return WebixAdminCreateUpdateForm

    def get_layers(self, area: str | None = None) -> list:
        """
        Function to obtain list of layers
        :param area: 'columns_list' or 'actions_list' or None
        :return: list of layers
        """
        layers = []
        if getattr(self, "model", None) is not None:
            layers = get_layers(getattr(self, "model", None), getattr(self, "qxs_layers", None))
        return layers

    def get_add_view(self) -> type:
        """
        Retrieves the view for creating objects.

        Returns:
            View: The view for creating objects.
        """
        if self.create_view is not None and issubclass(self.create_view, WebixWizardView):
            # Once the first step saves the root, the next steps open on the update url: it must open a wizard
            if self.create_view.save_each_step and (
                not self.enable_url_update or not issubclass(self.get_change_view(), WebixWizardView)
            ):
                raise ImproperlyConfigured(
                    f"{type(self).__name__}: a wizard that saves at every step needs a wizard on the update url"
                )
            return self.get_wizard_view(self.create_view)
        if self.create_view is not None:
            return self.create_view

        from django_webix.views import WebixCreateView

        attrs: dict = {}
        attrs.update(self._build_dispatch_attrs(has_history_redirect=True))
        attrs.update(self._build_common_view_attrs())
        attrs.update(self._build_url_override_attrs())
        attrs.update(self._build_form_view_attrs(view_type="create"))

        if self.add_form_template is not None:
            attrs["template_name"] = self.add_form_template

        WebixAdminCreateView = type("WebixAdminCreateView", (WebixCreateView,), attrs)
        WebixAdminCreateView = method_decorator(script_login_required, name="dispatch")(WebixAdminCreateView)
        return WebixAdminCreateView

    def get_change_view(self) -> type:
        """
        Retrieves the view for updating objects.

        Returns:
            View: The view for updating objects.
        """
        if self.update_view is not None and issubclass(self.update_view, WebixWizardView):
            return self.get_wizard_view(self.update_view)
        if self.update_view is not None:
            return self.update_view

        from django_webix.views import WebixUpdateView

        attrs: dict = {}
        attrs.update(self._build_dispatch_attrs(has_history_redirect=True))
        attrs.update(self._build_common_view_attrs())
        attrs.update(self._build_url_override_attrs())
        attrs.update(self._build_form_view_attrs(view_type="update"))

        if self.change_form_template is not None:
            attrs["template_name"] = self.change_form_template

        WebixAdminUpdateView = type("WebixAdminUpdateView", (WebixUpdateView,), attrs)
        WebixAdminUpdateView = method_decorator(script_login_required, name="dispatch")(WebixAdminUpdateView)
        return WebixAdminUpdateView

    def get_wizard_view(self, wizard_view: type) -> type:
        """
        Retrieves the wizard view of the create or update url, with the url names, the permissions and the
        queryset of the admin.

        Args:
            wizard_view (type): The WebixWizardView subclass set in create_view or update_view.

        Returns:
            View: The wizard view.
        """
        _admin = self
        attrs: dict = {}
        attrs.update(self._build_dispatch_attrs(has_history_redirect=True))
        attrs.update(self._build_common_view_attrs())
        attrs.update(self._build_url_override_attrs())
        # Finish goes where the wizard says: get_success_url and response_valid of the admin are written for a view
        # with one object, the steps keep their own
        attrs.pop("get_success_url", None)
        attrs.pop("response_valid", None)

        def get_step_extra_context(self, view: View) -> dict:
            """Namespace and extra context of the admin on the page of every step"""
            context = {"urls_namespace": _admin.admin_site.urls_namespace}
            context.update(_admin.get_extra_context(view=view, request=view.request))
            return context

        attrs["get_step_extra_context"] = get_step_extra_context

        WebixAdminWizardView = type("WebixAdminWizardView", (wizard_view,), attrs)
        WebixAdminWizardView = method_decorator(script_login_required, name="dispatch")(WebixAdminWizardView)
        return WebixAdminWizardView

    def get_delete_view(self) -> type:
        """
        Retrieves the view for deleting objects.

        Returns:
            View: The view for deleting objects.
        """
        if self.delete_view is not None:
            return self.delete_view

        from django_webix.views import WebixDeleteView

        attrs: dict = {}
        attrs.update(self._build_dispatch_attrs(has_history_redirect=True))
        attrs.update(self._build_common_view_attrs())
        attrs.update(self._build_url_override_attrs())

        if self.delete_template is not None:
            attrs["template_name"] = self.delete_template

        WebixAdminDeleteView = type("WebixAdminDeleteView", (WebixDeleteView,), attrs)
        WebixAdminDeleteView = method_decorator(script_login_required, name="dispatch")(WebixAdminDeleteView)
        return WebixAdminDeleteView

    def is_actions_flexport_enable(self, view, request: HttpRequest) -> list | bool:
        if request.user_agent.is_mobile:
            return []
        return super(view.__class__, view).is_actions_flexport_enable(request=request)

    def get_list_view(self) -> type:
        """
        Retrieves the view for listing objects.

        Returns:
            View: The view for listing objects.
        """
        if self.list_view is not None:
            return self.list_view

        from django_webix.views import WebixListView

        _admin = self
        attrs: dict = {}

        # List view has simpler dispatch (no history redirect on 404)
        if hasattr(_admin, "dispatch"):

            def dispatch(self, *args, **kwargs) -> HttpResponse:
                kwargs.update({"view": self})
                return _admin.dispatch(*args, **kwargs)

            attrs["dispatch"] = dispatch

        attrs.update(self._build_common_view_attrs())
        attrs.update(self._build_url_override_attrs())

        # List-specific attributes
        if hasattr(_admin, "get_adjust_row_height"):

            def get_adjust_row_height(self, request: HttpRequest) -> bool:
                return _admin.get_adjust_row_height(view=self, request=request)

            attrs["get_adjust_row_height"] = get_adjust_row_height

        attrs["adjust_row_height"] = False
        attrs["pk_field"] = _admin.pk_field
        attrs["order_by"] = _admin.ordering
        attrs["actions"] = _admin.actions

        def is_actions_flexport_enable(self, request: HttpRequest) -> bool:
            return _admin.is_actions_flexport_enable(view=self, request=request)

        attrs["is_actions_flexport_enable"] = is_actions_flexport_enable

        if hasattr(_admin, "get_actions"):

            def get_actions(self) -> list:
                return _admin.get_actions(view=self)

            attrs["get_actions"] = get_actions

        if hasattr(_admin, "get_choices_filters"):

            def get_choices_filters(self, empty: bool = False) -> list:
                return _admin.get_choices_filters(view=self, empty=empty)

            attrs["get_choices_filters"] = get_choices_filters

        attrs["errors_on_popup"] = _admin.errors_on_popup
        attrs["enable_json_loading"] = _admin.enable_json_loading
        attrs["paginate_count_default"] = _admin.paginate_count_default
        attrs["title"] = _admin.title
        attrs["enable_column_copy"] = _admin.enable_column_copy
        attrs["enable_column_delete"] = _admin.enable_column_delete
        attrs["column_delete_hidden_field"] = _admin.column_delete_hidden_field
        attrs["enable_row_click"] = _admin.enable_row_click
        attrs["is_enable_row_click"] = _admin.is_enable_row_click
        attrs["type_row_click"] = _admin.type_row_click
        attrs["enable_actions"] = _admin.enable_actions
        attrs["enable_column_webgis"] = _admin.enable_column_webgis
        attrs["lookup_paths"] = _admin.list_lookup_paths

        if self.change_list_template is not None:
            attrs["template_name"] = self.change_list_template

        if hasattr(_admin, "get_footer"):

            def get_footer(self) -> dict:
                return _admin.get_footer(view=self)

            attrs["get_footer"] = get_footer

        # Override get_queryset for list (uses get_initial_queryset)
        def get_initial_queryset(self) -> QuerySet:
            return _admin.get_queryset(view=self, request=self.request)

        attrs["get_initial_queryset"] = get_initial_queryset
        # Remove the generic get_queryset set by _build_common_view_attrs
        attrs.pop("get_queryset", None)

        def get_fields_editable(self) -> list[str]:
            return _admin.get_list_editable(request=self.request)

        attrs["get_fields_editable"] = get_fields_editable

        if hasattr(_admin, "_get_objects_datatable_values"):

            def _get_objects_datatable_values(self, qs: QuerySet) -> list[dict]:
                return _admin._get_objects_datatable_values(view=self, qs=qs)

            attrs["_get_objects_datatable_values"] = _get_objects_datatable_values

        @property
        def fields_editable(self) -> list[str]:
            return _admin.list_editable

        attrs["fields_editable"] = fields_editable

        @property
        def fields(self) -> list[dict | str] | None:
            _fields = _admin.get_list_display(view=self, request=self.request)
            if len(_fields) > 0:
                return _fields
            else:
                return None

        attrs["fields"] = fields

        WebixAdminListView = type("WebixAdminListView", (WebixListView,), attrs)
        WebixAdminListView = method_decorator(script_login_required, name="dispatch")(WebixAdminListView)
        return WebixAdminListView

    enable_url_list = True
    enable_url_create = True
    enable_url_delete = True
    enable_url_update = True

    def get_urls(self) -> list[URLPattern]:
        """
        Retrieves the URL patterns for the admin views.

        Returns:
            list: A list of URL patterns.
        """
        _prefix = self.get_prefix()
        if _prefix not in [None, ""]:
            _prefix += "/"
        else:
            _prefix = ""

        _urls = []
        if self.enable_url_list is True:
            _urls.append(path(_prefix + "", self.get_list_view().as_view(), name=self.get_url_pattern_list()))
        if self.enable_url_create is True:
            _urls.append(path(_prefix + "create/", self.get_add_view().as_view(), name=self.get_url_pattern_create()))
        if self.enable_url_delete is True:
            _urls.append(
                path(
                    _prefix + "<str:pk>/delete/", self.get_delete_view().as_view(), name=self.get_url_pattern_delete()
                )
            )
        if self.enable_url_update is True:
            _urls.append(
                path(
                    _prefix + "<str:pk>/update/", self.get_change_view().as_view(), name=self.get_url_pattern_update()
                )
            )
        return _urls

    @property
    def urls(self) -> list[URLPattern]:
        """
        Retrieves the URL patterns for the admin views.

        Returns:
            list: A list of URL patterns.
        """
        if not self.only_superuser_views:
            return self.get_urls()
        # Each URL is wrapped, so custom views and extra URLs of get_urls are closed too
        _urls = []
        for url_pattern in self.get_urls():
            # An include() shares its patterns with whoever includes them: it cannot be wrapped here
            if not isinstance(url_pattern, URLPattern):
                raise ImproperlyConfigured(
                    "{}: only_superuser_views does not support include() in get_urls".format(type(self).__name__)
                )
            url_pattern.callback = self.only_superuser_views_required(url_pattern.callback)
            _urls.append(url_pattern)
        return _urls

    def only_superuser_views_required(self, view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
        """
        Wraps a view of the admin with the `only_superuser_views` restriction.

        The anonymous user is sent to the login as by the generated views, any other user
        that is not a superuser gets PermissionDenied as a user without permission.
        """

        @wraps(view)
        def wrapper(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            """Denies the request before the view runs."""
            if not self.has_only_superuser_views_permission(request):
                raise PermissionDenied(_("View permission is not allowed"))
            return view(request, *args, **kwargs)

        return script_login_required(wrapper)
