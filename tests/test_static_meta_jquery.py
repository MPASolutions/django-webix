"""static_meta.html and jQuery 4: same origin dataType "script" requests must go through XHR, as in jQuery 3.

jQuery 4 sends every async dataType "script" request without headers through a <script> tag, forcing GET:
the POST of a form or of an action becomes a GET and saves nothing. The prefilter in static_meta.html restores
the jQuery 3 behaviour. The browser test needs playwright (`uv run --with playwright ...`) and is skipped without it.
"""

import re
from pathlib import Path

import django_webix
import pytest
from django.conf import settings
from django.template.loader import render_to_string

PREFILTER = "jQuery.ajaxPrefilter('+script'"
ORIGIN = "http://dwx.test"


def _static_meta_scripts():
    """Script tags of static_meta.html, in document order"""
    return re.findall(r"<script\b[^>]*>.*?</script>", render_to_string("django_webix/static_meta.html"), re.S)


def _jquery_index(scripts):
    """Position of the jQuery script tag"""
    return next(i for i, s in enumerate(scripts) if re.search(r'src="[^"]*django_webix/jquery-[\d.]+\.min\.js', s))


def test_prefilter_right_after_jquery():
    """The prefilter is the script right after jQuery: it runs before any other script can send a request"""
    scripts = _static_meta_scripts()
    i = _jquery_index(scripts)
    assert PREFILTER in scripts[i + 1]
    assert sum(PREFILTER in s for s in scripts) == 1


@pytest.fixture
def browser_page():
    """Chromium page, skipped when playwright is not installed"""
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            yield browser.new_page()
        finally:
            browser.close()


def _serve_page(page, received):
    """Serves jQuery and the static_meta prefilters (webix is missing: the other scripts would stop the page),
    records the method of every ajax request"""
    scripts = _static_meta_scripts()
    i = _jquery_index(scripts)
    page_scripts = [scripts[i]] + [s for s in scripts[i + 1 :] if "ajaxPrefilter" in s]
    html = "<!doctype html><html><head>{}</head><body></body></html>".format("".join(page_scripts))
    static_root = Path(django_webix.__file__).parent / "static"

    def handle(route, request):
        """Page and static files from disk, any other request is recorded and answered with a script"""
        url = request.url.split("?")[0]
        if url == ORIGIN + "/page":
            return route.fulfill(status=200, content_type="text/html", body=html)
        if url.startswith(ORIGIN + "/" + settings.STATIC_URL.strip("/") + "/"):
            path = static_root / url.split(settings.STATIC_URL, 1)[1]
            return route.fulfill(status=200, content_type="application/javascript", body=path.read_text())
        received.append(
            {
                "url": url,
                "method": request.method,
                "xhr": request.headers.get("x-requested-with"),
                "body": request.post_data,
            }
        )
        return route.fulfill(status=200, content_type="application/javascript", body="window.dwxDone = true;")

    page.route("**/*", handle)
    page.goto(ORIGIN + "/page")


def _send(page, options):
    """Runs $.ajax with the given options and waits for its end"""
    return page.evaluate(
        """function (options) {
            return new Promise(function (resolve) {
                $.ajax(options).always(function (a, textStatus) { resolve(textStatus); });
            });
        }""",
        options,
    )


def test_same_origin_post_script_stays_post(browser_page):
    """toolbar_form_save, actions and load_js: POST with dataType script and no headers"""
    received = []
    _serve_page(browser_page, received)
    assert (
        _send(browser_page, {"url": "/save/", "type": "POST", "dataType": "script", "data": {"a": "1"}}) == "success"
    )
    assert received == [{"url": ORIGIN + "/save/", "method": "POST", "xhr": "XMLHttpRequest", "body": "a=1"}]
    assert browser_page.evaluate("window.dwxDone") is True


@pytest.mark.parametrize(
    "options",
    [
        pytest.param({"url": "http://other.test/x.js", "type": "POST", "dataType": "script"}, id="cross_domain"),
        pytest.param(
            {"url": "/x.js", "type": "POST", "dataType": "script", "scriptAttrs": {"nonce": "n"}}, id="attrs"
        ),
    ],
)
def test_script_tag_cases_unchanged(browser_page, options):
    """Cross domain requests and scriptAttrs keep the jQuery script tag: GET without X-Requested-With"""
    received = []
    _serve_page(browser_page, received)
    assert _send(browser_page, options) == "success"
    assert [(r["method"], r["xhr"]) for r in received] == [("GET", None)]
