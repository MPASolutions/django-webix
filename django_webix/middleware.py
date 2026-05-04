from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin
from django_user_agents.utils import get_user_agent


def get_limit_version(family: str) -> int | None:
    # Chrom * >= 60(25 / 7 / 2017)
    # IE >= 11.0(26 / 06 / 2013)NO
    # Samsung Internet >= 8(1 / 12 / 2018)
    # Safari >= 11(1 / 1 / 2015)
    # Edge >= 40(1 / 4 / 2017)
    # Firefox >= 60(9 / 5 / 2018)
    # Opera >= 47(9 / 8 / 2017)
    if "chrom" in family:
        return 60
    elif "ie" in family:
        return 12  # escludo ogni 11
    elif "samsung internet" in family:
        return 8
    elif "safari" in family:
        return 11
    elif "edge" in family:
        return 40
    elif "firefox" in family:
        return 60
    elif "opera" in family:
        return 47


class UserAgentLimitMiddleware(MiddlewareMixin):
    # user_agent.browser  # returns Browser(family='Mobile Safari', version=(5, 1), version_string='5.1')
    # user_agent.browser.family  # returns 'Mobile Safari'
    # user_agent.browser.version  # returns (5, 1)
    # user_agent.browser.version_string   # returns '5.1'
    def process_request(self, request: HttpRequest) -> HttpResponseRedirect | None:

        user_agent = get_user_agent(request)
        if (
            user_agent is not None
            and user_agent.browser is not None
            and user_agent.browser.family is not None
            and user_agent.browser.version is not None
            and len(user_agent.browser.version) > 0
        ):
            family = user_agent.browser.family.lower()
            major_version = user_agent.browser.version[0]
            url_redirect = getattr(settings, "WEBIX_USER_AGENT_LIMIT_REDIRECT", "webix_user_agent_limit")

            limit_version = get_limit_version(family)
            if limit_version is not None and major_version < limit_version:
                if reverse(url_redirect) != request.path:
                    return HttpResponseRedirect(reverse(url_redirect))


class WebixAjaxLoginRedirectMiddleware:
    """Intercetta redirect verso settings.LOGIN_URL su richieste XHR e li sostituisce
    con una response JS che mostra un webix.modalbox e poi redirige in JS.

    Necessario perche' load_js usa dataType="script" e jQuery passa il body al
    converter "text script", causando SyntaxError quando il body e' HTML (pagina
    login). Questo middleware traduce il redirect HTTP in JS comprensibile da
    load_js / webix.

    Indipendente rispetto al backend di autenticazione: si attiva su qualsiasi
    301/302 verso settings.LOGIN_URL, a prescindere da Django auth standard,
    OIDC o altro.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self._login_url_cache = None

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code not in (301, 302):
            return response
        if not self._is_xhr(request):
            return response
        if not self._is_login_redirect(response):
            return response
        login_url = response.get("Location") or self._login_url()
        js = render_to_string("django_webix/redirect_to_login.js", {"login_url": login_url})
        return HttpResponse(js, content_type="application/javascript; charset=utf-8", status=200)

    @staticmethod
    def _is_xhr(request: HttpRequest) -> bool:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return True
        accept = request.headers.get("Accept", "")
        return "application/javascript" in accept or "text/javascript" in accept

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
