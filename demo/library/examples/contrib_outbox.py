"""The mails the demo has sent: EMAIL_BACKEND is the locmem backend, so they stay in django.core.mail.outbox

The sender and the password reset write here instead of a mail server: the page reads the list of the process.
"""

from django.core import mail
from django.utils.decorators import method_decorator
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixTemplateView


# [start-view]
@method_decorator(script_login_required, name="dispatch")
class OutboxView(WebixTemplateView):
    """The last mails first; the list is empty after every restart of the server"""

    template_name = "library/contrib_outbox.js"

    def get_context_data(self, **kwargs) -> dict:
        """The outbox exists only after the first mail"""
        context = super().get_context_data(**kwargs)
        context["mails"] = list(reversed(getattr(mail, "outbox", [])))
        return context


# [end-view]
