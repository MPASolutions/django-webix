"""Steps that depend on the steps before them, in a browser: the mark of a step to check and Next that confirms it.

The page fixture of tests/test_wizard_browser.py serves the real page of the package; without playwright and Webix
the tests are skipped.
"""

import pytest
from tests.app_name.views import BookDetailsStep
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard import wizard_url
from tests.test_wizard_browser import PREFIX, active_step, click, methods, open_step, page, steps_bar  # noqa: F401

# The callbacks of playwright reach the database on a connection of their own: the data of the test must be committed
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.usefixtures("english")]


@pytest.fixture
def full_book(book, review, chapters):
    """A book with its review and three chapters: every step is done"""
    return book


@pytest.fixture
def details_to_check(admin_client, full_book, monkeypatch):
    """The details depend on the title, and the title of the book was changed by Next"""
    monkeypatch.setattr(BookDetailsStep, "depends_on", {"title": ["title"]})
    data = {"title": "Il visconte dimezzato", "author": full_book.author_id, "_step_next": "details"}
    data["_step_forward"] = "true"
    admin_client.post(wizard_url(full_book.pk) + "?_step=title", data)
    return full_book


def notice(page):  # noqa: F811
    """Text of the line that says why the step is to check, None without it"""
    return page.evaluate(
        "() => { var line = document.querySelector('.dw_wizard_step_to_check_notice'); "
        "return line == null ? null : line.textContent.trim(); }"
    )


def test_browser_a_step_to_check_has_its_mark_and_its_line(page, details_to_check):  # noqa: F811
    """An orange circle with an exclamation mark, on the step on screen too, and the line under the bar"""
    open_step(page, wizard_url(details_to_check.pk) + "?_step=title")
    on_title = {step["id"]: step for step in steps_bar(page)}
    open_step(page, wizard_url(details_to_check.pk) + "?_step=details")
    on_details = {step["id"]: step for step in steps_bar(page)}

    for steps in (on_title, on_details):
        assert "dw_wizard_step_to_check" in steps["details"]["circle"]["css"]
        assert steps["details"]["circle"]["background"] == "rgb(243, 156, 18)"
        assert not steps["details"]["check"]
    assert notice(page) == "The step Title changed: check this step and press Next: the review"
    assert page.evaluate(f"() => $$('{PREFIX}wizard-steps').getOption('details').tooltip") == (
        "Step 2: Details (to check)"
    )
    open_step(page, wizard_url(details_to_check.pk) + "?_step=title")
    assert notice(page) is None
    assert page.errors == []


def test_browser_next_sends_a_step_to_check_without_changes(page, details_to_check):  # noqa: F811
    """Next on the step to check sends it even if the user changed nothing, and the server confirms it"""
    open_step(page, wizard_url(details_to_check.pk) + "?_step=details")

    click(page, PREFIX + "wizard_next")

    assert methods(page)[:1] == ["POST"]
    assert active_step(page) == "review"
    steps = {step["id"]: step for step in steps_bar(page)}
    assert steps["details"]["check"]
    assert "dw_wizard_step_to_check" not in steps["details"]["circle"]["css"]
    assert page.errors == []


def test_browser_back_sends_a_step_to_check_and_leaves_it_to_check(page, details_to_check):  # noqa: F811
    """Back sends the step too, but only Next confirms it: the bar still marks it"""
    open_step(page, wizard_url(details_to_check.pk) + "?_step=details")

    click(page, PREFIX + "wizard_back")

    assert methods(page)[:1] == ["POST"]
    assert active_step(page) == "title"
    steps = {step["id"]: step for step in steps_bar(page)}
    assert "dw_wizard_step_to_check" in steps["details"]["circle"]["css"]
    assert page.errors == []
