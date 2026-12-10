from django.contrib.auth.decorators import login_not_required
from django.utils.decorators import method_decorator
from django.views.generic import TemplateView
from django_user_agents.utils import get_user_agent
from django_webix.middleware import get_browser, get_limit_version


@method_decorator(login_not_required, name="dispatch")
class UserAgentLimit(TemplateView):
    template_name = "django_webix/user_agent_limit.html"

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        user_agent = get_user_agent(self.request)
        # the page can be opened directly by a browser that is not recognized
        family, major_version = get_browser(user_agent) or (None, None)
        context["user_agent"] = user_agent
        context["family"] = family
        context["major_version"] = major_version
        context["major_version_minimum"] = get_limit_version(family) if family is not None else None
        return context
