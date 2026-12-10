from hashlib import md5

from django.conf import settings
from django.core.cache import DEFAULT_CACHE_ALIAS, caches
from django.http import HttpRequest
from django_user_agents.parsers import UserAgent, parse

USER_AGENTS_CACHE = getattr(settings, "USER_AGENTS_CACHE", DEFAULT_CACHE_ALIAS)

cache = caches[USER_AGENTS_CACHE] if USER_AGENTS_CACHE else None


def get_cache_key(ua_string: str) -> str:
    """Cache key of a User-Agent: its MD5, since some user agents are longer than 250 characters"""
    # The prefix differs from the original one: its cached objects are instances of user_agents.parsers.UserAgent,
    # which cannot be unpickled once user-agents is uninstalled
    return "django_user_agents.webix." + md5(ua_string.encode("utf-8")).hexdigest()


def get_user_agent(request: HttpRequest) -> UserAgent | str:
    """The UserAgent of the request, from USER_AGENTS_CACHE when it is there"""
    if not hasattr(request, "META"):
        return ""
    ua_string = request.META.get("HTTP_USER_AGENT", "")
    if not isinstance(ua_string, str):
        ua_string = ua_string.decode("utf-8", "ignore")
    if not cache:
        return parse(ua_string)
    key = get_cache_key(ua_string)
    user_agent = cache.get(key)
    if user_agent is None:
        user_agent = parse(ua_string)
        cache.set(key, user_agent)
    return user_agent


def get_and_set_user_agent(request: HttpRequest) -> UserAgent | str:
    """request.user_agent, set from get_user_agent when the request does not have it yet"""
    if hasattr(request, "user_agent"):
        return request.user_agent
    if not request:
        return parse("")
    request.user_agent = get_user_agent(request)
    return request.user_agent
