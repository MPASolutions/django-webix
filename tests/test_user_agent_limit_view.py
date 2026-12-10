"""The page of django_webix.views.views_user_agent_limit.UserAgentLimit."""

from django.urls import reverse

IE11 = "Mozilla/5.0 (Windows NT 10.0; WOW64; Trident/7.0; rv:11.0) like Gecko"
CHROME_50 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.0.0 Safari/537.36"
)


class TestUserAgentLimitView:
    def test_old_chrome(self, client):
        response = client.get(reverse("webix_user_agent_limit"), HTTP_USER_AGENT=CHROME_50)
        assert response.status_code == 200
        assert response.context["user_agent"].ua_string == CHROME_50
        assert response.context["family"] == "chrome"
        assert response.context["major_version"] == 50
        assert response.context["major_version_minimum"] == 54
        assert "chrome 50 &lt; 54" in response.content.decode()

    def test_internet_explorer(self, client):
        response = client.get(reverse("webix_user_agent_limit"), HTTP_USER_AGENT=IE11)
        assert response.context["family"] == "ie"
        assert response.context["major_version"] == 11
        assert "ie 11 &lt; 12" in response.content.decode()

    def test_unknown_browser_opened_directly(self, client):
        """A browser that is not recognized can still open the page: no versions are shown."""
        response = client.get(reverse("webix_user_agent_limit"), HTTP_USER_AGENT="Konqueror/4.0")
        assert response.status_code == 200
        assert response.context["family"] is None
        assert response.context["major_version"] is None
        assert response.context["major_version_minimum"] is None
        assert "&lt;" not in response.content.decode()

    def test_without_user_agent_header(self, client):
        response = client.get(reverse("webix_user_agent_limit"))
        assert response.status_code == 200
        assert response.context["user_agent"].ua_string == ""

    def test_webix_skin_carries_the_webix_version(self, client, settings):
        """The version in the url of the skin makes the browser load it again after an update of Webix"""
        response = client.get(reverse("webix_user_agent_limit"))
        assert f"compact.min.css?ver={settings.WEBIX_VERSION}" in response.content.decode()
