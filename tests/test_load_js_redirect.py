"""load_js runs the answer as a script only when it comes from this site, also after a redirect.

popstate checks the origin of the state before the request, but jQuery sends a same origin script through XHR,
which follows a redirect to another site and runs its answer when that site allows any origin: an open redirect
of the site was enough to run the script of another site. Playwright does not route the requests of a redirect,
so a real server answers them: Chromium resolves the two sites to it, without its checks on local addresses.
"""

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from tests import test_ajax_errors as ajax, test_webix_template_injection as injection

pytestmark = pytest.mark.django_db

ajax_page = ajax.ajax_page

POPSTATE = """(lnk) => {
    window.ran = undefined;
    window.dispatchEvent(new PopStateEvent("popstate", {state: {lnk: lnk}}));
}"""


class Handler(BaseHTTPRequestHandler):
    """The script of each site marks the page with its name; another site allows any origin"""

    def do_GET(self):
        """Script of the site named by the Host header"""
        host = self.headers["Host"].split(":")[0]
        body = ("window.ran = '%s';" % ("here" if host == "dwx.test" else "other")).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/javascript")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        """Quiet: the requests are not printed in the test output"""


@pytest.fixture(scope="module")
def browser():
    """Chromium that sends this site and another site to the real server of the module"""
    sync_api = pytest.importorskip("playwright.sync_api")
    injection._webix_file("webix.min.js")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = "127.0.0.1:%d" % server.server_address[1]
    previous = os.environ.get("DJANGO_ALLOW_ASYNC_UNSAFE")
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
    try:
        with sync_api.sync_playwright() as p:
            chromium = p.chromium.launch(
                args=[
                    "--host-resolver-rules=MAP dwx.test %s, MAP other.example %s" % (address, address),
                    "--disable-features=BlockInsecurePrivateNetworkRequests,PrivateNetworkAccessSendPreflights,"
                    "PrivateNetworkAccessRespectPreflightResults,LocalNetworkAccessChecks",
                ]
            )
            try:
                yield chromium
            finally:
                chromium.close()
    finally:
        server.shutdown()
        if previous is None:
            os.environ.pop("DJANGO_ALLOW_ASYNC_UNSAFE")
        else:
            os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = previous


def redirected(page, location):
    """What popstate runs when the state of this site answers with a redirect to `location`"""
    page.route(
        injection.ORIGIN + "/redirect/**",
        lambda route, request: route.fulfill(status=302, headers={"Location": location}, body=""),
    )
    page.evaluate(POPSTATE, "/redirect/")
    page.wait_for_timeout(900)
    return page.evaluate("[window.ran === undefined ? null : window.ran, window.alerts]")


def test_redirect_to_another_site_does_not_run(ajax_page):
    """The answer of the other site is refused as a broken page"""
    assert redirected(ajax_page, "http://other.example/x.js") == [None, [ajax.SERVER]]


def test_redirect_on_this_site_runs(ajax_page):
    """A page moved on this site still runs, as before"""
    assert redirected(ajax_page, injection.ORIGIN + "/moved/x.js") == ["here", []]
