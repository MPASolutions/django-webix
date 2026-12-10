import copy
import json

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db.models import Model, QuerySet
from django.forms import BaseForm
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.utils.translation import gettext as _
from django.views.generic import DeleteView
from django_webix.views.generic.base import WebixBaseMixin, WebixPermissionsMixin, WebixUrlMixin
from django_webix.views.generic.signals import django_webix_view_post_delete, django_webix_view_pre_delete
from django_webix.views.generic.utils import NestedObjectsWithLimit, tree_formatter


class WebixDeleteView(WebixBaseMixin, WebixPermissionsMixin, WebixUrlMixin, DeleteView):
    logs_enable = True
    # True once delete() is running: form_valid then deletes instead of calling it again
    delete_called = False
    exclude_models = None
    only_models = None

    template_name = "django_webix/generic/delete.js"

    def get_exclude_models(self) -> list[type[Model]] | None:
        return self.exclude_models

    def get_only_models(self) -> list[type[Model]] | None:
        return self.only_models

    def get_object(self, queryset: QuerySet | None = None) -> Model:
        if getattr(self, "object", None) is not None:
            return self.object
        return super().get_object(queryset=queryset)

    def get_json(self) -> JsonResponse:
        context = self.get_context_data(object=self.object)
        return JsonResponse(
            {
                "has_delete_permission": context["has_delete_permission"],
                "info_no_delete_permission": context["info_no_delete_permission"],
            }
        )

    def dispatch(self, *args, **kwargs) -> HttpResponse:
        self.object = self.get_object()
        if self.request.method == "GET":
            if not self.has_view_permission(request=self.request, obj=self.object):
                raise PermissionDenied(_("View permission is not allowed"))
            if self.request.GET.get("json", None) is not None:
                return self.get_json()
        else:
            if not self.has_delete_permission(request=self.request, obj=self.object):
                raise PermissionDenied(_("Delete permission is not allowed"))
        return super().dispatch(*args, **kwargs)

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context.update(self.get_context_data_webix_permissions(request=self.request, obj=self.object))
        context.update(self.get_context_data_webix_url(request=self.request, obj=self.object))
        context.update(self.get_context_data_webix_base(request=self.request))
        context.update({"multiple_delete_confirmation": getattr(settings, "WEBIX_MULTIPLE_DELETE_CONFIRMATION", True)})
        # Nested objects
        collector = NestedObjectsWithLimit(
            using="default", exclude_models=self.get_exclude_models(), only_models=self.get_only_models()
        )
        collector.collect([self.object])
        context.update(
            {
                "related_objects": json.dumps(tree_formatter(collector.nested())),
            }
        )
        context["related_summary"] = [
            {"model_name": str(k._meta.verbose_name_plural), "count": len(collector.data[k])}
            for k in collector.data.keys()
        ]

        return context

    def get_success_url(self, next_step: str | None = None) -> str:
        if self.success_url is not None:
            url = self.success_url
        elif self.get_url_list() is not None:
            url = self.get_url_list()
            if "?" in url:
                url += "&full_state"
            else:
                url += "?full_state"
        else:
            raise ImproperlyConfigured(
                _("No URL to redirect to.  Either provide a url or define" " a get_absolute_url method on the Model.")
            )
        return url

    def get_failure_url(self) -> str:
        if self.failure_url:
            url = self.failure_url
        elif self.get_delete(obj=self.object) is not None:
            url = self.get_delete(obj=self.object)
        else:
            raise ImproperlyConfigured(
                _(
                    "No URL to failure redirect to.  Either provide a url or define"
                    " a get_absolute_url method on the Model."
                )
            )
        return url

    def pre_delete_valid(self, **kwargs):
        django_webix_view_pre_delete.send(sender=self, instance=self.object)

    def post_delete_valid(self, **kwargs):
        django_webix_view_post_delete.send(sender=self, instance=self.copied_object)

    def response_valid(self, success_url: str | None = None, **kwargs) -> HttpResponseRedirect:
        # No "state" here: this redirect is followed by an XHR, the address bar is handled by load_js
        return HttpResponseRedirect(success_url)

    def response_invalid(self, failure_url: str | None = None, **kwargs) -> HttpResponseRedirect:
        return HttpResponseRedirect(failure_url)

    def form_valid(self, form: BaseForm | None) -> HttpResponse:
        """
        Deletes the record, as Django does since 4.0: refused when related records stop it, otherwise logged and
        deleted between the pre and post delete signals. A view that still redefines delete() keeps it: delete() is
        called instead, and super().delete() comes back here to delete
        """
        if type(self).delete is not WebixDeleteView.delete and not self.delete_called:
            return self.delete(self.request)

        self.object = self.get_object()
        self.copied_object = copy.deepcopy(self.object)

        if len(self.get_failure_delete_related_objects(request=self.request, obj=self.object)) > 0:
            return self.response_invalid(failure_url=self.get_failure_url())

        if (
            self.logs_enable is True
            and not self.request.user.is_anonymous
            and apps.is_installed("django.contrib.admin")
        ):
            from django.contrib.admin.models import DELETION, LogEntry

            LogEntry.objects.log_actions(
                user_id=self.request.user.pk,
                queryset=[self.object],
                action_flag=DELETION,
                single_object=True,
            )

        self.pre_delete_valid()

        success_url = self.get_success_url()
        self.object.delete()
        self.post_delete_valid()

        return self.response_valid(success_url=success_url)

    def delete(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """The DELETE request, and super().delete() of the views that redefine it: the deletion of form_valid"""
        self.delete_called = True
        return self.form_valid(form=None)
