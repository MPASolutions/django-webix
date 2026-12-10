"""Browser recognition and limits of django_webix.middleware.UserAgentLimitMiddleware."""

import pytest
from django.http import HttpResponse
from django.urls import reverse
from django_user_agents.parsers import parse
from django_webix.middleware import UserAgentLimitMiddleware, get_browser, get_limit_version

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{}.0.0.0 Safari/537.36"
)
CHROME_ANDROID = (
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{}.0.0.0 Mobile Safari/537.36"
)
EDGE = CHROME.format(131) + " Edg/{}.0.0.0"
EDGE_LEGACY = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/70.0.3538.102 "
    "Safari/537.36 Edge/18.19582"
)
OPERA = CHROME.format(130) + " OPR/{}.0.0.0"
OPERA_PRESTO = "Opera/9.80 (Windows NT 6.1; WOW64) Presto/2.12.388 Version/12.18"
SAMSUNG = (
    "Mozilla/5.0 (Linux; Android 13; SAMSUNG SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/{}.0 "
    "Chrome/115.0.0.0 Mobile Safari/537.36"
)
FIREFOX = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{0}.0) Gecko/20100101 Firefox/{0}.0"
SAFARI = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/{} "
    "Safari/605.1.15"
)
SAFARI_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS {}_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 "
    "Mobile/15E148 Safari/604.1"
)
CHROME_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS {}_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1"
)
FIREFOX_IPAD = (
    "Mozilla/5.0 (iPad; CPU OS {}_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/132.0 "
    "Mobile/15E148 Safari/605.1.15"
)
EDGE_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS {}_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "EdgiOS/131.0.2903.68 Mobile/15E148 Safari/605.1.15"
)
IE11 = "Mozilla/5.0 (Windows NT 10.0; WOW64; Trident/7.0; rv:11.0) like Gecko"
IE10 = "Mozilla/5.0 (compatible; MSIE 10.0; Windows NT 6.1; Trident/6.0)"
GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
GOOGLEBOT_SMARTPHONE = (
    "Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/41.0.2272.96 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
)
ANDROID_BROWSER = (
    "Mozilla/5.0 (Linux; U; Android 4.0.3; ko-kr; LG-L160L Build/IML74K) AppleWebkit/534.30 (KHTML, like Gecko) "
    "Version/4.0 Mobile Safari/534.30"
)

USER_AGENTS = [
    # user agent, recognized browser, redirected to the limit page
    (CHROME.format(131), ("chrome", 131), False),
    (CHROME.format(54), ("chrome", 54), False),
    (CHROME.format(53), ("chrome", 53), True),
    (CHROME_ANDROID.format(131), ("chrome", 131), False),
    (CHROME_ANDROID.format(51), ("chrome", 51), True),
    (EDGE.format(131), ("edge", 131), False),
    (EDGE.format(79), ("edge", 79), False),
    (EDGE_LEGACY, ("edge", 18), True),
    (OPERA.format(115), ("opera", 115), False),
    (OPERA.format(40), ("opera", 40), True),
    (OPERA_PRESTO, ("opera", 12), True),
    (SAMSUNG.format(23), ("samsung internet", 23), False),
    (SAMSUNG.format(5), ("samsung internet", 5), True),
    (FIREFOX.format(133), ("firefox", 133), False),
    (FIREFOX.format(47), ("firefox", 47), False),
    (FIREFOX.format(46), ("firefox", 46), True),
    (SAFARI.format("18.1"), ("safari", 18), False),
    (SAFARI.format("11.0"), ("safari", 11), False),
    (SAFARI.format("10.1.2"), ("safari", 10), True),
    (SAFARI_IOS.format(18), ("safari", 18), False),
    (SAFARI_IOS.format(10), ("safari", 10), True),
    # on iOS every browser is WebKit: the iOS version decides, not CriOS, FxiOS or EdgiOS
    (CHROME_IOS.format(17), ("safari", 17), False),
    (CHROME_IOS.format(10), ("safari", 10), True),
    (FIREFOX_IPAD.format(16), ("safari", 16), False),
    (EDGE_IOS.format(17), ("safari", 17), False),
    (IE11, ("ie", 11), True),
    (IE10, ("ie", 10), True),
    # not recognized: let through, as before
    ("", None, False),
    (GOOGLEBOT, None, False),
    (GOOGLEBOT_SMARTPHONE, None, False),
    ("curl/8.5.0", None, False),
    (ANDROID_BROWSER, None, False),
]


@pytest.mark.parametrize("user_agent,expected,redirected", USER_AGENTS)
def test_get_browser(user_agent, expected, redirected):
    assert get_browser(parse(user_agent)) == expected


@pytest.mark.parametrize("user_agent,expected,redirected", USER_AGENTS)
def test_middleware_redirects_unsupported_browsers(rf, user_agent, expected, redirected):
    request = rf.get("/", HTTP_USER_AGENT=user_agent)
    response = UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request)
    if redirected:
        assert response.status_code == 302
        assert response.url == reverse("webix_user_agent_limit")
    else:
        assert response is None


def test_middleware_without_user_agent_header(rf):
    request = rf.get("/")
    request.META.pop("HTTP_USER_AGENT", None)
    assert UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request) is None


def test_middleware_redirects_ajax_requests_too(rf):
    """The limit does not look at the kind of request, as with django-user-agents."""
    request = rf.get("/", HTTP_USER_AGENT=CHROME.format(50), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    response = UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request)
    assert response.status_code == 302


def test_middleware_no_loop_on_limit_page(rf):
    request = rf.get(reverse("webix_user_agent_limit"), HTTP_USER_AGENT=IE11)
    assert UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request) is None


def test_middleware_redirect_setting(rf, settings):
    settings.WEBIX_USER_AGENT_LIMIT_REDIRECT = "mylogin"
    request = rf.get("/", HTTP_USER_AGENT=IE11)
    response = UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request)
    assert response.url == reverse("mylogin")


@pytest.mark.parametrize(
    "family,expected",
    [
        ("chrome", 54),
        ("edge", 79),
        ("opera", 41),
        ("samsung internet", 6),
        ("firefox", 47),
        ("safari", 11),
        ("ie", 12),
        # family names of django-user-agents
        ("chromium", 54),
        ("chrome mobile", 54),
        ("chrome mobile webview", 54),
        ("mobile safari", 11),
        ("firefox mobile", 47),
        ("edge mobile", 79),
        ("opera mobile", 41),
        ("ie mobile", 12),
        ("unknown browser", None),
    ],
)
def test_get_limit_version(family, expected):
    assert get_limit_version(family) == expected


def test_get_limit_version_ignores_case():
    assert get_limit_version("Samsung Internet") == 6


def test_limit_versions_setting_changes_a_limit(rf, settings):
    settings.WEBIX_USER_AGENT_LIMIT_VERSIONS = {"chrome": 120}
    assert get_limit_version("chrome") == 120
    assert get_limit_version("firefox") == 47
    request = rf.get("/", HTTP_USER_AGENT=CHROME.format(119))
    assert UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request).status_code == 302


def test_limit_versions_setting_none_disables_a_family(rf, settings):
    settings.WEBIX_USER_AGENT_LIMIT_VERSIONS = {"ie": None}
    request = rf.get("/", HTTP_USER_AGENT=IE11)
    assert UserAgentLimitMiddleware(lambda r: HttpResponse("ok")).process_request(request) is None
