"""Inlines inside the rows of an inline in a browser: the chapters of a book with their paragraphs.

A: chapters in panels, paragraphs in rows inside the panel. B: chapters in rows, paragraphs in rows in a window.
C: chapters in rows, paragraphs in panels in a window. D: chapters in panels, paragraphs in panels inside the panel.

The real page of the package runs in Chromium with the Django test client behind it, as in
tests/test_wizard_browser.py: the rows are drawn, added, deleted, validated and saved as a user does. Without
playwright and Webix the tests are skipped. DJANGO_WEBIX_TEST_SCREENS, when set, is the folder where the pages are
saved at 1280x720.
"""

import os
from pathlib import Path

import pytest
from django.urls import reverse
from tests.app_name.forms import (
    ChapterStackedTabularInline,
    ChapterTabularTabularInline,
    ParagraphSortableInline,
    ParagraphTabularInline,
)
from tests.app_name.models import Chapter, Paragraph
from tests.app_name.views import BookNestedUpdateView
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard_browser import click, open_step, page  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db(transaction=True)

SCREENS = os.environ.get("DJANGO_WEBIX_TEST_SCREENS", "")
FORM = "app_name.book"


@pytest.fixture(autouse=True)
def save_on_the_same_page(monkeypatch):
    """The views of the combinations have no routes of their own: Save sends the form to the page and opens it again"""
    monkeypatch.setattr(BookNestedUpdateView, "get_url_update", lambda view, obj=None: view.request.path)
    monkeypatch.setattr(BookNestedUpdateView, "get_success_url", lambda view, next_step=None: view.request.path)


@pytest.fixture
def library(book):
    """The book with three chapters and their paragraphs, as in the mockups"""
    book.chapters.all().delete()
    chapters = [
        ("Introduzione", [("Premessa", 40), ("Scopo del libro", 25)]),
        ("Metodo", [("Campionamento", 60), ("Analisi", 45), ("Limiti", 20)]),
        ("Risultati", [("Annata 2025", 80), ("Annata 2026", 75), ("Confronto", 50)]),
    ]
    for number, (title, paragraphs) in enumerate(chapters, start=1):
        chapter = Chapter.objects.create(book=book, number=number, title=title)
        for paragraph_title, lines in paragraphs:
            Paragraph.objects.create(chapter=chapter, title=paragraph_title, lines=lines)
    return book


@pytest.fixture
def posted(page):  # noqa: F811
    """Bodies of the POST requests of the page"""
    bodies = []
    page.on("request", lambda request: bodies.append(request.post_data or "") if request.method == "POST" else None)
    return bodies


def update_url(combination, book):
    """Update page of the book with the inlines of the combination"""
    return reverse(f"app_name:book.nested_{combination}_update", kwargs={"pk": book.pk})


def value(page, view_id):  # noqa: F811
    """Value of a Webix view, None when it does not exist"""
    return page.evaluate("(id) => $$(id) ? $$(id).getValue() : null", view_id)


def set_value(page, view_id, new_value):  # noqa: F811
    """Sets the value of a Webix input as the user does: the change event runs"""
    page.evaluate("([id, value]) => $$(id).setValue(value)", [view_id, new_value])


def visible(page, view_id):  # noqa: F811
    """True when a Webix view exists and is visible"""
    return page.evaluate("(id) => $$(id) != undefined && $$(id).isVisible()", view_id)


def collapsed(page, view_id):  # noqa: F811
    """True when an accordion item is closed: Webix calls its fields visible all the same"""
    return page.evaluate("(id) => $$(id).config.collapsed", view_id)


def screenshot(page, name):  # noqa: F811
    """Saves the page at 1280x720 in the folder of the screenshots"""
    if SCREENS:
        Path(SCREENS).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(SCREENS) / f"{name}.png"))


def save(page):  # noqa: F811
    """Save of the toolbar"""
    click(page, f"{FORM}_save")


def add_chapter(page, title):  # noqa: F811
    """Adds a chapter with the Add button of the chapters, after the extra rows, fills it and returns its index"""
    number = int(value(page, "id_chapters-TOTAL_FORMS"))
    click(page, "chapters-add")
    set_value(page, f"id_chapters-{number}-number", str(number + 1))
    set_value(page, f"id_chapters-{number}-title", title)
    return number


def open_paragraphs(page, combination, number):  # noqa: F811
    """B and C: opens the window of the paragraphs of a chapter with the button of its row"""
    if combination in ("b", "c"):
        click(page, f"chapters-{number}-row-nested-button")


def close_paragraphs(page, number):  # noqa: F811
    """Closes the window of the paragraphs of a chapter with the icon of its title bar"""
    page.locator(f'[view_id="chapters-{number}-row-nested-window"] .webix_win_head button').click()


def fill_paragraph(page, prefix, title, lines):  # noqa: F811
    """Fills a paragraph row"""
    set_value(page, f"id_{prefix}-title", title)
    set_value(page, f"id_{prefix}-lines", str(lines))


def trash(page, prefix):  # noqa: F811
    """Clicks the trash of a row, also in a closed panel or window, and returns the value of its delete box"""
    page.evaluate("(prefix) => $$(prefix + '-DELETE-icon').callEvent('onItemClick', [])", prefix)
    return value(page, f"id_{prefix}-DELETE")


@pytest.mark.parametrize("combination", ["a", "b", "c", "d"])
def test_pages_are_drawn(page, library, combination):  # noqa: F811
    """Every combination is drawn without errors, with the paragraphs of every chapter"""
    open_step(page, update_url(combination, library))

    assert page.errors == []
    assert value(page, "id_chapters-1-paragraphs-2-title") == "Limiti"
    assert value(page, "id_chapters-2-paragraphs-0-title") == "Annata 2025"
    screenshot(page, combination)


@pytest.mark.parametrize("combination", ["a", "d"])
def test_inline_position_draws_the_paragraphs_in_the_panel(page, library, combination):  # noqa: F811
    """A and D: one chapter open at a time, the number of the paragraphs in the header of the chapter"""
    open_step(page, update_url(combination, library))

    assert page.evaluate("() => $$('chapters-form').config.multi") is False
    assert not collapsed(page, "chapters-0-inline")
    assert collapsed(page, "chapters-1-inline")
    header = page.evaluate("() => $$('chapters-1-inline').$view.querySelector('.dw_nested_count').textContent")
    assert header == "3 Paragraphs"


def test_d_second_level_has_its_own_class(page, library):  # noqa: F811
    """D: the panels of the paragraphs are indented with lighter headers"""
    open_step(page, update_url("d", library))

    css = "(id) => $$(id).$view.classList.contains('dw_nested_stacked')"
    assert page.evaluate(css, "chapters-0-paragraphs-0-inline")
    assert not page.evaluate(css, "chapters-0-inline")
    assert page.evaluate("() => $$('chapters-0-paragraphs-form').config.multi") is False


@pytest.mark.parametrize("combination", ["b", "c"])
def test_window_position_opens_the_paragraphs_in_a_window(page, library, combination):  # noqa: F811
    """B and C: a button of the chapter row opens the hidden window with its paragraphs"""
    open_step(page, update_url(combination, library))

    button = page.evaluate("() => $$('chapters-1-row-nested-button').getValue()")
    assert button.endswith("3 Paragraphs")
    assert not visible(page, "chapters-1-row-nested-window")

    click(page, "chapters-1-row-nested-button")

    assert visible(page, "chapters-1-row-nested-window")
    assert visible(page, "id_chapters-1-paragraphs-0-title")
    assert page.errors == []
    screenshot(page, f"{combination}_finestra")


@pytest.mark.parametrize("combination", ["a", "b", "c", "d"])
def test_chapter_added_with_its_paragraphs_is_saved(page, library, posted, combination):  # noqa: F811
    """A chapter added in the page, with a paragraph filled and one added, reaches the database with both"""
    open_step(page, update_url(combination, library))
    number = add_chapter(page, "Conclusioni")
    prefix = f"chapters-{number}-paragraphs"
    open_paragraphs(page, combination, number)
    fill_paragraph(page, f"{prefix}-0", "Sintesi", 12)
    total = int(value(page, f"id_{prefix}-TOTAL_FORMS"))
    click(page, f"{prefix}-add")
    fill_paragraph(page, f"{prefix}-{total}", "Prospettive", 8)
    if combination in ("b", "c"):
        close_paragraphs(page, number)
        assert not visible(page, f"chapters-{number}-row-nested-window")
        assert value(page, f"chapters-{number}-row-nested-button").endswith("2 Paragraphs")

    save(page)

    assert page.errors == []
    assert f'name="{prefix}-0-title"' in posted[-1]
    assert f'name="{prefix}-{total}-title"' in posted[-1]
    chapter = library.chapters.get(title="Conclusioni")
    assert sorted(chapter.paragraphs.values_list("title", flat=True)) == ["Prospettive", "Sintesi"]
    assert library.chapters.get(title="Metodo").paragraphs.count() == 3


@pytest.mark.parametrize("combination", ["a", "b"])
def test_paragraph_added_to_a_saved_chapter_is_saved(page, library, combination):  # noqa: F811
    """A paragraph added with Add of a chapter drawn by the server is saved in that chapter"""
    open_step(page, update_url(combination, library))
    total = int(value(page, "id_chapters-0-paragraphs-TOTAL_FORMS"))

    open_paragraphs(page, combination, 0)
    click(page, "chapters-0-paragraphs-add")
    fill_paragraph(page, f"chapters-0-paragraphs-{total}", "Ringraziamenti", 5)
    if combination == "b":
        close_paragraphs(page, 0)
    save(page)

    assert page.errors == []
    assert "Ringraziamenti" in Chapter.objects.get(title="Introduzione").paragraphs.values_list("title", flat=True)


@pytest.mark.parametrize("combination", ["a", "b"])
def test_paragraph_deleted_with_its_trash(page, library, combination):  # noqa: F811
    """The trash of a paragraph marks it and the save deletes it"""
    open_step(page, update_url(combination, library))

    open_paragraphs(page, combination, 0)
    click(page, "chapters-0-paragraphs-0-DELETE-icon")
    assert value(page, "id_chapters-0-paragraphs-0-DELETE") == "2"
    if combination == "b":
        close_paragraphs(page, 0)
        assert value(page, "chapters-0-row-nested-button").endswith("1 Paragraphs")
    else:
        header = "() => $$('chapters-0-inline').$view.querySelector('.dw_nested_count').textContent"
        assert page.evaluate(header) == "1 Paragraphs"
    save(page)

    assert page.errors == []
    assert list(Chapter.objects.get(title="Introduzione").paragraphs.values_list("title", flat=True)) == [
        "Scopo del libro"
    ]


def test_client_error_on_a_paragraph_opens_its_panel(page, library, posted):  # noqa: F811
    """A: an empty paragraph title in a closed chapter stops the save and opens that chapter"""
    open_step(page, update_url("a", library))
    set_value(page, "id_chapters-1-paragraphs-0-title", "")

    save(page)

    assert posted == []
    assert not collapsed(page, "chapters-1-inline")
    assert page.evaluate("() => $$('chapters-1-paragraphs-form').getFormView().config.id") == FORM


def test_client_error_on_a_paragraph_opens_its_window(page, library, posted):  # noqa: F811
    """B: an empty paragraph title in a closed window stops the save and opens that window"""
    open_step(page, update_url("b", library))
    set_value(page, "id_chapters-1-paragraphs-0-title", "")

    save(page)

    assert posted == []
    assert visible(page, "chapters-1-row-nested-window")
    assert page.evaluate(
        "() => $$('chapters-1-row-nested-form').elements['chapters-1-paragraphs-0-title'].config.invalid"
    )


@pytest.mark.parametrize("combination", ["a", "b"])
def test_paragraph_of_a_deleted_chapter_does_not_stop_the_save(page, library, posted, combination):  # noqa: F811
    """An emptied paragraph title in a chapter marked for deletion: the save goes, no window opens, the chapter goes"""
    open_step(page, update_url(combination, library))
    set_value(page, "id_chapters-1-paragraphs-0-title", "")

    assert trash(page, "chapters-1") == "2"
    save(page)

    assert len(posted) == 1
    assert not visible(page, "chapters-1-row-nested-window")
    assert not Chapter.objects.filter(title="Metodo").exists()
    assert page.errors == []


@pytest.mark.parametrize("combination", ["a", "b"])
def test_paragraph_of_a_restored_chapter_stops_the_save_again(page, library, posted, combination):  # noqa: F811
    """The chapter deleted and taken back: its emptied paragraph stops the save as before"""
    open_step(page, update_url(combination, library))
    set_value(page, "id_chapters-1-paragraphs-0-title", "")

    trash(page, "chapters-1")
    assert trash(page, "chapters-1") == ""
    save(page)

    assert posted == []
    if combination == "b":
        assert visible(page, "chapters-1-row-nested-window")
    else:
        assert not collapsed(page, "chapters-1-inline")


@pytest.mark.parametrize("combination", ["a", "b"])
def test_deleted_paragraph_of_a_restored_chapter_stays_without_rules(page, library, posted, combination):  # noqa: F811
    """A paragraph deleted by itself keeps its rules off when its chapter is deleted and taken back"""
    open_step(page, update_url(combination, library))
    set_value(page, "id_chapters-1-paragraphs-0-title", "")

    trash(page, "chapters-1-paragraphs-0")
    trash(page, "chapters-1")
    trash(page, "chapters-1")
    save(page)

    assert len(posted) == 1
    assert list(Chapter.objects.get(title="Metodo").paragraphs.values_list("title", flat=True)) == [
        "Analisi",
        "Limiti",
    ]


@pytest.fixture
def sortable_paragraphs(monkeypatch):
    """A and B: the paragraphs are dragged into place and shown two at a time"""
    monkeypatch.setattr(ChapterStackedTabularInline, "inlines", [ParagraphSortableInline])
    monkeypatch.setattr(ChapterTabularTabularInline, "inlines", [ParagraphSortableInline])


def show_paragraphs(page, combination, number):  # noqa: F811
    """Opens the panel or the window of the paragraphs of a chapter"""
    if combination == "a":
        page.evaluate("(id) => $$(id).expand()", f"chapters-{number}-inline")
        page.wait_for_timeout(300)
    open_paragraphs(page, combination, number)


def draggable(page, row_prefix):  # noqa: F811
    """True when the handle of a row is wired for dragging"""
    return page.evaluate(
        "(id) => $$(id) != undefined && $$(id).$view.webix_drag != undefined", f"{row_prefix}-row-handle"
    )


def pager(page, prefix):  # noqa: F811
    """Text of the pager of an inline"""
    return page.evaluate("(id) => $$(id).$view.textContent.trim()", f"{prefix}-pager-label")


def add_sortable_paragraph(page, prefix, title):  # noqa: F811
    """Adds a paragraph with Add, fills its title and returns its index"""
    total = int(value(page, f"id_{prefix}-TOTAL_FORMS"))
    click(page, f"{prefix}-add")
    set_value(page, f"id_{prefix}-{total}-title", title)
    return total


@pytest.mark.parametrize("combination", ["a", "b"])
def test_sortable_paragraph_added_to_a_chapter(page, library, posted, sortable_paragraphs, combination):  # noqa: F811
    """Add of a nested inline does what Add of the first level does: the new row takes the last position and page"""
    open_step(page, update_url(combination, library))
    prefix = "chapters-1-paragraphs"
    show_paragraphs(page, combination, 1)
    assert "1 - 2 " in pager(page, prefix)
    number = add_sortable_paragraph(page, prefix, "Bibliografia")

    assert value(page, f"id_{prefix}-{number}-lines") == str((number + 1) * 10)
    assert draggable(page, f"{prefix}-{number}")
    assert visible(page, f"{prefix}-{number}-inline")
    assert f"{number} - {number + 1} " in pager(page, prefix)
    if combination == "b":
        close_paragraphs(page, 1)
    save(page)

    assert len(posted) == 1
    assert "Bibliografia" in Chapter.objects.get(title="Metodo").paragraphs.values_list("title", flat=True)
    assert page.errors == []


@pytest.mark.parametrize("combination", ["a", "b"])
def test_sortable_paragraphs_of_a_new_chapter(page, library, posted, sortable_paragraphs, combination):  # noqa: F811
    """The paragraphs of a chapter added in the page are dragged and paged as those drawn by the server"""
    open_step(page, update_url(combination, library))
    number = add_chapter(page, "Appendice")
    prefix = f"chapters-{number}-paragraphs"
    show_paragraphs(page, combination, number)
    numbers = [add_sortable_paragraph(page, prefix, title) for title in ("Figure", "Tabelle", "Glossario")]

    assert [value(page, f"id_{prefix}-{index}-lines") for index in numbers] == ["10", "20", "30"]
    assert all(draggable(page, f"{prefix}-{index}") for index in numbers)
    assert "3 - 3 " in pager(page, prefix)
    assert not visible(page, f"{prefix}-0-inline")
    page.locator(f'[view_id="{prefix}-pager"] button').first.click()
    assert visible(page, f"{prefix}-0-inline")
    assert not visible(page, f"{prefix}-2-inline")
    if combination == "b":
        close_paragraphs(page, number)
    save(page)

    assert len(posted) == 1
    assert sorted(Chapter.objects.get(title="Appendice").paragraphs.values_list("title", flat=True)) == [
        "Figure",
        "Glossario",
        "Tabelle",
    ]
    assert page.errors == []


class ParagraphSortableExtraInline(ParagraphTabularInline):
    """Paragraphs dragged into place by their lines, with two empty rows to start with"""

    sortable_field = "lines"
    factory_kwargs = {"extra": 2}


def test_sortable_rows_leave_the_extra_rows_empty(page, library, posted, monkeypatch):  # noqa: F811
    """
    B with chapters and paragraphs dragged into place and empty extra rows: Add numbers only the rows with data and
    the row added, the extra rows left empty are not required and the save goes through
    """
    monkeypatch.setattr(ChapterTabularTabularInline, "sortable_field", "number")
    monkeypatch.setattr(ChapterTabularTabularInline, "inlines", [ParagraphSortableExtraInline])
    open_step(page, update_url("b", library))
    first_extra_chapter = int(value(page, "id_chapters-INITIAL_FORMS"))
    number = int(value(page, "id_chapters-TOTAL_FORMS"))
    click(page, "chapters-add")
    set_value(page, f"id_chapters-{number}-title", "Appendice")
    open_paragraphs(page, "b", 0)
    first_extra_paragraph = int(value(page, "id_chapters-0-paragraphs-INITIAL_FORMS"))
    total = int(value(page, "id_chapters-0-paragraphs-TOTAL_FORMS"))
    click(page, "chapters-0-paragraphs-add")
    set_value(page, f"id_chapters-0-paragraphs-{total}-title", "Ringraziamenti")
    close_paragraphs(page, 0)

    assert value(page, f"id_chapters-{first_extra_chapter}-number") == ""
    assert value(page, f"id_chapters-{number}-number") == str((first_extra_chapter + 1) * 10)
    assert value(page, f"id_chapters-0-paragraphs-{first_extra_paragraph}-lines") == ""
    assert value(page, f"id_chapters-0-paragraphs-{total}-lines") == str((first_extra_paragraph + 1) * 10)
    save(page)

    assert len(posted) == 1
    assert page.errors == []
    assert library.chapters.filter(title="Appendice").exists()
    assert "Ringraziamenti" in Chapter.objects.get(title="Introduzione").paragraphs.values_list("title", flat=True)


def test_an_extra_row_filled_takes_a_position(page, library, posted, monkeypatch):  # noqa: F811
    """An extra row filled without Add takes the position after the rows with data, the empty ones stay empty"""
    monkeypatch.setattr(ChapterTabularTabularInline, "sortable_field", "number")
    open_step(page, update_url("b", library))
    first_extra = int(value(page, "id_chapters-INITIAL_FORMS"))
    set_value(page, f"id_chapters-{first_extra + 1}-title", "Appendice")

    assert value(page, f"id_chapters-{first_extra + 1}-number") == str((first_extra + 1) * 10)
    assert value(page, f"id_chapters-{first_extra}-number") == ""
    save(page)

    assert len(posted) == 1
    assert page.errors == []
    assert library.chapters.get(title="Appendice").number == (first_extra + 1) * 10


@pytest.fixture
def admin_page(page):  # noqa: F811
    """The page laid out as base_site.html of the admin: menu on the left, scrollbars of webix over the content"""
    page.set_viewport_size({"width": 1280, "height": 1025})
    page.evaluate(
        """() => {
            $$('content_right').destructor();
            if (webix.CustomScroll.init()) {
                webix.CustomScroll.trackBar = true;
            }
            webix.ui({type: 'space', cols: [
                {id: 'content_left', width: 180, template: ''},
                {view: 'scrollview', id: 'content_right_vertical', scroll: 'y', body: {rows: [
                    {margin: 5, id: 'content_right', type: 'space', rows: []}
                ]}}
            ]});
        }"""
    )
    return page


def test_a_paragraph_added_leaves_the_trashes_uncovered(admin_page, library):  # noqa: F811
    """
    A in the admin: the chapters grow past their box with a paragraph added, and the scrollbar that appears stays
    beside the trashes of the paragraphs
    """
    open_step(admin_page, update_url("a", library))
    screenshot(admin_page, "a_admin_before")
    click(admin_page, "chapters-0-paragraphs-add")
    admin_page.mouse.move(1200, 600)
    admin_page.wait_for_timeout(300)
    screenshot(admin_page, "a_admin_after")

    covered = admin_page.evaluate(
        """() => {
            var bars = Array.from(document.querySelectorAll('.webix_c_scroll_y')).filter((bar) => bar.offsetHeight);
            return $$('chapters-0-paragraphs-form').queryView((view) => /-DELETE-icon$/.test(view.config.id), 'all')
                .filter((icon) => bars.some((bar) => {
                    var b = bar.getBoundingClientRect(), i = icon.$view.getBoundingClientRect();
                    return b.left < i.right && b.right > i.left && b.top < i.bottom && b.bottom > i.top;
                })).map((icon) => icon.config.id);
        }"""
    )
    assert covered == []
    assert admin_page.errors == []


@pytest.mark.parametrize("combination", ["a", "d"])
def test_the_add_buttons_name_their_rows(page, library, combination):  # noqa: F811
    """A and D: Add of the paragraphs and Add of the chapters say what they add"""
    open_step(page, update_url(combination, library))

    chapters, paragraphs = page.evaluate(
        "() => [$$('chapters-add').config.label, $$('chapters-0-paragraphs-add').config.label]"
    )
    assert chapters.endswith(" chapter")
    assert paragraphs.endswith(" paragraph")
    assert page.evaluate("() => $$('chapters-0-paragraphs-add').$view.querySelector('button').scrollWidth") <= (
        page.evaluate("() => $$('chapters-0-paragraphs-add').$view.querySelector('button').clientWidth")
    )


def server_error(page, library, combination):  # noqa: F811
    """Saves a number the client accepts and the server refuses, on a paragraph of the second chapter"""
    open_step(page, update_url(combination, library))
    set_value(page, "id_chapters-1-paragraphs-0-lines", "-5")
    save(page)
    assert page.errors == []
    assert library.chapters.get(title="Metodo").paragraphs.get(title="Campionamento").lines == 60
    assert page.evaluate("() => $$('id_chapters-1-paragraphs-0-lines').config.invalid")


def test_server_error_on_a_paragraph_opens_its_panel(page, library, posted):  # noqa: F811
    """A: the page comes back from the server with the chapter of the refused paragraph open"""
    server_error(page, library, "a")

    assert len(posted) == 1
    assert not collapsed(page, "chapters-1-inline")


def test_server_error_on_a_paragraph_opens_its_window(page, library, posted):  # noqa: F811
    """B: the page comes back from the server with the window of the refused paragraph open"""
    server_error(page, library, "b")

    assert len(posted) == 1
    assert visible(page, "chapters-1-row-nested-window")


def marked(page, prefix):  # noqa: F811
    """True when a row is drawn as marked for deletion, as its trash draws it"""
    return page.evaluate("(id) => $$(id).getNode().className.indexOf('deleted-inline') !== -1", f"{prefix}-inline")


@pytest.mark.parametrize("combination", ["a", "b"])
def test_rows_marked_for_deletion_stay_marked_after_a_server_error(page, library, posted, combination):  # noqa: F811
    """The page refused by the server draws the rows marked for deletion as marked, and the trash takes them back"""
    open_step(page, update_url(combination, library))
    trash(page, "chapters-0")
    trash(page, "chapters-2-paragraphs-0")
    set_value(page, "id_chapters-1-paragraphs-0-lines", "-5")
    save(page)

    assert len(posted) == 1
    assert page.errors == []
    assert Chapter.objects.filter(title="Introduzione").exists()
    assert value(page, "id_chapters-0-DELETE") == "2"
    assert value(page, "id_chapters-2-paragraphs-0-DELETE") == "2"
    assert marked(page, "chapters-0")
    assert marked(page, "chapters-2-paragraphs-0")
    assert not marked(page, "chapters-1")

    assert trash(page, "chapters-0") == ""
    assert not marked(page, "chapters-0")


WINDOW_SIZE = """(prefix) => {
  var form = $$(prefix + '-form');
  return {window: $$(prefix + '-window').$height, form: form.$height,
          rows: form.$view.querySelector('.webix_scroll_cont').offsetHeight};
}"""


@pytest.mark.parametrize("combination", ["b", "c"])
def test_window_fits_its_rows(page, library, combination):  # noqa: F811
    """B and C: the window is as high as its rows, grows with Add and past most of the browser scrolls inside"""
    open_step(page, update_url(combination, library))
    click(page, "chapters-1-row-nested-button")
    size = page.evaluate(WINDOW_SIZE, "chapters-1-row-nested")

    assert size["window"] < 470
    assert size["rows"] <= size["form"] <= size["rows"] + 20

    click(page, "chapters-1-paragraphs-add")
    grown = page.evaluate(WINDOW_SIZE, "chapters-1-row-nested")

    assert grown["window"] > size["window"]
    assert grown["rows"] <= grown["form"]

    for _ in range(12):
        click(page, "chapters-1-paragraphs-add")
    capped = page.evaluate(WINDOW_SIZE, "chapters-1-row-nested")

    assert capped["window"] == round(720 * 0.8)
    assert capped["rows"] > capped["form"]
    assert page.errors == []
    screenshot(page, f"{combination}_finestra_adattata")


def test_no_window_is_left_by_a_new_load(page, library):  # noqa: F811
    """The windows of the rows go away with the form: a new load has one window per row, another page none"""
    open_step(page, update_url("b", library))
    open_step(page, update_url("b", library))

    assert page.locator('[view_id="chapters-0-row-nested-window"]').count() == 1

    open_step(page, reverse("app_name:book.update_inlines", kwargs={"pk": library.pk}))

    assert page.locator('[view_id="chapters-0-row-nested-window"]').count() == 0
    assert page.evaluate("() => Object.keys(dw_nested).length") == 0
    assert page.errors == []


@pytest.mark.parametrize("combination", ["a", "b"])
def test_trashed_paragraph_of_the_empty_extra_chapter_is_no_error(page, library, posted, combination):  # noqa: F811
    """The empty extra chapter drawn by the server, with its paragraph trashed: the save goes through"""
    open_step(page, update_url(combination, library))
    extra = int(value(page, "id_chapters-INITIAL_FORMS"))
    assert value(page, f"id_chapters-{extra}-title") == ""
    open_paragraphs(page, combination, extra)
    trash(page, f"chapters-{extra}-paragraphs-0")
    if combination == "b":
        page.evaluate("(p) => dw_nested_window_hide(p)", f"chapters-{extra}-row-nested")
    set_value(page, "id_chapters-0-title", "Introduzione rivista")
    save(page)

    assert page.errors == []
    assert Chapter.objects.filter(title="Introduzione rivista").exists()
