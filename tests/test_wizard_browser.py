"""The book wizard in a browser: Next and Back send the step only when the user changed it, the steps bar.

The real page of the package (static_meta.html with webix, jQuery and utils.js) runs in Chromium and every request of
the page goes to the Django test client, so the wizard runs end to end. The tests need playwright and Webix, as
tests/test_webix_template_injection.py: without them they are skipped.
"""

import base64
import io
import os
from pathlib import Path

import pytest
from django.contrib.auth.models import Permission, User
from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django_webix.forms import WebixModelForm
from django_webix.views import WebixWizardStep, WebixWizardTemplateStep
from django_webix.views.generic.wizard import WebixWizardStepViewMixin
from model_bakery import baker
from PIL import Image
from tests.app_name.forms import BookDetailsForm, BookTitleForm, ReviewForm, ReviewInline
from tests.app_name.models import Author, Book, Review
from tests.app_name.views import (
    BookDetailsStep,
    BookReviewStep,
    BookSummaryStep,
    BookTitleStep,
    BookWizardAtEndView,
    BookWizardView,
)
from tests.test_webix_template_injection import ORIGIN, browser  # noqa: F401 (fixture)
from tests.test_wizard import wizard_url
from tests.test_wizard_finish import finish, new_run

# The callbacks of playwright reach the database on a connection of their own: the data of the test must be committed
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.usefixtures("english")]

PREFIX = "app_name_book_wizard_"


def content_type(path):
    """Content type of a static file"""
    return "text/css" if path.endswith(".css") else "application/javascript"


@pytest.fixture
def page(browser, admin_client):  # noqa: F811
    """Page of the package served by the test client: `requests` lists the method and the url of every call"""
    static = Path(__file__).resolve().parent.parent / "django_webix" / "static"
    webix = Path(os.environ.get("DJANGO_WEBIX_TEST_WEBIX", ""))
    # static_meta.html loads the compact skin: without it the page has no Webix css and every layout is wrong
    if not (webix / "skins" / "compact.min.css").is_file():
        pytest.skip("DJANGO_WEBIX_TEST_WEBIX does not point to a Webix distribution with skins/compact.min.css")
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        + render_to_string("django_webix/static_meta.html")
        + "</head><body></body></html>"
    )
    new_page = browser.new_page(viewport={"width": 1280, "height": 720})
    new_page.requests = []
    new_page.responses = []
    new_page.errors = []
    new_page.on("pageerror", lambda error: new_page.errors.append(str(error)))

    def handle(route, request):
        """Static files from disk, every other request to the test client"""
        path = request.url[len(ORIGIN) :]
        name = path.split("?")[0]
        if name.startswith("/static/"):
            if name.startswith("/static/webix/"):
                file = webix / name[len("/static/webix/") :]
            else:
                file = static / name[len("/static/") :]
            if file.is_file():
                route.fulfill(body=file.read_bytes(), content_type=content_type(name))
            else:
                route.fulfill(status=404, body="")
            return
        if path == "/":
            route.fulfill(body=html, content_type="text/html")
            return
        if request.method == "POST":
            response = admin_client.generic(
                "POST", path, data=request.post_data_buffer, content_type=request.headers["content-type"]
            )
        else:
            response = admin_client.get(path)
        new_page.requests.append((request.method, path, response.status_code))
        new_page.responses.append(response.content.decode())
        # chromium does not route again the redirect of a fulfilled request: it is followed here, as jQuery does
        while response.status_code == 302:
            path = response["Location"]
            response = admin_client.get(path)
            new_page.requests.append(("GET", path, response.status_code))
            new_page.responses.append(response.content.decode())
        headers = {"Content-Type": response.get("Content-Type", "application/javascript")}
        route.fulfill(status=response.status_code, headers=headers, body=response.content)

    new_page.route(ORIGIN + "/**", handle)
    new_page.goto(ORIGIN + "/")
    new_page.evaluate('webix.ui({id: "content_right", rows: []})')
    try:
        yield new_page
    finally:
        new_page.close()


def open_step(page, url):
    """Loads a step as the menu does and forgets the requests of the load"""
    page.evaluate("(url) => load_js(url)", url)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(200)
    page.requests.clear()


def click(page, view_id):
    """Clicks a Webix button and waits for its requests"""
    page.locator(f'[view_id="{view_id}"] button').click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def active_step(page):
    """Step selected in the steps bar"""
    return page.evaluate(f"() => $$('{PREFIX}wizard-steps').getValue()")


def methods(page):
    """Methods of the requests of the page"""
    return [request[0] for request in page.requests]


@pytest.fixture
def full_book(book, review, chapters):
    """A book with its review and three chapters: every step is done"""
    return book


def test_browser_next_without_changes_does_not_post(page, full_book):
    """Next on a saved step not touched only loads the next step"""
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    click(page, PREFIX + "wizard_next")

    assert methods(page) == ["GET"]
    assert active_step(page) == "details"
    assert page.errors == []


def test_browser_next_after_a_field_change_posts(page, full_book):
    """A typed field makes Next save the step"""
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    page.locator('[view_id="id_title"] input').fill("Nuovo titolo")
    click(page, PREFIX + "wizard_next")

    assert methods(page)[:1] == ["POST"], page.errors
    assert active_step(page) == "details", (page.requests, page.responses[-1][-3000:])
    full_book.refresh_from_db()
    assert full_book.title == "Nuovo titolo"


def test_browser_a_new_file_turns_the_trash_off(page, full_book, settings, tmp_path):
    """Trash pressed on the saved cover, then a new file chosen: the trash goes off and Next saves the new cover"""
    settings.MEDIA_ROOT = tmp_path
    full_book.cover.save("saved_cover.txt", ContentFile(b"saved"))
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.locator('[view_id="id_cover_clean"] button').click()
    page.wait_for_timeout(200)
    trash = page.evaluate("() => $$('id_cover_clean').getValue()")

    page.evaluate("() => $$('id_cover').addFile(new File(['new'], 'new_cover.txt', {type: 'text/plain'}))")
    page.wait_for_timeout(200)

    assert trash == 1
    assert page.evaluate("() => $$('id_cover_clean').getValue()") == 0
    click(page, PREFIX + "wizard_next")
    full_book.refresh_from_db()
    assert full_book.cover.read() == b"new", (page.requests, page.errors)


def png(color):
    """A small png image"""
    data = io.BytesIO()
    Image.new("RGB", (20, 20), color).save(data, "PNG")
    return data.getvalue()


class AuthorPhotoForm(WebixModelForm):
    """The author of the book with the photo"""

    class Meta:
        model = Author
        fields = ["name", "photo"]


class AuthorPhotoStep(WebixWizardStep):
    """A step on the author of the book"""

    id = "author"
    name = "Author"
    model = Author
    form_class = AuthorPhotoForm

    def get_object(self):
        """The author of the root"""
        return self.wizard.root.author if self.wizard.root is not None else None


def test_browser_a_new_image_turns_the_trash_off(page, full_book, settings, tmp_path, monkeypatch):
    """Trash pressed on the saved photo, then a new image chosen: the trash goes off and Next saves the new photo"""
    settings.MEDIA_ROOT = tmp_path
    monkeypatch.setattr(BookWizardView, "steps", [BookTitleStep, AuthorPhotoStep, BookSummaryStep])
    full_book.author.photo.save("saved_photo.png", ContentFile(png("red")))
    open_step(page, wizard_url(full_book.pk) + "?_step=author")
    page.locator('[view_id="id_photo_clean"] button').click()
    page.wait_for_timeout(200)
    trash = page.evaluate("() => $$('id_photo_clean').getValue()")

    new_image = base64.b64encode(png("blue")).decode()
    page.evaluate(
        "(data) => $$('id_photo').addFile(new File([Uint8Array.from(atob(data), (c) => c.charCodeAt(0))], "
        "'new_photo.png', {type: 'image/png'}))",
        new_image,
    )
    page.wait_for_timeout(300)

    assert trash == 1
    assert page.evaluate("() => $$('id_photo_clean').getValue()") == 0
    click(page, PREFIX + "wizard_next")
    full_book.author.refresh_from_db()
    assert "new_photo" in full_book.author.photo.name, (page.requests, page.errors)


def add_file(page, view_id, name, content):
    """Chooses a text file in an uploader"""
    page.evaluate(
        "([id, name, content]) => $$(id).addFile(new File([content], name, {type: 'text/plain'}))",
        [view_id, name, content],
    )
    page.wait_for_timeout(300)


def add_image(page, view_id, color, name):
    """Chooses a png image in an uploader"""
    page.evaluate(
        "([id, data, name]) => $$(id).addFile(new File([Uint8Array.from(atob(data), (c) => c.charCodeAt(0))], "
        "name, {type: 'image/png'}))",
        [view_id, base64.b64encode(png(color)).decode(), name],
    )
    page.wait_for_timeout(300)


def press_trash(page, view_id):
    """Clicks the trash toggle of a file field"""
    page.locator(f'[view_id="{view_id}"] button').click()
    page.wait_for_timeout(300)


@pytest.fixture
def photo_book(full_book, settings, tmp_path, monkeypatch):
    """The wizard with a step on the author, whose photo is saved"""
    settings.MEDIA_ROOT = tmp_path
    monkeypatch.setattr(BookWizardView, "steps", [BookTitleStep, AuthorPhotoStep, BookSummaryStep])
    full_book.author.photo.save("saved_photo.png", ContentFile(png("red")))
    return full_book


@pytest.fixture
def covered_book(full_book, settings, tmp_path):
    """The book with a saved cover"""
    settings.MEDIA_ROOT = tmp_path
    full_book.cover.save("saved_cover.txt", ContentFile(b"saved"))
    return full_book


def test_browser_a_file_chosen_alone_is_sent_by_next(page, covered_book):
    """A done step: only a new cover chosen, Next saves it"""
    open_step(page, wizard_url(covered_book.pk) + "?_step=details")
    add_file(page, "id_cover", "chosen.txt", "chosen")

    click(page, PREFIX + "wizard_next")

    covered_book.refresh_from_db()
    assert covered_book.cover.read() == b"chosen", (page.requests, page.errors)


def test_browser_an_image_chosen_alone_is_sent_by_next(page, photo_book):
    """A done step: only a new photo chosen, Next saves it"""
    open_step(page, wizard_url(photo_book.pk) + "?_step=author")
    add_image(page, "id_photo", "blue", "chosen.png")

    click(page, PREFIX + "wizard_next")

    photo_book.author.refresh_from_db()
    assert "chosen" in photo_book.author.photo.name, (page.requests, page.errors)


def test_browser_the_trash_after_a_new_file_removes_the_file(page, covered_book):
    """A new cover chosen, then the trash: the last gesture wins, the cover is removed and the new one not saved"""
    open_step(page, wizard_url(covered_book.pk) + "?_step=details")
    add_file(page, "id_cover", "new_cover.txt", "new")
    press_trash(page, "id_cover_clean")

    files = page.evaluate("() => $$('id_cover').files.count()")
    click(page, PREFIX + "wizard_next")

    covered_book.refresh_from_db()
    assert files == 0
    assert not covered_book.cover, (page.requests, page.errors)


def test_browser_the_trash_after_a_new_image_removes_the_image(page, photo_book):
    """A new photo chosen, then the trash: the photo is removed and the new one not saved"""
    open_step(page, wizard_url(photo_book.pk) + "?_step=author")
    add_image(page, "id_photo", "blue", "new_photo.png")
    press_trash(page, "id_photo_clean")

    files = page.evaluate("() => $$('id_photo').files.count()")
    click(page, PREFIX + "wizard_next")

    photo_book.author.refresh_from_db()
    assert files == 0
    assert not photo_book.author.photo, (page.requests, page.errors)


def test_browser_the_trash_taken_back_keeps_the_new_file(page, covered_book):
    """A new cover chosen, the trash pressed and released: the new cover shown on the page is the one saved"""
    open_step(page, wizard_url(covered_book.pk) + "?_step=details")
    add_file(page, "id_cover", "chosen.txt", "chosen")
    press_trash(page, "id_cover_clean")
    press_trash(page, "id_cover_clean")

    name = page.evaluate("() => $$('block_name_id_cover').getNode().innerText")
    click(page, PREFIX + "wizard_next")

    covered_book.refresh_from_db()
    assert "chosen.txt" in name
    assert covered_book.cover.read() == b"chosen", (page.requests, page.errors)


def test_browser_the_trash_taken_back_keeps_the_new_image(page, photo_book):
    """A new photo chosen, the trash pressed and released: the new photo previewed is the one saved"""
    open_step(page, wizard_url(photo_book.pk) + "?_step=author")
    add_image(page, "id_photo", "blue", "chosen.png")
    press_trash(page, "id_photo_clean")
    press_trash(page, "id_photo_clean")

    click(page, PREFIX + "wizard_next")

    photo_book.author.refresh_from_db()
    assert "chosen" in photo_book.author.photo.name, (page.requests, page.errors)


def test_browser_the_trash_on_a_step_not_kept_marks_the_dependent_steps(page, covered_book, admin_client, monkeypatch):
    """
    Saving at the end: the details passed with Next untouched, the review sent, back to the details, trash and Next:
    the review, confirmed on the cover, is to check
    """
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["cover"]})
    run = new_run(admin_client, covered_book.pk)
    url = wizard_url(covered_book.pk, end=True)
    open_step(page, url + f"?_step=details&_run={run}")
    click(page, PREFIX + "wizard_next")
    page.evaluate("() => $$('id_rating').setValue('3')")
    click(page, PREFIX + "wizard_next")
    open_step(page, url + f"?_step=details&_run={run}")
    press_trash(page, "id_cover_clean")

    click(page, PREFIX + "wizard_next")

    assert list(admin_client.session["django_webix_wizard_to_check"].values()) == [{"review": ["details"]}]
    stopped = finish(admin_client, run, covered_book.pk)
    review = {"reviewer": "Critic A", "rating": "3", "comment": "", "_step_next": "summary", "_step_forward": "true"}
    admin_client.post(url + f"?_step=review&_run={run}", review)
    finish(admin_client, run, covered_book.pk)
    covered_book.refresh_from_db()
    assert "_step=review" in stopped["Location"]
    assert not covered_book.cover


def test_browser_a_kept_removal_stays_when_the_step_is_sent_again(page, covered_book, admin_client):
    """
    Saving at the end: trash and Next, back to the step (the cover drawn removed), the year changed and Next again:
    Finish removes the cover
    """
    run = new_run(admin_client, covered_book.pk)
    url = wizard_url(covered_book.pk, end=True) + f"?_step=details&_run={run}"
    open_step(page, url)
    press_trash(page, "id_cover_clean")
    click(page, PREFIX + "wizard_next")
    open_step(page, url)
    shown = page.evaluate("() => $$('id_cover_clean').isVisible() && $$('id_cover_clean').getValue() == 1")
    page.evaluate("() => $$('id_published_year').setValue('1999')")
    click(page, PREFIX + "wizard_next")

    finish(admin_client, run, covered_book.pk)

    covered_book.refresh_from_db()
    assert shown
    assert covered_book.published_year == 1999
    assert not covered_book.cover, (page.requests, page.errors)


def test_browser_next_after_a_combo_change_posts(page, full_book):
    """A combo changed makes Next save the step"""
    other = baker.make("app_name.Author", name="Primo Levi")
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", other.pk)
    click(page, PREFIX + "wizard_next")

    assert methods(page)[:1] == ["POST"], page.errors
    full_book.refresh_from_db()
    assert full_book.author == other


def test_browser_next_after_an_inline_row_added_posts(page, full_book):
    """A chapter added makes Next save the step"""
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    click(page, "chapters-add")
    page.evaluate("() => { $$('id_chapters-3-number').setValue('9'); $$('id_chapters-3-title').setValue('Nove'); }")
    click(page, PREFIX + "wizard_next")

    assert methods(page)[:1] == ["POST"], page.errors
    assert full_book.chapters.filter(title="Nove").exists()


def test_browser_next_after_an_inline_row_deleted_posts(page, full_book):
    """A chapter deleted makes Next save the step"""
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.evaluate("() => $$('id_chapters-0-DELETE').setValue('2')")
    click(page, PREFIX + "wizard_next")

    assert methods(page)[:1] == ["POST"], page.errors
    assert full_book.chapters.count() == 2


def test_browser_back_with_changes_saves(page, full_book):
    """Back saves the changes of the step before leaving it"""
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.locator('[view_id="id_isbn"] input').fill("777")
    click(page, PREFIX + "wizard_back")

    assert methods(page)[:1] == ["POST"], page.errors
    assert active_step(page) == "title"
    full_book.refresh_from_db()
    assert full_book.isbn == "777"


def test_browser_back_from_an_empty_step_does_not_post(page, author):
    """Back from a step not saved and not touched only loads the step before: nothing to fill"""
    book = baker.make(Book, title="Libro", author=author, isbn="1")
    open_step(page, wizard_url(book.pk) + "?_step=review")
    click(page, PREFIX + "wizard_back")

    assert methods(page) == ["GET"]
    assert active_step(page) == "details"


def test_browser_back_with_an_invalid_change_stays(page, full_book, author):
    """Back with a value the server refuses stays on the step"""
    baker.make(Book, title="Other", author=author, isbn="888")
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.locator('[view_id="id_isbn"] input').fill("888")
    click(page, PREFIX + "wizard_back")

    assert methods(page) == ["POST"]
    assert active_step(page) == "details"
    full_book.refresh_from_db()
    assert full_book.isbn != "888"


def test_browser_a_second_back_after_a_refused_change_sends_it_again(page, full_book, author):
    """The refused value is still on screen: the next Back sends it again instead of dropping it"""
    baker.make(Book, title="Other", author=author, isbn="888")
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.locator('[view_id="id_isbn"] input').fill("888")
    click(page, PREFIX + "wizard_back")
    assert page.evaluate("() => $$('id_isbn').getValue()") == "888"
    page.requests.clear()

    click(page, PREFIX + "wizard_back")

    assert methods(page)[:1] == ["POST"]
    assert active_step(page) == "details"


def test_browser_disabled_step_does_not_open(page):
    """A click on a step not reachable sends nothing"""
    open_step(page, wizard_url())
    page.locator(f'[view_id="{PREFIX}wizard-steps"] [button_id="review"]').click(force=True)
    page.wait_for_timeout(300)

    assert page.requests == []
    assert active_step(page) == "title"


def test_browser_last_step_shows_finish(page, full_book):
    """The Next button of the last step reads Finish"""
    open_step(page, wizard_url(full_book.pk) + "?_step=summary")

    assert page.evaluate(f"() => $$('{PREFIX}wizard_next').config.label") == "Finish"
    assert page.errors == []


def test_browser_finish_at_the_end_writes_the_book(page, author):
    """The whole wizard that saves at the end, from the first step to Finish"""
    open_step(page, wizard_url(end=True))
    page.locator('[view_id="id_title"] input').fill("Le cosmicomiche")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)
    click(page, PREFIX + "wizard_next")
    page.locator('[view_id="id_isbn"] input').fill("321")
    click(page, PREFIX + "wizard_next")
    page.locator('[view_id="id_reviewer"] input').fill("Critic")
    page.locator('[view_id="id_rating"] input').fill("4")
    click(page, PREFIX + "wizard_next")
    assert active_step(page) == "summary"
    assert not Book.objects.exists()

    click(page, PREFIX + "wizard_next")

    book = Book.objects.get()
    assert book.title == "Le cosmicomiche"
    assert Review.objects.get().book == book
    assert page.errors == []


@pytest.mark.parametrize("step_id", ["title", "details", "review", "summary"])
def test_browser_fits_1280(page, full_book, step_id):
    """Every step fits 1280 pixels without horizontal scroll"""
    open_step(page, wizard_url(full_book.pk) + f"?_step={step_id}")

    assert page.evaluate("() => document.documentElement.scrollWidth") <= 1280
    assert page.errors == []


def steps_bar(page):
    """Every tab of the steps bar: id, classes, text, check, place and its circle (classes, text, size, colours)"""
    return page.evaluate(
        """(bar) => Array.from(document.querySelectorAll('[view_id="' + bar + '"] .webix_item_tab')).map(
            function (tab) {
                var circle = tab.querySelector('.dw_wizard_step_number');
                var rect = tab.getBoundingClientRect();
                var step = {
                    id: tab.getAttribute('button_id'),
                    css: tab.className,
                    text: tab.textContent.trim(),
                    check: tab.querySelector('.fa-check') != null,
                    left: rect.left,
                    right: rect.right,
                    width: rect.width,
                    height: rect.height,
                    circle: null
                };
                if (circle != null) {
                    var style = getComputedStyle(circle);
                    step.circle = {
                        css: circle.className,
                        text: circle.textContent,
                        width: circle.offsetWidth,
                        height: circle.offsetHeight,
                        radius: style.borderRadius,
                        background: style.backgroundColor,
                        shadow: style.boxShadow
                    };
                }
                return step;
            }
        )""",
        PREFIX + "wizard-steps",
    )


def test_browser_steps_bar_shows_numbers_and_states(page, book, monkeypatch):
    """In the middle of the wizard: a check on the done step, the selected one highlighted, the others disabled"""
    monkeypatch.setattr(BookDetailsStep, "is_done", lambda self: False)
    open_step(page, wizard_url(book.pk) + "?_step=title")
    on_title = steps_bar(page)
    open_step(page, wizard_url(book.pk) + "?_step=details")
    steps = {step["id"]: step for step in steps_bar(page)}

    assert steps["title"]["check"] and steps["title"]["circle"]["text"] == ""
    assert "dw_wizard_step_done" in steps["title"]["circle"]["css"]
    assert steps["title"]["text"] == "Title"
    assert "webix_selected" in steps["details"]["css"] and steps["details"]["text"] == "2 Details"
    assert steps["details"]["circle"]["background"] == "rgb(52, 152, 219)"
    assert steps["details"]["circle"]["shadow"] != "none"
    for step_id, number in (("review", "3"), ("summary", "4")):
        assert "webix_disabled" in steps[step_id]["css"]
        assert steps[step_id]["circle"]["text"] == number
        assert steps[step_id]["circle"]["background"] == "rgba(0, 0, 0, 0)"
    for step in steps.values():
        assert step["circle"]["width"] == step["circle"]["height"] == 20
        assert step["circle"]["radius"] == "50%"
    # the bar is built again on every page: nothing moves
    for before, after in zip(on_title, steps.values()):
        assert (before["left"], before["width"], before["height"]) == (after["left"], after["width"], after["height"])
    assert page.evaluate(f"() => $$('{PREFIX}wizard-steps').getOption('review').tooltip") == "Step 3: Review"
    assert page.errors == []


@pytest.mark.parametrize("step_label", ["number", "name"])
def test_browser_steps_bar_step_label(page, book, monkeypatch, step_label):
    """Only the circle, or only the name with the check of the done steps"""
    monkeypatch.setattr(BookWizardView, "step_label", step_label)
    open_step(page, wizard_url(book.pk) + "?_step=details")
    steps = {step["id"]: step for step in steps_bar(page)}
    texts = [steps[step_id]["text"] for step_id in ("title", "details", "review", "summary")]

    if step_label == "number":
        assert texts == ["", "", "3", "4"]
        assert steps["title"]["check"] and steps["details"]["check"]
    else:
        assert texts == ["Title", "Details", "Review", "Summary"]
        assert all(step["circle"] is None for step in steps.values())
        assert steps["title"]["check"] and not steps["review"]["check"]
    assert page.errors == []


def test_browser_steps_bar_of_eight_steps_fits_1280(page, book, review, monkeypatch):
    """Eight steps with names of German length: every tab in the bar with the same width, no horizontal scroll"""
    steps = [BookTitleStep, BookDetailsStep, BookReviewStep]
    for index in range(4):
        steps.append(type(f"PageStep{index}", (WebixWizardTemplateStep,), {"id": f"page{index}"}))
    steps.append(BookSummaryStep)
    names = [
        "Titelangaben",
        "Detailangaben",
        "Rezensionen",
        "Pflanzenschutz",
        "Bodenanalysen",
        "Ernteschätzung",
        "Zertifizierung",
        "Zusammenfassen",
    ]
    monkeypatch.setattr(BookWizardView, "steps", steps)
    for step, name in zip(steps, names):
        monkeypatch.setattr(step, "name", name)
    open_step(page, wizard_url(book.pk) + "?_step=page0")
    tabs = steps_bar(page)

    assert [tab["id"] for tab in tabs] == ["title", "details", "review", "page0", "page1", "page2", "page3", "summary"]
    assert page.locator(".webix_tab_more_icon").count() == 0
    assert tabs[-1]["right"] <= 1280
    assert len({round(tab["width"]) for tab in tabs}) == 1
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 1280
    # no name is cut by the ellipsis of the tab
    assert page.evaluate(
        """() => Array.from(document.querySelectorAll('.webix_item_tab_text')).every(
            function (text) { return text.scrollWidth <= text.clientWidth; }
        )"""
    )
    assert page.errors == []


@pytest.fixture
def history(settings):
    """The address bar follows the pages, as WEBIX_HISTORY_ENABLE does in the projects: before the page fixture"""
    settings.WEBIX_HISTORY_ENABLE = True


def state(page):
    """Url in the state of the address bar, the one a reload loads"""
    return page.evaluate("() => new URLSearchParams(location.search).get('state')")


def fill_first_two_steps(page, author):
    """Title, author and isbn of a new book, each step sent by Next"""
    page.locator('[view_id="id_title"] input').fill("Le cosmicomiche")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)
    click(page, PREFIX + "wizard_next")
    page.locator('[view_id="id_isbn"] input').fill("321")
    click(page, PREFIX + "wizard_next")


@pytest.mark.parametrize("end", [True, False])
def test_browser_reload_after_next_reopens_the_step_on_screen(history, page, author, end):
    """After two Next the state is the step on screen with its run: a reload keeps the steps and the book"""
    open_step(page, wizard_url(end=end))
    fill_first_two_steps(page, author)
    assert active_step(page) == "review"

    # what the dashboard does on reload: it loads the state of the address bar
    open_step(page, state(page))

    assert active_step(page) == "review"
    assert Book.objects.count() == (0 if end else 1)
    assert page.errors == []


def test_browser_a_finish_stopped_by_a_step_becomes_the_state(history, page, author):
    """Finish refused by the details step: the state is the step on screen, not the summary Finish was sent from"""
    open_step(page, wizard_url(end=True))
    fill_first_two_steps(page, author)
    page.locator('[view_id="id_reviewer"] input').fill("Critic")
    page.locator('[view_id="id_rating"] input').fill("4")
    click(page, PREFIX + "wizard_next")
    baker.make(Book, title="Other", author=author, isbn="321")

    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "details"
    assert "_step=details" in state(page)
    assert Book.objects.count() == 1


def test_browser_a_user_who_cannot_save_only_navigates(page, admin_client, book, chapters, monkeypatch):
    """
    With the view permission only the step is drawn read only, its inline rows too, and Next loads the next page:
    nothing is posted to be refused
    """
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    viewer = User.objects.create_user("viewer", password="x")
    for codename in ("view_book", "view_review", "view_chapter"):
        viewer.user_permissions.add(Permission.objects.get(codename=codename))
    admin_client.force_login(viewer)
    page.evaluate("() => webix.extend($$('content_right'), webix.OverlayBox)")
    open_step(page, wizard_url(book.pk) + "?_step=title")
    assert page.locator('[view_id="id_title"] input').is_disabled()

    click(page, PREFIX + "wizard_next")

    assert methods(page) == ["GET"]
    assert active_step(page) == "details"
    assert page.evaluate("() => document.querySelectorAll('.webix_overlay').length") == 0
    assert page.locator('[view_id="id_isbn"] input').is_disabled()
    assert page.evaluate("() => $$('chapters-add') == undefined")
    # the saved chapters only, read only and without the delete icon: no empty row to fill
    assert page.evaluate("() => $$('id_chapters-0-title').isEnabled()") is False
    assert page.evaluate("() => $$('chapters-0-DELETE-icon').isVisible()") is False
    assert page.evaluate(f"() => $$('id_chapters-{len(chapters)}-title') == undefined")


def test_browser_a_refused_post_is_shown_and_frees_the_page(page, admin_client, full_book, monkeypatch):
    """A POST the server refuses (permission removed after the page opened) hides the overlay and says why"""
    page.evaluate("() => webix.extend($$('content_right'), webix.OverlayBox)")
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    admin_client.force_login(User.objects.create_user("viewer", password="x"))
    page.locator('[view_id="id_title"] input').fill("Changed")

    click(page, PREFIX + "wizard_next")

    assert [request[2] for request in page.requests] == [403]
    assert page.evaluate("() => document.querySelectorAll('.webix_overlay').length") == 0
    assert page.locator(".webix_modal_box").count() == 1


def test_browser_next_between_two_root_steps_with_inlines(page, full_book, monkeypatch):
    """Next from a step with the reviews inline to the step with the chapters: the chapters tab is selected"""
    monkeypatch.setattr(BookTitleStep, "inlines", [ReviewInline])
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    page.locator('[view_id="id_title"] input').fill("Changed title")

    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "details"
    tabbar = "$$('app_name.book-inlines-tabbar')"
    assert page.evaluate(f"() => {tabbar}.getValue()") == "chapters-group-container"
    assert page.evaluate(f"() => {tabbar}.$view.querySelectorAll('.webix_selected').length") == 1


def test_browser_a_step_template_without_the_toolbar_still_saves(page, full_book, monkeypatch):
    """A step template that replaces the toolbar_form block keeps the save of the step: the bar sends it"""
    monkeypatch.setattr(BookDetailsStep, "template_name", "wizard_step_without_toolbar.js")
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    assert page.evaluate(f"() => $$('{PREFIX}wizard_next') == undefined")
    page.locator('[view_id="id_isbn"] input').fill("777")

    page.locator(f'[view_id="{PREFIX}wizard-steps"] [button_id="review"]').click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)

    assert methods(page)[:1] == ["POST"], page.errors
    assert active_step(page) == "review"
    full_book.refresh_from_db()
    assert full_book.isbn == "777"


def test_browser_a_failed_save_frees_the_page(page, admin_client, full_book, monkeypatch):
    """Save refused by the server (permission removed after the page opened) frees the page"""
    page.evaluate("() => webix.extend($$('content_right'), webix.OverlayBox)")
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    admin_client.force_login(User.objects.create_user("viewer", password="x"))
    page.locator('[view_id="id_title"] input').fill("Changed")

    click(page, "app_name.book_save")

    assert [request[2] for request in page.requests] == [403]
    assert page.evaluate("() => document.querySelectorAll('.webix_overlay').length") == 0
    assert page.locator(".webix_modal_box").count() == 1


def test_browser_next_on_a_creation_becomes_the_state(history, page, author):
    """Next on the first step: the state is the update of the new book, a reload creates no other one"""
    open_step(page, wizard_url())
    page.locator('[view_id="id_title"] input').fill("Le cosmicomiche")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)

    click(page, PREFIX + "wizard_next")

    book = Book.objects.get()
    assert state(page) == wizard_url(book.pk) + "?_step=details"
    open_step(page, wizard_url(book.pk) + "?_step=title")
    assert page.evaluate("() => $$('id_title').getValue()") == "Le cosmicomiche"
    assert page.errors == []


def test_browser_save_becomes_the_state_of_the_list(history, page, full_book):
    """Save of a step goes to the list: the state is the list, not the step"""
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    page.locator('[view_id="id_title"] input').fill("Changed")

    click(page, "app_name.book_save")

    assert page.requests[-1][0] == "GET"
    assert state(page) == page.requests[-1][1]
    assert "_step=" not in state(page)


@pytest.mark.parametrize("end", [True, False])
def test_browser_finish_from_the_last_form_step_becomes_the_state(history, page, author, monkeypatch, end):
    """Finish sent with the changes of the last step: the state is where the wizard ends, not the step"""
    monkeypatch.setattr(BookWizardView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep])
    open_step(page, wizard_url(end=end))
    fill_first_two_steps(page, author)
    page.locator('[view_id="id_reviewer"] input').fill("Critic")
    page.locator('[view_id="id_rating"] input').fill("4")

    click(page, PREFIX + ("wizard_finish_button" if end else "wizard_next"))

    assert Review.objects.count() == 1
    assert page.requests[-1][:2] == ("GET", "/books/?full_state")
    assert state(page) == "/books/?full_state"


def test_browser_finish_from_the_summary_becomes_the_state(history, page, author):
    """Saving at the end, Finish from the summary writes the run: the state is where the wizard ends"""
    open_step(page, wizard_url(end=True))
    fill_first_two_steps(page, author)
    page.locator('[view_id="id_reviewer"] input').fill("Critic")
    page.locator('[view_id="id_rating"] input').fill("4")
    click(page, PREFIX + "wizard_next")
    assert active_step(page) == "summary"

    click(page, PREFIX + "wizard_next")

    assert Review.objects.count() == 1
    assert state(page) == "/books/?full_state"


@pytest.mark.parametrize("failure", ["related", "blocking"])
def test_browser_a_step_whose_form_is_not_drawn_only_navigates(page, book, chapters, monkeypatch, failure):
    """Objects that block the step: no form on the page, no error, moving forward only loads the next page"""
    if failure == "related":
        monkeypatch.setattr(
            Book,
            "get_failure_change_related_objects",
            staticmethod(lambda request, obj=None: [obj.author]),
            raising=False,
        )
        step_id, field, next_step = "title", "id_title", "details"
    else:
        # the blocking objects of a creation: the review of a book without one
        monkeypatch.setattr(
            WebixWizardStepViewMixin,
            "get_failure_add_blocking_objects",
            lambda self, request: [{"text": "Blocked", "url": ""}],
            raising=False,
        )
        step_id, field, next_step = "review", "id_reviewer", "summary"
    open_step(page, wizard_url(book.pk) + f"?_step={step_id}")
    assert page.evaluate(f"() => $$('{field}') == undefined")

    page.evaluate(f"() => {PREFIX}wizard_goto('{next_step}')")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)

    assert methods(page) == ["GET"]
    assert page.errors == []


@pytest.mark.parametrize("button", ["save", "finish_at_end", "finish"])
def test_browser_the_warnings_of_a_save_leave_the_state_as_it_is(
    history, page, author, full_book, monkeypatch, button
):
    """The answer with the warnings is not where the wizard goes: the state moves only after Continue anyway"""
    monkeypatch.setattr(BookWizardView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep])
    if button == "save":
        monkeypatch.setattr(BookTitleForm, "warnings_clean", lambda self: [("title", "Check")], raising=False)
        open_step(page, wizard_url(full_book.pk) + "?_step=title")
        page.locator('[view_id="id_title"] input').fill("Changed")
        button_id = "app_name.book_save"
    else:
        monkeypatch.setattr(ReviewForm, "warnings_clean", lambda self: [("reviewer", "Check")], raising=False)
        open_step(page, wizard_url(end=button == "finish_at_end"))
        fill_first_two_steps(page, author)
        page.locator('[view_id="id_reviewer"] input').fill("Critic")
        page.locator('[view_id="id_rating"] input').fill("4")
        button_id = PREFIX + ("wizard_finish_button" if button == "finish_at_end" else "wizard_next")
    before = state(page)

    click(page, button_id)

    assert page.evaluate("() => $$('popup_form_warnings_win') != undefined")
    assert state(page) == before
    page.locator('[view_id="warnings_ok"] button').click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    assert state(page) == "/books/?full_state"
    assert page.errors == []


def test_browser_a_step_template_without_the_buttons_continues_after_the_warnings(page, full_book, monkeypatch):
    """Continue anyway on a step template without the buttons of the wizard sends the step again and moves on"""
    monkeypatch.setattr(BookDetailsStep, "template_name", "wizard_step_without_toolbar.js")
    monkeypatch.setattr(BookDetailsForm, "warnings_clean", lambda self: [("isbn", "Check")], raising=False)
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.locator('[view_id="id_isbn"] input').fill("777")
    page.locator(f'[view_id="{PREFIX}wizard-steps"] [button_id="review"]').click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    assert page.evaluate("() => $$('popup_form_warnings_win') != undefined")

    page.locator('[view_id="warnings_ok"] button').click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)

    assert active_step(page) == "review"
    full_book.refresh_from_db()
    assert full_book.isbn == "777"


def test_browser_save_sends_no_next_step(page, full_book):
    """Save opens no other step: the POST has no _step_next"""
    bodies = []
    page.on("request", lambda request: bodies.append(request.post_data_buffer or b""))
    open_step(page, wizard_url(full_book.pk) + "?_step=title")
    page.locator('[view_id="id_title"] input').fill("Changed")

    click(page, "app_name.book_save")

    posted = [body for body in bodies if b'name="title"' in body]
    assert methods(page)[:1] == ["POST"]
    assert len(posted) == 1
    assert b'name="_step_next"' not in posted[0]


def reach_summary_at_end(page, author):
    """A new book kept step by step up to the summary"""
    open_step(page, wizard_url(end=True))
    fill_first_two_steps(page, author)
    page.locator('[view_id="id_reviewer"] input').fill("Critic")
    page.locator('[view_id="id_rating"] input').fill("4")
    click(page, PREFIX + "wizard_next")
    assert active_step(page) == "summary"


def test_browser_a_refused_finish_from_the_summary_leaves_the_state(history, page, admin_client, author, monkeypatch):
    """Finish refused by the server (403): the state stays on the summary, not where the wizard ends"""
    reach_summary_at_end(page, author)
    page.requests.clear()
    before = state(page)
    monkeypatch.setattr(BookWizardAtEndView, "check_permissions", True)
    admin_client.force_login(User.objects.create_user("viewer", password="x"))

    click(page, PREFIX + "wizard_next")

    assert [request[2] for request in page.requests] == [403]
    assert state(page) == before
    assert not Book.objects.exists()


def test_browser_finish_from_a_summary_with_a_notice_replaces_the_state(history, page, author):
    """The summary opened with a notice, Finish stopped by a step: the state is that step, no entry is added"""
    reach_summary_at_end(page, author)
    open_step(page, state(page) + "&_notice=unavailable")
    length = page.evaluate("() => history.length")
    baker.make(Book, title="Other", author=author, isbn="321")

    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "details"
    assert "_step=details" in state(page)
    assert "_notice" not in state(page)
    assert page.evaluate("() => history.length") == length


def text_left(page, node_js):
    """Left of the text of a node, rounded to the pixel"""
    return page.evaluate(
        f"""() => {{
            var range = document.createRange();
            range.selectNodeContents({node_js});
            return Math.round(range.getBoundingClientRect().left);
        }}"""
    )


def right(page, node_js):
    """Right edge of a node, rounded to the pixel"""
    return page.evaluate(f"() => Math.round(({node_js}).getBoundingClientRect().right)")


def test_browser_the_summary_has_the_margins_of_a_form(page, full_book):
    """Labels of the summary where the labels of a form start, tables and buttons where its inputs end"""
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    label_left = text_left(page, "$$('id_isbn').$view.querySelector('label')")
    input_right = right(page, "$$('id_isbn').getInputNode()")
    open_step(page, wizard_url(full_book.pk) + "?_step=summary")

    summary_label = "Array.from(document.querySelectorAll('.webix_template')).filter(n => n.textContent == 'Isbn')[0]"
    assert text_left(page, summary_label) == label_left
    assert right(page, "document.querySelector('.webix_scrollview button')") == input_right
    # the border of a table is its edge, an input has the 2px of its box around it
    assert right(page, "document.querySelector('.webix_dtable')") == input_right + 2


# ########## Buttons, skipped steps and Finish ##########


def test_browser_back_and_next_are_on_the_right_before_save(page, full_book):
    """Back, Next and Save in this order at the bottom right, Save the last one"""
    open_step(page, wizard_url(full_book.pk) + "?_step=details")

    lefts = page.evaluate(
        f"""() => ['{PREFIX}wizard_back', '{PREFIX}wizard_next', 'app_name.book_save'].map(
            id => $$(id).$view.getBoundingClientRect().left)"""
    )
    assert lefts == sorted(lefts)
    assert lefts[0] > 640
    assert page.locator('[view_id="app_name.book_save_continue"]').count() == 0


def test_browser_a_step_skipped_by_the_page_is_passed_over_by_next(page, author, monkeypatch):
    """A field of the title skips the details with wizard_skip(): Next opens the review, the bar marks the details"""
    monkeypatch.setattr(BookDetailsStep, "skippable", True)
    open_step(page, wizard_url(end=True))
    page.locator('[view_id="id_title"] input').fill("Le cosmicomiche")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)
    page.evaluate(f"() => {PREFIX}wizard_skip('details', true)")

    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "review"
    assert page.locator(".dw_wizard_step_skipped").count() == 1
    assert page.evaluate(f"() => $$('{PREFIX}wizard_back').config.click.toString()").count("'title'") == 1
    assert page.errors == []


def test_browser_the_skip_button_moves_on_without_sending_the_step(page, full_book, monkeypatch):
    """Skip of the review sends only the skip: the review is not written and the summary opens"""
    monkeypatch.setattr(BookReviewStep, "skippable", True)
    open_step(page, wizard_url(full_book.pk) + "?_step=review")
    page.locator('[view_id="id_comment"] textarea, [view_id="id_comment"] input').first.fill("Not sent")

    click(page, PREFIX + "wizard_skip")

    assert active_step(page) == "summary"
    assert Review.objects.get().comment != "Not sent"
    assert "Step skipped" in page.locator("body").inner_text()
    assert page.errors == []


def test_browser_finish_saving_each_step_runs_post_finish_valid(page, full_book, monkeypatch):
    """Finish from the summary goes through the server: post_finish_valid runs, the list opens"""
    seen = []
    monkeypatch.setattr(BookWizardView, "post_finish_valid", lambda self, forms: seen.append(forms))
    open_step(page, wizard_url(full_book.pk) + "?_step=summary")

    click(page, PREFIX + "wizard_next")

    assert seen == [{}]
    assert methods(page)[:1] == ["POST"]
    assert page.errors == []


def test_browser_next_from_a_skipped_step_opened_from_the_bar(page, full_book, monkeypatch):
    """The review skipped by the page and opened from the bar: Next moves on without sending it"""
    monkeypatch.setattr(BookReviewStep, "skippable", True)
    monkeypatch.setattr(BookReviewStep, "skip_button", False)
    Review.objects.all().delete()
    open_step(page, wizard_url(full_book.pk) + "?_step=details")
    page.evaluate(f"() => {PREFIX}wizard_skip('review', true)")
    page.evaluate(f"() => {PREFIX}wizard_goto('summary', true)")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    open_step(page, wizard_url(full_book.pk) + "?_step=review")

    click(page, PREFIX + "wizard_next")

    assert active_step(page) == "summary"
    assert methods(page) == ["GET"]
    assert page.errors == []


class BookChaptersForm(WebixModelForm):
    """A step made only of the chapters: the form of the book has no field"""

    class Meta:
        model = Book
        fields = []


def test_browser_a_step_with_only_inlines_is_drawn(page, full_book, monkeypatch):
    """The form of the step without fields: the chapters are drawn and Next moves on"""
    monkeypatch.setattr(BookDetailsStep, "form_class", BookChaptersForm)
    open_step(page, wizard_url(full_book.pk) + "?_step=details")

    assert page.errors == []
    assert page.evaluate("() => $$('id_chapters-0-title') != undefined")
    click(page, PREFIX + "wizard_next")
    assert active_step(page) == "review"
