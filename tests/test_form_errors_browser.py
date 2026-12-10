"""The errors of a form, as message or popup, close when the user moves to another page.

Same page of the package as tests/test_wizard_browser.py: without playwright and Webix the tests are skipped.
"""

import pytest
from django.urls import reverse
from tests.app_name.models import Book
from tests.app_name.views import BookCreateView
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard import wizard_url
from tests.test_wizard_browser import PREFIX, active_step, click, open_step, page  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db(transaction=True)


def form_errors_shown(page):  # noqa: F811
    """True while the errors of the form are on the screen, as message or popup"""
    return page.evaluate(
        "() => $('.webix_message_area > div:not(.hidden)').filter(function () {"
        " return this.textContent.indexOf('Oops!') !== -1; }).length > 0"
        " || ($$('popup_form_errors_win') != undefined && $$('popup_form_errors_win').isVisible())"
    )


def save_empty_book(page):  # noqa: F811
    """Opens the book form and saves it empty: the client validation shows the errors"""
    open_step(page, reverse("app_name:book.create"))
    save_id = page.evaluate(
        "() => $$('content_right').queryView(function (view) { return /_save$/.test(view.config.id); }).config.id"
    )
    click(page, save_id)
    return save_id


@pytest.mark.parametrize("errors_on_popup", [False, True])
def test_form_errors_close_on_menu_navigation(page, monkeypatch, errors_on_popup):  # noqa: F811
    """The errors close when the menu opens another page"""
    monkeypatch.setattr(BookCreateView, "errors_on_popup", errors_on_popup)
    save_empty_book(page)
    assert form_errors_shown(page)

    open_step(page, reverse("app_name:book.list"))

    assert not form_errors_shown(page)
    assert page.errors == []


def test_form_errors_close_on_save(page, monkeypatch, author):  # noqa: F811
    """The form saved after its errors goes to the list without them"""
    # the book urls live in the app_name namespace: without it the form has no url to send to
    monkeypatch.setattr(BookCreateView, "url_using_namespace", True)
    save_id = save_empty_book(page)
    assert form_errors_shown(page)

    page.locator('[view_id="id_title"] input').fill("Le cosmicomiche")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)
    click(page, save_id)

    assert Book.objects.count() == 1, (page.errors, page.requests)
    assert not form_errors_shown(page)
    assert page.errors == []


@pytest.mark.parametrize("end", [True, False])
def test_form_errors_close_on_next_wizard_step(page, author, end):  # noqa: F811
    """The errors of the first step close when Next opens the second one"""
    open_step(page, wizard_url(end=end))
    click(page, PREFIX + "wizard_next")
    assert active_step(page) == "title"
    assert form_errors_shown(page)

    page.locator('[view_id="id_title"] input').fill("Le cosmicomiche")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)
    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "details"
    assert not form_errors_shown(page)
    assert page.errors == []
