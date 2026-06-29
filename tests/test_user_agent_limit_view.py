"""Coverage push for django_webix.views.views_user_agent_limit.UserAgentLimit."""

from unittest.mock import MagicMock, patch

from django_webix.views.views_user_agent_limit import UserAgentLimit


def _make_ua(family="Chrome", version=(60,)):
    ua = MagicMock()
    ua.browser.family = family
    ua.browser.version = version
    return ua


class TestUserAgentLimitView:
    def test_get_context_data_with_chrome(self, rf):
        request = rf.get("/")
        view = UserAgentLimit()
        view.request = request
        view.kwargs = {}
        with patch(
            "django_webix.views.views_user_agent_limit.get_user_agent",
            return_value=_make_ua("Chrome", (50,)),
        ):
            ctx = view.get_context_data()
        assert ctx["family"] == "chrome"
        assert ctx["major_version"] == 50
        assert ctx["major_version_minimum"] == 60
        assert ctx["user_agent"] is not None

    def test_get_context_data_with_unknown(self, rf):
        request = rf.get("/")
        view = UserAgentLimit()
        view.request = request
        view.kwargs = {}
        with patch(
            "django_webix.views.views_user_agent_limit.get_user_agent",
            return_value=_make_ua("Konqueror", (4,)),
        ):
            ctx = view.get_context_data()
        assert ctx["family"] == "konqueror"
        assert ctx["major_version"] == 4
        assert ctx["major_version_minimum"] is None

    def test_view_renders_via_url(self, client):
        # webix_user_agent_limit url is wired in django_webix.urls
        from django.urls import reverse

        url = reverse("webix_user_agent_limit")
        response = client.get(url, HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0) Chrome/50.0.0.0")
        assert response.status_code == 200
