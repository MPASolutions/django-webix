"""Back and forward reload the page saved in the history: load_js runs it as a script, so only a page of this site.

The state comes from the history or from the `state` parameter of the URL, which anyone can write in a link: a
script of another site would run in the session of who opens it. The test runs the real utils.js in Chromium.
"""

import pytest
from tests import test_ajax_errors as ajax, test_webix_template_injection as injection

pytestmark = pytest.mark.django_db

browser = injection.browser
ajax_page = ajax.ajax_page

POPSTATE = """(lnk) => {
    window.ran = undefined;
    window.dispatchEvent(new PopStateEvent("popstate", {state: {lnk: lnk}}));
}"""


@pytest.fixture
def other_site(ajax_page):
    """Requests to another site are recorded and answered with a script that marks the page"""
    requested = []

    def handle(route, request):
        requested.append(request.url)
        route.fulfill(status=200, content_type="application/javascript", body="window.ran = 'other';")

    ajax_page.route("**://other.example/**", handle)
    return requested


def test_a_page_of_this_site_is_loaded(ajax_page, other_site):
    ajax_page.answers["page"] = (200, "application/javascript", "window.ran = 'here';")
    ajax_page.evaluate(POPSTATE, "/answer/page")
    ajax_page.wait_for_timeout(900)
    assert ajax_page.evaluate("window.ran") == "here"


@pytest.mark.parametrize("lnk", ["https://other.example/x.js", "//other.example/x.js"])
def test_a_page_of_another_site_is_not_loaded(ajax_page, other_site, lnk):
    ajax_page.evaluate(POPSTATE, lnk)
    ajax_page.wait_for_timeout(900)
    assert other_site == []
    assert ajax_page.evaluate("window.ran === undefined")
