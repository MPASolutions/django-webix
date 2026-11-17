"""Text from the database or from the user must reach Webix as text, never as code or HTML.

Webix compiles every string `template`, `tooltip` and accordion `header` with Function(): `#a#` becomes `obj.a`,
so a name like CODE runs in the session of whoever opens the page. Many views also write a value as HTML.
The tests take the JavaScript the package renders, decode it as the browser does and give it to the real Webix in
Chromium: nothing runs, no element is created and the page shows the text as it was typed.

The browser tests need playwright (`uv run --with playwright ...`) and Webix: the folder with `webix.min.js` and
`webix.min.css` goes in the environment variable DJANGO_WEBIX_TEST_WEBIX. Without them they are skipped.
"""

import datetime
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.test import modify_settings
from django.urls import reverse
from django_webix.forms import WebixModelForm
from tests.app_name.models import Book, Chapter, Review
from tests.app_name.views import BookDeleteView, BookListView

CODE = "#constructor.constructor(/globalThis.pwned=1/.source)()#"
HTML = "<img src=x onerror=alert(1)>"
BREAK = "fine riga\\"  # a trailing backslash closes no JS string when the text is not escaped for JavaScript
QUOTES = 'un\'unità "x" & y'  # an ordinary text: the escape shows it unchanged
PAYLOADS = [CODE, HTML, BREAK, QUOTES]
# a file name has no "/": the same code through atob
CODE_FILE = "#constructor.constructor(atob(`Z2xvYmFsVGhpcy5wd25lZD0x`))()#"
MARKS = ("constructor", "onerror", "fine riga", "unit")
WEBIX_DIR = os.environ.get("DJANGO_WEBIX_TEST_WEBIX", "")
ORIGIN = "http://dwx.test"

pytestmark = pytest.mark.django_db

PAGE = (
    "<!doctype html><html><head><meta charset='utf-8'><link rel='stylesheet' href='/webix.min.css'>"
    "<script src='/webix.min.js'></script></head><body></body></html>"
)

# Runs a rendered snippet as load_js does: the page keeps its globals, alert marks an executed handler
SETUP = """(extensions) => {
    globalThis.pwned = undefined;
    window.alert = function () { globalThis.pwned = "alert"; };
    window.load_js = function () {};
    window.whenWebgisReady = function () {};
    (0, eval)(extensions);
    webix.ui({id: "content_right", rows: [], width: 1000, height: 700});
}"""

RUN = """async (code) => {
    let error = null;
    try { (0, eval)(code); } catch (e) { error = String(e); }
    await new Promise((resolve) => setTimeout(resolve, 300));
    return {
        error: error,
        pwned: globalThis.pwned === undefined ? null : globalThis.pwned,
        imgs: document.querySelectorAll('img[src="x"]').length,
        text: document.body.innerText,
    };
}"""

# A string literal of the rendered JavaScript, decoded by the browser, then given to the Webix piece that uses it
PIECE = """(piece) => {
    const value = Function("return " + piece.literal)();
    if (piece.kind === "header")
        webix.ui({view: "accordion", rows: [{header: value, body: {template: "-"}}]}, $$("content_right"));
    else if (piece.kind === "tree")
        webix.ui({view: "tree", data: JSON.parse(value)}, $$("content_right"));
    else if (piece.kind === "tooltip") {
        const node = document.createElement("div");
        node.innerHTML = webix.template(value)({});
        document.body.appendChild(node);
    } else
        webix.ui({view: "template", template: value}, $$("content_right"));
    return null;
}"""


def _webix_file(name):
    path = Path(WEBIX_DIR) / name
    if not WEBIX_DIR or not path.is_file():
        pytest.skip("DJANGO_WEBIX_TEST_WEBIX does not point to a folder with " + name)
    return path.read_text()


@pytest.fixture(scope="module")
def browser():
    """Chromium, skipped when playwright or webix are missing"""
    sync_api = pytest.importorskip("playwright.sync_api")
    _webix_file("webix.min.js")
    # the sync API of playwright keeps an event loop in this thread: the ORM of the tests would refuse to run
    previous = os.environ.get("DJANGO_ALLOW_ASYNC_UNSAFE")
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
    try:
        with sync_api.sync_playwright() as p:
            chromium = p.chromium.launch()
            try:
                yield chromium
            finally:
                chromium.close()
    finally:
        if previous is None:
            os.environ.pop("DJANGO_ALLOW_ASYNC_UNSAFE")
        else:
            os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = previous


@pytest.fixture
def page(browser):
    """A page with webix and the package extensions (tootipButton), served from disk"""
    files = {"/webix.min.js": _webix_file("webix.min.js"), "/webix.min.css": _webix_file("webix.min.css")}
    extensions = render_to_string("django_webix/include/utils/webix_extensions.js")
    new_page = browser.new_page()

    def handle(route, request):
        path = request.url[len(ORIGIN) :]
        if path in files:
            kind = "application/javascript" if path.endswith(".js") else "text/css"
            route.fulfill(body=files[path], content_type=kind)
        else:
            route.fulfill(body=PAGE, content_type="text/html")

    new_page.route(ORIGIN + "/**", handle)
    new_page.goto(ORIGIN + "/")
    new_page.evaluate(SETUP, extensions)
    try:
        yield new_page
    finally:
        new_page.close()


def run(page, code):
    return page.evaluate(RUN, code)


def run_pieces(page, pieces):
    """Gives each (kind, literal) to webix, then reads the page"""
    assert pieces
    for kind, literal in pieces:
        page.evaluate(PIECE, {"kind": kind, "literal": literal})
    return run(page, "")


def assert_text_only(result, *texts):
    """Nothing ran, no element came from the text and the page reads it as typed"""
    assert result["error"] is None, result
    assert result["pwned"] is None, result
    assert result["imgs"] == 0, result
    for text in texts:
        assert text in result["text"], (text, result["text"])


JS_STRING = r"""(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')"""


def literals(js, key, mark):
    """The value of `key: "..."` in the rendered JavaScript (string literals, also joined by +) carrying the payload"""
    found = re.findall(r"\b%s\s*:\s*(%s(?:\s*\+\s*%s)*)" % (key, JS_STRING, JS_STRING), js)
    return [literal for literal in found if mark in literal]


def mark_of(payload):
    return next(mark for mark in MARKS if mark in payload)


def request_stub(is_mobile=False):
    return SimpleNamespace(user_agent=SimpleNamespace(is_mobile=is_mobile), GET={})


@pytest.fixture
def superuser_client(client):
    client.force_login(User.objects.create_superuser(username="admin", password="x", email="a@b.it"))
    return client


# ---------- filter ----------


@pytest.mark.parametrize(
    "value, expected",
    [
        (CODE, "&#35;constructor.constructor(/globalThis.pwned=1/.source)()&#35;"),
        (HTML, "&lt;img src=x onerror=alert(1)&gt;"),
        ("{obj.a} {common.b()}", "&#123;obj.a} &#123;common.b()}"),
        ("O'Neil & #1", "O&#x27;Neil &amp; &#35;1"),
        (None, "None"),
    ],
)
def test_escape_webix_plain_text(value, expected):
    """Plain text: HTML escaped, `#` and `{` as entities, the entities of the escape left whole"""
    from django_webix.utils.escape import escape_webix

    assert escape_webix(value) == expected


def test_escape_webix_safe_html_keeps_markup_and_entities():
    """HTML marked safe keeps its tags and numeric entities, its `#` and `{` become entities"""
    from django.utils.safestring import mark_safe
    from django_webix.utils.escape import escape_webix

    assert escape_webix(mark_safe("<b>a&#39;b&#x27;</b> #x# {obj.y}")) == (
        "<b>a&#39;b&#x27;</b> &#35;x&#35; &#123;obj.y}"
    )


def test_escape_webix_template_filter():
    """The template filter is the same function, its output is not escaped again"""
    from django.template import Context, Template

    rendered = Template("{% load django_webix_utils %}{{ value|escape_webix }}").render(
        Context({"value": HTML + CODE})
    )
    assert (
        rendered
        == "&lt;img src=x onerror=alert(1)&gt;&#35;constructor.constructor(/globalThis.pwned=1/.source)()&#35;"
    )


# ---------- title of the form and of the delete confirmation (toolbar_navigation.js) ----------


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize("is_mobile", [False, True])
def test_toolbar_navigation_title(page, payload, is_mobile):
    js = render_to_string(
        "django_webix/include/toolbar_navigation.js",
        {
            "webix_container_id": "content_right",
            "object": Book(title=payload),
            "model": Book,
            "request": request_stub(is_mobile),
            "url_list": "/back/",
        },
    )
    assert_text_only(run(page, js), payload)


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize("url_name", ["book.update", "book.delete"])
def test_title_of_update_and_delete_views(page, superuser_client, author, monkeypatch, payload, url_name):
    """The real views: the title piece of the response, as the browser reads it"""
    # the confirmation shows the bar only with a way back
    monkeypatch.setattr(BookDeleteView, "get_url_list", lambda self: "/books/")
    book = Book.objects.create(title=payload, author=author, isbn="1", published_year=2000)
    js = superuser_client.get(reverse("app_name:" + url_name, kwargs={"pk": book.pk})).content.decode()
    pieces = [("template", literal) for literal in literals(js, "template", mark_of(payload)) if "<strong>" in literal]
    assert_text_only(run_pieces(page, pieces), payload)


# ---------- delete confirmation: reason header and tree of the objects (delete.js, tree_formatter) ----------


@pytest.mark.parametrize("payload", PAYLOADS)
def test_delete_tree_of_related_objects(page, superuser_client, author, payload):
    book = Book.objects.create(title="Libro", author=author, isbn="1", published_year=2000)
    Chapter.objects.create(book=book, number=1, title=payload)
    js = superuser_client.get(reverse("app_name:book.delete", kwargs={"pk": book.pk})).content.decode()
    found = re.findall(r'data: JSON\.parse\(("(?:[^"\\\n]|\\.)*")\)', js)
    assert_text_only(run_pieces(page, [("tree", literal) for literal in found]), payload)


@pytest.mark.parametrize("payload", PAYLOADS)
def test_delete_reason_header(page, superuser_client, author, monkeypatch, payload):
    """A project explains the refusal with the data of the object"""
    monkeypatch.setattr(BookDeleteView, "has_delete_permission", lambda self, request, obj=None: False)
    monkeypatch.setattr(
        BookDeleteView, "get_info_no_delete_permission", lambda self, has_permission, request, obj=None: [payload]
    )
    book = Book.objects.create(title="Libro", author=author, isbn="1", published_year=2000)
    js = superuser_client.get(reverse("app_name:book.delete", kwargs={"pk": book.pk})).content.decode()
    assert_text_only(
        run_pieces(page, [("template", lit) for lit in literals(js, "template", mark_of(payload))]), payload
    )


# ---------- disabled buttons with the reason as tooltip (toolbar_form.js, toolbar_list.js) ----------


def hover(page, view_id):
    box = page.evaluate(
        "(id) => { const r = $$(id).$view.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }",
        view_id,
    )
    page.mouse.move(0, 0)
    page.mouse.move(box[0], box[1])
    page.mouse.move(box[0] + 2, box[1] + 1)
    page.wait_for_timeout(1000)


def assert_tooltips(page, button_ids, payload):
    """The browser title shows the text; enabled, webix compiles the tooltip and shows the text, running nothing"""
    for button_id in button_ids:
        assert page.evaluate("(id) => $$(id).$view.title", button_id) == payload
        page.evaluate("(id) => $$(id).enable()", button_id)
        hover(page, button_id)
        result = run(page, "")
        assert_text_only(result)
        assert payload in page.evaluate("() => document.querySelector('.webix_tooltip').innerText")


@pytest.mark.parametrize("payload", PAYLOADS)
def test_toolbar_form_tooltips(page, payload):
    js = render_to_string(
        "django_webix/include/toolbar_form.js",
        {
            "webix_container_id": "content_right",
            "object": SimpleNamespace(pk=1),
            "url_delete": "/delete/",
            "form": SimpleNamespace(webix_id="f"),
            "request": request_stub(),
            "is_enable_button_save_gotolist": True,
            "has_delete_permission": False,
            "has_change_permission": False,
            "info_no_delete_permission": [payload],
            "info_no_change_permission": [payload],
        },
    )
    assert_text_only(run(page, js))
    assert_tooltips(page, ["f_delete", "f_save"], payload)


@pytest.mark.parametrize("payload", PAYLOADS)
def test_toolbar_list_tooltip(page, payload):
    js = render_to_string(
        "django_webix/include/toolbar_list.js",
        {
            "webix_container_id": "content_right",
            "view_prefix": "",
            "request": request_stub(),
            "has_add_permission": False,
            "info_no_add_permission": [payload],
            "url_create": "/create/",
        },
    )
    run(page, '$$("content_right").addView({view: "datatable", id: "datatable", columns: [{id: "a"}], data: []});')
    assert_text_only(run(page, js))
    assert_tooltips(page, ["_addnew"], payload)


# ---------- stacked inline header (edit_inline/stacked.js) ----------


@pytest.mark.parametrize("payload", PAYLOADS)
def test_stacked_inline_header(page, superuser_client, author, payload):
    book = Book.objects.create(title="Libro", author=author, isbn="1", published_year=2000)
    Review.objects.create(book=book, reviewer=payload, rating=4)
    js = superuser_client.get(reverse("app_name:book.update_inlines", kwargs={"pk": book.pk})).content.decode()
    pieces = [("header", literal) for literal in literals(js, "header", mark_of(payload))]
    assert_text_only(run_pieces(page, pieces), payload + " (4/5)")


# ---------- objects that block the operation (list_failure_*.js) ----------


@pytest.mark.parametrize("payload", PAYLOADS)
def test_failure_related_objects(page, payload):
    js = render_to_string(
        "django_webix/include/list_failure_related_objects.js",
        {"webix_container_id": "content_right", "failure_related_objects": [Book(pk=1, title=payload)]},
    )
    assert_text_only(run(page, js), payload)


@pytest.mark.parametrize("payload", PAYLOADS)
def test_failure_blocking_objects(page, payload):
    js = render_to_string(
        "django_webix/include/list_failure_blocking_objects.js",
        {"webix_container_id": "content_right", "failure_blocking_objects": [{"text": payload, "url": ""}]},
    )
    assert_text_only(run(page, js), payload)


# ---------- title of the list (generic/list.js) ----------


@pytest.mark.parametrize("payload", PAYLOADS)
def test_list_title(page, superuser_client, monkeypatch, payload):
    monkeypatch.setattr(BookListView, "get_title", lambda self: payload)
    js = superuser_client.get(reverse("app_name:book.list")).content.decode()
    assert_text_only(
        run_pieces(page, [("template", lit) for lit in literals(js, "template", mark_of(payload))]), payload
    )


# ---------- name of the uploaded file in the form (forms.py) ----------


class BookCoverForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "cover"]


@pytest.mark.parametrize("payload", [CODE_FILE, HTML, BREAK, QUOTES])
def test_file_name_in_form(page, author, payload):
    book = Book.objects.create(title="Libro", author=author, isbn="1", published_year=2000)
    book.cover.name = "covers/" + payload
    elements = json.loads("[" + BookCoverForm(instance=book).as_webix() + "]")
    pieces = []

    def walk(node):
        if isinstance(node, dict):
            for key in ("template", "tooltip"):
                if isinstance(node.get(key), str) and mark_of(payload) in node[key]:
                    pieces.append((key, json.dumps(node[key])))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(elements)
    assert {kind for kind, _ in pieces} == {"template", "tooltip"}
    assert_text_only(run_pieces(page, pieces), payload)


def test_file_name_chosen_in_the_browser(page, author):
    """The file the user picks: its name goes in the tooltip and in the block, both as text"""
    book = Book.objects.create(title="Libro", author=author, isbn="1", published_year=2000)
    elements = BookCoverForm(instance=book).get_elements
    handler = next(el["on"]["onAfterFileAdd"] for el in _walk_dicts(elements) if "onAfterFileAdd" in el.get("on", {}))
    auto_id = BookCoverForm(instance=book)["cover"].auto_id
    run(
        page,
        '$$("content_right").addView({rows: [{view: "button", id: "%s_download", hidden: true},'
        ' {view: "button", id: "%s_clean", hidden: true}, {view: "template", id: "block_name_%s", template: ""}]});'
        % (auto_id, auto_id, auto_id),
    )
    for payload in (CODE_FILE, HTML):
        page.evaluate("([code, name]) => (0, eval)(code)({file: {name: name}})", [handler, payload])
        result = run(page, "")
        assert_text_only(result, payload)
        tooltip = page.evaluate("(id) => $$(id + '_download').config.tooltip.template", auto_id)
        page.evaluate(PIECE, {"kind": "tooltip", "literal": json.dumps(tooltip)})
        assert_text_only(run(page, ""), payload)


def _walk_dicts(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk_dicts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_dicts(value)


# ---------- contrib.admin: name of the user ----------


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize("url_name", ["dwadmin:index", "dwadmin:password_change", "dwadmin:password_change_done"])
def test_admin_user_name(page, client, payload, url_name):
    client.force_login(User.objects.create_superuser(username=payload, password="x", email="a@b.it"))
    js = client.get(reverse(url_name), HTTP_USER_AGENT="Mozilla/5.0 (X11; Linux x86_64)").content.decode()
    assert_text_only(
        run_pieces(page, [("template", lit) for lit in literals(js, "template", mark_of(payload))]), payload
    )


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize(
    "template_name", ["django_webix/admin/account/password_reset.html", "django_webix/admin/password_change.html"]
)
def test_admin_user_name_pages(page, payload, template_name):
    html = render_to_string(template_name, {"user": User(username=payload), "form": None})
    assert_text_only(
        run_pieces(page, [("template", lit) for lit in literals(html, "template", mark_of(payload))]), payload
    )


# ---------- contrib.sender: body of the message to read, name of the sender ----------


@pytest.mark.parametrize("payload", PAYLOADS)
@modify_settings(INSTALLED_APPS={"append": "django.contrib.humanize"})  # the template loads humanize
def test_sender_message_to_read(page, payload):
    message = SimpleNamespace(
        message_sent=SimpleNamespace(body=payload, attachments=SimpleNamespace(all=list)),
        creation_date=datetime.datetime(2026, 1, 1, 10, 0),
    )
    js = render_to_string(
        "django_webix/sender/include/popup_message_read_required.js",
        {"message_unread": message, "request": request_stub()},
    )
    pieces = [("template", lit) for lit in literals(js, "template", mark_of(payload)) if "padding:10px" in lit]
    assert_text_only(run_pieces(page, pieces), payload)


@pytest.mark.parametrize("payload", PAYLOADS)
def test_sender_invoices_name(page, payload):
    js = render_to_string(
        "django_webix/sender/invoices.js",
        {
            "webix_container_id": "content_right",
            "request": request_stub(),
            "send_methods": [],
            "senders": [SimpleNamespace(name=payload, send_method="email", periods=[], send_method_code="e")],
        },
    )
    assert_text_only(
        run_pieces(page, [("template", lit) for lit in literals(js, "template", mark_of(payload))]), payload
    )


# ---------- contrib.validator: cells of the imported file ----------


@pytest.mark.parametrize("payload", PAYLOADS)
def test_validator_errors_of_the_import(page, payload):
    importer = SimpleNamespace(
        valid=False,
        nerrors=1,
        nwarnings=0,
        warnings=[],
        errors=[{"pos": "2", "field": payload, "value": payload, "mess": payload}],
        meta={"filename": payload + ".xlsx", "sheet": "1"},
    )
    js = render_to_string("django_webix/validator/form_import_validation.js", {"importer": importer})
    assert_text_only(run(page, js), payload)
