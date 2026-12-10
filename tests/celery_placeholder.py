"""Celery app placeholder for the tests.

django_webix.contrib.commands_manager.tasks imports
DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY at module level with importlib.
Without a real module named by the setting, the import fails.

This module exposes a no-op ``app`` object, compatible with the use the package makes of it.
"""

from unittest.mock import MagicMock

app = MagicMock()
app.task = lambda *args, **kwargs: (lambda f: f)
