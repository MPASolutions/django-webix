"""Coverage push for django_webix.middleware:
UserAgentLimitMiddleware + WebixAjaxLoginRedirectMiddleware."""

from unittest.mock import MagicMock, patch

import pytest
from django.http import HttpResponse, HttpResponseRedirect

from django_webix.middleware import UserAgentLimitMiddleware, WebixAjaxLoginRedirectMiddleware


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
        request = rf.get("/", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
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
