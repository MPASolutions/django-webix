"""Steps with nested inlines: the chapters of the details step, each with its paragraphs.

The paragraphs are a formset of every chapter row, bound to the same data: saving at the end they are kept in the
session with the chapters and written by Finish after them, saving at every step Next writes them with their chapter.
The summary shows them under their chapter.
"""

import shutil
import subprocess

import pytest
from django.core.exceptions import ValidationError
from django.db.models.signals import post_save
from django_webix.views import WebixCreateView
from tests.app_name.forms import (
    ChapterInline,
    ChapterStackedTabularInline,
    ChapterTabularTabularInline,
    ParagraphSortableInline,
)
from tests.app_name.models import Book, Chapter, Paragraph, Review
from tests.app_name.views import BookDetailsStep, BookReviewStep
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard import chapters_data, keep_title, run_of, wizard_url
from tests.test_wizard_browser import open_step, page  # noqa: F401 (fixture)
from tests.test_wizard_depends import to_check
from tests.test_wizard_finish import finish, keep_review, post_step

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def nested(monkeypatch):
    """The chapters of the details step have their paragraphs"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [ChapterStackedTabularInline])


@pytest.fixture
def chapter(book):
    """A saved chapter of the book with one paragraph"""
    chapter = Chapter.objects.create(book=book, number=1, title="Uno")
    Paragraph.objects.create(chapter=chapter, title="Primo", lines=10)
    return chapter


@pytest.fixture
def saved(monkeypatch):
    """Records saved by the request, by model: post_save of books, chapters and paragraphs"""
    records = []

    def receiver(sender, instance, **kwargs):
        """Every saved record"""
        records.append(instance)

    for model in (Book, Chapter, Paragraph):
        post_save.connect(receiver, sender=model, dispatch_uid=f"test_wizard_nested_{model.__name__}")
    yield records
    for model in (Book, Chapter, Paragraph):
        post_save.disconnect(sender=model, dispatch_uid=f"test_wizard_nested_{model.__name__}")


def details_data(chapters=(), **values):
    """
    Data of the details step: every chapter is a row with its paragraphs in "paragraphs", a row with an id is saved
    """
    rows = []
    for chapter in chapters:
        rows.append({key: value for key, value in chapter.items() if key != "paragraphs"})
    data = {"isbn": "555", "published_year": "1959"}
    data.update(chapters_data(rows, initial=len([row for row in rows if "id" in row])))
    for index, chapter in enumerate(chapters):
        paragraphs = chapter.get("paragraphs", [])
        prefix = f"chapters-{index}-paragraphs"
        data.update(
            {
                f"{prefix}-TOTAL_FORMS": str(len(paragraphs)),
                f"{prefix}-INITIAL_FORMS": str(len([row for row in paragraphs if "id" in row])),
                f"{prefix}-MIN_NUM_FORMS": "0",
                f"{prefix}-MAX_NUM_FORMS": "1000",
            }
        )
        for paragraph_index, paragraph in enumerate(paragraphs):
            for key, value in paragraph.items():
                data[f"{prefix}-{paragraph_index}-{key}"] = value
    data.update(values)
    return data


NEW_CHAPTER = {
    "number": "1",
    "title": "Uno",
    "paragraphs": [{"title": "Primo", "lines": "10"}, {"title": "Secondo", "lines": "20"}],
}


def saved_chapter(chapter, **paragraph):
    """Row of a saved chapter with its saved paragraph, with the values given"""
    row = {"id": str(chapter.pk), "book": str(chapter.book_id), "number": "1", "title": "Uno"}
    first = chapter.paragraphs.get()
    row["paragraphs"] = [{"id": str(first.pk), "chapter": str(chapter.pk), "title": "Primo", "lines": "10"}]
    row["paragraphs"][0].update(paragraph)
    return row


def keep_details(client, run, chapters=(NEW_CHAPTER,)):
    """Keeps the details step of a run with its chapters and paragraphs"""
    return post_step(client, run, "details", details_data(chapters, _step_next="review"))


def kept_run(client, author):
    """A run saving at the end with every step kept: a new book with a chapter of two paragraphs"""
    run = run_of(keep_title(client, author))
    keep_details(client, run)
    keep_review(client, run)
    return run


def send_details(client, book, chapters):
    """Next on the details step of the wizard that saves at every step"""
    data = details_data(chapters, isbn=book.isbn, published_year=str(book.published_year))
    data.update({"_step_next": "review", "_step_forward": "true"})
    return client.post(wizard_url(book.pk) + "?_step=details", data)


# ########## Save at the end ##########


def test_finish_writes_the_chapters_and_their_paragraphs(admin_client, author):
    """The paragraphs kept with their chapter are written by Finish, linked to it"""
    run = kept_run(admin_client, author)
    assert not Paragraph.objects.exists()

    response = finish(admin_client, run)

    assert response.status_code == 302
    chapter = Chapter.objects.get(book=Book.objects.get())
    assert list(chapter.paragraphs.order_by("lines").values_list("title", "lines")) == [("Primo", 10), ("Secondo", 20)]


def test_a_kept_step_shows_its_paragraphs_again(admin_client, author):
    """The details step opened again draws the kept paragraphs in the rows of their chapter"""
    run = kept_run(admin_client, author)

    response = admin_client.get(wizard_url(end=True) + f"?_step=details&_run={run}")

    paragraphs = response.context["inlines"][0].forms[0].nested[0]
    assert [form["title"].value() for form in paragraphs.forms] == ["Primo", "Secondo"]
    assert not Paragraph.objects.exists()


def test_next_refuses_an_invalid_paragraph(admin_client, author):
    """A paragraph without its lines: the step is not kept and shows the error of the paragraph"""
    run = run_of(keep_title(admin_client, author))
    chapter = dict(NEW_CHAPTER, paragraphs=[{"title": "Primo", "lines": ""}])

    response = keep_details(admin_client, run, chapters=[chapter])

    assert response.status_code == 200
    assert "chapters-0-paragraphs-0-lines" in response.content.decode()
    assert "details" not in list(admin_client.session["django_webix_wizard"].values())[0]


def test_an_invalid_paragraph_stops_finish_and_opens_its_step(admin_client, author, monkeypatch):
    """A kept paragraph no longer valid at Finish: nothing is written and the details step opens with its error"""
    run = kept_run(admin_client, author)

    def refuse(paragraph):
        """The paragraph is no longer accepted"""
        raise ValidationError("Paragraph refused")

    monkeypatch.setattr(Paragraph, "clean", refuse)
    response = finish(admin_client, run)
    content = response.content.decode()

    assert response.status_code == 200
    assert "value: 'details'" in content
    assert "Paragraph refused" in content
    assert not Book.objects.exists()
    assert not Paragraph.objects.exists()
    assert "details" in list(admin_client.session["django_webix_wizard"].values())[0]


def test_a_rolled_back_finish_leaves_the_paragraphs_to_create_again(admin_client, author, monkeypatch, saved):
    """
    An error after the paragraphs are written rolls them back: no row in the database and their records without a pk,
    so the page of the step does not point to rows that do not exist
    """
    run = kept_run(admin_client, author)
    validate_unique_together = WebixCreateView.validate_unique_together

    def refuse_review(self, form=None, inlines=None, exclude=None, **kwargs):
        """The review, written after the book, breaks a constraint"""
        if self.model is Review:
            raise ValidationError("Review already written for this book")
        return validate_unique_together(self, form=form, inlines=inlines, exclude=exclude, **kwargs)

    monkeypatch.setattr(WebixCreateView, "validate_unique_together", refuse_review)
    response = finish(admin_client, run)

    assert "Review already written for this book" in response.content.decode()
    assert not Book.objects.exists()
    assert not Paragraph.objects.exists()
    paragraphs = [record for record in saved if isinstance(record, Paragraph)]
    assert len(paragraphs) == 2
    assert [paragraph.pk for paragraph in paragraphs] == [None, None]
    assert all(paragraph._state.adding for paragraph in paragraphs)


def test_a_paragraph_changed_marks_the_step_that_depends_on_the_chapters(admin_client, author, monkeypatch):
    """The prefix of the chapters counts the changes of their paragraphs too"""
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["chapters"]})
    run = kept_run(admin_client, author)
    changed = dict(NEW_CHAPTER, paragraphs=[{"title": "Primo", "lines": "11"}, {"title": "Secondo", "lines": "20"}])

    keep_details(admin_client, run, chapters=[changed])

    assert to_check(admin_client, wizard_url(end=True) + f"?_step=review&_run={run}") == ["review"]


# ########## Save at every step ##########


def test_next_saves_the_chapters_and_their_paragraphs(admin_client, book):
    """Next writes a new chapter and its paragraphs"""
    response = send_details(admin_client, book, [NEW_CHAPTER])

    assert response.status_code == 302
    chapter = book.chapters.get()
    assert list(chapter.paragraphs.order_by("lines").values_list("title", flat=True)) == ["Primo", "Secondo"]


def test_a_step_changed_only_in_a_paragraph_is_saved(admin_client, book, chapter):
    """Book and chapter as they are, one paragraph changed: the step is written"""
    response = send_details(admin_client, book, [saved_chapter(chapter, title="Primo rivisto")])

    assert response.status_code == 302
    assert chapter.paragraphs.get().title == "Primo rivisto"


def test_a_step_not_changed_with_its_paragraphs_writes_nothing(admin_client, book, chapter, saved):
    """Book, chapter and paragraph as they are: Next validates and writes nothing"""
    response = send_details(admin_client, book, [saved_chapter(chapter)])

    assert response.status_code == 302
    assert saved == []


def test_a_readonly_step_locks_the_paragraphs(admin_client, book, chapter, monkeypatch):
    """The paragraphs of a read only step have no Add, no empty rows, no change and no delete"""
    normal = admin_client.get(wizard_url(book.pk) + "?_step=details").context["inlines"][0].forms[0].nested[0]
    monkeypatch.setattr(BookDetailsStep, "is_readonly", lambda self: True)

    response = admin_client.get(wizard_url(book.pk) + "?_step=details")

    paragraphs = response.context["inlines"][0].forms[0].nested[0]
    assert normal.has_add_permission is not False
    assert len(normal.forms) > 1
    assert paragraphs.has_add_permission is False
    assert paragraphs.has_change_permission is False
    assert paragraphs.has_delete_permission is False
    assert len(paragraphs.forms) == 1


# ########## Summary ##########


def summary_chapters(response):
    """Table of the chapters in the section of the details step"""
    for section in response.context["summary"]:
        if section["id"] == "details":
            return section["tables"][0]
    return None


def test_summary_shows_the_saved_paragraphs_under_their_chapter(admin_client, book, chapter, review):
    """Saving at every step: a table of paragraphs in the row of its chapter, with the saved paragraphs"""
    response = admin_client.get(wizard_url(book.pk) + "?_step=summary")
    chapters = summary_chapters(response)
    content = response.content.decode()

    assert chapters["rows"][0]["values"] == ["1", "Uno"]
    assert chapters["rows"][0]["label"] == str(chapter)
    paragraphs = chapters["rows"][0]["tables"][0]
    assert [column["name"] for column in paragraphs["columns"]] == ["title", "lines"]
    assert paragraphs["rows"][0]["values"] == ["Primo", "10"]
    assert paragraphs["rows"][0]["tables"] == []
    assert "Primo" in content
    assert content.count("c0: '") == 2  # one chapter, one paragraph


def test_summary_shows_the_paragraphs_to_save_under_their_chapter(admin_client, author):
    """Saving at the end: the kept paragraphs, without the empty rows and the deleted ones"""
    run = run_of(keep_title(admin_client, author))
    chapter = dict(
        NEW_CHAPTER,
        paragraphs=[
            {"title": "Primo", "lines": "10"},
            {"title": "Cancellato", "lines": "5", "DELETE": "on"},
            {"title": "", "lines": ""},
        ],
    )
    keep_details(admin_client, run, chapters=[chapter])
    keep_review(admin_client, run)

    response = admin_client.get(wizard_url(end=True) + f"?_step=summary&_run={run}")
    paragraphs = summary_chapters(response)["rows"][0]["tables"][0]

    assert [row["values"] for row in paragraphs["rows"]] == [["Primo", "10"]]
    assert "Cancellato" not in response.content.decode()


def test_summary_without_nested_inlines_does_not_read_the_rows_as_text(
    admin_client, book, chapter, review, monkeypatch
):
    """
    Chapters without paragraphs: the summary shows only their values and never calls __str__, which can read a relation
    not assigned yet and costs a query per row on many models
    """
    calls = []

    def strict_str(record):
        """A __str__ that fails, as one reading a relation filled only by save()"""
        calls.append(record.pk)
        raise Chapter.DoesNotExist("relation not assigned yet")

    monkeypatch.setattr(BookDetailsStep, "inlines", [ChapterInline])
    monkeypatch.setattr(Chapter, "__str__", strict_str)
    response = admin_client.get(wizard_url(book.pk) + "?_step=summary")

    assert response.status_code == 200
    assert calls == []
    assert summary_chapters(response)["rows"][0]["values"] == ["1", "Uno"]


def test_summary_leaves_out_the_ordering_field(admin_client, book, chapter, review, monkeypatch):
    """The field of sortable_field is the drag handle on the page: the summary shows no column of it, at both levels"""

    class SortableChapterInline(ChapterTabularTabularInline):
        """Chapters in rows dragged into place by their number, paragraphs by their lines"""

        sortable_field = "number"
        inlines = [ParagraphSortableInline]

    monkeypatch.setattr(BookDetailsStep, "inlines", [SortableChapterInline])
    chapters = summary_chapters(admin_client.get(wizard_url(book.pk) + "?_step=summary"))

    assert [column["name"] for column in chapters["columns"]] == ["title"]
    assert chapters["rows"][0]["values"] == ["Uno"]
    paragraphs = chapters["rows"][0]["tables"][0]
    assert [column["name"] for column in paragraphs["columns"]] == ["title"]
    assert paragraphs["rows"][0]["values"] == ["Primo"]


def test_summary_keeps_the_ordering_field_of_stacked_rows(admin_client, book, chapter, review, monkeypatch):
    """A stacked row has no drag handle: its ordering field is a field the user writes, and the summary shows it"""

    class StackedSortableChapterInline(ChapterStackedTabularInline):
        """Chapters in panels with an ordering field"""

        sortable_field = "number"

    monkeypatch.setattr(BookDetailsStep, "inlines", [StackedSortableChapterInline])
    chapters = summary_chapters(admin_client.get(wizard_url(book.pk) + "?_step=summary"))

    assert [column["name"] for column in chapters["columns"]] == ["number", "title"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_summary_with_paragraphs_compiles(admin_client, book, chapter, review, tmp_path):
    """The JavaScript of the summary with a table of paragraphs is valid for node"""
    content = admin_client.get(wizard_url(book.pk) + "?_step=summary").content.decode()
    path = tmp_path / "summary.js"
    path.write_text(content)

    result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)

    assert "Paragraphs (Ch. 1: Uno)" in content
    assert result.returncode == 0, result.stderr


@pytest.mark.django_db(transaction=True)
def test_browser_summary_draws_the_paragraphs_under_the_chapters(page, book, chapter, review):  # noqa: F811
    """The table of the paragraphs is drawn with its row after the table of the chapters, within 1280 pixels"""
    open_step(page, wizard_url(book.pk) + "?_step=summary")

    rows = page.evaluate(
        '() => $$("content_right").queryView({view: "datatable"}, "all").map((table) => table.count())'
    )
    assert rows == [1, 1]
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 1280
    assert page.errors == []
