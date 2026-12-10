from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.http import HttpRequest
from django_dal.params import ContextParam, ContextParams


class DemoContextParams(ContextParams):
    """User and group of the request, the context django-dal gives to the querysets"""

    params = [
        ContextParam("user", get_user_model(), "Django User object"),
        ContextParam("group", Group, "Django Group object"),
    ]

    def get_from_request(self, request: HttpRequest) -> dict:
        """The logged user and its first group, None for an anonymous request"""
        if not request.user.is_authenticated:
            return {"user": None, "group": None}
        return {"user": request.user, "group": request.user.groups.first()}

    def get_from_request_post(self, request: HttpRequest) -> dict:
        """Same values on a POST"""
        return self.get_from_request(request)
