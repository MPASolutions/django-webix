from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class DjangoUserAgentsConfig(AppConfig):
    """App of the module that replaces django-user-agents"""

    name = "django_user_agents"
    verbose_name = _("User agents")

    def ready(self) -> None:
        """Register the system checks of the module."""
        import django_user_agents.checks  # noqa: F401
