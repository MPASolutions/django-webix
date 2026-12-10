"""Coverage push for django_webix.middleware.WebixAjaxLoginRedirectMiddleware
(UserAgentLimitMiddleware is tested in test_user_agent_middleware.py)."""

import json
from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseNotFound, HttpResponseRedirect
from django.template.loader import render_to_string
from django_webix.middleware import WebixAjaxLoginRedirectMiddleware

# Accept header that jQuery 3.7.1 sends with dataType "script"
JQUERY_ACCEPT_SCRIPT = (
    "text/javascript, application/javascript, application/ecmascript, application/x-ecmascript, */*; q=0.01"
)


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
        """Request with the session cookie still in the browser but an anonymous user"""
        request = rf.get("/", **headers)
        request.COOKIES[settings.SESSION_COOKIE_NAME] = "scaduta"
        request.user = AnonymousUser()
        return request

    def test_webix_ajax_login_redirect_returns_401_json(self, rf, settings):
        """webix.ajax sent back to the login receives 401 with the login_url, without next"""
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_WEBIX_AJAX="1")
        response = self._mw(HttpResponseRedirect("/login/?next=/foo"))(request)
        assert response.status_code == 401
        assert json.loads(response.content) == {"login_url": "/login/"}

    def test_webix_ajax_expired_session_404_returns_401_json(self, rf, settings):
        """Expired session and view without login_required: the 404 becomes 401"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(rf, settings, HTTP_X_WEBIX_AJAX="1")
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 401
        assert json.loads(response.content) == {"login_url": "/login/"}

    def test_xhr_expired_session_403_returns_js(self, rf, settings):
        """Expired session on a jQuery or load_js call: the redirect script answers"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(
            rf, settings, HTTP_X_REQUESTED_WITH="XMLHttpRequest", HTTP_ACCEPT=JQUERY_ACCEPT_SCRIPT
        )
        response = self._mw(HttpResponseForbidden())(request)
        assert response.status_code == 200
        assert "javascript" in response["Content-Type"]

    def test_webix_ajax_404_without_session_cookie_passthrough(self, rf, settings):
        """Without a session cookie a 404 stays a 404: there was no session to lose"""
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_WEBIX_AJAX="1")
        request.user = AnonymousUser()
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 404

    def test_webix_ajax_404_authenticated_passthrough(self, rf, settings):
        """Authenticated user: the 404 is real and passes as it is"""
        settings.LOGIN_URL = "/login/"
        request = rf.get("/", HTTP_X_WEBIX_AJAX="1")
        request.COOKIES[settings.SESSION_COOKIE_NAME] = "valida"
        request.user = MagicMock(is_authenticated=True)
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 404

    def test_non_xhr_expired_session_404_passthrough(self, rf, settings):
        """A page loaded by the browser is not an ajax call: the 404 passes"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(rf, settings)
        response = self._mw(HttpResponseNotFound())(request)
        assert response.status_code == 404

    # Accept of jQuery 3.7.1 with dataType "json" and without dataType
    @pytest.mark.parametrize("accept", ["application/json, text/javascript, */*; q=0.01", "*/*"])
    def test_jquery_not_script_login_redirect_returns_401_json(self, rf, settings, accept):
        """$.ajax with dataType json or without dataType sent back to the login receives 401 and not the script"""
        settings.LOGIN_URL = "/login/"
        request = rf.post("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest", HTTP_ACCEPT=accept)
        response = self._mw(HttpResponseRedirect("/login/?next=/foo"))(request)
        assert response.status_code == 401
        assert json.loads(response.content) == {"login_url": "/login/"}

    def test_webix_ajax_success_passthrough(self, rf, settings):
        """Successful responses are left alone"""
        settings.LOGIN_URL = "/login/"
        request = self._expired_request(rf, settings, HTTP_X_WEBIX_AJAX="1")
        response = self._mw(HttpResponse("ok"))(request)
        assert response.status_code == 200
        assert response.content == b"ok"


def test_ajax_js_marks_webix_ajax_and_handles_401():
    """ajax.js adds the header to the webix.ajax calls and handles the 401 only once"""
    js = render_to_string("django_webix/include/utils/ajax.js")
    assert 'headers["X-Webix-Ajax"] = "1"' in js
    assert 'webix.attachEvent("onAjaxError", webix_login_required_notice)' in js
    assert "$(document).ajaxError(" in js
    assert "window.webix_login_required = true" in js


def test_redirect_to_login_js_shows_one_notice():
    """The redirect script opens no second notice when the first one is already open"""
    js = render_to_string("django_webix/redirect_to_login.js", {"login_url": "/login/"})
    assert "if (!window.webix_login_required)" in js
    assert 'loading("/login/")' in js
