"""Celery app placeholder per test.

django_webix.contrib.commands_manager.tasks importa
DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY a module-level con importlib.
Senza un modulo reale puntato dalla setting, l'import crasha.

Esponiamo un oggetto ``app`` no-op compatibile con l'uso che ne fa la lib.
"""
from unittest.mock import MagicMock

app = MagicMock()
app.task = lambda *args, **kwargs: (lambda f: f)
