"""fitOptions: a richselect, combo or select as wide as its longest option, in Chromium with the real Webix.

The page is the one of tests/test_webix_template_injection.py: Webix and the package extensions, with a container
1000 pixels wide. Each field sits in a row with a spacer, which without fitOptions gives it half of the row. After
each change the tests wait until the widths of the page stop changing, not for a fixed time.
"""

import pytest
from tests.test_webix_template_injection import browser, page  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db

SHORT = ["One", "Two"]
LONG = ["One", "A much longer option that needs more room"]
# an option that needs about 700 pixels
VERY_LONG = "An option long enough to need about seven hundred pixels of room in the field, " * 2

# Waits until the widths of every view stop changing: three equal readings 30 ms apart; fails after three seconds
SETTLE = """async () => {
    var read = () => Array.from(document.querySelectorAll("[view_id]"))
        .map((n) => n.getBoundingClientRect().width).join();
    var last = read(), same = 0, start = Date.now();
    while (same < 3) {
        if (Date.now() - start > 3000)
            throw new Error("the widths of the page did not settle in 3 seconds");
        await new Promise((resolve) => setTimeout(resolve, 30));
        var now = read();
        same = now === last ? same + 1 : 0;
        last = now;
    }
}"""

# Draws the given rows in the container
DRAW_ROWS = """(rows) => {
    webix.ui({id: "content_right", width: 1000, height: 700, rows: rows.concat([{}])}, $$("content_right"));
}"""

# The style of a text, as the page draws it
TEXT_STYLE = (
    "['fontFamily', 'fontSize', 'fontStyle', 'fontWeight', 'fontStretch', 'fontKerning', 'fontVariantCaps', "
    "'fontVariantLigatures', 'fontVariantNumeric', 'fontFeatureSettings', 'letterSpacing', 'wordSpacing', "
    "'textTransform']"
)

# Width of the field, room of the text node and width of the given text in the style of that node
MEASURE = (
    """(args) => {
    var view = $$(args.id);
    var node = view.name === "richselect" ? view.$view.querySelector(".webix_inp_static") :
        view.name === "select" ? view.$view.querySelector("select") : view.getInputNode();
    var style = window.getComputedStyle(node);
    var room = node.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    var span = document.createElement("span");
    span.style.cssText = "position: absolute; visibility: hidden; white-space: pre;";
    """
    + TEXT_STYLE
    + """.forEach((name) => { span.style[name] = style[name]; });
    span.textContent = args.text;
    document.body.appendChild(span);
    var text = span.getBoundingClientRect().width;
    document.body.removeChild(span);
    var box = view.$view.getBoundingClientRect();
    return {width: view.$width, room: room, text: text, title: node.title, left: box.left, right: box.right};
}"""
)


def settle(page):  # noqa: F811
    page.evaluate(SETTLE)


def draw_rows(page, rows):  # noqa: F811
    page.evaluate(DRAW_ROWS, rows)
    settle(page)


# the spacer the documentation suggests next to a field that must take all the room it needs
SPACER = {"gravity": 0.001}


def draw(page, field, spacer=None):  # noqa: F811
    """A field in a row with a spacer, by default an empty one"""
    draw_rows(page, [{"cols": [field, spacer or {}]}])


def measure(page, view_id, text):  # noqa: F811
    return page.evaluate(MEASURE, {"id": view_id, "text": text})


def container_right(page, width=None):  # noqa: F811
    """Right edge of the container; with a width, the edge it had at that width"""
    right = page.evaluate("() => $$('content_right').$view.getBoundingClientRect().right")
    if width is None:
        return right
    return right - page.evaluate("() => $$('content_right').$width") + width


# room the field leaves after the longest text (MARGIN of _fit_options.js), plus the rounding of the layout
MARGIN = 8


def fits(sizes):
    """The text has its room plus the margin, two pixels of rounding at most"""
    return sizes["text"] + MARGIN - 2 <= sizes["room"] <= sizes["text"] + MARGIN + 2


def options(texts):
    return [{"id": str(i + 1), "value": text} for i, text in enumerate(texts)]


# The default


@pytest.mark.parametrize("view", ["richselect", "combo", "select"])
def test_without_fit_options_the_field_keeps_the_width_of_the_layout(page, view):  # noqa: F811
    """The default does not change: the field shares the row with the spacer"""
    draw(page, {"view": view, "id": "field", "options": LONG})

    assert abs(measure(page, "field", LONG[1])["width"] - 500) <= 1


# Counts the redraws of a field while the page settles: a field that keeps resizing is in a loop
REDRAWS = """async (id) => {
    var count = 0;
    $$(id).attachEvent("onAfterRender", function () { count += 1; });
    await new Promise((resolve) => setTimeout(resolve, 500));
    return count;
}"""


@pytest.mark.parametrize("view", ["multicombo", "multiselect"])
def test_the_views_that_inherit_keep_their_width(page, view):  # noqa: F811
    """multicombo and multiselect inherit the init of combo and richselect: they keep the width of the layout"""
    draw(page, {"view": view, "id": "field", "options": LONG, "fitOptions": True})

    assert abs(page.evaluate("() => $$('field').$width") - 500) <= 1
    assert page.evaluate(REDRAWS, "field") == 0


def test_a_field_with_an_input_width_keeps_it(page):  # noqa: F811
    """inputWidth fixes the room of the text: fitOptions does nothing and the field does not grow"""
    draw(page, {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True, "inputWidth": 200})

    assert page.evaluate(REDRAWS, "field") == 0
    assert abs(page.evaluate("() => $$('field').$width") - 500) <= 1


def test_a_width_given_to_the_field_wins(page):  # noqa: F811
    """The width written by the project stays"""
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True, "width": 300})

    assert page.evaluate("() => $$('field').$width") == 300


# The measure


@pytest.mark.parametrize("view", ["richselect", "combo"])
def test_the_field_is_as_wide_as_its_longest_option(page, view):  # noqa: F811
    """The room of the text is the longest option"""
    draw(page, {"view": view, "id": "field", "options": LONG, "fitOptions": True})

    sizes = measure(page, "field", LONG[1])
    assert fits(sizes)
    assert sizes["width"] < 500


def test_a_native_select_leaves_room_for_its_arrow(page):  # noqa: F811
    """The select fits its longest option plus the arrow the browser draws"""
    draw(page, {"view": "select", "id": "field", "options": LONG, "fitOptions": True})

    sizes = measure(page, "field", LONG[1])
    assert sizes["text"] + 20 + MARGIN - 2 <= sizes["room"] <= sizes["text"] + 26 + MARGIN + 2
    assert sizes["width"] < 500


def test_the_label_on_the_left_is_added_to_the_width(page):  # noqa: F811
    """The label keeps its width and the options still have their room"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {
                        "view": "richselect",
                        "id": "field",
                        "label": "Label",
                        "labelWidth": 200,
                        "options": LONG,
                        "fitOptions": True,
                    },
                    SPACER,
                ]
            },
            {"cols": [{"view": "richselect", "id": "other", "options": LONG, "fitOptions": True}, SPACER]},
        ],
    )

    sizes = measure(page, "field", LONG[1])
    assert fits(sizes)
    assert sizes["width"] - measure(page, "other", LONG[1])["width"] == 200


def test_a_label_on_top_is_read_whole(page):  # noqa: F811
    """A label on top longer than the options gives the field its width"""
    label = "A label on top longer than every option"
    draw(
        page,
        {
            "view": "richselect",
            "id": "field",
            "options": SHORT,
            "fitOptions": True,
            "label": label,
            "labelPosition": "top",
        },
    )

    assert page.evaluate(
        "() => { var l = $$('field').$view.querySelector('label'); return l.scrollWidth <= l.clientWidth; }"
    )


def test_the_placeholder_is_read_whole(page):  # noqa: F811
    """Short options and a longer placeholder: the placeholder has its room"""
    placeholder = "Click and select something"
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True, "placeholder": placeholder})

    assert fits(measure(page, "field", placeholder))


def test_the_texts_of_the_options_are_measured_as_the_user_reads_them(page):  # noqa: F811
    """An option written in a Django template arrives with entities: it is measured decoded"""
    draw(
        page,
        {
            "view": "richselect",
            "id": "field",
            "options": [{"id": 1, "value": "&lt;b&gt;" + "x" * 40}],
            "fitOptions": True,
        },
    )

    assert fits(measure(page, "field", "<b>" + "x" * 40))


def test_the_font_features_of_the_field_are_measured(page):  # noqa: F811
    """A field with tabular digits in a monospace font: the measure follows the font the page draws"""
    page.evaluate(
        "() => webix.html.addStyle('.fit_digits .webix_inp_static {font-family: monospace; font-size: 20px; "
        "font-variant-numeric: tabular-nums;}')"
    )
    digits = "1234567890" * 2
    draw(page, {"view": "richselect", "id": "field", "css": "fit_digits", "options": [digits], "fitOptions": True})

    assert fits(measure(page, "field", digits))


# The bounds


def test_min_width_keeps_short_options_from_a_narrow_field(page):  # noqa: F811
    """Short options alone would give a narrow field: minWidth is the floor"""
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True, "minWidth": 300})

    assert measure(page, "field", SHORT[0])["width"] == 300


def test_max_width_cuts_the_text_and_puts_the_whole_option_in_the_tooltip(page):  # noqa: F811
    """Above maxWidth the field stops growing; the chosen option is whole in the tooltip"""
    draw(page, {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True, "maxWidth": 150})
    page.evaluate("() => $$('field').setValue($$('field').getList().getLastId())")

    sizes = measure(page, "field", LONG[1])
    assert sizes["width"] == 150
    assert sizes["title"] == LONG[1]


def test_a_short_choice_has_no_tooltip(page):  # noqa: F811
    """Within maxWidth nothing is cut and the field has no tooltip"""
    draw(page, {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True, "maxWidth": 900})
    page.evaluate("() => $$('field').setValue($$('field').getList().getLastId())")

    assert measure(page, "field", LONG[1])["title"] == ""


def test_a_select_cut_by_max_width_shows_the_text_of_the_option(page):  # noqa: F811
    """The tooltip of a select is the text of the chosen option, not its id"""
    draw(page, {"view": "select", "id": "field", "options": options([LONG[1]]), "fitOptions": True, "maxWidth": 150})

    assert measure(page, "field", LONG[1])["title"] == LONG[1]


def test_without_max_width_the_field_stays_in_its_row(page):  # noqa: F811
    """A very long option stops at the width of the row, with the whole option in the tooltip"""
    long_option = "x" * 300
    draw(page, {"view": "richselect", "id": "field", "options": [{"id": 1, "value": long_option}], "fitOptions": True})
    page.evaluate("() => $$('field').setValue(1)")
    settle(page)

    sizes = measure(page, "field", long_option)
    assert sizes["right"] <= container_right(page)
    assert sizes["title"] == long_option
    assert page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")


def test_two_fields_in_a_row_share_it(page):  # noqa: F811
    """Two fields that both need more than the row: each keeps a share, none disappears"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "richselect", "id": "first", "options": [VERY_LONG], "fitOptions": True},
                    {"view": "richselect", "id": "second", "options": [VERY_LONG], "fitOptions": True},
                ]
            }
        ],
    )

    first = measure(page, "first", VERY_LONG)
    second = measure(page, "second", VERY_LONG)
    assert first["width"] >= 400
    assert second["width"] >= 400
    assert second["right"] <= container_right(page)


def test_the_field_follows_its_row_when_the_window_changes(page):  # noqa: F811
    """The row narrows: the field narrows with it; the row widens again: the field takes back its room"""
    text = LONG[1] * 2
    draw(page, {"view": "richselect", "id": "field", "options": [text], "fitOptions": True}, SPACER)
    wide = measure(page, "field", text)

    page.evaluate("() => { $$('content_right').define('width', 300); $$('content_right').resize(); }")
    settle(page)
    narrow = measure(page, "field", text)
    page.evaluate("() => { $$('content_right').define('width', 1000); $$('content_right').resize(); }")
    settle(page)
    back = measure(page, "field", text)

    assert fits(wide)
    # Webix rounds a row of 300 pixels to 301 also without fitOptions (151 plus 150 with a spacer)
    assert narrow["right"] <= container_right(page, 300) + 1
    assert fits(back)


def test_a_field_in_a_toolbar_stays_inside_it(page):  # noqa: F811
    """The paddings of a toolbar count: the field ends inside the toolbar"""
    draw_rows(
        page,
        [
            {
                "view": "toolbar",
                "id": "bar",
                "cols": [{"view": "richselect", "id": "field", "options": ["x" * 300], "fitOptions": True}, {}],
            }
        ],
    )

    assert measure(page, "field", "x")["right"] <= page.evaluate("() => $$('bar').$view.getBoundingClientRect().right")


# Options that arrive later


def test_options_loaded_later_fit_again(page):  # noqa: F811
    """A list filled after the draw, as by a request, widens the field"""
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True})
    before = measure(page, "field", SHORT[0])["width"]

    page.evaluate(
        "(texts) => { var list = $$('field').getList(); list.clearAll(); list.parse(texts); }", options(LONG)
    )
    settle(page)

    sizes = measure(page, "field", LONG[1])
    assert sizes["width"] > before
    assert fits(sizes)


def test_options_loaded_once_from_a_url_fit(page):  # noqa: F811
    """A list loaded from a url (not a search while typing) fits when its options arrive"""
    page.evaluate(
        """(texts) => {
            window.fit_url = () => new Promise((resolve) => setTimeout(() => resolve(texts), 50));
            webix.ui({id: "content_right", width: 1000, height: 700, rows: [
                {cols: [
                    {view: "richselect", id: "field", fitOptions: true, suggest: {body: {url: window.fit_url}}}, {}
                ]},
                {}
            ]}, $$("content_right"));
        }""",
        options(LONG),
    )
    page.wait_for_function("() => $$('field').getList().count() === 2")
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


def test_a_field_with_nothing_to_measure_keeps_its_width(page):  # noqa: F811
    """No options and no placeholder: the field keeps the width of the layout until options arrive"""
    draw(page, {"view": "combo", "id": "field", "options": [], "fitOptions": True})
    empty = page.evaluate("() => $$('field').$width")

    page.evaluate("(texts) => $$('field').getList().parse(texts)", options(LONG))
    settle(page)

    assert abs(empty - 500) <= 1
    assert fits(measure(page, "field", LONG[1]))


def test_new_options_of_a_select_fit_again(page):  # noqa: F811
    """define("options") redraws the select, which fits the new options"""
    draw(page, {"view": "select", "id": "field", "options": SHORT, "fitOptions": True})
    before = measure(page, "field", SHORT[0])["width"]

    page.evaluate("(texts) => { $$('field').define('options', texts); $$('field').refresh(); }", LONG)
    settle(page)

    assert measure(page, "field", LONG[1])["width"] > before


def test_a_field_in_a_hidden_tab_fits_when_shown(page):  # noqa: F811
    """Drawn hidden the field has no size: it fits when its tab is shown"""
    draw_rows(
        page,
        [
            {
                "view": "tabview",
                "cells": [
                    {"header": "First", "body": {"template": "first"}},
                    {
                        "header": "Second",
                        "body": {
                            "id": "second",
                            "rows": [
                                {
                                    "cols": [
                                        {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True},
                                        {},
                                    ]
                                },
                                {},
                            ],
                        },
                    },
                ],
            }
        ],
    )
    page.evaluate("() => $$('second').show()")
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


# While the user works on the field


SERVER_SEARCH = """(option) => {
    webix.ui({id: "content_right", width: 1000, height: 700, rows: [
        {cols: [{view: "combo", id: "field", fitOptions: true, suggest: {body: {
            dataFeed: function () {
                this.clearAll();
                this.parse([{id: 1, value: option}]);
            }
        }}}, {}]},
        {}
    ]}, $$("content_right"));
}"""


def test_a_list_that_searches_on_the_server_keeps_what_the_user_types(page):  # noqa: F811
    """The autocomplete loads options while the user types: the field keeps the focus, the text and its width"""
    page.evaluate(SERVER_SEARCH, "an option much longer than what the field shows now, from the server")
    settle(page)
    before = page.evaluate("() => $$('field').$width")

    page.locator('[view_id="field"] input').click()
    page.keyboard.type("an")
    settle(page)

    assert page.evaluate("() => $$('field').$view.contains(document.activeElement)")
    assert page.locator('[view_id="field"] input').input_value() == "an"
    assert page.evaluate("() => $$('field').$width") == before


def test_the_click_that_leaves_the_field_reaches_its_button(page):  # noqa: F811
    """Options arrive while the field has the focus: the click on the button next to it is not lost"""
    page.evaluate(
        """() => {
            window.fit_clicks = 0;
            webix.ui({id: "content_right", width: 1000, height: 700, rows: [
                {cols: [
                    {view: "combo", id: "field", options: ["One"], fitOptions: true},
                    {view: "button", id: "button", value: "Go", width: 80, click: () => { window.fit_clicks += 1; }},
                    {gravity: 0.001}
                ]},
                {}
            ]}, $$("content_right"));
        }"""
    )
    settle(page)
    page.locator('[view_id="field"] input').click()
    page.evaluate("(texts) => $$('field').getList().parse(texts)", options([VERY_LONG]))
    settle(page)

    page.locator('[view_id="button"] button').click()
    settle(page)

    assert page.evaluate("() => window.fit_clicks") == 1
    assert measure(page, "field", VERY_LONG)["width"] > 500


# Tabular inlines


TABULAR = """(args) => {
    var row = (n) => ({id: "book-" + n + "-inline", cols: [
        {view: "richselect", id: "field-" + n, options: args.texts, fitOptions: true}
    ]});
    webix.ui({id: "content_right", width: 1000, height: 700, rows: [
        {view: "datatable", id: "book-0-datatable", columns: [{id: "a", fillspace: true}], data: [], autoheight: true},
        {id: "book-form", dw_tabular: true, rows: [row(0), row(1), row(2)]},
        {}
    ]}, $$("content_right"));
    $$("book-form").addView(row(3));
}"""


def test_every_row_of_a_tabular_inline_keeps_the_width_of_its_column(page):  # noqa: F811
    """The headings lay out the rows: no row is resized, the one added later included"""
    page.evaluate(TABULAR, {"texts": LONG})
    settle(page)

    widths = page.evaluate("() => [0, 1, 2, 3].map((n) => $$('field-' + n).$width)")
    assert widths == [1000, 1000, 1000, 1000]


# Rows shared with other views


def test_a_view_next_to_the_field_keeps_its_share(page):  # noqa: F811
    """A text field next to a field with very long options: both keep a share of the row"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "richselect", "id": "field", "options": ["x" * 300], "fitOptions": True},
                    {"view": "text", "id": "other", "label": "Other", "labelWidth": 80},
                ]
            }
        ],
    )

    assert page.evaluate("() => $$('other').$width") >= 450
    assert page.evaluate("() => $$('field').$width") >= 450


def test_a_view_with_its_own_gravity_keeps_it(page):  # noqa: F811
    """A datatable with gravity 3 next to the field keeps three quarters of the row"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "richselect", "id": "field", "options": [VERY_LONG], "fitOptions": True},
                    {"view": "datatable", "id": "table", "gravity": 3, "columns": [{"id": "a"}], "data": []},
                ]
            }
        ],
    )

    assert page.evaluate("() => $$('table').$width") >= 740
    assert page.evaluate("() => $$('field').config.gravity") != 1000


def test_the_gravity_of_the_project_stays(page):  # noqa: F811
    """fitOptions writes no gravity on the field"""
    draw(page, {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True, "gravity": 2})

    assert page.evaluate("() => $$('field').config.gravity") == 2


def test_in_a_layout_of_rows_the_spacers_keep_their_height(page):  # noqa: F811
    """Fields one under the other: the spacer below is not touched and shares the height as before"""
    rows = [
        {"rows": [{"view": "richselect", "id": "field", "options": LONG, "fitOptions": True}, {"id": "space"}]},
    ]
    draw_rows(page, rows)
    with_fit = page.evaluate("() => [$$('space').$height, $$('space').config.gravity]")
    rows[0]["rows"][0]["fitOptions"] = False
    draw_rows(page, rows)

    assert with_fit == page.evaluate("() => [$$('space').$height, $$('space').config.gravity]")


def test_a_long_press_on_the_button_next_to_the_field_is_a_click(page):  # noqa: F811
    """Options arrive while the field has the focus; the button next to it is held for almost a second"""
    page.evaluate(
        """() => {
            window.fit_clicks = 0;
            webix.ui({id: "content_right", width: 1000, height: 700, rows: [
                {cols: [
                    {view: "combo", id: "field", options: ["One"], fitOptions: true},
                    {view: "button", id: "button", value: "Go", width: 80, click: () => { window.fit_clicks += 1; }},
                    {gravity: 0.001}
                ]},
                {}
            ]}, $$("content_right"));
        }"""
    )
    settle(page)
    page.locator('[view_id="field"] input').click()
    page.evaluate("(texts) => $$('field').getList().parse(texts)", options([VERY_LONG]))
    settle(page)

    button = page.locator('[view_id="button"] button').bounding_box()
    page.mouse.move(button["x"] + button["width"] / 2, button["y"] + button["height"] / 2)
    page.mouse.down()
    page.wait_for_timeout(900)
    page.mouse.up()
    page.wait_for_function("() => $$('field').$width > 500")

    assert page.evaluate("() => window.fit_clicks") == 1


def test_a_blur_from_the_keyboard_fits_after_a_moment(page):  # noqa: F811
    """Options arrive while the field has the focus; Tab leaves it and the field fits"""
    draw(page, {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True})
    page.locator('[view_id="field"] input').click()
    page.evaluate("(texts) => $$('field').getList().parse(texts)", options([LONG[1]]))
    page.keyboard.press("Tab")
    page.wait_for_function("() => $$('field').$width > 200")
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


def test_a_config_copied_from_a_drawn_field_fits_its_own_options(page):  # noqa: F811
    """A row copied as JSON from a drawn field: the copy fits its longer options, not the width of the source"""
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True})
    copied = page.evaluate(
        """() => {
            var config = JSON.parse(JSON.stringify($$('field').config));
            delete config.id;
            delete config.suggest;
            return config;
        }"""
    )
    copied.update({"id": "copy", "options": LONG})
    draw(page, copied)

    assert fits(measure(page, "copy", LONG[1]))


def test_a_spacer_next_to_another_flexible_view_keeps_its_share(page):  # noqa: F811
    """A row with the field, a text field and a spacer: the text field does not take the room of the spacer"""
    row = [
        {"view": "richselect", "id": "field", "options": [VERY_LONG], "fitOptions": True},
        {"view": "text", "id": "other"},
        {"id": "space"},
    ]
    draw_rows(page, [{"cols": row}])
    with_fit = page.evaluate("() => [$$('other').$width, $$('space').$width]")
    row[0]["fitOptions"] = False
    draw_rows(page, [{"cols": row}])
    without = page.evaluate("() => [$$('other').$width, $$('space').$width]")

    assert abs(with_fit[0] - without[0]) <= 2
    assert abs(with_fit[1] - without[1]) <= 2


def test_a_max_width_defined_after_the_draw_bounds_the_field(page):  # noqa: F811
    """The project bounds the field after the draw; longer options arrive and the field stays within the bound"""
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True})
    page.evaluate("() => { $$('field').define('maxWidth', 150); $$('field').resize(); }")
    page.evaluate(
        "(texts) => { var list = $$('field').getList(); list.clearAll(); list.parse(texts); }", options([VERY_LONG])
    )
    settle(page)

    assert page.evaluate("() => $$('field').$width") <= 150


BUTTON_ROW = """() => {
    window.fit_clicks = 0;
    webix.ui({id: "content_right", width: 1000, height: 700, rows: [
        {cols: [
            {view: "combo", id: "field", options: ["One"], fitOptions: true},
            {view: "button", id: "button", value: "Go", width: 80, click: () => { window.fit_clicks += 1; }},
            {gravity: 0.001}
        ]},
        {}
    ]}, $$("content_right"));
}"""


def press_down_on_the_button(page):  # noqa: F811
    button = page.locator('[view_id="button"] button').bounding_box()
    page.mouse.move(button["x"] + button["width"] / 2, button["y"] + button["height"] / 2)
    page.mouse.down()


def test_a_press_right_after_a_tab_is_a_click(page):  # noqa: F811
    """Options arrive while the field has the focus, Tab leaves it and the button next to it is pressed at once"""
    page.evaluate(BUTTON_ROW)
    settle(page)
    page.locator('[view_id="field"] input').click()
    page.evaluate("(texts) => $$('field').getList().parse(texts)", options([VERY_LONG]))
    page.keyboard.press("Tab")
    page.wait_for_timeout(300)
    press_down_on_the_button(page)
    page.wait_for_timeout(400)
    page.mouse.up()
    page.wait_for_function("() => $$('field').$width > 500")

    assert page.evaluate("() => window.fit_clicks") == 1


def test_a_max_width_defined_before_the_first_fit_bounds_the_field(page):  # noqa: F811
    """The project bounds the field in the same script that draws it: the bound holds from the first fit"""
    page.evaluate(
        """(texts) => {
            webix.ui({id: "content_right", width: 1000, height: 700, rows: [
                {cols: [{view: "richselect", id: "field", options: texts, fitOptions: true}, {gravity: 0.001}]}, {}
            ]}, $$("content_right"));
            $$("field").define("maxWidth", 150);
        }""",
        [VERY_LONG],
    )
    settle(page)

    assert page.evaluate("() => $$('field').$width") <= 150
