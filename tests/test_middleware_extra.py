"""Coverage push for django_webix.middleware:
UserAgentLimitMiddleware + WebixAjaxLoginRedirectMiddleware."""

import json
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotFound, HttpResponseRedirect
from django.template.loader import render_to_string
from django_webix.middleware import UserAgentLimitMiddleware, WebixAjaxLoginRedirectMiddleware

# header Accept che jQuery 3.7.1 manda con dataType "script"
JQUERY_ACCEPT_SCRIPT = (
    "text/javascript, application/javascript, application/ecmascript, application/x-ecmascript, */*; q=0.01"
)


def _make_ua(family=None, version=None):
    if family is None:
        return None
    ua = MagicMock()
    ua.browser.family = family
    ua.browser.version = version if version is not None else ()
    return ua


class TestUserAgentLimitMiddleware:
    def test_modern_chrome_passes(self, rf):
        request = rf.get("/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=_make_ua("Chrome", (120,))):
            response = mw.process_request(request)
        assert response is None

    def test_old_chrome_redirects(self, rf):
        request = rf.get("/some-page/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=_make_ua("Chrome", (50,))):
            response = mw.process_request(request)
        assert isinstance(response, HttpResponseRedirect)

    def test_old_ie_redirects(self, rf):
        request = rf.get("/x/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=_make_ua("IE", (11,))):
            response = mw.process_request(request)
        assert isinstance(response, HttpResponseRedirect)

    def test_no_user_agent_passes(self, rf):
        request = rf.get("/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=None):
            response = mw.process_request(request)
        assert response is None

    def test_user_agent_missing_browser_passes(self, rf):
        request = rf.get("/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        ua = MagicMock()
        ua.browser = None
        with patch("django_webix.middleware.get_user_agent", return_value=ua):
            response = mw.process_request(request)
        assert response is None

    def test_user_agent_missing_version_passes(self, rf):
        request = rf.get("/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=_make_ua("Chrome", ())):
            response = mw.process_request(request)
        assert response is None

    def test_unknown_browser_passes(self, rf):
        request = rf.get("/")
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=_make_ua("Lynx", (2,))):
            response = mw.process_request(request)
        assert response is None

    def test_already_on_limit_page_no_loop(self, rf):
        from django.urls import reverse

        url = reverse("webix_user_agent_limit")
        request = rf.get(url)
        mw = UserAgentLimitMiddleware(lambda r: HttpResponse("ok"))
        with patch("django_webix.middleware.get_user_agent", return_value=_make_ua("Chrome", (50,))):
            response = mw.process_request(request)
        assert response is None


class TestWebixAjaxLoginRedirectMiddleware:
    def _mw(self, response):
        return WebixAjaxLoginRedirectMiddleware(lambda r: response)

    def test_non_redirect_passthrough(self, rf):
        request = rf.get("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        mw = self._mw(HttpResponse("ok"))
        response = mw(request)
        assert response.status_code == 200
        assert response.content == b"ok"

    def test_non_xhr_redirect_passthrough(self, rf):
        request = rf.get("/")
        mw = self._mw(HttpResponseRedirect("/login/"))
        response = mw(request)
        assert response.status_code == 302

    def test_xhr_redirect_non_login_passthrough(self, rf, settings):
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        mw = self._mw(HttpResponseRedirect("/other/"))
        response = mw(request)
        # not login redirect → passthrough
        assert response.status_code == 302

    def test_xhr_login_redirect_returns_js(self, rf, settings):
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest", HTTP_ACCEPT=JQUERY_ACCEPT_SCRIPT)
        mw = self._mw(HttpResponseRedirect("/login/?next=/foo"))
        response = mw(request)
        assert response.status_code == 200
        assert "javascript" in response["Content-Type"]

    def test_xhr_via_accept_header(self, rf, settings):
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_ACCEPT="application/javascript")
        mw = self._mw(HttpResponseRedirect("/login/"))
        response = mw(request)
        assert response.status_code == 200
        assert "javascript" in response["Content-Type"]

    def test_redirect_with_no_location_passthrough(self, rf, settings):
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        resp = HttpResponse(status=302)
        # explicitly remove Location
        if "Location" in resp:
            del resp["Location"]
        mw = self._mw(resp)
        response = mw(request)
        assert response.status_code == 302

    def test_login_url_resolves_named_url(self, rf, settings):
        # named URL → reverse path
        settings.LOGIN_URL = "admin:login"
        mw = WebixAjaxLoginRedirectMiddleware(lambda r: HttpResponse())
        url = mw._login_url()
        # admin:login reverses to /admin/login/ in test project
        assert url is not None
        assert url.startswith("/")

    def test_login_url_invalid_returns_none(self, rf, settings):
        settings.LOGIN_URL = "nonexistent:nope"
        mw = WebixAjaxLoginRedirectMiddleware(lambda r: HttpResponse())
        url = mw._login_url()
        assert url is None

    def test_login_url_absolute_passthrough(self, rf, settings):
        settings.LOGIN_URL = "https://example.com/login"
        mw = WebixAjaxLoginRedirectMiddleware(lambda r: HttpResponse())
        url = mw._login_url()
        assert url == "https://example.com/login"

    def test_login_url_cached(self, rf, settings):
        settings.LOGIN_URL = "/login/"
        mw = WebixAjaxLoginRedirectMiddleware(lambda r: HttpResponse())
        first = mw._login_url()
        # change setting after caching
        settings.LOGIN_URL = "/other/"
        second = mw._login_url()
        assert first == second  # cached

    def _expired_request(self, rf, settings, **headers):
        """Richiesta con il cookie di sessione ancora nel browser ma utente anonimo"""
        request = rf.get("/", **headers)
        request.COOKIES[settings.SESSION_COOKIE_NAME] = "scaduta"
        request.user = AnonymousUser()
        return request

    def test_webix_ajax_login_redirect_returns_401_json(self, rf, settings):
        """webix.ajax rimandata al login riceve 401 con il login_url, senza next"""
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_WEBIX_AJAX="1")
        response = self._mw(HttpResponseRedirect("/login/?next=/foo"))(request)
        assert response.status_code == 401
        assert json.loads(response.content) == {"login_url": "/login/"}

    def test_webix_ajax_expired_session_404_returns_401_json(self, rf, settings):
        """Sessione scaduta e view senza login_required: il 404 diventa 401"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(rf, settings, HTTP_X_WEBIX_AJAX="1")
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 401
        assert json.loads(response.content) == {"login_url": "/login/"}

    def test_xhr_expired_session_403_returns_js(self, rf, settings):
        """Sessione scaduta su una chiamata jQuery o load_js: risponde lo script di redirect"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(
            rf, settings, HTTP_X_REQUESTED_WITH="XMLHttpRequest", HTTP_ACCEPT=JQUERY_ACCEPT_SCRIPT
        )
        response = self._mw(HttpResponseForbidden())(request)
        assert response.status_code == 200
        assert "javascript" in response["Content-Type"]

    def test_webix_ajax_404_without_session_cookie_passthrough(self, rf, settings):
        """Senza cookie di sessione un 404 resta un 404: non c'era una sessione da perdere"""
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_WEBIX_AJAX="1")
        request.user = AnonymousUser()
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 404

    def test_webix_ajax_404_authenticated_passthrough(self, rf, settings):
        """Utente autenticato: il 404 e' vero e passa com'e'"""
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_WEBIX_AJAX="1")
        request.COOKIES[settings.SESSION_COOKIE_NAME] = "valida"
        request.user = MagicMock(is_authenticated=True)
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 404

    def test_non_xhr_expired_session_404_passthrough(self, rf, settings):
        """Una pagina caricata dal browser non e' una chiamata ajax: il 404 passa"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(rf, settings)
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 404

    # Accept di jQuery 3.7.1 con dataType "json" e senza dataType
    @pytest.mark.parametrize("accept", ["application/json, text/javascript, */*; q=0.01", "*/*"])
    def test_jquery_not_script_login_redirect_returns_401_json(self, rf, settings, accept):
        """$.ajax con dataType json o senza dataType rimandata al login riceve 401 e non lo script"""
        settings.LOGIN_URL = "/login/"
        request = rf.post("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest", HTTP_ACCEPT=accept)
        response = self._mw(HttpResponseRedirect("/login/?next=/foo"))(request)
        assert response.status_code == 401
        assert json.loads(response.content) == {"login_url": "/login/"}

    def test_webix_ajax_success_passthrough(self, rf, settings):
        """Le risposte riuscite non si toccano"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(rf, settings, HTTP_X_WEBIX_AJAX="1")
        response = self._mw(HttpResponse("ok"))(request)
        assert response.status_code == 200
        assert response.content == b"ok"


def test_ajax_js_marks_webix_ajax_and_handles_401():
    """ajax.js aggiunge l'header alle chiamate webix.ajax e gestisce il 401 una volta sola"""
    js = render_to_string("django_webix/include/utils/ajax.js")
    assert 'headers["X-Webix-Ajax"] = "1"' in js
    assert 'webix.attachEvent("onAjaxError", webix_login_required_notice)' in js
    assert "$(document).ajaxError(" in js
    assert "window.webix_login_required = true" in js


def test_redirect_to_login_js_shows_one_notice():
    """Lo script di redirect non apre un secondo avviso se il primo e' gia' aperto"""
    js = render_to_string("django_webix/redirect_to_login.js", {"login_url": "/login/"})
    assert "if (!window.webix_login_required)" in js
    assert 'loading("/login/")' in js
