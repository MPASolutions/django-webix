from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class DemoProjectConfig(AppConfig):
    """Shell of the demo: the home page, the menu of the examples and the Code window"""

    name = "demo_project"
    verbose_name = _("django-webix demo")
