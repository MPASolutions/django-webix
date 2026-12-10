import re

from demo_project.menu import get_entry
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404
from django.utils.decorators import method_decorator
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixTemplateView


@method_decorator(script_login_required, name="dispatch")
class CodeView(WebixTemplateView):
    """The source files of an example in a window: only the files its menu entry lists, read from the demo folder"""

    template_name = "demo/code.js"

    def get_context_data(self, **kwargs) -> dict:
        """The entry of the key in the url and its files"""
        context = super().get_context_data(**kwargs)
        entry = get_entry(kwargs["key"])
        if entry is None:
            raise Http404("Unknown example")
        files = []
        for path in entry.files:
            files.append({"path": path, "name": path.rsplit("/", 1)[-1], "text": self.read_source(path)})
        context.update({"entry": entry, "files": files})
        return context

    def read_source(self, path: str) -> str:
        """Text of a file of the demo without the markers the documentation includes by"""
        file = (settings.BASE_DIR / path).resolve()
        if not file.is_relative_to(settings.BASE_DIR) or not file.is_file():
            raise ImproperlyConfigured(f"{path} is not a file of the demo")
        lines = []
        for line in file.read_text(encoding="utf-8").splitlines():
            # "# [start-x]" in python, "{# [start-x] #}" in templates
            if re.match(r"^\s*(#|\{#)\s*\[(start|end)-[\w-]+\]", line) is None:
                lines.append(line)
        # the markers leave runs of empty lines: at most two in a row, as black writes them
        return re.sub(r"\n{4,}", "\n\n\n", "\n".join(lines)).strip() + "\n"
