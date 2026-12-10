"""Layout of the create and update pages in a browser: where the messages open, where the labels start, how wide the
stacked panels are.

The pages run in Chromium as in tests/test_wizard_browser.py, with the same page served by the test client. The tests
need playwright and Webix: without them they are skipped.
"""

import pytest
from django.urls import reverse
from tests.app_name.forms import ChapterInline, ChapterStackedTabularInline, ParagraphSortableInline, ReviewInline
from tests.app_name.views import BookCreateView, BookDetailsStep, BookUpdateWithInlinesView
from tests.test_inline_nested_browser import screenshot
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard import wizard_url
from tests.test_wizard_browser import click, open_step, page  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db(transaction=True)


def box(page, node_js):  # noqa: F811
    """Top, bottom, left and right of a node"""
    return page.evaluate(
        f"() => {{ var b = ({node_js}).getBoundingClientRect(); return [b.top, b.bottom, b.left, b.right]; }}"
    )


def text_left(page, node_js):  # noqa: F811
    """Left of the text of a node, rounded to the pixel"""
    return page.evaluate(
        f"""() => {{
            var range = document.createRange();
            range.selectNodeContents({node_js});
            return Math.round(range.getBoundingClientRect().left);
        }}"""
    )


def test_the_errors_of_the_server_cover_no_command(page, book, author, monkeypatch):  # noqa: F811
    """A save refused by the server: its message opens between the title bar and the buttons of the form"""
    monkeypatch.setattr(BookCreateView, "url_pattern_create", "app_name:book.create", raising=False)
    open_step(page, reverse("app_name:book.create"))
    page.locator('[view_id="id_title"] input').fill("Another")
    page.evaluate("(pk) => $$('id_author').setValue(String(pk))", author.pk)
    page.locator('[view_id="id_isbn"] input').fill(book.isbn)

    click(page, "app_name.book_save")

    assert page.locator(".webix_message").count() == 1
    message = box(page, "document.querySelector('.webix_message')")
    title_bar = box(page, "$$('main_toolbar_navigation').$view")
    buttons = box(page, "$$('main_toolbar_form').$view")
    assert message[0] >= title_bar[1]
    assert message[1] <= buttons[0]


def test_the_label_of_a_file_field_starts_with_the_other_labels(page):  # noqa: F811
    """Cover is a block with its own label: it starts where the label of an input starts"""
    open_step(page, reverse("app_name:book.create"))

    title = text_left(page, "$$('id_title').$view.querySelector('label')")
    cover = text_left(page, "$$('block_label_id_cover').$view.querySelector('.webix_template')")

    assert cover == title


@pytest.fixture
def menu_page(page):  # noqa: F811
    """The page laid out as base_site.html of the admin: the menu on the left, the content in a scrollview"""
    page.evaluate(
        """() => {
            $$('content_right').destructor();
            webix.ui({type: 'space', cols: [
                {id: 'content_left', width: 180, template: ''},
                {view: 'scrollview', id: 'content_right_vertical', scroll: 'y', body: {rows: [
                    {margin: 5, id: 'content_right', type: 'space', rows: []}
                ]}}
            ]});
        }"""
    )
    return page


@pytest.mark.parametrize("stacked", ["simple", "nested_a", "nested_d", "wizard"])
def test_a_stacked_inline_takes_the_whole_width(menu_page, book, review, chapters, monkeypatch, stacked):
    """
    The panels of a stacked inline with the default layout are as wide as the content: the delete icon does not
    narrow them, nor the page around them
    """
    if stacked == "simple":
        monkeypatch.setattr(BookUpdateWithInlinesView, "inlines", [ReviewInline])
        url, panel = reverse("app_name:book.update_inlines", kwargs={"pk": book.pk}), "reviews-0-inline"
    elif stacked == "wizard":
        monkeypatch.setattr(BookDetailsStep, "inlines", [ChapterStackedTabularInline])
        url, panel = wizard_url(book.pk) + "?_step=details", "chapters-0-inline"
    else:
        url, panel = reverse(f"app_name:book.{stacked}_update", kwargs={"pk": book.pk}), "chapters-0-inline"
    open_step(menu_page, url)

    # what is left of the window by the menu, the margins and the scrollbar
    room, content, panel_width, empty_width = menu_page.evaluate(
        """(panel) => [window.innerWidth - $$('content_left').$width - 30 - webix.env.scrollSize,
            $$('content_right').$width, $$(panel).$width,
            $$(panel.replace(/-0-inline$/, '-empty_form')).$getSize(0, 0)[1]]""",
        panel,
    )
    assert content >= room
    assert panel_width > room - 60
    assert empty_width > room


def test_the_delete_icon_of_a_stacked_row_stays_on_the_right(menu_page, book, review, monkeypatch):
    """The icon keeps its width at the end of its line, and still marks the row deleted"""
    monkeypatch.setattr(BookUpdateWithInlinesView, "inlines", [ReviewInline])
    open_step(menu_page, reverse("app_name:book.update_inlines", kwargs={"pk": book.pk}))

    icon = box(menu_page, "$$('reviews-0-DELETE-icon').$view")
    body = box(menu_page, "$$('reviews-0-inline-body').$view")
    assert icon[3] - icon[2] == 28
    assert body[3] - icon[3] < 20

    menu_page.evaluate("() => $$('reviews-0-DELETE-icon').callEvent('onItemClick', [])")
    assert menu_page.evaluate("() => $$('id_reviews-0-DELETE').getValue()") == "2"


def test_a_stacked_row_has_no_handle_nor_panel_button(menu_page, book, review, monkeypatch):
    """
    sortable_field and panel_fields act on tabular rows: a stacked row keeps its fields, with no drag handle and no
    panel button narrowing it
    """

    class ReviewSortableInline(ReviewInline):
        """Reviews with the settings of the tabular rows"""

        sortable_field = "rating"
        panel_fields = ["comment"]

    monkeypatch.setattr(BookUpdateWithInlinesView, "inlines", [ReviewSortableInline])
    open_step(menu_page, reverse("app_name:book.update_inlines", kwargs={"pk": book.pk}))
    screenshot(menu_page, "stacked_settings_of_tabular")

    assert menu_page.evaluate("() => $$('reviews-0-row-handle') == undefined")
    assert menu_page.evaluate("() => $$('reviews-0-row-panel-toggle') == undefined")
    assert menu_page.evaluate("() => $$('id_reviews-0-rating').isVisible()")
    assert menu_page.evaluate("() => $$('id_reviews-0-comment').isVisible()")
    room = menu_page.evaluate("() => window.innerWidth - $$('content_left').$width - 30 - webix.env.scrollSize")
    assert menu_page.evaluate("() => $$('reviews-0-inline').$width") > room - 60
    assert menu_page.errors == []


def tab_count(page, container_id):  # noqa: F811
    """Number in the badge of the tab of an inline, as the user reads it"""
    return page.evaluate(
        """(id) => $$('app_name.book-inlines-tabbar').$view
            .querySelector('[button_id="' + id + '"] .webix_badge').textContent""",
        container_id,
    )


@pytest.mark.parametrize("where", ["page", "wizard"])
def test_the_tab_of_an_inline_counts_its_rows(page, book, chapters, review, where):  # noqa: F811
    """The badge of the tab follows the rows: a row added and filled counts, a row in the trash does not"""
    if where == "wizard":
        open_step(page, wizard_url(book.pk) + "?_step=details")
    else:
        open_step(page, reverse("app_name:book.update_inlines", kwargs={"pk": book.pk}))
    screenshot(page, f"tab_count_{where}_before")
    assert tab_count(page, "chapters-group-container") == "3"

    number = int(page.evaluate("() => $$('id_chapters-TOTAL_FORMS').getValue()"))
    click(page, "chapters-add")
    page.evaluate(f"() => $$('id_chapters-{number}-number').setValue('9')")
    page.evaluate(f"() => $$('id_chapters-{number}-title').setValue('Nove')")
    assert tab_count(page, "chapters-group-container") == "4"
    page.evaluate("() => $$('chapters-0-DELETE-icon').callEvent('onItemClick', [])")
    assert tab_count(page, "chapters-group-container") == "3"
    if where == "page":
        page.evaluate("() => $$('reviews-0-DELETE-icon').callEvent('onItemClick', [])")
        assert tab_count(page, "reviews-group-container") == "0"
    screenshot(page, f"tab_count_{where}_after")
    assert page.errors == []


def column_headers(page, prefix):  # noqa: F811
    """Headings of the tabular header of an inline that the user sees"""
    return page.evaluate(
        """(prefix) => $$(prefix + '-form').getParentView().queryView({view: 'datatable'}, 'all')
            .filter((table) => table.isVisible() && table.$height > 0)
            .map((table) => table.config.columns.map((column) => column.header[0].text))""",
        prefix,
    )


def test_a_tabular_inline_without_rows_shows_its_headings_after_add(page, book, monkeypatch):  # noqa: F811
    """No chapter and no extra row: after Add the new row has its headings on top"""

    class ChapterWithoutExtraInline(ChapterInline):
        """Chapters with no empty row to start with"""

        factory_kwargs = {"extra": 0}

    monkeypatch.setattr(BookUpdateWithInlinesView, "inlines", [ChapterWithoutExtraInline])
    open_step(page, reverse("app_name:book.update_inlines", kwargs={"pk": book.pk}))
    screenshot(page, "tabular_empty_before")
    click(page, "chapters-add")
    screenshot(page, "tabular_empty_after")

    headers = column_headers(page, "chapters")
    assert len(headers) == 1
    assert "<strong>Title</strong>" in headers[0]
    assert page.errors == []


def test_the_paragraphs_of_a_new_chapter_show_their_headings_after_add(page, book, monkeypatch):  # noqa: F811
    """A: a chapter added, its paragraphs without extra rows: after Add the paragraph has its headings on top"""
    monkeypatch.setattr(ChapterStackedTabularInline, "inlines", [ParagraphSortableInline])
    open_step(page, reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}))
    number = int(page.evaluate("() => $$('id_chapters-TOTAL_FORMS').getValue()"))
    click(page, "chapters-add")
    click(page, f"chapters-{number}-paragraphs-add")

    headers = column_headers(page, f"chapters-{number}-paragraphs")
    assert len(headers) == 1
    assert "<strong>Title</strong>" in headers[0]
    assert page.errors == []


def test_the_rows_of_a_tabular_inline_of_the_package_are_marked(page, book, chapters):  # noqa: F811
    """Every row of a real tabular inline, the one added with Add included, sits in the marked container"""
    open_step(page, reverse("app_name:book.update_inlines", kwargs={"pk": book.pk}))
    click(page, "chapters-add")

    marked = page.evaluate(
        """() => {
            var total = Number($$('id_chapters-TOTAL_FORMS').getValue());
            var rows = [];
            for (var n = 0; n < total; n++) {
                var view = $$('chapters-' + n + '-inline');
                var found = false;
                for (var parent = view; parent; parent = parent.getParentView())
                    found = found || !!parent.config.dw_tabular;
                rows.push(found);
            }
            return rows;
        }"""
    )
    assert len(marked) >= 2
    assert all(marked)
