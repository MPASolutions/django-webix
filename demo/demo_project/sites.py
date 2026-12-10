from demo_project.menu import get_menu
from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.admin import AdminWebixSite


class DemoAdminSite(AdminWebixSite):
    """The admin site of the package as the shell of the demo: login, side menu of the examples, home page"""

    site_title = _("django-webix demo")
    site_header = _("django-webix demo")
    index_title = _("django-webix demo")

    webix_menu_type = "sidebar"
    webix_menu_width = 230

    index_template = "demo/index.html"
    login_template = "demo/login.html"
    dashboard_template = "demo/home.js"

    def extra_index_context(self, request: HttpRequest) -> dict:
        """The menu of the examples for the side menu"""
        return {"demo_menu": get_menu()}

    def dashboard(self, request: HttpRequest, extra_context: dict | None = None) -> HttpResponse:
        """The home page shows the same examples as cards"""
        return super().dashboard(request, {"demo_menu": get_menu(), **(extra_context or {})})


# The site of the demo, mounted at the root in urls.py: the examples register their models here with site=site
site = DemoAdminSite(name="dwadmin")
