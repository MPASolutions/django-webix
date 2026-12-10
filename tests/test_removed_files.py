"""A saved file the user removes with its trash toggle (<field>_clean).

The removal is a change of the step even when it is the only one, in a row and in a nested row too; it never empties a
disabled field, never creates an empty new row and never throws away a new file sent with it. The same rules hold for
the generic views and for the wizard, saving at every step and at the end.
"""

import pytest
from django import forms
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django_webix.forms import WebixModelForm
from tests.app_name.forms import AttachmentInline, ChapterParagraphFilesInline
from tests.app_name.models import Attachment, Book, Chapter, Paragraph
from tests.app_name.views import (
    BookDetailsStep,
    BookReviewStep,
    BookSummaryStep,
    BookTitleStep,
    BookWizardAtEndView,
    BookWizardView,
)
from tests.test_wizard import chapters_data, wizard_url
from tests.test_wizard_finish import finish, new_run

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("english")]


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    """Uploaded files in a folder of the test"""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


class DetailsCoverForm(WebixModelForm):
    """The details with the cover"""

    class Meta:
        model = Book
        fields = ["isbn", "published_year", "cover"]


class DisabledCoverForm(DetailsCoverForm):
    """The details with the cover shown and not changeable"""

    def __init__(self, *args, **kwargs):
        """The cover is disabled"""
        super().__init__(*args, **kwargs)
        self.fields["cover"].disabled = True


def management(prefix, total, initial):
    """Management form of an inline"""
    return {
        f"{prefix}-TOTAL_FORMS": str(total),
        f"{prefix}-INITIAL_FORMS": str(initial),
        f"{prefix}-MIN_NUM_FORMS": "0",
        f"{prefix}-MAX_NUM_FORMS": "1000",
    }


def details_data(book, **values):
    """Data of the details step, unchanged but for the values given"""
    data = {"isbn": book.isbn, "published_year": str(book.published_year)}
    data.update(values)
    return data


def next_details(client, book, data, run=None):
    """Next on the details step, saving at every step or, with a run, at the end"""
    data = dict(data, _step_next="review", _step_forward="true")
    if run is None:
        return client.post(wizard_url(book.pk) + "?_step=details", data)
    return client.post(wizard_url(book.pk, end=True) + f"?_step=details&_run={run}", data)


@pytest.fixture
def covered_book(book):
    """The book with a saved cover"""
    book.cover.save("saved_cover.txt", ContentFile(b"saved"))
    return book


@pytest.fixture
def paragraph(book):
    """A chapter of the book with a paragraph whose attachment is saved"""
    chapter = Chapter.objects.create(book=book, number=1, title="Uno")
    paragraph = Paragraph.objects.create(chapter=chapter, title="P", lines=3)
    paragraph.attachment.save("saved_attachment.txt", ContentFile(b"saved"))
    return paragraph


def nested_data(book, paragraph, **values):
    """Details with the chapter and its paragraph, unchanged but for the values of the paragraph given"""
    chapter = paragraph.chapter
    data = details_data(book)
    data.update(chapters_data([{"id": chapter.pk, "book": book.pk, "number": "1", "title": "Uno"}], initial=1))
    prefix = "chapters-0-paragraphs"
    data.update(management(prefix, 1, 1))
    row = {"id": paragraph.pk, "chapter": chapter.pk, "title": "P", "lines": "3"}
    row.update(values)
    for key, value in row.items():
        data[f"{prefix}-0-{key}"] = value
    return data


# ########## Nested rows ##########


def test_next_writes_the_removal_of_a_file_of_a_nested_row(admin_client, book, paragraph, monkeypatch):
    """The removal of the attachment of a paragraph is the only change: Next writes it"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [ChapterParagraphFilesInline])

    response = next_details(admin_client, book, nested_data(book, paragraph, attachment_clean="1"))

    paragraph.refresh_from_db()
    assert response.status_code == 302
    assert not paragraph.attachment


def test_finish_writes_the_removal_of_a_file_of_a_nested_row(admin_client, book, paragraph, monkeypatch):
    """The kept removal of the attachment of a paragraph is the only change: Finish writes it"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [ChapterParagraphFilesInline])
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookSummaryStep])
    run = new_run(admin_client, book.pk)
    next_details(admin_client, book, nested_data(book, paragraph, attachment_clean="1"), run)

    response = finish(admin_client, run, book.pk)

    paragraph.refresh_from_db()
    assert "_step=" not in response["Location"]
    assert not paragraph.attachment


def test_a_nested_row_without_changes_is_not_written(admin_client, book, paragraph, monkeypatch):
    """The same data without the trash changes nothing"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [ChapterParagraphFilesInline])

    next_details(admin_client, book, nested_data(book, paragraph))

    paragraph.refresh_from_db()
    assert paragraph.attachment


# ########## New rows with a default file ##########


def attachment_data(book, **values):
    """Details with one new attachment row left empty, but for the values given"""
    data = details_data(book)
    data.update(management("attachments", 1, 0))
    data["attachments-0-label"] = ""
    for key, value in values.items():
        data[f"attachments-0-{key}"] = value
    return data


@pytest.mark.parametrize("other_change", [False, True])
def test_the_trash_of_a_default_file_does_not_create_an_empty_row(admin_client, book, monkeypatch, other_change):
    """A new row left empty, with only the trash of its default file pressed, is not created"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [AttachmentInline])
    data = attachment_data(book, file_clean="1")
    if other_change:
        data["published_year"] = "1999"

    next_details(admin_client, book, data)

    assert not Attachment.objects.exists()


def test_the_trash_of_a_default_file_empties_a_new_row_filled(admin_client, book, monkeypatch):
    """A new row filled, with the trash of its default file pressed, is created without the default file"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [AttachmentInline])

    next_details(admin_client, book, attachment_data(book, label="L", file_clean="1"))

    assert not Attachment.objects.get().file


# ########## Disabled file fields ##########


@pytest.mark.parametrize("other_change", [False, True])
def test_a_disabled_file_field_is_never_emptied(admin_client, covered_book, monkeypatch, other_change):
    """The page draws the trash of a disabled cover disabled: a POST that sends it anyway changes nothing"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", DisabledCoverForm)
    data = details_data(covered_book, cover_clean="1")
    if other_change:
        data["published_year"] = "1999"

    next_details(admin_client, covered_book, data)

    covered_book.refresh_from_db()
    assert covered_book.cover


# ########## A file removed and replaced together ##########


def new_cover():
    """The file that replaces the cover"""
    return SimpleUploadedFile("new_cover.txt", b"new", content_type="text/plain")


def test_next_keeps_the_new_file_sent_with_the_trash(admin_client, covered_book, monkeypatch):
    """Trash pressed, then a new cover chosen: the new cover is saved"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", DetailsCoverForm)

    next_details(admin_client, covered_book, details_data(covered_book, cover_clean="1", cover=new_cover()))

    covered_book.refresh_from_db()
    assert covered_book.cover.read() == b"new"


def test_finish_keeps_the_new_file_sent_with_the_trash(admin_client, covered_book, monkeypatch):
    """The same kept by the run: Finish saves the new cover"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", DetailsCoverForm)
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookSummaryStep])
    run = new_run(admin_client, covered_book.pk)
    data = details_data(covered_book, cover_clean="1", cover=new_cover())
    next_details(admin_client, covered_book, data, run)

    response = finish(admin_client, run, covered_book.pk)

    covered_book.refresh_from_db()
    assert "_step=" not in response["Location"]
    assert covered_book.cover.read() == b"new"


def test_the_update_view_keeps_the_new_file_sent_with_the_trash(admin_client, covered_book):
    """The generic update view: the new cover is saved"""
    data = details_data(covered_book, title=covered_book.title, author=covered_book.author_id)
    data.update({"cover_clean": "1", "cover": new_cover()})

    admin_client.post(reverse("app_name:book.update", kwargs={"pk": covered_book.pk}), data)

    covered_book.refresh_from_db()
    assert covered_book.cover.read() == b"new"


def test_the_update_view_still_removes_a_file(admin_client, covered_book):
    """The generic update view: the trash alone removes the cover"""
    data = details_data(covered_book, title=covered_book.title, author=covered_book.author_id, cover_clean="1")

    admin_client.post(reverse("app_name:book.update", kwargs={"pk": covered_book.pk}), data)

    covered_book.refresh_from_db()
    assert not covered_book.cover


# ########## Saving at the end ##########


def keep_details(client, book, run, **values):
    """Next on the details step of the run, saving at the end"""
    data = details_data(book, _step_next="summary")
    data.update(values)
    return client.post(wizard_url(book.pk, end=True) + f"?_step=details&_run={run}", data)


@pytest.fixture
def cover_steps(monkeypatch):
    """The wizard saving at the end with the details on the cover"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", DetailsCoverForm)
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookSummaryStep])


def test_a_kept_step_with_a_forged_trash_on_a_disabled_file_shows_the_file(
    admin_client, covered_book, cover_steps, monkeypatch
):
    """The trash of a disabled cover changes nothing: the kept step still draws the cover, Finish keeps it"""
    monkeypatch.setattr(BookDetailsStep, "form_class", DisabledCoverForm)
    run = new_run(admin_client, covered_book.pk)
    keep_details(admin_client, covered_book, run, cover_clean="1", published_year="1999")

    page = admin_client.get(wizard_url(covered_book.pk, end=True) + f"?_step=details&_run={run}")
    finish(admin_client, run, covered_book.pk)

    covered_book.refresh_from_db()
    assert "saved_cover.txt" in page.content.decode()
    assert covered_book.cover.read() == b"saved"


def test_a_forged_trash_on_a_disabled_file_does_not_mark_the_dependent_steps(
    admin_client, covered_book, cover_steps, monkeypatch
):
    """Nothing can change on a disabled cover: the review that depends on it is not to check"""
    monkeypatch.setattr(BookDetailsStep, "form_class", DisabledCoverForm)
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["cover"]})
    monkeypatch.setattr(
        BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    )
    run = new_run(admin_client, covered_book.pk)
    keep_details(admin_client, covered_book, run, _step_next="review")
    review = {"reviewer": "R", "rating": "3", "comment": "", "_step_next": "summary"}
    admin_client.post(wizard_url(covered_book.pk, end=True) + f"?_step=review&_run={run}", review)

    keep_details(admin_client, covered_book, run, cover_clean="1")

    assert admin_client.session.get("django_webix_wizard_to_check", {}) == {}


def test_a_kept_removal_sent_again_does_not_mark_the_dependent_steps(
    admin_client, covered_book, cover_steps, monkeypatch
):
    """The kept step is drawn with its trash on: Next sends the removal again, only the year changed"""
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["cover"]})
    monkeypatch.setattr(
        BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    )
    run = new_run(admin_client, covered_book.pk)
    review = {"reviewer": "R", "rating": "3", "comment": "", "_step_next": "summary"}
    keep_details(admin_client, covered_book, run, cover_clean="1", _step_next="review")
    admin_client.post(wizard_url(covered_book.pk, end=True) + f"?_step=review&_run={run}", review)

    keep_details(admin_client, covered_book, run, cover_clean="1", published_year="1999")

    assert admin_client.session.get("django_webix_wizard_to_check", {}) == {}


# ########## A page drawn again after an error ##########


def find(node, wanted):
    """The element with the id wanted inside the Webix configuration of a form"""
    if isinstance(node, dict):
        if node.get("id") == wanted:
            return node
        node = list(node.values())
    if isinstance(node, (list, tuple)):
        for value in node:
            found = find(value, wanted)
            if found is not None:
                return found
    return None


@pytest.mark.parametrize("trash", ["1", "0"])
def test_a_page_drawn_again_after_an_error_names_the_file_and_its_trash(admin_client, covered_book, trash):
    """The page refused by the server shows the saved cover with its trash as the user left it, to take it back"""
    data = details_data(covered_book, title="", author=covered_book.author_id, cover_clean=trash)

    response = admin_client.post(reverse("app_name:book.update", kwargs={"pk": covered_book.pk}), data)

    elements = response.context["form"].get_elements
    toggle = find(elements, "id_cover_clean")
    assert toggle["hidden"] is False
    assert toggle["value"] == int(trash)
    assert "saved_cover.txt" in find(elements, "block_name_id_cover")["template"]


def test_a_kept_removal_taken_back_marks_the_dependent_steps(admin_client, covered_book, cover_steps, monkeypatch):
    """The trash turned off on the kept step brings the cover back: the review confirmed without it is to check"""
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["cover"]})
    monkeypatch.setattr(
        BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    )
    run = new_run(admin_client, covered_book.pk)
    review = {"reviewer": "R", "rating": "3", "comment": "", "_step_next": "summary"}
    keep_details(admin_client, covered_book, run, cover_clean="1", _step_next="review")
    admin_client.post(wizard_url(covered_book.pk, end=True) + f"?_step=review&_run={run}", review)

    keep_details(admin_client, covered_book, run, cover_clean="0")

    assert list(admin_client.session["django_webix_wizard_to_check"].values()) == [{"review": ["details"]}]


class SwitchableCoverForm(DetailsCoverForm):
    """The cover is disabled while the class says so: a rule of the form that changes during the run"""

    cover_disabled = False

    def __init__(self, *args, **kwargs):
        """The cover follows the rule"""
        super().__init__(*args, **kwargs)
        self.fields["cover"].disabled = SwitchableCoverForm.cover_disabled


def test_a_forged_trash_on_a_disabled_field_keeps_the_kept_file(admin_client, covered_book, cover_steps, monkeypatch):
    """A cover kept while the field was enabled, then the field disabled: a forged trash is neither applied nor kept"""
    monkeypatch.setattr(BookDetailsStep, "form_class", SwitchableCoverForm)
    run = new_run(admin_client, covered_book.pk)
    keep_details(admin_client, covered_book, run, cover=new_cover())
    monkeypatch.setattr(SwitchableCoverForm, "cover_disabled", True)
    keep_details(admin_client, covered_book, run, cover_clean="1", published_year="1999")
    monkeypatch.setattr(SwitchableCoverForm, "cover_disabled", False)

    finish(admin_client, run, covered_book.pk)

    covered_book.refresh_from_db()
    assert covered_book.published_year == 1999
    assert covered_book.cover.read() == b"new"


class MultipleFileInput(forms.ClearableFileInput):
    """A file input that takes more files"""

    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """A field with more files"""

    def __init__(self, *args, **kwargs):
        """The input takes more files"""
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        """Every file cleaned"""
        if isinstance(data, (list, tuple)):
            return [super(MultipleFileField, self).clean(item, initial) for item in data]
        return super().clean(data, initial)


class ManyFilesForm(DetailsCoverForm):
    """The details with more files outside the model"""

    extra_files = MultipleFileField(required=False)


def test_a_kept_step_names_every_kept_file(admin_client, covered_book, cover_steps, monkeypatch):
    """Two files kept on one field: the page of the kept step names both"""
    monkeypatch.setattr(BookDetailsStep, "form_class", ManyFilesForm)
    run = new_run(admin_client, covered_book.pk)
    two = [SimpleUploadedFile("first.txt", b"a"), SimpleUploadedFile("second.txt", b"b")]
    keep_details(admin_client, covered_book, run, extra_files=two)

    page = admin_client.get(wizard_url(covered_book.pk, end=True) + f"?_step=details&_run={run}").content.decode()

    assert "first.txt" in page and "second.txt" in page


# ########## Steps refused, dependents of a removal, inline rows ##########


class RefusingCoverForm(DetailsCoverForm):
    """The details refused by a rule only the server knows: the year 1111"""

    def clean(self):
        """The year 1111 is refused"""
        cleaned_data = super().clean()
        if self.data.get(self.add_prefix("published_year")) == "1111":
            raise ValidationError("server only error")
        return cleaned_data


class ManyRefusingFilesForm(RefusingCoverForm):
    """The details with more files outside the model, refused on the year 1111"""

    extra_files = MultipleFileField(required=False)


def test_a_refused_kept_step_names_the_kept_file(admin_client, covered_book, cover_steps, monkeypatch):
    """A new cover kept, then the step refused by the server: the page names the kept cover, the one Finish saves"""
    monkeypatch.setattr(BookDetailsStep, "form_class", RefusingCoverForm)
    run = new_run(admin_client, covered_book.pk)
    keep_details(admin_client, covered_book, run, cover=new_cover())

    response = keep_details(admin_client, covered_book, run, published_year="1111")

    elements = response.context["form"].get_elements
    assert "new_cover.txt" in find(elements, "block_name_id_cover")["template"]
    assert find(elements, "id_cover_clean")["hidden"] is False
    keep_details(admin_client, covered_book, run, published_year="1999")
    finish(admin_client, run, covered_book.pk)
    covered_book.refresh_from_db()
    assert covered_book.cover.read() == b"new"


def test_a_refused_kept_step_names_every_kept_file(admin_client, covered_book, cover_steps, monkeypatch):
    """Two files kept on one field, the step refused by the server: the page names both"""
    monkeypatch.setattr(BookDetailsStep, "form_class", ManyRefusingFilesForm)
    run = new_run(admin_client, covered_book.pk)
    two = [SimpleUploadedFile("first.txt", b"a"), SimpleUploadedFile("second.txt", b"b")]
    keep_details(admin_client, covered_book, run, extra_files=two)

    response = keep_details(admin_client, covered_book, run, published_year="1111")

    name = find(response.context["form"].get_elements, "block_name_id_extra_files")["template"]
    assert "first.txt" in name and "second.txt" in name


@pytest.fixture
def review_steps(monkeypatch):
    """Details on the cover, the review depending on it, in both wizards"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", DetailsCoverForm)
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["cover"]})
    for view in (BookWizardAtEndView, BookWizardView):
        monkeypatch.setattr(view, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep])


REVIEW = {"reviewer": "R", "rating": "3", "comment": "", "_step_next": "summary", "_step_forward": "true"}


def test_saving_at_every_step_a_removal_marks_the_dependent_steps(admin_client, covered_book, review_steps):
    """The saved cover removed by Next: the review, confirmed on it, is to check"""
    admin_client.post(wizard_url(covered_book.pk) + "?_step=review", REVIEW)

    next_details(admin_client, covered_book, details_data(covered_book, cover_clean="1"))

    covered_book.refresh_from_db()
    assert not covered_book.cover
    assert list(admin_client.session["django_webix_wizard_to_check"].values()) == [{"review": ["details"]}]


def test_a_first_keep_with_a_removal_marks_the_dependent_steps(admin_client, covered_book, review_steps):
    """Saving at the end the details not kept yet: their first Next with the trash marks the review kept before"""
    run = new_run(admin_client, covered_book.pk)
    admin_client.post(wizard_url(covered_book.pk, end=True) + f"?_step=review&_run={run}", REVIEW)

    keep_details(admin_client, covered_book, run, cover_clean="1")

    assert list(admin_client.session["django_webix_wizard_to_check"].values()) == [{"review": ["details"]}]


def attachment_rows(attachment, **values):
    """The saved attachment row of the details"""
    data = management("attachments", 1, 1)
    row = {"id": attachment.pk, "book": attachment.book_id, "label": attachment.label}
    row.update(values)
    for key, value in row.items():
        data[f"attachments-0-{key}"] = value
    return data


@pytest.fixture
def saved_attachment(covered_book):
    """A saved attachment of the book, with its file"""
    return Attachment.objects.create(book=covered_book, label="A", file=ContentFile(b"att", name="att.txt"))


def test_a_new_file_on_a_kept_inline_row_marks_the_dependent_steps(
    admin_client, covered_book, saved_attachment, review_steps, monkeypatch
):
    """A kept step: a file chosen alone on an attachment row marks the review that depends on the attachments"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [AttachmentInline])
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["attachments"]})
    run = new_run(admin_client, covered_book.pk)
    keep_details(admin_client, covered_book, run, **attachment_rows(saved_attachment))
    admin_client.post(wizard_url(covered_book.pk, end=True) + f"?_step=review&_run={run}", REVIEW)

    row_file = SimpleUploadedFile("row.txt", b"row")
    keep_details(admin_client, covered_book, run, **attachment_rows(saved_attachment, file=row_file))

    assert list(admin_client.session["django_webix_wizard_to_check"].values()) == [{"review": ["details"]}]


class SwitchableFileAttachmentInline(AttachmentInline):
    """Attachments whose file is disabled while the class says so"""

    file_disabled = False

    def get_form_class(self):
        """The file of the rows follows the rule"""
        form_class = super().get_form_class()

        class Form(form_class):
            def __init__(self, *args, **kwargs):
                """The file follows the rule"""
                super().__init__(*args, **kwargs)
                self.fields["file"].disabled = SwitchableFileAttachmentInline.file_disabled

        return Form


def test_a_forged_trash_on_a_disabled_inline_file_keeps_the_kept_file(
    admin_client, covered_book, saved_attachment, cover_steps, monkeypatch
):
    """A file kept on a row, the file of the rows disabled: a forged trash of the row neither applies nor is kept"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [SwitchableFileAttachmentInline])
    run = new_run(admin_client, covered_book.pk)
    row_file = SimpleUploadedFile("row.txt", b"row")
    keep_details(admin_client, covered_book, run, **attachment_rows(saved_attachment, file=row_file))
    monkeypatch.setattr(SwitchableFileAttachmentInline, "file_disabled", True)
    keep_details(admin_client, covered_book, run, **attachment_rows(saved_attachment, file_clean="1"))
    monkeypatch.setattr(SwitchableFileAttachmentInline, "file_disabled", False)

    finish(admin_client, run, covered_book.pk)

    saved_attachment.refresh_from_db()
    assert saved_attachment.file.read() == b"row"


class CleanNamedFieldForm(SwitchableCoverForm):
    """A field of the form whose name ends with _clean, next to the isbn the form disables"""

    isbn_clean = forms.CharField(required=False)

    def __init__(self, *args, **kwargs):
        """The isbn is disabled"""
        super().__init__(*args, **kwargs)
        self.fields["isbn"].disabled = True


def test_a_field_named_like_a_trash_is_kept(admin_client, covered_book, cover_steps, monkeypatch):
    """Only the trash of a disabled file field is dropped: a field of the form named isbn_clean is kept"""
    monkeypatch.setattr(BookDetailsStep, "form_class", CleanNamedFieldForm)
    run = new_run(admin_client, covered_book.pk)

    keep_details(admin_client, covered_book, run, isbn_clean="1")

    kept = list(admin_client.session["django_webix_wizard"].values())[0]["details"]["data"]
    assert kept["isbn_clean"] == ["1"]


def test_the_download_of_a_kept_file_opens_no_relative_name(admin_client, covered_book, cover_steps):
    """A kept file has no address yet: its download does not open its bare name"""
    run = new_run(admin_client, covered_book.pk)
    keep_details(admin_client, covered_book, run, cover=new_cover())

    response = admin_client.get(wizard_url(covered_book.pk, end=True) + f"?_step=details&_run={run}")

    click = find(response.context["form"].get_elements, "id_cover_download")["on"]["onItemClick"]
    assert "new_cover.txt" not in click
