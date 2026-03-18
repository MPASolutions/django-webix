from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from django.db import models
    from django_webix.contrib.admin.sites import AdminWebixSite


def register(
    *models: type[models.Model],
    site: AdminWebixSite | None = None,
    prefix: str | None = None,
) -> Callable[[type], type]:
    """
    Register the given model(s) classes and wrapped ModelWebixAdmin class with
    admin site:
    @register(Author)
    class AuthorAdmin(admin.ModelAdmin):
    The `site` kwarg is an admin site to use instead of the default admin site.

    :param models:
    :param site:
    :return:
    """

    from django_webix.contrib.admin import ModelWebixAdmin
    from django_webix.contrib.admin.sites import AdminWebixSite, site as default_site

    def _model_admin_wrapper(admin_class: type[ModelWebixAdmin]) -> type[ModelWebixAdmin]:
        if not models:
            raise ValueError("At least one model must be passed to register.")

        admin_site = site or default_site

        if not isinstance(admin_site, AdminWebixSite):
            raise ValueError("Site must subclass AdminSite")

        if not issubclass(admin_class, ModelWebixAdmin):
            raise ValueError("Wrapped class must subclass ModelAdmin.")

        admin_site.register(models, admin_class=admin_class, prefix=prefix)

        return admin_class

    return _model_admin_wrapper
