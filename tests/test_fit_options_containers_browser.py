"""fitOptions in Chromium with the real Webix: the focus around the field and the containers it is drawn in."""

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
from tests.test_fit_options_focus_browser import errors_of, focus_and_parse  # noqa: F401
from tests.test_webix_template_injection import browser, page  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db


def parse(page, texts, view_id="field"):  # noqa: F811
    page.evaluate("(args) => $$(args.id).getList().parse(args.texts)", {"id": view_id, "texts": options(texts)})


# focus on views that are not boxes where the user types


NEIGHBOURS = {
    "richselect": ({"view": "richselect", "options": SHORT}, ".webix_inp_static"),
    "datepicker": ({"view": "datepicker"}, ".webix_inp_static"),
    "checkbox": ({"view": "checkbox", "labelRight": "Check"}, ".webix_custom_checkbox, input, button"),
    "slider": ({"view": "slider", "value": 30}, ".webix_slider_handle"),
    "button": ({"view": "button", "value": "Go"}, "button"),
}


@pytest.mark.parametrize("kind", sorted(NEIGHBOURS))
def test_the_keyboard_focus_on_the_view_next_to_the_field_is_kept_by_the_fit(page, kind):  # noqa: F811
    """The user tabs from the field to the flexible view next to it: the fit redraws that view"""
    config, _ = NEIGHBOURS[kind]
    neighbour = dict(config, id="next")
    draw_rows(
        page, [{"cols": [{"view": "combo", "id": "field", "options": ["One"], "fitOptions": True}, neighbour, SPACER]}]
    )
    focus_and_parse(page, [LONG[1]])
    page.keyboard.press("Tab")
    before = page.evaluate(
        "() => [$$('next').$view.contains(document.activeElement), document.activeElement.outerHTML.slice(0, 80)]"
    )
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)
    settle(page)
    after = page.evaluate("() => [$$('next').$view.contains(document.activeElement), document.activeElement.tagName]")

    assert before[0], before
    assert after[0], (before, after)


def test_a_datatable_editor_in_the_row_keeps_its_text(page):  # noqa: F811
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True},
                    {
                        "view": "datatable",
                        "id": "grid",
                        "editable": True,
                        "height": 120,
                        "columns": [{"id": "a", "editor": "text", "fillspace": True}],
                        "data": [{"id": 1, "a": "x"}],
                    },
                    SPACER,
                ]
            }
        ],
    )
    page.evaluate("() => $$('grid').edit({row: 1, column: 'a'})")
    page.wait_for_timeout(100)
    page.keyboard.type("typed")
    parse(page, [VERY_LONG])
    page.wait_for_timeout(800)
    settle(page)
    state = page.evaluate(
        "() => [$$('grid').getEditor() ? $$('grid').getEditor().getValue() : null, document.activeElement.tagName]"
    )

    assert state == ["xtyped", "INPUT"] or state[0] and state[0].endswith("typed"), state


# the resize redraws more than the parent of the field


def test_the_text_typed_in_the_column_next_to_the_fields_column_is_kept(page):  # noqa: F811
    """Two columns of fields: the fit narrows the column of the field and widens the other one"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {
                        "rows": [
                            {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True},
                            {"view": "text", "id": "below"},
                        ]
                    },
                    {"rows": [{"view": "text", "id": "other"}]},
                ]
            }
        ],
    )
    before = page.evaluate("() => $$('other').$width")
    page.locator('[view_id="other"] input').click()
    page.keyboard.type("typed")
    parse(page, [LONG[1]])
    page.wait_for_timeout(800)
    settle(page)
    page.keyboard.type(" more")
    state = page.evaluate(
        "() => [$$('other').$width, $$('field').$width, $$('other').getInputNode().value,"
        " $$('other').$view.contains(document.activeElement)]"
    )

    assert state[2:] == ["typed more", True], (before, state)


def test_a_field_directly_in_a_form_waits_for_a_box_of_the_form(page):  # noqa: F811
    """The parent of the field is the whole form: a box anywhere in it keeps the field waiting"""
    draw_rows(
        page,
        [
            {
                "view": "form",
                "id": "form",
                "elements": [
                    {"cols": [{"view": "text", "id": "other"}, {}]},
                    {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True},
                ],
            }
        ],
    )
    page.locator('[view_id="other"] input').click()
    page.keyboard.type("typed")
    parse(page, [LONG[1]])
    page.wait_for_timeout(800)
    page.keyboard.type(" more")

    assert page.evaluate("() => $$('other').getInputNode().value") == "typed more"


def test_a_field_in_a_toolbar_keeps_the_text_of_the_search_next_to_it(page):  # noqa: F811
    draw_rows(
        page,
        [
            {
                "view": "toolbar",
                "cols": [
                    {"view": "combo", "id": "field", "options": ["One"], "fitOptions": True},
                    {"view": "search", "id": "other"},
                    SPACER,
                ],
            }
        ],
    )
    page.locator('[view_id="other"] input').click()
    page.keyboard.type("typed")
    parse(page, [LONG[1]])
    page.wait_for_timeout(800)
    page.keyboard.type(" more")

    assert page.evaluate("() => $$('other').getInputNode().value") == "typed more"


# popups


def test_a_field_inside_a_popup_fits(page):  # noqa: F811
    """A form in a popup (a panel of filters): the popup is open the whole time the field is used"""
    page.evaluate(
        """(texts) => {
            webix.ui({view: "popup", id: "pop", width: 900, height: 120, left: 0, top: 0, body: {cols: [
                {view: "richselect", id: "field", options: texts, fitOptions: true}, {gravity: 0.001}
            ]}}).show();
        }""",
        LONG,
    )
    page.wait_for_timeout(500)
    settle(page)

    assert fits(measure(page, "field", LONG[1])), measure(page, "field", LONG[1])


def test_the_popup_class_of_its_container_is_what_keeps_the_field_waiting(page):  # noqa: F811
    """The same field fits in a container without the webix_popup class"""
    page.evaluate(
        """(texts) => {
            var pop = webix.ui({view: "popup", id: "pop", width: 900, height: 120, left: 0, top: 0, body: {cols: [
                {view: "richselect", id: "field", options: ["One"], fitOptions: true}, {gravity: 0.001}
            ]}});
            pop.$view.classList.remove("webix_popup");
            pop.show();
            $$("field").getList().parse(texts);
        }""",
        options(LONG),
    )
    page.wait_for_timeout(500)
    settle(page)

    assert fits(measure(page, "field", LONG[1])), measure(page, "field", LONG[1])


def test_a_field_inside_a_sidemenu_fits(page):  # noqa: F811
    page.evaluate(
        """(texts) => {
            webix.ui({view: "sidemenu", id: "side", width: 600, position: "left", body: {rows: [{cols: [
                {view: "richselect", id: "field", options: texts, fitOptions: true}, {gravity: 0.001}
            ]}, {}]}}).show();
        }""",
        LONG,
    )
    page.wait_for_timeout(800)
    settle(page)

    assert fits(measure(page, "field", LONG[1])), measure(page, "field", LONG[1])


def test_a_field_inside_a_window_fits(page):  # noqa: F811
    """A window is not a popup: its fields fit while it is open"""
    page.evaluate(
        """(texts) => {
            webix.ui({view: "window", id: "win", width: 900, height: 160, left: 0, top: 0, body: {cols: [
                {view: "richselect", id: "field", options: texts, fitOptions: true}, {gravity: 0.001}
            ]}}).show();
        }""",
        LONG,
    )
    page.wait_for_timeout(500)
    settle(page)

    assert fits(measure(page, "field", LONG[1]))


def test_fields_queued_while_a_popup_is_open_all_fit_when_it_closes_with_one_listener(page):  # noqa: F811
    """The timer stays set while the fields wait: the later fields join the queue, one onHide is attached"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True},
                    {"view": "richselect", "id": "second", "options": ["One"], "fitOptions": True},
                    SPACER,
                ]
            }
        ],
    )
    page.evaluate(
        """() => {
            window.attached = 0;
            var pop = webix.ui({view: "popup", id: "pop", width: 200, height: 80, body: {template: "p"}});
            var original = pop.attachEvent;
            pop.attachEvent = function (name) {
                if (String(name).toLowerCase() === "onhide") window.attached += 1;
                return original.apply(this, arguments);
            };
            pop.show({x: 600, y: 400});
        }"""
    )
    widths = page.evaluate("() => [$$('field').$width, $$('second').$width]")
    for i in range(5):
        parse(page, [LONG[1] + " " + str(i)])
        page.wait_for_timeout(50)
    parse(page, [LONG[1]], "second")
    page.wait_for_timeout(400)
    waiting = page.evaluate("() => [$$('field').$width, $$('second').$width, window.attached]")
    page.evaluate("() => $$('pop').hide()")
    page.wait_for_timeout(300)
    settle(page)

    assert waiting[:2] == widths, waiting
    assert waiting[2] <= 1, waiting
    assert fits(measure(page, "field", LONG[1] + " 4")) and fits(measure(page, "second", LONG[1]))


def test_the_list_of_a_combo_closed_by_its_window_lets_the_fields_fit(page):  # noqa: F811
    """The list of a combo in a window is open when the window is destroyed"""
    draw(page, {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True}, SPACER)
    page.evaluate(
        """() => {
            webix.ui({view: "window", id: "win", width: 300, height: 120, left: 300, top: 300, body: {rows: [
                {view: "combo", id: "other", options: ["Alpha", "Beta"]}
            ]}}).show();
        }"""
    )
    page.locator('[view_id="other"] input').click()
    page.evaluate("() => $$('other').getPopup().show($$('other').getInputNode())")
    parse(page, [LONG[1]])
    page.wait_for_timeout(300)
    assert page.evaluate("() => $$('field').$width < 300")
    page.evaluate("() => $$('win').close()")
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)


def test_a_contextmenu_closed_by_a_click_lets_the_fields_fit(page):  # noqa: F811
    draw(page, {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True}, SPACER)
    page.evaluate("() => webix.ui({view: 'contextmenu', id: 'menu', data: ['Copy', 'Paste']}).show({x: 600, y: 400})")
    parse(page, [LONG[1]])
    page.wait_for_timeout(300)
    assert page.evaluate("() => $$('field').$width < 300")
    page.mouse.click(900, 650)
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)


# the focusout listener


@pytest.mark.parametrize("how", ["hide", "destructor"])
def test_a_box_of_the_row_removed_while_focused_lets_the_field_fit(page, how):  # noqa: F811
    """The user types next to the field, then the page hides or removes that box: no focusout comes"""
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True},
                    {"view": "text", "id": "other"},
                    SPACER,
                ]
            }
        ],
    )
    page.locator('[view_id="other"] input').click()
    page.keyboard.type("typed")
    parse(page, [LONG[1]])
    page.wait_for_timeout(300)
    if how == "hide":
        page.evaluate("() => $$('other').hide()")
    else:
        page.evaluate("() => { var v = $$('other'); v.getParentView().removeView(v); }")
    page.mouse.click(900, 650)
    page.wait_for_timeout(1500)

    assert page.evaluate("() => $$('field').$width > 300"), page.evaluate(
        "() => [$$('field').$width, document.activeElement.tagName]"
    )


def test_two_fields_of_a_row_waiting_on_the_focus_fit_together_once(page):  # noqa: F811
    errors = errors_of(page)
    draw_rows(
        page,
        [
            {
                "cols": [
                    {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True},
                    {"view": "richselect", "id": "second", "options": ["One"], "fitOptions": True},
                    {"view": "text", "id": "other"},
                    SPACER,
                ]
            }
        ],
    )
    page.locator('[view_id="other"] input').click()
    for i in range(3):
        parse(page, [LONG[1]])
        parse(page, [LONG[1]], "second")
        page.wait_for_timeout(100)
    page.mouse.click(900, 650)
    page.wait_for_function("() => $$('field').$width > 300 && $$('second').$width > 300", timeout=3000)

    assert errors == []


def test_the_row_rebuilt_while_the_field_waits_lets_it_fit(page):  # noqa: F811
    """The view next to the field is replaced (webix.ui on its id) while the user types elsewhere in the row"""
    draw_rows(
        page,
        [
            {
                "id": "row",
                "cols": [
                    {"view": "richselect", "id": "field", "options": ["One"], "fitOptions": True},
                    {"view": "text", "id": "other"},
                    {"view": "text", "id": "replaced"},
                    SPACER,
                ],
            }
        ],
    )
    page.locator('[view_id="other"] input').click()
    parse(page, [LONG[1]])
    page.wait_for_timeout(200)
    page.evaluate("() => webix.ui({view: 'text', id: 'replaced', value: 'new'}, $$('replaced'))")
    page.mouse.click(900, 650)
    page.wait_for_function("() => $$('field').$width > 300", timeout=3000)
