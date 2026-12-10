"""fitOptions in Chromium with the real Webix: focus, popups, life cycle and measure of the fields next to it."""

import pytest
from tests.test_fit_options_browser import (  # noqa: F401
    LONG,
    SHORT,
    SPACER,
    VERY_LONG,
    draw,
    draw_rows,
    fits,
    measure,
    options,
    settle,
)
from tests.test_webix_template_injection import browser, page  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db


def errors_of(page):  # noqa: F811
    found = []
    page.on("pageerror", lambda error: found.append(str(error)))
    return found


def focus_and_parse(page, texts, view_id="field"):  # noqa: F811
    """The user is in the combo when longer options arrive"""
    page.locator('[view_id="%s"] input' % view_id).click()
    page.evaluate("(args) => $$(args.id).getList().parse(args.texts)", {"id": view_id, "texts": options(texts)})
    settle(page)


# life cycle


def test_a_field_in_a_hidden_window_fits_when_shown(page):  # noqa: F811
    """A form in a window created hidden, shown later"""
    page.evaluate(
        """(texts) => {
            webix.ui({view: "window", id: "win", width: 1000, height: 200, left: 0, top: 0, body: {cols: [
                {view: "richselect", id: "field", options: texts, fitOptions: true}, {gravity: 0.001}
            ]}});
        }""",
        LONG,
    )
    page.wait_for_timeout(300)
    page.evaluate("() => $$('win').show()")
    page.wait_for_timeout(300)
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


def test_a_field_in_a_collapsed_accordion_fits_when_expanded(page):  # noqa: F811
    draw_rows(
        page,
        [
            {
                "view": "accordion",
                "multi": True,
                "rows": [
                    {"header": "A", "body": {"template": "a"}},
                    {
                        "id": "panel",
                        "header": "B",
                        "collapsed": True,
                        "body": {
                            "cols": [
                                {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True},
                                SPACER,
                            ]
                        },
                    },
                ],
            }
        ],
    )
    page.evaluate("() => $$('panel').expand()")
    page.wait_for_timeout(300)
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


def test_a_field_destroyed_while_it_waits_after_a_tab_gives_no_error(page):  # noqa: F811
    errors = errors_of(page)
    draw(page, {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True}, SPACER)
    focus_and_parse(page, [LONG[1]])
    page.keyboard.press("Tab")
    page.wait_for_timeout(100)
    page.evaluate("() => webix.ui({id: 'content_right', width: 1000, height: 700, rows: [{}]}, $$('content_right'))")
    page.wait_for_timeout(900)

    assert errors == []


def test_a_field_destroyed_in_the_same_tick_as_its_options_gives_no_error(page):  # noqa: F811
    errors = errors_of(page)
    draw(page, {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True}, SPACER)
    page.evaluate(
        """(texts) => {
            $$('field').getList().parse(texts);
            webix.ui({id: 'content_right', width: 1000, height: 700, rows: [{}]}, $$('content_right'));
        }""",
        options([LONG[1]]),
    )
    page.wait_for_timeout(300)

    assert errors == []


def test_a_field_destroyed_during_the_press_that_blurred_it_gives_no_error(page):  # noqa: F811
    """The button next to the field closes the form: the blur waits for a press whose end finds no field"""
    errors = errors_of(page)
    page.evaluate(
        """() => {
            webix.ui({id: "content_right", width: 1000, height: 700, rows: [
                {cols: [
                    {view: "combo", id: "field", options: ["One"], fitOptions: true},
                    {view: "button", id: "button", value: "Close", width: 80, click: () => {
                        webix.ui({id: "content_right", width: 1000, height: 700, rows: [{}]}, $$("content_right"));
                    }},
                    {gravity: 0.001}
                ]},
                {}
            ]}, $$("content_right"));
        }"""
    )
    settle(page)
    focus_and_parse(page, [LONG[1]])
    page.locator('[view_id="button"] button').click()
    page.wait_for_timeout(800)

    assert errors == []
    assert page.evaluate("() => !$$('field')")


def test_a_width_defined_after_the_fit_wins_over_later_options(page):  # noqa: F811
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True}, SPACER)
    page.evaluate("() => { $$('field').define('width', 600); $$('field').resize(); }")
    page.evaluate(
        "(texts) => { var list = $$('field').getList(); list.clearAll(); list.parse(texts); }", options([VERY_LONG])
    )
    settle(page)

    assert page.evaluate("() => $$('field').$width") == 600


def test_fonts_loaded_while_the_user_types_keep_the_text(page):  # noqa: F811
    draw(page, {"view": "combo", "id": "field", "options": LONG, "fitOptions": True}, SPACER)
    before = page.evaluate("() => $$('field').$width")
    page.locator('[view_id="field"] input').click()
    page.keyboard.type("an")
    page.evaluate("() => { $$('field').getList().parse([{id: 9, value: 'x'.repeat(200)}]); }")
    page.evaluate("() => document.fonts.dispatchEvent(new Event('loadingdone'))")
    settle(page)

    assert page.locator('[view_id="field"] input').input_value() == "an"
    assert page.evaluate("() => $$('field').$width") == before


def test_a_placeholder_defined_later_fits(page):  # noqa: F811
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True}, SPACER)
    page.evaluate("(text) => { $$('field').define('placeholder', text); $$('field').refresh(); }", LONG[1])
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


# focus, presses and popups


def test_a_tab_to_a_richselect_next_to_the_field_fits_it(page):  # noqa: F811
    """The next field is a richselect: the focus goes to a div, not an input"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True},
                    {"view": "richselect", "id": "next", "options": SHORT},
                    SPACER,
                ]
            }
        ],
    )
    focus_and_parse(page, [LONG[1]])
    page.keyboard.press("Tab")
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)


def test_a_click_outside_webix_fits_the_field(page):  # noqa: F811
    draw(page, {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True}, SPACER)
    focus_and_parse(page, [LONG[1]])
    page.evaluate(
        "() => { window.fit_blurs = 0; $$('field').attachEvent('onBlur', () => { window.fit_blurs += 1; }); }"
    )
    page.wait_for_timeout(300)
    page.mouse.click(1150, 100)
    page.wait_for_timeout(1500)
    state = page.evaluate(
        "() => [$$('field').$width, window.fit_blurs, document.activeElement.tagName,"
        " document.elementFromPoint(1150, 100).tagName, document.body.getBoundingClientRect().height]"
    )

    assert state[0] > 300, state


NEIGHBOUR_ROW = """(kind) => {
    var neighbour = {view: kind, id: "next"};
    if (kind !== "datepicker")
        neighbour.options = ["Alpha", "Beta"];
    webix.ui({id: "content_right", width: 1000, height: 700, rows: [
        {cols: [{view: "combo", id: "field", options: ["One"], fitOptions: true}, neighbour, {gravity: 0.001}]},
        {}
    ]}, $$("content_right"));
}"""

# left of the neighbour field and of its popup, and whether the popup is shown
NEIGHBOUR_POPUP = """() => {
    var next = $$("next");
    var popup = next.getPopup();
    var input = next.$view.querySelector(".webix_inp_static, input, .webix_el_box");
    return {
        input: input.getBoundingClientRect().left,
        popup: popup.$view.getBoundingClientRect().left,
        shown: popup.isVisible(),
    };
}"""


@pytest.mark.parametrize("kind", ["richselect", "combo", "datepicker"])
def test_the_popup_opened_by_the_click_that_blurs_the_field_stays_on_its_field(page, kind):  # noqa: F811
    """The user is in the field when longer options arrive, then clicks the field next to it, which opens its popup:
    the field waits for the popup to close, so the neighbour does not move away from it"""
    page.evaluate(NEIGHBOUR_ROW, kind)
    settle(page)
    focus_and_parse(page, [LONG[1]])
    selector = '[view_id="next"] input' if kind == "combo" else '[view_id="next"] .webix_inp_static'
    page.locator(selector).click()
    opened = page.evaluate(NEIGHBOUR_POPUP)
    page.wait_for_timeout(1000)
    settle(page)
    after = page.evaluate(NEIGHBOUR_POPUP)

    assert opened["shown"] and after["shown"]
    assert abs(after["popup"] - after["input"]) <= abs(opened["popup"] - opened["input"]) + 2, (opened, after)

    # the popup closes and the focus leaves the row: the field fits
    page.evaluate("() => $$('next').getPopup().hide()")
    page.mouse.click(500, 500)
    page.wait_for_function("() => $$('field').$width > 200", timeout=3000)


# the measure


RANGE_WIDTH = """(id) => {
    var view = $$(id);
    var node = view.$view.querySelector(".webix_inp_static");
    var range = document.createRange();
    range.selectNodeContents(node);
    var style = getComputedStyle(node);
    var room = node.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    return {content: range.getBoundingClientRect().width, room: room, html: node.innerHTML};
}"""


def test_an_option_written_as_html_in_the_data_is_not_cut(page):  # noqa: F811
    """Tags in the value are shown as text by the package: the measure reads the same text"""
    text = "<b>" + LONG[1] + "</b>"
    draw(
        page,
        {
            "view": "richselect",
            "id": "field",
            "value": "1",
            "options": [{"id": "1", "value": text}],
            "fitOptions": True,
        },
        SPACER,
    )
    sizes = page.evaluate(RANGE_WIDTH, "field")

    assert sizes["content"] <= sizes["room"], sizes


# off by default


def test_without_fit_options_nothing_is_written_on_the_field(page):  # noqa: F811
    draw(page, {"view": "combo", "id": "field", "options": LONG})
    page.locator('[view_id="field"] input').click()
    page.keyboard.press("Tab")
    page.evaluate("() => document.fonts.dispatchEvent(new Event('loadingdone'))")
    page.wait_for_timeout(700)
    config = page.evaluate(
        "() => [$$('field').config.maxWidth, $$('field').config.fitOptionsWritten, $$('field')._fitOptionsMax]"
    )

    assert config == [None, None, None]


def test_a_min_width_defined_after_the_fit_counts_from_the_next_fit(page):  # noqa: F811
    """A minWidth defined after the draw counts from the next fit, as Webix does with a maxWidth of the project"""
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "maxWidth": 82}, SPACER)
    page.evaluate("() => { $$('field').define('minWidth', 300); $$('field').resize(); }")
    settle(page)
    plain = page.evaluate("() => $$('field').$width")
    draw(page, {"view": "richselect", "id": "field", "options": SHORT, "fitOptions": True}, SPACER)
    page.evaluate("() => { $$('field').define('minWidth', 300); $$('field').resize(); }")
    page.evaluate("() => document.fonts.dispatchEvent(new Event('loadingdone'))")
    settle(page)

    assert [plain, page.evaluate("() => $$('field').$width")] == [82, 300]


def test_a_click_into_an_iframe_fits_the_field(page):  # noqa: F811
    """The user leaves the field for an editor in an iframe next to it"""
    draw_rows(
        page,
        [
            {"cols": [{"view": "combo", "id": "field", "options": ["One"], "fitOptions": True}, SPACER]},
            {
                "view": "template",
                "template": "<iframe srcdoc='<input id=i>' style='width:300px;height:60px'></iframe>",
            },
        ],
    )
    focus_and_parse(page, [LONG[1]])
    page.wait_for_timeout(300)
    page.frame_locator("iframe").locator("#i").click()
    page.wait_for_timeout(1500)

    # webix does not close the list of the field for a click in a frame: the field waits for it
    assert page.evaluate("() => $$('field').getPopup().isVisible() && $$('field').$width < 200")
    page.evaluate("() => $$('field').getPopup().hide()")
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)


@pytest.mark.parametrize("neighbour", ["text", "combo"])
def test_the_text_typed_next_to_a_field_that_fits_is_kept(page, neighbour):  # noqa: F811
    """The user types in the view next to the field when the options of the field arrive"""
    other = {"view": neighbour, "id": "other"}
    if neighbour == "combo":
        other["options"] = ["Alpha", "Beta"]
    draw_rows(
        page,
        [{"cols": [{"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True}, other, SPACER]}],
    )
    page.locator('[view_id="other"] input').click()
    page.keyboard.type("typed")
    page.evaluate("(texts) => $$('field').getList().parse(texts)", options([VERY_LONG]))
    settle(page)
    page.keyboard.type(" more")
    state = page.evaluate(
        "() => [$$('field').$width, $$('other').getInputNode().value,"
        " $$('other').$view.contains(document.activeElement), document.activeElement.tagName]"
    )

    assert state[1:3] == ["typed more", True], state

    # the focus leaves the row: the field fits. The combo filters its list a moment after each key, and a filter that
    # ends after the click opens the list again: the click waits for it
    page.wait_for_timeout(300)
    page.mouse.click(500, 500)
    page.wait_for_function("() => $$('field').$width > 400", timeout=3000)


def test_a_field_drawn_hidden_fits_when_shown(page):  # noqa: F811
    draw(page, {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True, "hidden": True}, SPACER)
    page.evaluate("() => $$('field').show()")
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


def test_back_in_the_field_before_the_keyboard_wait_ends_keeps_it(page):  # noqa: F811
    """Tab out, Shift+Tab back in and type before the first timer: the timer finds the field focused"""
    draw(page, {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True}, SPACER)
    focus_and_parse(page, [LONG[1]])
    before = page.evaluate("() => $$('field').$width")
    page.keyboard.press("Tab")
    page.wait_for_timeout(200)
    page.keyboard.press("Shift+Tab")
    page.keyboard.type("an")
    page.wait_for_timeout(700)
    state = page.evaluate(
        "() => [$$('field').$width, $$('field').$view.contains(document.activeElement),"
        " $$('field').getInputNode().value]"
    )

    assert state[:2] == [before, True], state
    assert state[2].endswith("an"), state
    page.keyboard.press("Tab")
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)


def test_a_label_on_the_left_defined_after_the_draw_fits(page):  # noqa: F811
    draw(page, {"view": "richselect", "id": "field", "options": LONG, "fitOptions": True}, SPACER)
    page.evaluate("() => { $$('field').define({label: 'Label', labelWidth: 200}); $$('field').refresh(); }")
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


@pytest.mark.parametrize("view", ["richselect", "combo", "select"])
def test_a_long_label_on_top_is_whole_on_every_view(page, view):  # noqa: F811
    label = "A label on top much longer than the short options of the field"
    draw(
        page,
        {"view": view, "id": "field", "label": label, "labelPosition": "top", "options": SHORT, "fitOptions": True},
        SPACER,
    )
    sizes = page.evaluate(
        """() => {
            var node = $$('field').$view.querySelector('label');
            return {scroll: node.scrollWidth, client: node.clientWidth, width: $$('field').$width};
        }"""
    )

    assert sizes["scroll"] <= sizes["client"] and sizes["width"] < 500, sizes
