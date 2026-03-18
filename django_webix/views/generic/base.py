from typing import TYPE_CHECKING

from django.conf import settings
from django.db.models import Model
from django.http import HttpRequest

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractBaseUser
from django.urls import resolve, reverse
from django.urls.exceptions import NoReverseMatch
from django.utils.translation import gettext as _
from django.views.generic import TemplateView
from django.views.generic.edit import BaseFormView
from django_webix.utils.layers import get_layers


class WebixPermissionsBaseMixin:
    """
    A base mixin for handling permissions in Django Webix views.

    This mixin provides methods to check and manage permissions for CRUD operations (add, change, delete, view)
    on Django models. It also supports checking for related objects that might block these operations.

    Attributes:
        model (Model, optional): The Django model associated with the view.
        request (HttpRequest, optional): The HTTP request object.
        check_permissions (bool): Whether to enforce permission checks. Defaults to `True`.
        add_permission (bool, optional): Override for add permission.
        change_permission (bool, optional): Override for change permission.
        delete_permission (bool, optional): Override for delete permission.
        view_permission (bool, optional): Override for view permission.
        view_or_change_permission (bool, optional): Override for view or change permission.
        module_permission (bool, optional): Override for module-level permission.
        remove_disabled_buttons (bool): Whether to remove disabled buttons from the UI. Defaults to `False`.
    """

    model = None
    request = None
    check_permissions = True

    add_permission = None
    change_permission = None
    delete_permission = None
    view_permission = None
    view_or_change_permission = None
    module_permission = None

    _failure_add_related_objects = None
    _failure_change_related_objects = None
    _failure_delete_related_objects = None
    _failure_view_related_objects = None

    remove_disabled_buttons = False

    def get_failure_add_blocking_objects(self, request: HttpRequest) -> list[dict]:
        return []  # {'text': '', 'url': ''},

    def get_failure_change_blocking_objects(self, request: HttpRequest, obj: Model | None = None) -> list[dict]:
        return []

    def get_failure_delete_blocking_objects(self, request: HttpRequest, obj: Model | None = None) -> list[dict]:
        return []

    def get_failure_view_blocking_objects(self, request: HttpRequest, obj: Model | None = None) -> list[dict]:
        return []

    def get_failure_add_related_objects(self, request: HttpRequest) -> list[dict]:
        if self.model is not None:
            model_related_objects = getattr(self.model, "get_failure_add_related_objects", None)
            if model_related_objects is not None:
                return model_related_objects(request=request)
        return []

    def get_failure_change_related_objects(self, request: HttpRequest, obj: Model | None = None) -> list[dict]:
        if self.model is not None:
            model_related_objects = getattr(self.model, "get_failure_change_related_objects", None)
            if model_related_objects is not None:
                return model_related_objects(request=request, obj=obj)
        return []

    def get_failure_delete_related_objects(self, request: HttpRequest, obj: Model | None = None) -> list[dict]:
        if self.model is not None:
            model_related_objects = getattr(self.model, "get_failure_delete_related_objects", None)
            if model_related_objects is not None:
                return model_related_objects(request=request, obj=obj)
        return []

    def get_failure_view_related_objects(self, request: HttpRequest, obj: Model | None = None) -> list[dict]:
        if self.model is not None:
            model_related_objects = getattr(self.model, "get_failure_view_related_objects", None)
            if model_related_objects is not None:
                return model_related_objects(request=request, obj=obj)
        return []

    def has_add_django_user_permission(self, user: "AbstractBaseUser") -> bool:
        if self.model is not None:
            return user.has_perm("{}.add_{}".format(self.model._meta.app_label, self.model._meta.model_name))
        return False

    def has_change_django_user_permission(self, user: "AbstractBaseUser") -> bool:
        if self.model is not None:
            return user.has_perm("{}.change_{}".format(self.model._meta.app_label, self.model._meta.model_name))
        return False

    def has_delete_django_user_permission(self, user: "AbstractBaseUser") -> bool:
        if self.model is not None:
            return user.has_perm("{}.delete_{}".format(self.model._meta.app_label, self.model._meta.model_name))
        return False

    def has_view_django_user_permission(self, user: "AbstractBaseUser") -> bool:
        if self.model is not None:
            return user.has_perm("{}.view_{}".format(self.model._meta.app_label, self.model._meta.model_name))
        return False

    def has_module_permission(self, request: HttpRequest) -> bool:
        if not self.check_permissions:
            return True
        if self.module_permission is not None:
            return self.module_permission
        if self.model is not None:
            return request.user.has_module_perms(self.model._meta.app_label)
        return False

    def get_remove_disabled_buttons(self, request: HttpRequest) -> bool:
        return self.remove_disabled_buttons

    def _has_add_permission(self, request: HttpRequest) -> bool:
        if not self.check_permissions:
            return True
        elif self.add_permission is not None:
            return self.add_permission
        elif len(self.get_failure_add_related_objects(request)) > 0:
            return False
        elif not self.has_add_django_user_permission(user=request.user):
            return False
        elif self.model is not None:
            has_permission = getattr(self.model, "has_add_permission", None)
            if has_permission is not None:
                return has_permission(request=request)
        return True

    def _has_change_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        if not self.check_permissions:
            return True
        elif self.change_permission is not None:
            return self.change_permission
        elif len(self.get_failure_change_related_objects(request, obj=obj)) > 0:
            return False
        elif not self.has_change_django_user_permission(user=request.user):
            return False
        elif self.model is not None:
            has_permission = getattr(self.model, "has_change_permission", None)
            if has_permission is not None:
                return has_permission(request=request, obj=obj)
        return True

    def _has_delete_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        if not self.check_permissions:
            return True
        elif self.delete_permission is not None:
            return self.delete_permission
        elif len(self.get_failure_delete_related_objects(request, obj=obj)) > 0:
            return False
        elif not self.has_delete_django_user_permission(user=request.user):
            return False
        elif self.model is not None:
            has_permission = getattr(self.model, "has_delete_permission", None)
            if has_permission is not None:
                return has_permission(request=request, obj=obj)
        return True

    def _has_view_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        if not self.check_permissions:
            return True
        elif self.view_permission is not None:
            return self.view_permission
        elif len(self.get_failure_view_related_objects(request, obj=obj)) > 0:
            return False
        elif not self.has_view_django_user_permission(user=request.user):
            return False
        elif self.model is not None:
            has_permission = getattr(self.model, "has_view_permission", None)
            if has_permission is not None:
                return has_permission(request=request, obj=obj)
        return True

    def _has_view_or_change_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        if self.view_permission is not None or self.change_permission is not None:
            return self.view_permission or self.change_permission
        return self._has_view_permission(request=request, obj=obj) or self._has_change_permission(
            request=request, obj=obj
        )

    def _get_info_no_add_permission(self, has_permission: bool, request: HttpRequest) -> list[str]:
        if not has_permission:
            return [_("You haven't add permission")]
        return []

    def _get_info_no_change_permission(
        self,
        has_permission: bool,
        request: HttpRequest,
        obj: Model | None = None,
    ) -> list[str]:
        if not has_permission:
            return [_("You haven't change permission")]
        return []

    def _get_info_no_delete_permission(
        self, has_permission: bool, request: HttpRequest, obj: Model | None = None
    ) -> list[str]:
        if not has_permission:
            return [_("You haven't delete permission")]
        return []

    def _get_info_no_view_permission(
        self, has_permission: bool, request: HttpRequest, obj: Model | None = None
    ) -> list[str]:
        if not has_permission:
            return [_("You haven't view permission")]
        return []


class WebixPermissionsMixin(WebixPermissionsBaseMixin):
    """
    A mixin for handling permissions in Django Webix views.

    This mixin extends `WebixPermissionsBaseMixin` and provides methods to check permissions
    for CRUD operations and retrieve context data for Webix templates.
    """

    def has_view_or_change_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return self._has_view_or_change_permission(request, obj)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return self._has_add_permission(request)

    def has_change_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return self._has_change_permission(request, obj)

    def has_delete_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return self._has_delete_permission(request, obj)

    def has_view_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return self._has_view_permission(request, obj)

    def get_info_no_add_permission(self, has_permission: bool, request: HttpRequest) -> list[str]:
        return self._get_info_no_add_permission(has_permission, request)

    def get_info_no_change_permission(
        self, has_permission: bool, request: HttpRequest, obj: Model | None = None
    ) -> list[str]:
        return self._get_info_no_change_permission(has_permission, request, obj)

    def get_info_no_delete_permission(
        self, has_permission: bool, request: HttpRequest, obj: Model | None = None
    ) -> list[str]:
        return self._get_info_no_delete_permission(has_permission, request, obj)

    def get_info_no_view_permission(
        self, has_permission: bool, request: HttpRequest, obj: Model | None = None
    ) -> list[str]:
        return self._get_info_no_view_permission(has_permission, request, obj)

    def get_context_data_webix_permissions(self, request: HttpRequest, obj: Model | None = None, **kwargs) -> dict:
        """
        Retrieves context data for Webix permissions.

        Args:
            request (HttpRequest): The HTTP request object.
            obj (Model, optional): The model instance to check permissions for.
            **kwargs: Additional keyword arguments.

        Returns:
            dict: A dictionary containing permission-related context data.
        """
        _has_view_permission = self.has_view_permission(request=self.request, obj=obj)
        _has_add_permission = self.has_add_permission(request=self.request)
        _has_change_permission = self.has_change_permission(request=self.request, obj=obj)
        _has_delete_permission = self.has_delete_permission(request=self.request, obj=obj)
        return {
            # Buttons
            "remove_disabled_buttons": self.get_remove_disabled_buttons(request=self.request),
            # Permissions
            "has_view_permission": _has_view_permission,
            "has_add_permission": _has_add_permission,
            "has_change_permission": _has_change_permission,
            "has_delete_permission": _has_delete_permission,
            "has_view_or_change_permission": self.has_view_or_change_permission(request=self.request, obj=obj),
            "has_module_permission": self.has_module_permission(request=self.request),
            # info no permissions
            "info_no_add_permission": self.get_info_no_add_permission(
                has_permission=_has_add_permission, request=self.request
            ),
            "info_no_change_permission": self.get_info_no_change_permission(
                has_permission=_has_change_permission, request=self.request, obj=obj
            ),
            "info_no_delete_permission": self.get_info_no_delete_permission(
                has_permission=_has_delete_permission, request=self.request, obj=obj
            ),
            "info_no_view_permission": self.get_info_no_view_permission(
                has_permission=_has_view_permission, request=self.request, obj=obj
            ),
            # failure related objects
            "failure_view_related_objects": self.get_failure_view_related_objects(request=self.request, obj=obj),
            "failure_add_related_objects": self.get_failure_add_related_objects(request=self.request),
            "failure_change_related_objects": self.get_failure_change_related_objects(request=self.request, obj=obj),
            "failure_delete_related_objects": self.get_failure_delete_related_objects(request=self.request, obj=obj),
            # filure add missing_objects
            "failure_add_blocking_objects": self.get_failure_add_blocking_objects(request=self.request),
        }


class WebixUrlUtilsMixin:
    """
    A mixin for handling URL utilities in Django Webix views.

    This mixin provides methods to check if a URL is a popup and wrap URLs for popup usage.
    """

    def is_popup(self) -> bool:
        return self.request.GET.get("_popup", self.request.POST.get("_popup", False)) is not False

    def wrap_url_popup(self, url: str | None) -> str | None:
        if url is not None:
            if self.is_popup():
                return url + "&_popup" if "?" in url else url + "?_popup"
            else:
                return url
        else:
            return None

    def _check_url(self, url_name: str, reverse_kwargs: dict[str, str | int] | None = None) -> str | None:
        """
        Check if url_name exists

        :param url_name: url name
        :return: url_name if exists, otherwhise None
        """

        if reverse_kwargs is None:
            reverse_kwargs = {}

        try:
            reverse(url_name, kwargs=reverse_kwargs)
            # attention: here return original pattern and not reversed: this is a check url not reverse url
            return url_name
        except NoReverseMatch:
            return None


class WebixUrlMixin(WebixUrlUtilsMixin):
    """
    A mixin for handling URLs in Django Webix views.

    This mixin extends `WebixUrlUtilsMixin` and provides methods to generate URLs for CRUD operations.
    """

    model = None

    url_pattern_list = None
    url_pattern_create = None
    url_pattern_update = None
    url_pattern_delete = None

    url_using_namespace = False

    def get_url_pattern_list(self) -> str:
        if self.url_pattern_list is not None:
            return self.url_pattern_list
        else:
            return "{}.list".format(self.get_model_name())

    def get_url_pattern_create(self) -> str:
        if self.url_pattern_create is not None:
            return self.url_pattern_create
        else:
            return "{}.create".format(self.get_model_name())

    def get_url_pattern_update(self) -> str:
        if self.url_pattern_update is not None:
            return self.url_pattern_update
        else:
            return "{}.update".format(self.get_model_name())

    def get_url_pattern_delete(self) -> str:
        if self.url_pattern_delete is not None:
            return self.url_pattern_delete
        else:
            return "{}.delete".format(self.get_model_name())

    def get_model_name(self) -> str | None:
        if self.model is not None:
            if self.url_using_namespace is True:
                _separator = ":"
            else:
                _separator = "."
            return "{}{}{}".format(self.model._meta.app_label, _separator, self.model._meta.model_name)
        return None

    def get_url_list(self) -> str | None:
        if self.model is not None:
            _url_pattern_name = self._check_url(self.get_url_pattern_list())
            if _url_pattern_name is not None:
                return self.wrap_url_popup(reverse(_url_pattern_name))
        return None

    def get_url_create_kwargs(self) -> dict[str, str] | None:
        return None

    def get_url_create(self) -> str | None:

        if self.model is not None:
            # noinspection PyNoneFunctionAssignment
            create_kwargs = self.get_url_create_kwargs()
            if create_kwargs is not None:
                _url_pattern_name = self._check_url(
                    self.get_url_pattern_create(), reverse_kwargs=self.get_url_create_kwargs()
                )
            else:
                _url_pattern_name = self._check_url(self.get_url_pattern_create())
            if _url_pattern_name is not None:
                if create_kwargs is not None:
                    return self.wrap_url_popup(reverse(_url_pattern_name, kwargs=create_kwargs))
                else:
                    return self.wrap_url_popup(reverse(_url_pattern_name))

        return None

    def get_url_update(self, obj: Model | None = None) -> str | None:
        if self.model is not None:
            _url_pattern_name = self._check_url(self.get_url_pattern_update(), {"pk": 0})
            if _url_pattern_name is not None:
                if obj is not None and obj.pk is not None:
                    _pk = obj.pk
                else:
                    _pk = 0
                return self.wrap_url_popup(reverse(_url_pattern_name, kwargs={"pk": _pk}))
        return None

    def get_url_delete(self, obj: Model | None = None) -> str | None:
        if self.model is not None:
            _url_pattern_name = self._check_url(self.get_url_pattern_delete(), {"pk": 0})
            if _url_pattern_name is not None:
                if obj is not None and obj.pk is not None:
                    _pk = obj.pk
                else:
                    _pk = 0
                return self.wrap_url_popup(reverse(_url_pattern_name, kwargs={"pk": _pk}))
        return None

    def get_view_prefix(self) -> str:
        return "{}_{}_".format(self.model._meta.app_label, self.model._meta.model_name)

    def get_context_data_webix_url(
        self, request: HttpRequest, obj: Model | None = None, **kwargs
    ) -> dict[str, str | bool | type[Model] | None]:
        """
        Retrieves context data for Webix URLs.

        Args:
            request (HttpRequest): The HTTP request object.
            obj (Model, optional): The model instance.
            **kwargs: Additional keyword arguments.

        Returns:
            dict: A dictionary containing URL-related context data.
        """
        return {
            # Urls
            "url_list": self.get_url_list(),
            "url_create": self.get_url_create(),
            "url_update": self.get_url_update(obj=obj),
            "url_delete": self.get_url_delete(obj=obj),
            # Model info
            "is_popup": self.is_popup(),
            "model": self.model,
            "model_name": self.get_model_name(),
            "app_label": self.model._meta.app_label if self.model else None,
            "module_name": self.model._meta.model_name if self.model else None,
            "view_prefix": self.get_view_prefix(),
        }


class WebixBaseMixin:
    """
    A base mixin for Django Webix views.

    This mixin provides common functionality for Webix views, such as retrieving container IDs
    and layers for the Webix UI.
    """

    content_type = "application/javascript"

    def get_container_id(self, request: HttpRequest) -> str:
        return settings.WEBIX_CONTAINER_ID

    def get_overlay_container_id(self, request: HttpRequest) -> str:
        return getattr(settings, "WEBIX_OVERLAY_CONTAINER_ID", settings.WEBIX_CONTAINER_ID)

    def get_layers(self, area: str | None = None) -> list[dict]:
        """
        Function to obtain list of layers
        :param area: 'columns_list' or 'actions_list' or None
        :return: list of layers
        """
        layers = []

        if getattr(self, "model", None) is not None:
            layers = get_layers(getattr(self, "model", None), getattr(self, "qxs_layers", None))

        return layers

    def get_context_data_webix_base(self, request: HttpRequest, **kwargs) -> dict:

        context = {
            "webix_container_id": self.get_container_id(request=self.request),
            "webix_overlay_container_id": self.get_overlay_container_id(request=self.request),
        }
        if hasattr(self, "model") and self.model is not None:
            context.update(
                {
                    "pk_field_name": self.model._meta.pk.name,
                }
            )

        # extra data id django_webix_leaflet is installed
        context.update(
            {
                "layers": self.get_layers(),
            }
        )

        return context


class WebixTemplateView(WebixBaseMixin, TemplateView):
    """
    A template view for rendering Webix templates.

    This view extends `WebixBaseMixin` and `TemplateView` to provide a base for rendering
    Webix templates with additional context data.
    """

    content_type = "text/html"

    def get_context_data(self, **kwargs) -> dict[str, str | bool | None]:
        context = super(WebixTemplateView, self).get_context_data(**kwargs)
        context.update(self.get_context_data_webix_base(request=self.request))
        return context

    def get_view_prefix(self) -> str:
        return ""


class WebixFormView(WebixTemplateView, WebixUrlUtilsMixin, BaseFormView):
    """
    A base view for displaying a form with Webix.

    This view extends `WebixTemplateView`, `WebixUrlUtilsMixin`, and `BaseFormView` to provide
    functionality for rendering forms in Webix.
    """

    template_name = "django_webix/generic/form.js"

    url_pattern_send = None

    def get_form_kwargs(self) -> dict[str, str | bool | None]:
        kwargs = super().get_form_kwargs()
        kwargs.update({"request": self.request})
        return kwargs

    def get_url_pattern_send(self) -> str:
        if self.url_pattern_send is not None:
            return self.url_pattern_send
        else:
            return resolve(self.request.path_info).url_name

    def get_url_send(self) -> str:
        _url_pattern_name = self._check_url(self.get_url_pattern_send())
        if _url_pattern_name is not None:
            return self.wrap_url_popup(reverse(_url_pattern_name))
        return None

    def get_view_prefix(self) -> str:
        return self.__module__

    def get_context_data(self, **kwargs) -> dict[str, str | bool | None]:
        context = super(WebixFormView, self).get_context_data(**kwargs)
        context.update(
            {
                "response_datatype": "script",
                # Urls
                "url_send": self.get_url_send(),
                # form view info
                "is_popup": self.is_popup(),
                "view_prefix": self.get_view_prefix(),
            }
        )
        return context
