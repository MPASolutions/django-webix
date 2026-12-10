"""The circle of a step that stopped Finish is red, also when that step is the one on screen.

Same page of the package as tests/test_wizard_browser.py: without playwright and Webix the tests are skipped.
"""

import pytest
from model_bakery import baker
from tests.app_name.models import Book
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard import wizard_url
from tests.test_wizard_browser import PREFIX, active_step, click, fill_first_two_steps, open_step, page  # noqa: F401

pytestmark = pytest.mark.django_db(transaction=True)

RED = "rgb(231, 76, 60)"


def step_circle_background(page, step_id):  # noqa: F811
    """Background of the circle of a step in the steps bar"""
    return page.evaluate(
        "(step_id) => getComputedStyle(document.querySelector("
        " '[button_id=\"' + step_id + '\"] .dw_wizard_step_number')).backgroundColor",
        step_id,
    )


def test_step_that_stopped_finish_is_red_when_selected(page, author):  # noqa: F811
    """Finish refused by the details step opens it: its circle is red, not the blue of the selected tab"""
    open_step(page, wizard_url(end=True))
    fill_first_two_steps(page, author)
    page.locator('[view_id="id_reviewer"] input').fill("Critic")
    page.locator('[view_id="id_rating"] input').fill("4")
    click(page, PREFIX + "wizard_next")
    baker.make(Book, title="Other", author=author, isbn="321")

    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "details"
    assert page.locator('[button_id="details"].webix_selected .dw_wizard_step_error').count() == 1
    assert step_circle_background(page, "details") == RED
    assert page.errors == []
