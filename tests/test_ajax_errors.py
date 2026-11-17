"""A failed request tells what went wrong, and an update of a list cell without its row is refused with a 400.

load_js showed "Server error" for every status but 403: a 404 or a refused request looked like a crash of the
server. The browser tests run the real utils.js in Chromium against answers of every kind and read the alert;
the text that comes from the server is shown as text.

The browser tests need playwright and Webix as tests/test_webix_template_injection.py, whose Chromium they share.
"""

import json
import re
from pathlib import Path
from urllib.parse import urlencode

import django_webix
import pytest
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.urls import path
from django.utils.translation import gettext
from django_webix.views.generic.list import WebixListView
from tests import test_webix_cells_options as cells, test_webix_template_injection as injection
from tests.app_name.models import Author, Book

JQUERY = Path(django_webix.__file__).parent / "static" / "django_webix" / "jquery-4.0.0.min.js"
HTML = "<img src=x onerror=window.pwned=1>"

pytestmark = pytest.mark.django_db

browser = injection.browser
list_page = cells.list_page

# alerts are recorded instead of shown; the answers of /answer/<n> are given by the test
SETUP = """([prefilter, utils]) => {
    globalThis.pwned = undefined;
    window.whenWebgisReady = function () {};
    (0, eval)(prefilter);
    (0, eval)(utils);
    webix.ui({id: "content_right", rows: [], width: 1000, height: 700});
    window.alerts = [];
    webix.alert = function (message) { window.alerts.push(message); };
}"""

LOAD = """([url, dataType]) => {
    window.alerts = [];
    if (dataType === "json")
        load_js(url, undefined, undefined, "GET", undefined, undefined, "json", false, undefined, undefined,
                undefined, undefined, false, false);
    else
        load_js(url, undefined, undefined, undefined, undefined, undefined, undefined, false, undefined, undefined,
                undefined, undefined, false);
}"""

SHOWN = """() => {
    const box = document.createElement("div");
    box.innerHTML = window.alerts.join("|");
    document.body.appendChild(box);
    return {alerts: window.alerts, imgs: document.querySelectorAll('img[src="x"]').length,
            pwned: globalThis.pwned === undefined ? null : globalThis.pwned};
}"""

NOT_FOUND = "Pagina o oggetto non trovato"
INVALID = "Richiesta non valida"
DENIED = "Permesso negato"
# the catalogue of an app earlier in INSTALLED_APPS translates it before the package one
SERVER = gettext("Server error")
OFFLINE = "Il server non è raggiungibile: controlla la connessione"


@pytest.fixture
def ajax_page(browser, rf):
    """A page with webix, jquery and utils.js; /answer/<name> gives the answer registered in page.answers"""
    request = rf.get("/")
    request.user = User()
    context = {"webix_container_id": "content_right", "webix_overlay_container_id": "content_right"}
    utils = render_to_string("django_webix/include/utils.js", context, request=request)
    # the jQuery prefilter of the pages: same origin scripts go through XHR, with their real status
    meta = render_to_string("django_webix/static_meta.html", request=request)
    prefilter = re.search(
        r"<script[^>]*>\s*(//[^\n]*\n\s*)*if \(typeof jQuery[^<]*ajaxPrefilter.*?</script>", meta, re.S
    )
    prefilter = prefilter.group(0).split(">", 1)[1].rsplit("</script>", 1)[0]
    files = {
        "/webix.min.js": injection._webix_file("webix.min.js"),
        "/webix.min.css": injection._webix_file("webix.min.css"),
    }
    new_page = browser.new_page()
    new_page.answers = {}

    def handle(route, request):
        path = request.url[len(injection.ORIGIN) :]
        if path in files:
            kind = "application/javascript" if path.endswith(".js") else "text/css"
            route.fulfill(body=files[path], content_type=kind)
        elif path.startswith("/answer/"):
            # jquery adds ?_=<time> to the scripts
            answer = new_page.answers[path[len("/answer/") :].split("?")[0]]
            if answer is None:
                route.abort("connectionrefused")
            else:
                status, content_type, body = answer
                route.fulfill(status=status, content_type=content_type, body=body)
        else:
            route.fulfill(body=injection.PAGE, content_type="text/html")

    new_page.route(injection.ORIGIN + "/**", handle)
    new_page.goto(injection.ORIGIN + "/")
    new_page.add_script_tag(path=str(JQUERY))
    new_page.evaluate(SETUP, [prefilter, utils])
    try:
        yield new_page
    finally:
        new_page.close()


def shown(page, name, answer, data_type="script"):
    """What load_js shows when the server gives `answer` (status, content type, body), or None for no connection"""
    page.answers[name] = answer
    page.evaluate(LOAD, ["/answer/" + name, data_type])
    page.wait_for_timeout(900)
    return page.evaluate(SHOWN)


def test_not_found(ajax_page):
    assert shown(ajax_page, "404", (404, "text/html", "<h1>Not Found</h1>"))["alerts"] == [NOT_FOUND]


def test_not_found_json_request(ajax_page):
    """The json requests of load_js (delete check, list editing) tell the same"""
    assert shown(ajax_page, "404j", (404, "text/html", "<h1>Not Found</h1>"), "json")["alerts"] == [NOT_FOUND]


def test_permission_denied(ajax_page):
    assert shown(ajax_page, "403", (403, "text/html", "<h1>403 Forbidden</h1>"))["alerts"] == [DENIED]


def test_server_error(ajax_page):
    assert shown(ajax_page, "500", (500, "text/html", "<h1>Server Error (500)</h1>"))["alerts"] == [SERVER]


def test_bad_request_without_message(ajax_page):
    """An HTML page of error is not shown"""
    assert shown(ajax_page, "400", (400, "text/html", "<h1>Bad Request (400)</h1>"))["alerts"] == [INVALID]


@pytest.mark.parametrize("data_type", ["script", "json"])
def test_bad_request_message_of_the_server_as_text(ajax_page, data_type):
    """The message of a JSON answer is shown escaped: nothing in it runs"""
    body = json.dumps({"status": False, "message": "Valore " + HTML})
    result = shown(ajax_page, "400m" + data_type, (400, "application/json", body), data_type)
    assert result["alerts"] == [INVALID + "<br>Valore &lt;img src=x onerror=window.pwned=1&gt;"]
    assert result["imgs"] == 0
    assert result["pwned"] is None


def test_bad_request_plain_text(ajax_page):
    result = shown(ajax_page, "400t", (400, "text/plain", "Data non valida & <b>"))
    assert result["alerts"] == [INVALID + "<br>Data non valida &amp; &lt;b&gt;"]


def test_no_connection(ajax_page):
    assert shown(ajax_page, "offline", None)["alerts"] == [OFFLINE]


def test_no_connection_while_leaving_the_page(ajax_page):
    """Firefox cuts the requests as soon as the page starts to leave: nothing is told on the page being left"""
    ajax_page.evaluate("() => window.dispatchEvent(new Event('beforeunload'))")
    assert shown(ajax_page, "leaving", None)["alerts"] == []


def test_expired_session_left_to_its_notice(ajax_page):
    """401 is told once by the notice of the expired session, not by load_js"""
    assert shown(ajax_page, "401", (401, "application/json", "{}"))["alerts"] == []


# ---------- update of a list cell ----------


class BookEditListView(WebixListView):
    model = Book
    check_permissions = False
    fields_editable = ["title"]


urlpatterns = [path("books/", BookEditListView.as_view())]


@pytest.fixture
def editor(client):
    """A client logged in as superuser"""
    client.force_login(User.objects.create_superuser(username="admin", password="x", email="a@b.it"))
    return client


def update(client, data):
    """Answer of the list to the POST of a cell edit"""
    return client.post("/books/?update", urlencode(data), content_type="application/x-www-form-urlencoded")


@pytest.mark.urls("tests.test_ajax_errors")
@pytest.mark.parametrize("data", [{"title": "Nuovo"}, {"pk": "", "title": "Nuovo"}, {"pk": "abc", "title": "Nuovo"}])
def test_update_without_valid_pk_is_a_bad_request(editor, data):
    """It used to raise in the update view: a 500"""
    response = update(editor, data)
    assert response.status_code == 400
    assert json.loads(response.content) == {"status": False, "message": "La riga da aggiornare manca o non è valida"}


@pytest.mark.urls("tests.test_ajax_errors")
def test_update_with_pk_still_saves(editor):
    book = Book.objects.create(title="Vecchio", author=Author.objects.create(name="A"), isbn="1")
    response = update(editor, {"pk": str(book.pk), "title": "Nuovo"})
    assert response.status_code == 200
    assert json.loads(response.content)["status"] is True
    book.refresh_from_db()
    assert book.title == "Nuovo"


@pytest.mark.django_db(transaction=True)
@pytest.mark.urls("tests.test_webix_cells_options")
def test_list_edit_of_a_row_gone_tells_not_found(list_page):
    """The cell edit of a row deleted meanwhile: the list tells it is not found and keeps the old value"""
    item = cells.book("Vecchio", "Autore")
    cells.open_list(list_page, "book", 1)
    list_page.evaluate("() => { window.alerts = []; webix.alert = (message) => window.alerts.push(message); }")
    item.delete()
    list_page.evaluate(cells.EDIT, [cells.DATATABLE, "title", "Nuovo"])
    list_page.wait_for_timeout(600)
    assert list_page.evaluate("() => window.alerts") == [NOT_FOUND]
    assert [cell["text"] for cell in cells.cells(list_page, "title")] == ["Vecchio"]
