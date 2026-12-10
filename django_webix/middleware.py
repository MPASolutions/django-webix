from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from django_user_agents.parsers import UserAgent
from django_user_agents.utils import get_user_agent


def get_family_key(family: str) -> str | None:
    """Family of the limits for a browser family of ua-parser ("Chrome Mobile WebView" is chrome)"""
    family = family.lower()
    for alias, key in (
        ("chrom", "chrome"),
        ("ie", "ie"),
        ("samsung internet", "samsung internet"),
        ("safari", "safari"),
        ("edge", "edge"),
        ("firefox", "firefox"),
        ("opera", "opera"),
    ):
        if alias in family:
            return key
    return None


def get_browser(user_agent: UserAgent) -> tuple[str, int] | None:
    """Family of the limits and major version of a browser, None for bots and browsers not recognized"""
    if user_agent.is_bot:
        return None
    # On iOS every browser is WebKit (Chrome, Firefox and Edge too): the iOS version is the Safari version
    if user_agent.os.family == "iOS":
        family, version = "safari", user_agent.os.version
    else:
        family, version = get_family_key(user_agent.browser.family), user_agent.browser.version
    if family is None or not version or not isinstance(version[0], int):
        return None
    return family, version[0]


def get_limit_version(family: str) -> int | None:
    """Lowest supported major version of a browser family, None when the family is not checked"""
    # First versions that run webix.min.js 11.4.1 and the JavaScript of the package (let and const, arrow functions,
    # destructuring in for...of, Object.entries, URLSearchParams, Proxy), from MDN browser-compat-data
    limits = {
        "chrome": 54,  # Object.entries
        "edge": 79,  # first Edge on Chromium: Webix does not support EdgeHTML (Edge/12 to 18)
        "opera": 41,  # Object.entries
        "samsung internet": 6,  # Object.entries
        "firefox": 47,  # Object.entries
        "safari": 11,  # Object.entries and URLSearchParams arrive in 10.1, the minor version is not compared
        "ie": 12,  # no Internet Explorer
    } | getattr(settings, "WEBIX_USER_AGENT_LIMIT_VERSIONS", {})
    family = family.lower()
    if family in limits:
        return limits[family]
    return limits.get(get_family_key(family))


class UserAgentLimitMiddleware(MiddlewareMixin):
    def process_request(self, request: HttpRequest) -> HttpResponseRedirect | None:
        """Redirects the browsers older than the supported versions to WEBIX_USER_AGENT_LIMIT_REDIRECT"""
        browser = get_browser(get_user_agent(request))
        if browser is None:
            return None
        family, major_version = browser
        limit_version = get_limit_version(family)
        if limit_version is None or major_version >= limit_version:
            return None
        url_redirect = reverse(getattr(settings, "WEBIX_USER_AGENT_LIMIT_REDIRECT", "webix_user_agent_limit"))
        if url_redirect == request.path:
            return None
        return HttpResponseRedirect(url_redirect)


class WebixAjaxLoginRedirectMiddleware:
    """Intercepts redirects to settings.LOGIN_URL on XHR requests and replaces them
    with a JS response that shows a webix.modalbox and then redirects in JS.

    Needed because load_js uses dataType="script" and jQuery hands the body to
    the "text script" converter, which raises a SyntaxError when the body is HTML
    (the login page). This middleware turns the HTTP redirect into JS that
    load_js / webix understand.

    Independent of the authentication backend: it acts on any 301/302 to
    settings.LOGIN_URL, whether the login is the standard Django auth, OIDC or
    anything else.

    The webix.ajax calls (X-Webix-Ajax header, added by ajax.js) and the jQuery
    calls that do not ask for a script expect JSON and not JS: they receive a 401
    with login_url, which the onAjaxError and ajaxError handlers of ajax.js turn
    into the same notice.

    With an expired session the browser still sends the cookie but the user is
    anonymous: the views without login_required answer 403 or 404 instead of
    redirecting to the login, and those responses become the notice too.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self._login_url_cache = None

    def __call__(self, request):
        response = self.get_response(request)
        if not self._is_xhr(request):
            return response
        if response.status_code in (301, 302):
            if not self._is_login_redirect(response):
                return response
            login_url = response.get("Location") or self._login_url()
        elif response.status_code in (403, 404):
            if not self._is_session_expired(request) or not self._login_url():
                return response
            login_url = self._login_url()
        else:
            return response
        if self._is_webix_ajax(request) or not self._wants_script(request):
            # webix.ajax and jQuery without dataType script: login_url without next, never back to an ajax endpoint
            return JsonResponse({"login_url": self._login_url()}, status=401)
        js = render_to_string("django_webix/redirect_to_login.js", {"login_url": login_url})
        return HttpResponse(js, content_type="application/javascript; charset=utf-8", status=200)

    @staticmethod
    def _is_webix_ajax(request: HttpRequest) -> bool:
        """Call made with webix.ajax, which expects a JSON response"""
        return request.headers.get("X-Webix-Ajax") == "1"

    @staticmethod
    def _wants_script(request: HttpRequest) -> bool:
        """load_js and $.ajax with dataType script: the first accepted type is javascript"""
        accept = request.headers.get("Accept", "")
        first = accept.split(",")[0].split(";")[0].strip()
        return first in ("text/javascript", "application/javascript")

    @classmethod
    def _is_xhr(cls, request: HttpRequest) -> bool:
        """Ajax call: webix.ajax, jQuery on the same domain or load_js asking for a script"""
        if cls._is_webix_ajax(request):
            return True
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return True
        accept = request.headers.get("Accept", "")
        return "application/javascript" in accept or "text/javascript" in accept

    @staticmethod
    def _is_session_expired(request: HttpRequest) -> bool:
        """The browser sends the session cookie but the session is gone: the user is anonymous"""
        if settings.SESSION_COOKIE_NAME not in request.COOKIES:
            return False
        user = getattr(request, "user", None)
        return user is not None and not user.is_authenticated

    def _is_login_redirect(self, response) -> bool:
        location = response.get("Location", "")
        if not location:
            return False
        login_url = self._login_url()
        if not login_url:
            return False
        return location.startswith(login_url) or login_url in location

    def _login_url(self) -> str | None:
        if self._login_url_cache is not None:
            return self._login_url_cache
        url = getattr(settings, "LOGIN_URL", None)
        if not url:
            return None
        if url.startswith("/") or url.startswith("http"):
            self._login_url_cache = url
        else:
            try:
                self._login_url_cache = reverse(url)
            except Exception:
                self._login_url_cache = None
        return self._login_url_cache
