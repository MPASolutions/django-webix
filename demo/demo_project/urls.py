from demo_project.sites import site
from demo_project.views import CodeView
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin as django_admin
from django.urls import include, path

urlpatterns = [
    path("library/", include("library.urls")),
    path("library/books/", include("library.urls_nested")),
    path("library/wizard/", include("library.urls_wizard")),
    path("demo/code/<str:key>/", CodeView.as_view(), name="demo.code"),
    path("library/contrib/", include("library.urls_contrib")),
    path("django-webix/", include("django_webix.urls")),
    # the contrib applications, each with its urls, as the documentation of each one writes them
    path("django-webix-filter/", include("django_webix.contrib.filter.urls")),
    path("django-webix-extra-fields/", include("django_webix.contrib.extra_fields.urls")),
    path("django-webix-sender/", include("django_webix.contrib.sender.urls")),
    path("s/", include("django_webix.contrib.sender.urls_shorts")),  # the short links of the attachments
    path("django-webix/", include("django_webix.contrib.commands_manager.urls")),
    path("", include("django_webix.contrib.tutorial.urls")),
    path("auth/", include("django_webix.contrib.auth.urls")),
    path("admin/", django_admin.site.urls),  # the cogs icon of the header opens /admin/
    # the admin site of the package is the shell of the demo: login, menu and home page at the root
    path("", site.urls),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
