from django.apps import AppConfig


class AppNameConfig(AppConfig):
    name = "tests.app_name"

    def ready(self):
        from tests.app_name import signals  # noqa: F401
