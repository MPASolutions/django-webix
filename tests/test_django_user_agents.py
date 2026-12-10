"""The django_user_agents module of django-webix, compared with the original django-user-agents and user-agents."""

import gzip
import importlib.util
import json
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from django.http import HttpResponse
from django.template import Context, Template
from django.utils.functional import SimpleLazyObject
from django_user_agents import checks, utils
from django_user_agents.middleware import UserAgentMiddleware
from django_user_agents.parsers import Browser, Device, OperatingSystem, UserAgent, parse

# Values of user-agents 2.2.0 on a stratified sample of real user agents (device-detector fixtures,
# crawler-user-agents, the devices of Playwright, the tests of user-agents): see the first line of the file
DATA = Path(__file__).parent / "data" / "user_agents_original.jsonl.gz"

ATTRIBUTES = {
    "is_mobile": lambda ua: ua.is_mobile,
    "is_tablet": lambda ua: ua.is_tablet,
    "is_pc": lambda ua: ua.is_pc,
    "is_bot": lambda ua: ua.is_bot,
    "is_touch_capable": lambda ua: ua.is_touch_capable,
    "is_email_client": lambda ua: ua.is_email_client,
    "browser": lambda ua: [ua.browser.family, list(ua.browser.version), ua.browser.version_string],
    "os": lambda ua: [ua.os.family, list(ua.os.version), ua.os.version_string],
    "device": lambda ua: list(ua.device),
    "str": lambda ua: str(ua),
}

IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1"
)
DESKTOP = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def read_rows() -> list[dict]:
    with gzip.open(DATA, "rt", encoding="utf-8") as data:
        return [json.loads(line) for line in data][1:]


ROWS = read_rows()
PARSED = [parse(row["ua"]) for row in ROWS]


def test_sample_covers_the_kinds_of_user_agents():
    assert len(ROWS) > 1900
    assert {row["source"] for row in ROWS} == {
        "crawler-user-agents",
        "device-detector",
        "playwright-devices",
        "user-agents-tests",
    }
    assert any(row["ua"] == "" for row in ROWS)
    assert {True, False} <= {row["is_mobile"] for row in ROWS}
    assert any(row["is_tablet"] for row in ROWS) and any(row["is_bot"] for row in ROWS)


@pytest.mark.parametrize("attribute", ATTRIBUTES)
def test_same_values_as_the_original(attribute):
    differences = [
        (row["ua"], row[attribute], ATTRIBUTES[attribute](user_agent))
        for row, user_agent in zip(ROWS, PARSED)
        if ATTRIBUTES[attribute](user_agent) != row[attribute]
    ]
    assert differences == []


@pytest.mark.skipif(importlib.util.find_spec("user_agents") is None, reason="user-agents is not installed")
@pytest.mark.parametrize("attribute", ATTRIBUTES)
def test_same_values_as_the_installed_original(attribute):
    """With user-agents installed the comparison also runs live, on the ua-parser data installed now."""
    from user_agents import parse as original_parse

    differences = [
        row["ua"]
        for row, user_agent in zip(ROWS, PARSED)
        if ATTRIBUTES[attribute](user_agent) != ATTRIBUTES[attribute](original_parse(row["ua"]))
    ]
    assert differences == []


def test_named_tuples():
    user_agent = parse(IPHONE)
    assert user_agent.ua_string == IPHONE
    assert user_agent.browser == Browser("Chrome Mobile iOS", (131, 0, 6778), "131.0.6778")
    assert user_agent.os == OperatingSystem("iOS", (17, 7), "17.7")
    assert user_agent.device == Device("iPhone", "Apple", "iPhone")
    assert user_agent.get_browser() == "Chrome Mobile iOS 131.0.6778"
    assert user_agent.get_os() == "iOS 17.7"
    assert user_agent.get_device() == "iPhone"


def test_middleware_sets_a_lazy_user_agent(rf):
    request = rf.get("/", HTTP_USER_AGENT=IPHONE)
    response = UserAgentMiddleware(lambda r: HttpResponse("ok"))(request)
    assert response.content == b"ok"
    assert isinstance(request.user_agent, SimpleLazyObject)
    assert request.user_agent.is_mobile is True
    assert request.user_agent.browser.family == "Chrome Mobile iOS"


def test_middleware_without_user_agent_header(rf):
    request = rf.get("/")
    request.META.pop("HTTP_USER_AGENT", None)
    UserAgentMiddleware().process_request(request)
    assert request.user_agent.is_mobile is False
    assert request.user_agent.browser == Browser("Other", (), "")


def test_get_user_agent_uses_the_cache(rf):
    request = rf.get("/", HTTP_USER_AGENT=DESKTOP)
    utils.cache.delete(utils.get_cache_key(DESKTOP))
    user_agent = utils.get_user_agent(request)
    assert isinstance(user_agent, UserAgent)
    assert utils.cache.get(utils.get_cache_key(DESKTOP)).is_pc is True


def test_cache_key_is_not_the_one_of_the_original():
    """The original cached user_agents.parsers.UserAgent objects: reading them back needs user-agents installed."""
    assert utils.get_cache_key(DESKTOP).startswith("django_user_agents.webix.")


def test_get_user_agent_without_cache(rf, monkeypatch):
    monkeypatch.setattr(utils, "cache", None)
    assert utils.get_user_agent(rf.get("/", HTTP_USER_AGENT=DESKTOP)).is_pc is True


def test_get_user_agent_without_meta():
    assert utils.get_user_agent(object()) == ""


def test_get_and_set_user_agent(rf):
    request = rf.get("/", HTTP_USER_AGENT=IPHONE)
    user_agent = utils.get_and_set_user_agent(request)
    assert request.user_agent is user_agent
    assert utils.get_and_set_user_agent(request) is user_agent


@pytest.mark.parametrize(
    "user_agent,expected",
    [(IPHONE, "True False False False True"), (DESKTOP, "False True False False False")],
)
def test_template_filters(rf, user_agent, expected):
    template = Template(
        "{% load user_agents %}{{ request|is_mobile }} {{ request|is_pc }} {{ request|is_tablet }} "
        "{{ request|is_bot }} {{ request|is_touch_capable }}"
    )
    assert template.render(Context({"request": rf.get("/", HTTP_USER_AGENT=user_agent)})) == expected


def test_check_without_the_original():
    with patch("django_user_agents.checks.distribution", side_effect=PackageNotFoundError):
        assert checks.check_original_package(None) == []


def test_check_with_the_original_installed():
    with patch("django_user_agents.checks.distribution", return_value=MagicMock(version="0.4.0")):
        warnings = checks.check_original_package(None)
    assert [warning.id for warning in warnings] == ["django_user_agents.W001"]
    assert "0.4.0" in warnings[0].msg
