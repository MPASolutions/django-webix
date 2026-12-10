from collections.abc import Callable

from django.http import HttpRequest, HttpResponse
from django.utils.functional import SimpleLazyObject
from django_user_agents.utils import get_user_agent


class UserAgentMiddleware:
    """Sets request.user_agent, as django_user_agents.middleware.UserAgentMiddleware"""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse] | None = None) -> None:
        """get_response is optional, as in the original"""
        if get_response is not None:
            self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Sets request.user_agent and goes on with the request"""
        self.process_request(request)
        return self.get_response(request)

    def process_request(self, request: HttpRequest) -> None:
        """request.user_agent, parsed the first time it is read"""
        request.user_agent = SimpleLazyObject(lambda: get_user_agent(request))
