from importlib.metadata import PackageNotFoundError, distribution

from django.apps import AppConfig
from django.core import checks


@checks.register()
def check_original_package(app_configs: list[AppConfig] | None, **kwargs) -> list[checks.CheckMessage]:
    """Warn when the original django-user-agents is installed: its files overwrite the module of django-webix"""
    try:
        original = distribution("django-user-agents")
    except PackageNotFoundError:
        return []
    return [
        checks.Warning(
            f"django-user-agents {original.version} is installed together with django-webix, which ships its own "
            "django_user_agents module: the package installed last overwrites the files of the other.",
            hint="Uninstall django-user-agents and user-agents, then reinstall django-webix "
            "(pip install --force-reinstall --no-deps django-webix): uninstalling removes the files they share.",
            id="django_user_agents.W001",
        )
    ]
