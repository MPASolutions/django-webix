"""Values of the database in the cells of the lists and in the options of the dropdowns reach the page as text.

Webix writes a cell without template and the option of a dropdown as HTML: a value like <img src=x onerror=...> ran in
the session of whoever opened the list or the dropdown. The tests open the real list in Chromium (its JavaScript,
utils.js and the JSON of the data served by the view), or give the dropdowns to the real Webix: nothing runs, the page
shows the value as typed, and filters, sort and list editing keep working on the real values.

The `#...#` payload is not run even without the escape (data are never compiled as a Webix template): it stays as a
guard that the escape shows it unchanged.

The browser tests need playwright and Webix as tests/test_webix_template_injection.py, whose Chromium they share.
"""

import json
import re
from pathlib import Path
from urllib.parse import parse_qs

import django_webix
import pytest
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.urls import include, path, reverse
from django_webix.contrib.admin import ModelWebixAdmin
from django_webix.contrib.admin.sites import AdminWebixSite
from tests import test_webix_template_injection as injection
from tests.app_name.forms import BookForm
from tests.app_name.models import Author, Book, Chapter, Genre

HTML = "<img src=x onerror=window.pwned=1>"
PAYLOADS = [HTML, injection.CODE]
UA = "Mozilla/5.0 (X11; Linux x86_64)"
JQUERY = Path(django_webix.__file__).parent / "static" / "django_webix" / "jquery-4.0.0.min.js"
DATATABLE = "app_name_book_datatable"
OTHER = 'Dell\'Acqua & "figli" a < b'  # an ordinary option

# the data requests of the page reach the views in the handler of playwright, on another database connection:
# the rows must be committed
pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.urls("tests.test_webix_cells_options"),
]

browser = injection.browser
page = injection.page


class BookAdmin(ModelWebixAdmin):
    """Columns made by the package: text, foreign key with options, boolean, number"""

    list_display = ["title", "author__name", "is_reading", "published_year"]
    list_editable = ["title"]


class ChapterAdmin(ModelWebixAdmin):
    """A foreign key edited in the list: the select editor"""

    list_display = ["title", "book__title"]
    list_editable = ["book__title"]


class AuthorAdmin(ModelWebixAdmin):
    """Columns of a project that keep their HTML"""

    list_display = [
        {
            "field_name": "name",
            "datalist_column": '{id: "name", header: ["Name", {content: "serverFilter"}], html: true}',
        },
        {
            "field_name": "bio",
            "datalist_column": (
                '{id: "bio", header: ["Bio"], template: function (obj) { return "<i>" + obj.bio + "</i>"; }}'
            ),
        },
    ]


site = AdminWebixSite(name="cells")
site.register(Book, BookAdmin)
site.register(Author, AuthorAdmin)
site.register(Chapter, ChapterAdmin)
# the package urls serve the autocomplete lookup
urlpatterns = [path("cells/", site.urls), path("", include("django_webix.urls"))]

SETUP = """(utils) => {
    globalThis.pwned = undefined;
    window.alert = function () { globalThis.pwned = "alert"; };
    window.whenWebgisReady = function () {};
    (0, eval)(utils);
    webix.ui({id: "content_right", rows: [], width: 1200, height: 700});
}"""

# Text and HTML of the cells of a column, row by row
CELLS = """([datatable, column]) => {
    const view = $$(datatable);
    const cells = [];
    view.eachRow(function (row) {
        const node = view.getItemNode({row: row, column: column});
        cells.push({text: node.innerText, html: node.innerHTML});
    });
    return cells;
}"""

STATE = """() => ({
    pwned: globalThis.pwned === undefined ? null : globalThis.pwned,
    imgs: document.querySelectorAll('img[src="x"]').length,
})"""


@pytest.fixture
def list_page(browser, client, rf, settings):
    """A page with webix, jquery and utils.js: the data requests reach the views through the test client"""
    # the lists of contrib.admin read request.user_agent
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware"]
    user = User.objects.create_superuser(username="admin", password="x", email="a@b.it")
    client.force_login(user)
    request = rf.get("/")
    request.user = user
    utils = render_to_string("django_webix/include/utils.js", request=request)
    files = {
        "/webix.min.js": injection._webix_file("webix.min.js"),
        "/webix.min.css": injection._webix_file("webix.min.css"),
    }
    new_page = browser.new_page()
    new_page.posts = []

    def handle(route, request):
        """Files of webix, the views for the data requests, the page for the rest"""
        path = request.url[len(injection.ORIGIN) :]
        if path in files:
            kind = "application/javascript" if path.endswith(".js") else "text/css"
            route.fulfill(body=files[path], content_type=kind)
        elif request.method == "POST":
            new_page.posts.append((path, parse_qs(request.post_data)))
            response = client.post(
                path, request.post_data, content_type="application/x-www-form-urlencoded", HTTP_USER_AGENT=UA
            )
            route.fulfill(body=response.content, status=response.status_code, content_type=response["Content-Type"])
        elif path.startswith(reverse("webix_autocomplete_lookup")):
            response = client.get(path, HTTP_USER_AGENT=UA)
            route.fulfill(body=response.content, status=response.status_code, content_type=response["Content-Type"])
        else:
            route.fulfill(body=injection.PAGE, content_type="text/html")

    new_page.route(injection.ORIGIN + "/**", handle)
    new_page.goto(injection.ORIGIN + "/")
    new_page.add_script_tag(path=str(JQUERY))
    new_page.evaluate(SETUP, utils)
    new_page.client = client
    try:
        yield new_page
    finally:
        new_page.close()


def open_list(page, model_name, rows):
    """The list of the model in the page, once its first page of data is shown"""
    js = page.client.get(reverse("cells:app_name.%s.list" % model_name), HTTP_USER_AGENT=UA).content.decode()
    result = injection.run(page, js)
    assert result["error"] is None, result
    datatable = "app_name_%s_datatable" % model_name
    page.wait_for_function("([id, rows]) => $$(id) && $$(id).count() === rows", arg=[datatable, rows])
    page.wait_for_timeout(300)


def cells(page, column, datatable=DATATABLE):
    """Text and HTML of the cells of a column"""
    return page.evaluate(CELLS, [datatable, column])


def assert_nothing_ran(page):
    """No handler ran and no element came from the values"""
    assert page.evaluate(STATE) == {"pwned": None, "imgs": 0}


def combo_text(text):
    """What a combo shows of an option: its text without tags, as webix writes it in the input"""
    return re.sub(r"<[^>]*>", "", text)


def assert_cells_as_text(page, column, values):
    """The cells read the values and hold no HTML element"""
    found = cells(page, column)
    assert [cell["text"] for cell in found] == values, found
    for cell in found:
        assert "<" not in cell["html"], cell


def book(title, author_name):
    """A book of an author, created when missing"""
    author, created = Author.objects.get_or_create(name=author_name)
    return Book.objects.create(title=title, author=author, isbn=str(Book.objects.count() + 1))


# ---------- cells ----------


@pytest.mark.parametrize("payload", PAYLOADS)
def test_cells_show_the_values_as_text(list_page, payload):
    """A column without template and a column with the options of a foreign key"""
    book(payload, payload)
    open_list(list_page, "book", 1)
    assert_nothing_ran(list_page)
    assert_cells_as_text(list_page, "title", [payload])
    assert_cells_as_text(list_page, "author__name", [payload])


def test_columns_with_html_keep_it(list_page):
    """html: true and a template of the project keep their HTML, as the templates of the package"""
    Author.objects.create(name="<b>grassetto</b>", bio="corsivo")
    open_list(list_page, "author", 1)
    names = cells(list_page, "name", "app_name_author_datatable")
    bios = cells(list_page, "bio", "app_name_author_datatable")
    assert names == [{"text": "grassetto", "html": "<b>grassetto</b>"}]
    assert bios == [{"text": "corsivo", "html": "<i>corsivo</i>"}]


def test_template_of_the_package_keeps_html(list_page):
    book("Libro", "Autore")
    open_list(list_page, "book", 1)
    assert cells(list_page, "is_reading")[0]["html"] == '<div style="color:red;">No</div>'


# ---------- filters, sort and list editing on the real values ----------


RICHSELECT_FILTER = """([datatable, column, value]) => {
    const filter = $$($$(datatable).getColumnConfig(column).header[1].richselect);
    filter.getPopup().show(filter.$view);
    const nodes = filter.getPopup().$view.querySelectorAll(".webix_list_item");
    const items = Array.from(nodes).map((node) => node.innerText);
    filter.getPopup().hide();
    filter.setValue(value);
    return {items: items, text: filter.$view.querySelector(".webix_inp_static").innerText};
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
def test_filter_options_are_text_and_filter_on_the_value(list_page, payload):
    """The options of the list filter are text and the filter sends the real value"""
    book("Primo", payload)
    book("Secondo", "Altro")
    open_list(list_page, "book", 2)
    shown = list_page.evaluate(RICHSELECT_FILTER, [DATATABLE, "author__name", payload])
    assert payload in shown["items"]
    assert shown["text"] == payload
    # the button "Filter" of the list
    list_page.evaluate("() => app_name_book_apply_filters()")
    list_page.wait_for_function("(id) => $$(id).count() === 1", arg=DATATABLE)
    assert_nothing_ran(list_page)
    path, data = list_page.posts[-1]
    assert path.endswith("?json")
    assert payload in data["filters"][0]
    assert_cells_as_text(list_page, "author__name", [payload])
    assert_cells_as_text(list_page, "title", ["Primo"])


HEADER = """([datatable, column]) => {
    const box = $$(datatable).getHeaderNode(column).getBoundingClientRect();
    return [box.x + 5, box.y + 5];
}"""


def test_server_sort_on_the_values(list_page):
    """The server sorts the real values, the cells show them as text"""
    titles = ["b <b>", "a & b", "C'era", "<a>"]
    for title in titles:
        book(title, "Autore")
    open_list(list_page, "book", len(titles))
    header = list_page.evaluate(HEADER, [DATATABLE, "title"])
    # two clicks on the header: ascending, then descending
    for click in range(2):
        list_page.mouse.click(header[0], header[1])
        list_page.wait_for_timeout(800)
    assert list_page.posts[-1][1]["sort[]"] == ["-title"]
    expected = list(Book.objects.order_by("-title").values_list("title", flat=True))
    assert_cells_as_text(list_page, "title", expected)


EDIT = """([datatable, column, value]) => {
    const view = $$(datatable);
    view.editCell(view.getFirstId(), column, false, true);
    const editor = view.getEditor();
    const before = editor.getInputNode().value;
    editor.getInputNode().value = value;
    view.editStop();
    return before;
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
def test_list_editing_works_on_the_value(list_page, payload):
    """The editor starts from the value, the server saves what was typed and the cell shows it as text"""
    item = book(payload, "Autore")
    open_list(list_page, "book", 1)
    assert list_page.evaluate(EDIT, [DATATABLE, "title", payload + " 2"]) == payload
    list_page.wait_for_function("() => document.querySelectorAll('.webix_loading_overlay').length === 0")
    list_page.wait_for_timeout(500)
    assert list_page.posts[-1][0].endswith("?update")
    item.refresh_from_db()
    assert item.title == payload + " 2"
    assert_nothing_ran(list_page)
    assert_cells_as_text(list_page, "title", [payload + " 2"])


SELECT_EDITOR = """([datatable, column]) => {
    const view = $$(datatable);
    view.editCell(view.getFirstId(), column, false, true);
    const options = Array.from(view.getEditor().getInputNode().options).map((option) => [option.value, option.text]);
    view.editCancel();
    return options;
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
def test_select_editor_options_are_text(list_page, payload):
    """The options of the select editor of a foreign key"""
    Chapter.objects.create(book=book(payload, "Autore"), number=1, title="Capitolo")
    open_list(list_page, "chapter", 1)
    options = list_page.evaluate(SELECT_EDITOR, ["app_name_chapter_datatable", "book__title"])
    assert options == [["null", "---"], [payload, payload]]
    assert_nothing_ran(list_page)


# ---------- the state of the list is saved by one handler ----------


def test_state_handlers_attached_once(list_page):
    """Every page of data used to attach the handlers again: a scroll after N pages saved the state N times"""
    book("Libro", "Autore")
    open_list(list_page, "book", 1)
    for load in range(5):
        list_page.evaluate("() => app_name_book_apply_filters()")
        list_page.wait_for_timeout(400)
    assert len([post for post in list_page.posts if post[0].endswith("?json")]) >= 6
    saves = list_page.evaluate(
        """(id) => {
        let saves = 0;
        window.app_name_book_save_state = function () { saves += 1; };
        $$(id).callEvent("onAfterScroll", []);
        $$(id).callEvent("onAfterSort", []);
        return saves;
    }""",
        DATATABLE,
    )
    assert saves == 2


# ---------- dropdowns ----------


# A dropdown with the payload as option, opened and set on it
DROPDOWN = """([view, payload, other]) => {
    const options = [{id: "1", value: payload}, {id: "2", value: other}];
    const widget = webix.ui({view: view, options: options, value: "1"}, $$("content_right"));
    let items = [];
    if (widget.getPopup) {
        widget.getPopup().show(widget.$view);
        items = Array.from(widget.getPopup().$view.querySelectorAll(".webix_list_item")).map((node) => node.innerText);
        widget.getPopup().hide();
    } else
        items = Array.from(widget.getInputNode().options).map((option) => option.text);
    const shown = () => {
        const input = widget.getInputNode();
        if (view === "multicombo")
            return widget.$view.querySelector(".webix_multicombo_value").innerText;
        if (view === "select")
            return input.options[input.selectedIndex].text;
        return input.value !== undefined ? input.value : input.innerText;
    };
    const first = shown();
    widget.setValue("2");
    return {items: items, first: first, second: shown(), value: widget.getValue()};
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize("view", ["richselect", "combo", "multicombo", "multiselect", "select"])
def test_dropdown_options_are_text(page, view, payload):
    """Options of the project, as a list filter or a form widget gets them"""
    shown = page.evaluate(DROPDOWN, [view, payload, OTHER])
    injection.assert_text_only(injection.run(page, ""))
    assert shown == {
        "items": [payload, OTHER],
        "first": combo_text(payload) if view == "combo" else payload,
        "second": OTHER,
        "value": "2",
    }


def test_dropdown_with_its_own_template_keeps_html(page):
    """A suggest with a template of the project shows its HTML"""
    shown = page.evaluate(
        """() => {
        const widget = webix.ui({view: "richselect", value: "1", suggest: {body: {template: "<b>#value#</b>",
            data: [{id: "1", value: "uno"}]}}}, $$("content_right"));
        widget.getPopup().show(widget.$view);
        return widget.getPopup().$view.querySelector(".webix_list_item").innerHTML;
    }"""
    )
    assert shown == "<b>uno</b>"


# an option written in a Django template with {{ x }}: autoescape gives it as entities
ESCAPED = "Mal dell&#x27;esca &amp; co"
ESCAPED_TEXT = "Mal dell'esca & co"


@pytest.mark.parametrize("view", ["richselect", "combo", "multicombo", "multiselect", "select"])
def test_dropdown_options_escaped_by_the_server_read_as_before(page, view):
    """Options already escaped by the template show their text, not the entities"""
    shown = page.evaluate(DROPDOWN, [view, ESCAPED, OTHER])
    assert shown == {"items": [ESCAPED_TEXT, OTHER], "first": ESCAPED_TEXT, "second": OTHER, "value": "2"}


COMBO_TEXT = """(option) => {
    const widget = webix.ui({view: "combo", options: [{id: "1", value: option}], value: "1"}, $$("content_right"));
    webix.message({text: "<b>" + widget.getText() + "</b>"});
    widget.$onBlur();
    return [widget.getText(), widget.getValue()];
}"""


@pytest.mark.parametrize(
    "option, text",
    [
        ("&lt;img src=x onerror=window.pwned=1//", "&lt;img src=x onerror=window.pwned=1//"),
        (OTHER, OTHER),
        (ESCAPED, ESCAPED_TEXT),
    ],
)
def test_combo_text_put_in_html(page, option, text):
    """Projects put getText() of a combo in HTML messages: an option typed as entities stays text there"""
    assert page.evaluate(COMBO_TEXT, option) == [text, "1"]
    injection.assert_text_only(injection.run(page, ""))


def test_select_editor_options_escaped_by_the_server_read_as_before(page):
    """The select editor of a list shows the text of an option already escaped by the template"""
    shown = page.evaluate(
        """(escaped) => {
        const view = webix.ui({view: "datatable", editable: true, columns: [{id: "a", editor: "select",
            options: [{id: "1", value: escaped}]}], data: [{id: 1, a: "1"}]}, $$("content_right"));
        view.editCell(1, "a");
        const option = view.getEditor().getInputNode().options[0];
        view.editStop();
        return option.text;
    }""",
        ESCAPED,
    )
    assert shown == ESCAPED_TEXT


def test_tree_suggest_keeps_its_branches(page):
    """A combo with a tree body (the adversities of a treatment) still opens its branches"""
    shown = page.evaluate(
        """() => {
        const widget = webix.ui({view: "combo", suggest: {body: {view: "tree", data: [{id: "f", value: "Famiglia",
            data: [{id: "c", value: "Figlia"}]}]}}}, $$("content_right"));
        widget.getPopup().show(widget.$view);
        const tree = widget.getPopup().getBody();
        const closed = tree.$view.querySelectorAll(".webix_tree_close").length;
        tree.open("f");
        const text = tree.$view.innerText;
        widget.getPopup().hide();
        return {closed: closed, text: text};
    }"""
    )
    assert shown["closed"] == 1
    assert "Figlia" in shown["text"]


def test_colorboard_suggest_keeps_its_colors(page):
    """A colorpicker with a colorboard body (the charts of the pivot) shows its colors"""
    colors = page.evaluate(
        """() => {
        const widget = webix.ui({view: "colorpicker", suggest: {type: "colorboard", body: {view: "colorboard",
            palette: [["#ff0000", "#00ff00"], ["#0000ff", "#ffffff"]]}}}, $$("content_right"));
        widget.getPopup().show(widget.$view);
        const nodes = widget.getPopup().getBody().$view.querySelectorAll(".webix_color_item");
        widget.getPopup().hide();
        return nodes.length;
    }"""
    )
    assert colors == 4


COMBO_EDITOR = """(payload) => {
    const view = webix.ui({view: "datatable", editable: true, columns: escape_datatable_columns([{id: "a",
        editor: "combo", options: [{id: "1", value: payload}]}]), data: [{id: 1, a: "1"}]}, $$("content_right"));
    view.editCell(1, "a");
    const text = view.getEditor().getInputNode().value;
    view.editStop();
    return {text: text, value: view.getItem(1).a, cell: view.getItemNode({row: 1, column: "a"}).innerText};
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
def test_combo_editor_shows_the_text(page, payload):
    """A datatable of a project with escape_datatable_columns: the option is text in the cell and in the editor"""
    shown = page.evaluate(COMBO_EDITOR, payload)
    injection.assert_text_only(injection.run(page, ""))
    assert shown == {"text": payload, "value": "1", "cell": payload}


FORM = """(elements) => {
    webix.ui({view: "form", id: "book_form", elements: elements}, $$("content_right"));
    const read = (name) => {
        const widget = $$("book_form").elements[name];
        const input = widget.getInputNode();
        if (widget.config.view === "multicombo")
            return widget.$view.querySelector(".webix_multicombo_value").innerText;
        return input.value !== undefined ? input.value : input.innerText;
    };
    return {author: read("author"), author_view: $$("book_form").elements.author.config.view, genres: read("genres")};
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
@pytest.mark.parametrize("authors, view", [(1, "richselect"), (7, "combo")])
def test_form_dropdowns_show_the_options_as_text(page, payload, authors, view):
    """The options of the foreign key and of the many to many of a WebixModelForm, filled with str()"""
    item = book("Libro", payload)
    for number in range(authors - 1):
        Author.objects.create(name="Autore %s" % number)
    genre = Genre.objects.create(name=payload)
    item.genres.add(genre)
    elements = json.loads("[" + BookForm(instance=item).as_webix() + "]")
    shown = page.evaluate(FORM, elements)
    injection.assert_text_only(injection.run(page, ""))
    assert shown == {
        "author": combo_text(payload) if view == "combo" else payload,
        "author_view": view,
        "genres": payload,
    }


class BookAutocompleteForm(BookForm):
    """Author and genres through the autocomplete lookup"""

    def __init__(self, *args, **kwargs):
        # autocomplete_fields is reset by BaseWebixMixin.__init__, so it is filled after it
        super().__init__(*args, **kwargs)
        self.autocomplete_fields = ["author", "genres"]


# Types in the field, waits for the options of the lookup and picks the first one
AUTOCOMPLETE_PICK = """async ([name, text]) => {
    const widget = $$("book_form").elements[name];
    const list = widget.getList();
    widget.getInputNode().focus();
    widget.getInputNode().value = text;
    widget.getPopup().show(widget.getInputNode());
    list.clearAll();
    await list.load(list.config.dataFeed + "&filter[value]=" + encodeURIComponent(text));
    const nodes = widget.getPopup().$view.querySelectorAll(".webix_list_item");
    const items = Array.from(nodes).map((node) => node.innerText);
    widget.setValue(list.getFirstId());
    widget.getPopup().hide();
    return items;
}"""

AUTOCOMPLETE_READ = """(name) => {
    const widget = $$("book_form").elements[name];
    if (widget.config.view === "multicombo")
        return widget.$view.querySelector(".webix_multicombo_value").innerText;
    return widget.getInputNode().value;
}"""


@pytest.mark.parametrize("payload", PAYLOADS)
def test_autocomplete_options_are_text(list_page, monkeypatch, payload):
    """The options that the autocomplete lookup sends while the user types, chosen in the combo and multicombo"""
    # the lookup searches only the models that name their fields
    monkeypatch.setattr(Genre, "autocomplete_search_fields", staticmethod(lambda: ("name__icontains",)), raising=False)
    item = book("Libro", "Autore")
    Author.objects.create(name="Autore " + payload)
    Genre.objects.create(name="Genere " + payload)
    elements = json.loads("[" + BookAutocompleteForm(instance=item).as_webix() + "]")
    list_page.evaluate(
        """(elements) => webix.ui({view: "form", id: "book_form", elements: elements}, $$("content_right"))""",
        elements,
    )
    assert list_page.evaluate("() => $$('book_form').elements.author.config.view") == "combo"
    assert list_page.evaluate(AUTOCOMPLETE_PICK, ["author", "Autore " + payload]) == ["Autore " + payload]
    assert list_page.evaluate(AUTOCOMPLETE_PICK, ["genres", "Genere"]) == ["Genere " + payload]
    assert_nothing_ran(list_page)
    assert list_page.evaluate(AUTOCOMPLETE_READ, "author") == combo_text("Autore " + payload)
    assert list_page.evaluate(AUTOCOMPLETE_READ, "genres") == "Genere " + payload
    assert_nothing_ran(list_page)


# ---------- objects that block the operation: the filter reads the text ----------


FAILURE_FILTER = """(text) => {
    const view = $$("list_failure_related_objects");
    view.getFilter("object").value = text;
    view.filterByAll();
    const cells = [];
    view.eachRow(function (row) {
        cells.push(view.getItemNode({row: row, column: "object"}).innerText);
    });
    return cells;
}"""


@pytest.mark.parametrize("payload", [*injection.PAYLOADS, HTML])
def test_failure_related_objects_filter_on_the_text(page, payload):
    """The filter of the table finds "#12" in the description, which shows as text"""
    js = render_to_string(
        "django_webix/include/list_failure_related_objects.js",
        {
            "webix_container_id": "content_right",
            "failure_related_objects": [Book(pk=1, title="Lotto #12 " + payload), Book(pk=2, title="Altro")],
        },
    )
    injection.assert_text_only(injection.run(page, js), payload)
    assert page.evaluate(FAILURE_FILTER, "#12") == ["Lotto #12 " + payload]
    injection.assert_text_only(injection.run(page, ""))
