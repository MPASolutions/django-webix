from django import template
from django.http import HttpRequest
from django_user_agents.utils import get_and_set_user_agent

register = template.Library()


@register.filter()
def is_mobile(request: HttpRequest) -> bool:
    """The request comes from a phone"""
    return get_and_set_user_agent(request).is_mobile


@register.filter()
def is_pc(request: HttpRequest) -> bool:
    """The request comes from a desktop"""
    return get_and_set_user_agent(request).is_pc


@register.filter()
def is_tablet(request: HttpRequest) -> bool:
    """The request comes from a tablet"""
    return get_and_set_user_agent(request).is_tablet


@register.filter()
def is_bot(request: HttpRequest) -> bool:
    """The request comes from a crawler"""
    return get_and_set_user_agent(request).is_bot


@register.filter()
def is_touch_capable(request: HttpRequest) -> bool:
    """The request comes from a touch screen"""
    return get_and_set_user_agent(request).is_touch_capable
