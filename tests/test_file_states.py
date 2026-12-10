"""The state of a file field (django_webix.forms.files): what the page shows, what the save writes, what changes.

A name sent with the data is never shown; a kept file removed stays aside until Finish; a required file is not emptied
by its delete toggle; a file chosen on a page refused by the server is to choose again; only a saved file in its
storage has an address and a thumbnail.
"""

import pytest
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django_webix.forms import WebixModelForm, WebixTabularInlineFormSet
from tests.app_name.forms import AttachmentInline, ParagraphFileInline
from tests.app_name.models import Attachment, Author, Book, Chapter, Paragraph
from tests.app_name.views import (
    BookCreateView,
    BookDetailsStep,
    BookReviewStep,
    BookSummaryStep,
    BookTitleStep,
    BookUpdateView,
    BookWizardAtEndView,
)
from tests.test_removed_files import (
    DetailsCoverForm,
    DisabledCoverForm,
    RefusingCoverForm,
    details_data,
    find,
    keep_details,
    management,
    nested_data,
    new_cover,
    next_details,
)
from tests.test_wizard import wizard_url
from tests.test_wizard_browser import AuthorPhotoStep, png
from tests.test_wizard_finish import finish, new_run

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("english")]


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    """Uploaded files in a folder of the test"""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def request_obj(rf):
    """A request of an anonymous user, for a form built alone"""
    request = rf.get("/")
    request.user = AnonymousUser()
    return request


@pytest.fixture
def paragraph(book):
    """A chapter of the book with a paragraph whose attachment is saved"""
    chapter = Chapter.objects.create(book=book, number=1, title="Uno")
    paragraph = Paragraph.objects.create(chapter=chapter, title="P", lines=3)
    paragraph.attachment.save("saved_attachment.txt", ContentFile(b"saved"))
    return paragraph


@pytest.fixture
def saved_cover(book):
    """The book with a saved cover"""
    book.cover.save("saved_cover.txt", ContentFile(b"saved"))
    return book


@pytest.fixture
def details_steps(monkeypatch):
    """The wizard saving at the end with the details on the cover, refused by the server on the year 1111"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", RefusingCoverForm)
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookSummaryStep])


def kept_files(client, step_id="details"):
    """Names of the files kept for a step of the run, by field"""
    for run in client.session.get("django_webix_wizard", {}).values():
        if step_id in run:
            return {name: [kept["name"] for kept in files] for name, files in run[step_id]["files"].items()}
    return {}


def to_check(client):
    """Steps to check of every run"""
    found = {}
    for value in client.session.get("django_webix_wizard_to_check", {}).values():
        found.update(value)
    return found


def open_details(client, book, run):
    """The details step of the run opened again"""
    return client.get(wizard_url(book.pk, end=True) + f"?_step=details&_run={run}")


def shown(form, auto_id):
    """Name, download and trash the page draws for a file field"""
    elements = form.get_elements
    download = find(elements, f"{auto_id}_download")
    trash = find(elements, f"{auto_id}_clean")
    return {
        "name": download["tooltip"],
        "download": download["on"]["onItemClick"],
        "trash": trash["value"],
        "trash_hidden": trash["hidden"],
    }


# ########## Summary and required fields ##########


def test_the_summary_names_no_saved_file_removed(admin_client, saved_cover, details_steps):
    """A kept removal of the saved cover: the summary shows what Finish leaves, no cover"""
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover_clean="1")

    page = admin_client.get(wizard_url(saved_cover.pk, end=True) + f"?_step=summary&_run={run}").content.decode()

    assert "saved_cover.txt" not in page


class RequiredCoverForm(DetailsCoverForm):
    """The details with the cover required"""

    def __init__(self, *args, **kwargs):
        """The cover is required"""
        super().__init__(*args, **kwargs)
        self.fields["cover"].required = True


def test_the_trash_on_a_required_file_is_refused_by_the_wizard(admin_client, saved_cover, details_steps, monkeypatch):
    """The trash of a required cover: Next is refused with the error of the field, Finish keeps the cover"""
    monkeypatch.setattr(BookDetailsStep, "form_class", RequiredCoverForm)
    run = new_run(admin_client, saved_cover.pk)

    response = keep_details(admin_client, saved_cover, run, cover_clean="1")
    finish(admin_client, run, saved_cover.pk)

    saved_cover.refresh_from_db()
    assert response.context["form"].errors["cover"]
    assert saved_cover.cover.read() == b"saved"


def test_the_trash_on_a_required_file_is_an_error_of_the_form(saved_cover, request_obj):
    """The rule lives in the form: the generic views refuse it as well"""
    data = details_data(saved_cover, cover_clean="1")

    form = RequiredCoverForm(data=data, instance=saved_cover, request=request_obj)

    assert not form.is_valid()
    assert "cover" in form.errors


# ########## A kept file removed stays aside ##########


def test_a_kept_file_removed_stays_aside_and_comes_back(admin_client, saved_cover, details_steps):
    """
    A new cover kept, then its trash: the reopened step names it with the trash on; the trash turned off gives back
    the kept cover, which Finish writes
    """
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover=new_cover())
    keep_details(admin_client, saved_cover, run, cover_clean="1")
    removed = shown(open_details(admin_client, saved_cover, run).context["form"], "id_cover")

    keep_details(admin_client, saved_cover, run, cover_clean="0")
    back = shown(open_details(admin_client, saved_cover, run).context["form"], "id_cover")
    finish(admin_client, run, saved_cover.pk)

    saved_cover.refresh_from_db()
    assert "new_cover.txt" in removed["name"] and removed["trash"] == 1
    assert "new_cover.txt" in back["name"] and back["trash"] == 0
    assert saved_cover.cover.read() == b"new"


def test_a_kept_file_removed_empties_the_field_at_finish(admin_client, saved_cover, details_steps):
    """A new cover kept, then its trash: Finish leaves no cover, as the page said"""
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover=new_cover())
    keep_details(admin_client, saved_cover, run, cover_clean="1")

    finish(admin_client, run, saved_cover.pk)

    saved_cover.refresh_from_db()
    assert not saved_cover.cover


# ########## Names sent with the data, files chosen on a refused page ##########


def test_a_name_sent_with_the_data_is_never_drawn(admin_client, saved_cover, details_steps):
    """The name of the cover of another book in a valid Next: the step does not draw it, Finish keeps the cover"""
    other = Book.objects.create(title="Other", isbn="9999999999", published_year=2000, author=saved_cover.author)
    other.cover.save("other_cover.txt", ContentFile(b"other"))
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover=other.cover.name)

    page = shown(open_details(admin_client, saved_cover, run).context["form"], "id_cover")
    finish(admin_client, run, saved_cover.pk)

    saved_cover.refresh_from_db()
    assert "other_cover" not in page["name"] and "other_cover" not in page["download"]
    assert saved_cover.cover.read() == b"saved"


def test_a_file_chosen_on_a_refused_step_is_to_choose_again(admin_client, saved_cover, details_steps):
    """The server refuses the step: the file chosen does not come back, its field says to choose it again"""
    run = new_run(admin_client, saved_cover.pk)

    response = keep_details(admin_client, saved_cover, run, cover=new_cover(), published_year="1111")

    form = response.context["form"]
    assert form.errors["cover"] == ["Choose the file again: it was not kept because of the errors"]
    assert "saved_cover.txt" in shown(form, "id_cover")["name"]


def test_a_file_chosen_on_a_page_refused_by_the_update_view_is_to_choose_again(admin_client, saved_cover):
    """The same in the generic views"""
    data = details_data(saved_cover, title="", author=saved_cover.author_id, cover=new_cover())

    response = admin_client.post(reverse("app_name:book.update", kwargs={"pk": saved_cover.pk}), data)

    assert response.context["form"].errors["cover"] == ["Choose the file again: it was not kept because of the errors"]


# ########## Disabled fields ##########


def test_a_file_forged_on_a_disabled_field_is_not_kept(admin_client, saved_cover, details_steps, monkeypatch):
    """A file sent on a disabled cover is not kept and the step does not name it"""
    monkeypatch.setattr(BookDetailsStep, "form_class", DisabledCoverForm)
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover=new_cover())

    page = open_details(admin_client, saved_cover, run).content.decode()

    assert kept_files(admin_client) == {}
    assert "new_cover.txt" not in page


class SwitchableParagraphInline(ParagraphFileInline):
    """Paragraphs whose attachment is disabled while the class says so"""

    file_disabled = False

    def get_form_class(self):
        """The attachment follows the rule"""
        form_class = super().get_form_class()

        class Form(form_class):
            """The form of the paragraph"""

            def __init__(self, *args, **kwargs):
                """The attachment follows the rule"""
                super().__init__(*args, **kwargs)
                self.fields["attachment"].disabled = SwitchableParagraphInline.file_disabled

        return Form


class SwitchableChapterInline(WebixTabularInlineFormSet):
    """Chapters with their paragraphs"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [SwitchableParagraphInline]


def test_a_forged_trash_on_a_disabled_nested_file_keeps_the_kept_file(admin_client, book, paragraph, monkeypatch):
    """A file kept on a nested row, the field disabled, a forged trash: the kept file stays"""
    monkeypatch.setattr(BookDetailsStep, "form_class", DetailsCoverForm)
    monkeypatch.setattr(BookDetailsStep, "inlines", [SwitchableChapterInline])
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookSummaryStep])
    field = "chapters-0-paragraphs-0-attachment"
    run = new_run(admin_client, book.pk)
    chosen = dict(nested_data(book, paragraph), **{field: SimpleUploadedFile("p.txt", b"p")})
    next_details(admin_client, book, chosen, run)

    monkeypatch.setattr(SwitchableParagraphInline, "file_disabled", True)
    next_details(admin_client, book, nested_data(book, paragraph, attachment_clean="1"), run)

    assert kept_files(admin_client) == {field: ["p.txt"]}


# ########## Rows of a kept step ##########


@pytest.fixture
def attachment_steps(monkeypatch):
    """The details with the attachments, the review depending on them"""
    monkeypatch.setattr(BookDetailsStep, "form_class", DetailsCoverForm)
    monkeypatch.setattr(BookDetailsStep, "inlines", [AttachmentInline])
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["attachments"]})
    monkeypatch.setattr(
        BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    )


def rows_data(book, attachment, extra=0, **values):
    """Details with the saved attachment and the empty row the page sends, unchanged but for the values given"""
    data = details_data(book)
    data.update(management("attachments", 1 + extra, 1))
    data.update({"attachments-0-id": attachment.pk, "attachments-0-book": book.pk, "attachments-0-label": "A"})
    # the page sends the empty row it copies to add a row
    data.update({"attachments-__prefix__-label": "", "attachments-__prefix__-file_clean": "0"})
    data.update(values)
    return data


def keep_rows(client, book, run, data):
    """Next on the details with their rows"""
    return client.post(wizard_url(book.pk, end=True) + f"?_step=details&_run={run}", dict(data, _step_next="review"))


def test_a_kept_row_file_then_another_field_changed_does_not_mark_the_rows(
    admin_client, saved_cover, attachment_steps
):
    """A file chosen on a saved row and kept, the review kept, then only the year changed: the rows did not change"""
    attachment = Attachment.objects.create(book=saved_cover, label="A", file=ContentFile(b"a", name="a.txt"))
    run = new_run(admin_client, saved_cover.pk)
    chosen = rows_data(saved_cover, attachment, **{"attachments-0-file": SimpleUploadedFile("row.txt", b"row")})
    keep_rows(admin_client, saved_cover, run, chosen)
    admin_client.post(wizard_url(saved_cover.pk, end=True) + f"?_step=review&_run={run}", dict(REVIEW))

    keep_rows(admin_client, saved_cover, run, rows_data(saved_cover, attachment, published_year="1999"))

    assert kept_files(admin_client) == {"attachments-0-file": ["row.txt"]}
    assert "review" not in to_check(admin_client)


def test_a_new_row_left_empty_on_a_kept_step_is_not_a_change(admin_client, saved_cover, attachment_steps):
    """A row added and left empty would not be saved: the review on the attachments is not to check"""
    attachment = Attachment.objects.create(book=saved_cover, label="A", file=ContentFile(b"a", name="a.txt"))
    run = new_run(admin_client, saved_cover.pk)
    keep_rows(admin_client, saved_cover, run, rows_data(saved_cover, attachment))
    admin_client.post(wizard_url(saved_cover.pk, end=True) + f"?_step=review&_run={run}", dict(REVIEW))

    keep_rows(
        admin_client, saved_cover, run, rows_data(saved_cover, attachment, extra=1, **{"attachments-1-label": ""})
    )

    assert "review" not in to_check(admin_client)


REVIEW = {"reviewer": "R", "rating": "3", "comment": "", "_step_next": "summary", "_step_forward": "true"}


# ########## Images ##########


class PhotoForm(WebixModelForm):
    """The author with the photo, refused by the server on the name ERR"""

    class Meta:
        model = Author
        fields = ["name", "photo"]

    def clean(self):
        """The name ERR is refused"""
        cleaned_data = super().clean()
        if self.data.get(self.add_prefix("name")) == "ERR":
            raise ValidationError("server only error")
        return cleaned_data


@pytest.fixture
def photo_steps(monkeypatch):
    """The wizard saving at the end with the photo of the author"""
    monkeypatch.setattr(AuthorPhotoStep, "form_class", PhotoForm)
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, AuthorPhotoStep, BookSummaryStep])


def keep_author(client, book, run, **values):
    """Next on the step of the author"""
    data = {"name": book.author.name, "_step_next": "summary"}
    data.update(values)
    return client.post(wizard_url(book.pk, end=True) + f"?_step=author&_run={run}", data)


def preview(form):
    """What the page shows in the preview of the photo"""
    return find(form.get_elements, "block_preview_id_photo")["template"]


def test_a_kept_image_shows_its_name_without_a_thumbnail(admin_client, book, photo_steps, caplog):
    """The kept photo has no thumbnail, on the reopened step and on a refused one: its name only, no error of sorl"""
    book.author.photo.save("saved_photo.png", ContentFile(png("red")))
    run = new_run(admin_client, book.pk)
    keep_author(admin_client, book, run, photo=SimpleUploadedFile("chosen.png", png("blue"), "image/png"))

    reopened = admin_client.get(wizard_url(book.pk, end=True) + f"?_step=author&_run={run}").context["form"]
    refused = keep_author(admin_client, book, run, name="ERR").context["form"]

    for form in (reopened, refused):
        assert preview(form) == "chosen.png"
        assert "window.open" not in find(form.get_elements, "id_photo_download")["on"]["onItemClick"]
    assert not [record for record in caplog.records if record.levelname == "ERROR"]


def test_a_name_of_another_image_is_never_shown(admin_client, book, photo_steps):
    """A name in the POST that is the photo of another author: the refused page shows the photo of this author"""
    other = Author.objects.create(name="Victim")
    other.photo.save("victim.png", ContentFile(png("green")))
    run = new_run(admin_client, book.pk)

    form = keep_author(admin_client, book, run, name="ERR", photo=other.photo.name).context["form"]

    assert preview(form) == ""
    assert "victim" not in str(form.get_elements)


def test_a_saved_image_missing_from_the_storage_has_no_thumbnail(admin_client, book, photo_steps, media):
    """The photo of the record no longer in the storage: its name only, no thumbnail asked"""
    book.author.photo.save("saved_photo.png", ContentFile(png("red")))
    (media / book.author.photo.name).unlink()
    run = new_run(admin_client, book.pk)

    form = admin_client.get(wizard_url(book.pk, end=True) + f"?_step=author&_run={run}").context["form"]

    assert preview(form) == "saved_photo.png"


# ########## Kept files read from the session ##########


class SwitchableCoverForm(RefusingCoverForm):
    """The details refused on the year 1111, with the cover disabled while the class says so"""

    cover_disabled = False

    def __init__(self, *args, **kwargs):
        """The cover follows the rule"""
        super().__init__(*args, **kwargs)
        self.fields["cover"].disabled = SwitchableCoverForm.cover_disabled


@pytest.fixture
def review_steps(monkeypatch):
    """The details on a switchable cover, the review depending on the cover"""
    monkeypatch.setattr(BookDetailsStep, "inlines", [])
    monkeypatch.setattr(BookDetailsStep, "form_class", SwitchableCoverForm)
    monkeypatch.setattr(SwitchableCoverForm, "cover_disabled", False)
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["cover"]})
    monkeypatch.setattr(
        BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    )


def test_a_refused_step_with_another_file_names_the_kept_one(admin_client, saved_cover, details_steps):
    """A cover kept, another chosen on a step the server refuses: the page names the kept cover, which Finish writes"""
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover=new_cover())
    other = SimpleUploadedFile("other.txt", b"other", content_type="text/plain")

    form = keep_details(admin_client, saved_cover, run, cover=other, published_year="1111").context["form"]
    keep_details(admin_client, saved_cover, run)
    finish(admin_client, run, saved_cover.pk)

    saved_cover.refresh_from_db()
    assert "new_cover.txt" in shown(form, "id_cover")["name"]
    assert "window.open" not in shown(form, "id_cover")["download"]
    assert form.errors["cover"] == ["Choose the file again: it was not kept because of the errors"]
    assert saved_cover.cover.read() == b"new"


def test_a_file_forged_on_a_field_disabled_after_a_kept_file_changes_nothing(
    admin_client, saved_cover, review_steps, monkeypatch
):
    """
    A cover kept, the field disabled, a file sent on it: the kept cover stays, the review is not to check, the summary
    and Finish leave the saved cover and the record is not written
    """
    run = new_run(admin_client, saved_cover.pk)
    keep_details(admin_client, saved_cover, run, cover=new_cover(), _step_next="review")
    admin_client.post(wizard_url(saved_cover.pk, end=True) + f"?_step=review&_run={run}", dict(REVIEW))
    monkeypatch.setattr(SwitchableCoverForm, "cover_disabled", True)
    forged = SimpleUploadedFile("forged.txt", b"forged", content_type="text/plain")

    keep_details(admin_client, saved_cover, run, cover=forged)
    kept = kept_files(admin_client)
    checked = to_check(admin_client)
    summary = admin_client.get(wizard_url(saved_cover.pk, end=True) + f"?_step=summary&_run={run}").content.decode()
    finish(admin_client, run, saved_cover.pk)

    saved_cover.refresh_from_db()
    assert kept == {"cover": ["new_cover.txt"]}
    assert "review" not in checked
    assert "new_cover.txt" not in summary and "forged.txt" not in summary
    assert saved_cover.cover.read() == b"saved"
    assert not LogEntry.objects.filter(object_id=str(saved_cover.pk), action_flag=CHANGE).exists()


# ########## Names that never come from the request ##########


class ReadonlyCoverForm(DetailsCoverForm):
    """The details with the cover read only"""

    def get_readonly_fields(self):
        """The cover is read only"""
        return ["cover"]


def test_a_read_only_file_field_shows_its_record(admin_client, saved_cover, monkeypatch):
    """A name sent for a read only cover on a page refused by the server is not drawn, the cover stays"""
    monkeypatch.setattr(BookUpdateView, "form_class", ReadonlyCoverForm)
    monkeypatch.setattr(BookUpdateView, "inlines", [])
    data = details_data(saved_cover, published_year="abc", cover="../../etc/passwd", cover_clean="1")

    response = admin_client.post(reverse("app_name:book.update", kwargs={"pk": saved_cover.pk}), data)

    saved_cover.refresh_from_db()
    assert "passwd" not in str(response.context["form"].get_elements)
    assert saved_cover.cover.name == "covers/saved_cover.txt"


def test_send_initial_data_never_draws_a_name_of_a_file(admin_client, monkeypatch):
    """SEND_INITIAL_DATA turns a POST into initial values: a file field shows no name from it"""
    monkeypatch.setattr(BookCreateView, "form_class", DetailsCoverForm)

    response = admin_client.post(
        reverse("app_name:book.create"), {"SEND_INITIAL_DATA": "1", "cover": "covers/../../etc/passwd"}
    )

    assert "passwd" not in str(response.context["form"].get_elements)


# ########## Cost: the storage is asked only for a thumbnail ##########


@pytest.mark.parametrize("rows", [1, 20])
def test_the_page_asks_the_storage_only_for_a_thumbnail(admin_client, saved_cover, monkeypatch, rows):
    """A file field and its rows draw their link without asking the storage, however many rows"""
    calls = []
    exists = FileSystemStorage.exists

    def counted(storage, name):
        """The call counted"""
        calls.append(name)
        return exists(storage, name)

    for index in range(rows):
        Attachment.objects.create(book=saved_cover, label=f"A{index}", file=ContentFile(b"a", name=f"a{index}.txt"))
    monkeypatch.setattr(BookUpdateView, "form_class", DetailsCoverForm)
    monkeypatch.setattr(BookUpdateView, "inlines", [AttachmentInline])
    monkeypatch.setattr(FileSystemStorage, "exists", counted)

    admin_client.get(reverse("app_name:book.update", kwargs={"pk": saved_cover.pk}))

    assert calls == []


def test_the_storage_is_asked_once_for_a_thumbnail(admin_client, book, photo_steps, monkeypatch):
    """The saved photo of the author: one question to the storage for its thumbnail"""
    book.author.photo.save("saved_photo.png", ContentFile(png("red")))
    run = new_run(admin_client, book.pk)
    calls = []
    exists = FileSystemStorage.exists

    def counted(storage, name):
        """The call counted"""
        calls.append(name)
        return exists(storage, name)

    monkeypatch.setattr(FileSystemStorage, "exists", counted)

    admin_client.get(wizard_url(book.pk, end=True) + f"?_step=author&_run={run}")

    assert calls.count(book.author.photo.name) == 1
