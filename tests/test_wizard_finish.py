"""Finish of a wizard that saves at the end, with more steps on the root.

The steps on the root fill one record saved once at Finish; their inlines, files and many to many are saved with
it. These tests change the steps of `BookWizardAtEndView` to put inlines, files and rules on both steps of the book.
"""

from pathlib import Path

import pytest
from django.contrib.admin.models import ADDITION, CHANGE, LogEntry
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.db import OperationalError
from django.db.models.signals import post_save
from django.urls import reverse
from django_webix.forms import WebixModelForm
from django_webix.forms.formsets import BaseWebixInlineFormSet
from django_webix.views import WebixCreateView, WebixUpdateView, WebixWizardStep
from django_webix.views.generic.signals import django_webix_view_post_save
from model_bakery import baker
from tests.app_name.forms import BookDetailsForm, BookTitleForm, ChapterInline, ReviewForm
from tests.app_name.models import Book, Review
from tests.app_name.views import (
    BookDetailsStep,
    BookReviewStep,
    BookSummaryStep,
    BookTitleStep,
    BookWizardAtEndView,
    ReviewWizardAtEndView,
)
from tests.test_wizard import chapters_data, cover_file, run_files, wizard_url

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("english")]


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    """Uploaded and temporary files in a folder of the test"""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


class TitleChaptersStep(WebixWizardStep):
    """First step on the book, with its chapters"""

    id = "title"
    model = Book
    form_class = BookTitleForm
    inlines = [ChapterInline]


class DetailsChaptersStep(WebixWizardStep):
    """Second step on the same book, with the chapters again"""

    id = "details"
    model = Book
    form_class = BookDetailsForm
    inlines = [ChapterInline]


def new_run(client, pk=None):
    """Opens the first step and reads the id of the run"""
    return client.get(wizard_url(pk, end=True) + "?_step=title").content.decode().split("_run=")[1][:32]


def post_step(client, run, step, data, pk=None):
    """Sends a step of the run"""
    return client.post(wizard_url(pk, end=True) + f"?_step={step}&_run={run}", data)


def finish(client, run, pk=None):
    """Sends Finish from the summary"""
    return client.post(wizard_url(pk, end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})


def keep_review(client, run, pk=None):
    """Keeps the review step"""
    data = {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary"}
    return post_step(client, run, "review", data, pk)


def keep_book(client, run, pk, title):
    """Keeps both steps on an existing book, the first with the given title"""
    post_step(client, run, "title", {"title": title, "author": Book.objects.get(pk=pk).author_id}, pk)
    book = Book.objects.get(pk=pk)
    data = {"isbn": book.isbn, "published_year": str(book.published_year), "_step_next": "review"}
    data.update(chapters_data())
    post_step(client, run, "details", data, pk)


def test_rows_in_conflict_over_two_root_steps_stop_finish(admin_client, author, media, monkeypatch):
    """The same chapter on both steps: the database refuses it, nothing stays written and the cover is removed"""
    steps = [TitleChaptersStep, DetailsChaptersStep, BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardAtEndView, "steps", steps)
    run = new_run(admin_client)
    data = {"title": "T", "author": author.pk, "_step_next": "details"}
    data.update(chapters_data([{"number": "1", "title": "Uno"}]))
    post_step(admin_client, run, "title", data)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "cover": cover_file(b"c")}
    data.update(chapters_data([{"number": "1", "title": "Again"}]))
    post_step(admin_client, run, "details", data)
    keep_review(admin_client, run)

    response = finish(admin_client, run)

    assert response.status_code == 200
    assert "Finish stopped on this step" in response.content.decode()
    assert not Book.objects.exists()
    assert list((Path(media) / "covers").glob("*")) == []


def test_an_inline_error_that_stops_finish_is_shown(admin_client, author, monkeypatch):
    """A rule of the chapters reads a value of the first step: its error is on the page after the rollback"""

    class NeedChapters(BaseWebixInlineFormSet):
        """A book being read needs its chapters"""

        def clean(self):
            """Refuses a book being read without chapters"""
            super().clean()
            rows = [form for form in self.forms if form.has_changed() and not self._should_delete_form(form)]
            if self.instance.is_reading and not rows:
                raise ValidationError("A book being read needs its chapters")

    class NeedChaptersInline(ChapterInline):
        """Chapters with the rule"""

        custom_formset_class = NeedChapters

    class DetailsStep(DetailsChaptersStep):
        """Second step with the rule on the chapters"""

        inlines = [NeedChaptersInline]

    steps = [BookWizardAtEndView.steps[0], DetailsStep, BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardAtEndView, "steps", steps)
    run = new_run(admin_client)
    data = {"title": "T", "author": author.pk, "is_reading": "on", "_step_next": "details"}
    post_step(admin_client, run, "title", data)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)
    keep_review(admin_client, run)

    content = finish(admin_client, run).content.decode()

    assert not Book.objects.exists()
    assert "value: 'details'" in content
    assert "A book being read needs its chapters" in content


def test_the_log_of_an_update_has_the_changes_of_every_root_step(admin_client, book, review):
    """Only the first step changed: the log entry and the signal name its field"""
    run = new_run(admin_client, book.pk)
    keep_book(admin_client, run, book.pk, "Nuovo")
    received = []

    def receiver(sender, form=None, created=None, **kwargs):
        """Records the changed fields"""
        received.append((created, list(form.changed_data)))

    django_webix_view_post_save.connect(receiver)
    try:
        finish(admin_client, run, book.pk)
    finally:
        django_webix_view_post_save.disconnect(receiver)

    entry = LogEntry.objects.get()
    assert entry.action_flag == CHANGE
    assert "title" in entry.change_message.lower()
    assert received == [(False, ["title"])]


def test_unchanged_root_steps_leave_nothing_waiting(admin_client, book, review, monkeypatch):
    """Root steps not changed: the review after them gets its own record, the root steps keep the book"""
    seen = {}
    save_steps = BookWizardAtEndView.save_steps

    def spy(self):
        """Reads the records after Finish"""
        response = save_steps(self)
        seen.update({key: type(value).__name__ for key, value in self.objects.items()})
        return response

    monkeypatch.setattr(BookWizardAtEndView, "save_steps", spy)
    run = new_run(admin_client, book.pk)
    keep_book(admin_client, run, book.pk, book.title)
    data = {"reviewer": "Changed", "rating": "2", "comment": "", "_step_next": "summary"}
    post_step(admin_client, run, "review", data, book.pk)

    finish(admin_client, run, book.pk)

    assert Review.objects.get().reviewer == "Changed"
    assert seen == {"title": "Book", "details": "Book", "review": "Review", "summary": "NoneType"}


def test_a_refused_finish_leaves_the_root_of_the_page_as_in_the_database(admin_client, book, review, monkeypatch):
    """The steps fill a copy of the root: after the rollback the root of the wizard has the saved values"""
    seen = {}
    save_steps = BookWizardAtEndView.save_steps

    def spy(self):
        """Reads the root after Finish"""
        response = save_steps(self)
        seen["root"] = self.root.title
        return response

    def refuse(self):
        """The review is no longer valid at Finish"""
        raise ValidationError("Review refused")

    monkeypatch.setattr(BookWizardAtEndView, "save_steps", spy)
    run = new_run(admin_client, book.pk)
    keep_book(admin_client, run, book.pk, "Nuovo")
    keep_review(admin_client, run, book.pk)
    monkeypatch.setattr(ReviewForm, "clean", refuse)

    response = finish(admin_client, run, book.pk)

    book.refresh_from_db()
    assert response.status_code == 200
    assert book.title == "Il barone rampante"
    assert seen == {"root": "Il barone rampante"}


class TitleCoverForm(WebixModelForm):
    """First step with a file and a many to many"""

    class Meta:
        model = Book
        fields = ["title", "author", "cover", "genres"]


class TitleCoverStep(WebixWizardStep):
    """First step on the book with its cover and genres"""

    id = "title"
    model = Book
    form_class = TitleCoverForm


def test_file_and_many_to_many_of_an_earlier_root_step_are_saved(
    admin_client, author, genre, media, monkeypatch, django_capture_on_commit_callbacks
):
    """The cover and the genres of the first step are saved with the book of the second"""
    steps = [TitleCoverStep, BookWizardAtEndView.steps[1], BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardAtEndView, "steps", steps)
    run = new_run(admin_client)
    data = {"title": "T", "author": author.pk, "genres": [genre.pk], "cover": cover_file(b"cover")}
    post_step(admin_client, run, "title", data)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)
    keep_review(admin_client, run)

    with django_capture_on_commit_callbacks(execute=True):
        finish(admin_client, run)

    book = Book.objects.get()
    assert book.cover.read() == b"cover"
    assert list(book.genres.all()) == [genre]
    assert book.isbn == "555"


def keep_new_book(client, author, title_data=None, details_data=None):
    """Keeps both steps of a new book and its review, returns the id of the run"""
    run = new_run(client)
    data = {"title": "T", "author": author.pk, "_step_next": "details"}
    data.update(title_data or {})
    post_step(client, run, "title", data)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    data.update(details_data or {})
    post_step(client, run, "details", data)
    keep_review(client, run)
    return run


def test_finish_shows_the_errors_of_two_steps_found_together(admin_client, author, monkeypatch):
    """Two kept steps not valid any more: the first opens with its errors and names the other, nothing is written"""
    run = keep_new_book(admin_client, author)

    def refuse_details(self):
        """The details are no longer valid at Finish"""
        raise ValidationError("Details refused")

    def refuse_review(self):
        """The review is no longer valid at Finish"""
        raise ValidationError("Review refused")

    monkeypatch.setattr(BookDetailsForm, "clean", refuse_details)
    monkeypatch.setattr(ReviewForm, "clean", refuse_review)
    saves = []
    django_webix_view_post_save.connect(saves.append)
    try:
        response = finish(admin_client, run)
    finally:
        django_webix_view_post_save.disconnect(saves.append)
    content = response.content.decode()

    assert response.status_code == 200
    assert "value: 'details'" in content
    assert "Details refused" in content
    assert "Also to check before Finish: Review" in content
    # the steps bar marks both to check, not done; the title still done
    assert '<span class="dw_wizard_step_number dw_wizard_step_error">2</span>' in content
    assert '<span class="dw_wizard_step_number dw_wizard_step_error">3</span>' in content
    assert content.count("dw_wizard_step_done") == 1
    assert not Book.objects.exists()
    assert not Review.objects.exists()
    assert not LogEntry.objects.exists()
    assert saves == []


def test_a_refused_finish_sends_the_step_again_on_the_next_click(admin_client, author, monkeypatch):
    """The step opened by a refused Finish marks its values as changed: Next sends them again"""
    run = keep_new_book(admin_client, author)

    def refuse(self):
        """The review is no longer valid at Finish"""
        raise ValidationError("Review refused")

    monkeypatch.setattr(ReviewForm, "clean", refuse)

    content = finish(admin_client, run).content.decode()

    assert "value: 'review'" in content
    assert "app_name_book_wizard_wizard_changed = true;" in content


def test_finish_writes_the_root_once_with_the_fields_of_every_root_step(admin_client, author):
    """A new book with two steps on it: one INSERT, one ADDITION, fields of both steps"""
    run = keep_new_book(admin_client, author, title_data={"title": "Palomar"})
    saves = []

    def receiver(sender, instance=None, created=None, **kwargs):
        """Records the saves of the books"""
        saves.append((instance.title, created))

    post_save.connect(receiver, sender=Book)
    try:
        finish(admin_client, run)
    finally:
        post_save.disconnect(receiver, sender=Book)

    book = Book.objects.get()
    assert (book.title, book.isbn) == ("Palomar", "555")
    assert saves == [("Palomar", True)]
    entries = LogEntry.objects.filter(content_type__model="book")
    assert list(entries.values_list("action_flag", flat=True)) == [ADDITION]


def test_an_inline_rule_reads_the_values_of_an_earlier_root_step(admin_client, author, monkeypatch):
    """The rule of the chapters reads is_reading of the first step: a book not being read needs no chapter"""
    seen = []

    class SeeReading(BaseWebixInlineFormSet):
        """Records the value of the first step seen by the chapters"""

        def clean(self):
            """Reads is_reading of the record of the root"""
            super().clean()
            seen.append(self.instance.is_reading)

    class SeeReadingInline(ChapterInline):
        """Chapters with the rule"""

        custom_formset_class = SeeReading

    class DetailsStep(DetailsChaptersStep):
        """Second step with the rule on the chapters"""

        inlines = [SeeReadingInline]

    steps = [BookWizardAtEndView.steps[0], DetailsStep, BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardAtEndView, "steps", steps)
    run = keep_new_book(admin_client, author, title_data={"is_reading": "on"})
    seen.clear()

    response = finish(admin_client, run)

    assert response.status_code == 302
    assert seen == [True]
    assert Book.objects.get().is_reading is True


def test_a_conflict_while_writing_keeps_the_run(admin_client, author, media, monkeypatch):
    """A chapter on two root steps: rolled back, cover removed, temporary files and session kept, no update url"""
    steps = [TitleChaptersStep, DetailsChaptersStep, BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardAtEndView, "steps", steps)
    run = keep_new_book(
        admin_client,
        author,
        title_data=chapters_data([{"number": "1", "title": "Uno"}]),
        details_data=dict(chapters_data([{"number": "1", "title": "Again"}]), cover=cover_file(b"c")),
    )

    content = finish(admin_client, run).content.decode()

    assert "value: 'details'" in content
    assert "Finish stopped on this step" in content
    assert "/update/" not in content
    assert not Book.objects.exists()
    assert list((Path(media) / "covers").glob("*")) == []
    assert len(run_files(media, run)) == 1
    assert list(admin_client.session["django_webix_wizard"].values())[0]


def test_an_unexpected_error_while_writing_removes_the_files_and_goes_up(admin_client, author, media, monkeypatch):
    """An exception that is not of the database: rollback, saved cover removed, the exception reaches the caller"""
    run = keep_new_book(admin_client, author, details_data={"cover": cover_file(b"c")})

    def explode(self, *args, **kwargs):
        """The save of the review breaks"""
        raise RuntimeError("broken")

    monkeypatch.setattr(Review, "save", explode)

    with pytest.raises(RuntimeError):
        finish(admin_client, run)

    assert not Book.objects.exists()
    assert list((Path(media) / "covers").glob("*")) == []
    assert len(run_files(media, run)) == 1


def test_the_other_steps_are_linked_to_the_root_saved_by_finish(admin_client, author, monkeypatch):
    """pre_forms_valid of the review runs after the book is saved: it reads its pk"""
    seen = []
    pre_forms_valid = BookReviewStep.pre_forms_valid

    def spy(self, view, form, inlines):
        """Records the pk of the root seen by the review"""
        seen.append(self.wizard.root.pk)
        pre_forms_valid(self, view, form, inlines)

    monkeypatch.setattr(BookReviewStep, "pre_forms_valid", spy)
    run = keep_new_book(admin_client, author)

    finish(admin_client, run)

    book = Book.objects.get()
    assert seen == [book.pk]
    assert Review.objects.get().book == book


def test_an_update_of_the_second_root_step_is_logged_once(admin_client, book, review):
    """Only the second step on the book changed: one CHANGE that names its field"""
    run = new_run(admin_client, book.pk)
    post_step(admin_client, run, "title", {"title": book.title, "author": book.author_id}, book.pk)
    data = {"isbn": "111", "published_year": str(book.published_year), "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data, book.pk)

    finish(admin_client, run, book.pk)

    book.refresh_from_db()
    entry = LogEntry.objects.get()
    assert book.isbn == "111"
    assert entry.action_flag == CHANGE
    assert "isbn" in entry.change_message.lower()


def test_warnings_are_not_shown_again_at_finish(admin_client, author, monkeypatch):
    """The warnings were shown at Next: Finish writes the steps without them"""
    run = keep_new_book(admin_client, author)
    monkeypatch.setattr(BookTitleForm, "warnings_clean", lambda self: [("title", "Check the title")], raising=False)

    response = finish(admin_client, run)

    assert response.status_code == 302
    assert Book.objects.exists()


def test_summary_of_a_kept_step_that_became_readonly(admin_client, book, review, monkeypatch):
    """A kept step read only now is not written by Finish: the summary shows the database, not the kept rows"""
    run = new_run(admin_client, book.pk)
    data = {"isbn": book.isbn, "published_year": "1957", "_step_next": "review"}
    data.update(chapters_data([{"number": "7", "title": "Kept chapter"}]))
    post_step(admin_client, run, "details", data, book.pk)
    url = wizard_url(book.pk, end=True) + f"?_step=summary&_run={run}"

    assert "Kept chapter" in admin_client.get(url).content.decode()
    monkeypatch.setattr(BookDetailsStep, "is_readonly", lambda self: True)
    assert "Kept chapter" not in admin_client.get(url).content.decode()


def no_review_change(monkeypatch):
    """The user loses the change permission on the reviews"""
    original = WebixUpdateView.has_change_permission

    def has_change_permission(self, request, obj=None):
        """The review cannot be changed anymore"""
        if self.model is Review:
            return False
        return original(self, request, obj)

    monkeypatch.setattr(WebixUpdateView, "has_change_permission", has_change_permission)


def test_a_kept_step_the_user_can_no_longer_save_opens_from_the_database(admin_client, book, review, monkeypatch):
    """A kept step whose change permission is lost opens read only from the database"""
    run = new_run(admin_client, book.pk)
    data = {"reviewer": "Kept reviewer", "rating": "1", "comment": "", "_step_next": "summary"}
    post_step(admin_client, run, "review", data, book.pk)
    no_review_change(monkeypatch)

    page = admin_client.get(wizard_url(book.pk, end=True) + f"?_step=review&_run={run}")

    assert page.status_code == 200
    assert "Kept reviewer" not in page.content.decode()
    assert "Critic A" in page.content.decode()


@pytest.mark.parametrize("lost", ["permission", "readonly"])
def test_finish_says_which_kept_changes_it_discards(admin_client, book, review, monkeypatch, lost):
    """
    A kept step changed and no longer savable stops Finish once: the page names it, then Finish writes the run
    without it
    """
    run = new_run(admin_client, book.pk)
    data = {"reviewer": "Kept reviewer", "rating": "1", "comment": "", "_step_next": "summary"}
    post_step(admin_client, run, "review", data, book.pk)
    if lost == "permission":
        no_review_change(monkeypatch)
    else:
        monkeypatch.setattr(BookReviewStep, "is_readonly", lambda self: True)

    stopped = finish(admin_client, run, book.pk)
    notice = admin_client.get(stopped["Location"]).context["webix_wizard"]["notice"]
    response = finish(admin_client, run, book.pk)

    review.refresh_from_db()
    assert stopped["Location"].startswith(wizard_url(book.pk, end=True) + f"?_step=review&_run={run}&")
    assert "Review" in notice
    assert "_step=" not in response["Location"]
    assert review.reviewer == "Critic A"


def test_finish_does_not_stop_on_a_kept_step_no_longer_savable_without_changes(
    admin_client, book, review, monkeypatch
):
    """Nothing is lost when the kept values are the saved ones: Finish writes the run"""
    run = new_run(admin_client, book.pk)
    data = {"reviewer": "Critic A", "rating": "5", "comment": "Capolavoro", "_step_next": "summary"}
    post_step(admin_client, run, "review", data, book.pk)
    no_review_change(monkeypatch)

    response = finish(admin_client, run, book.pk)

    assert "_step=" not in response["Location"]


def no_review_add(monkeypatch):
    """The user loses the add permission on the reviews"""
    original = WebixCreateView.has_add_permission

    def has_add_permission(self, request):
        """No review can be added anymore"""
        if self.model is Review:
            return False
        return original(self, request)

    monkeypatch.setattr(WebixCreateView, "has_add_permission", has_add_permission)


@pytest.mark.parametrize("lost", ["permission", "readonly"])
def test_a_kept_step_that_creates_its_record_is_never_discarded_in_silence(admin_client, book, monkeypatch, lost):
    """The review kept with the initial values of the step would be created: losing it stops Finish once"""
    monkeypatch.setattr(BookReviewStep, "get_initial", lambda self: {"reviewer": "Anon", "rating": 3})
    run = new_run(admin_client, book.pk)
    data = {"reviewer": "Anon", "rating": "3", "comment": "", "_step_next": "summary"}
    post_step(admin_client, run, "review", data, book.pk)
    if lost == "permission":
        no_review_add(monkeypatch)
    else:
        monkeypatch.setattr(BookReviewStep, "is_readonly", lambda self: True)

    response = finish(admin_client, run, book.pk)

    assert "_notice=discarded" in response["Location"]
    assert "Review" in admin_client.get(response["Location"]).context["webix_wizard"]["notice"]
    assert not Review.objects.exists()


class CoverForm(WebixModelForm):
    """Only the cover of the book"""

    class Meta:
        model = Book
        fields = ["cover"]


class CoverStep(WebixWizardStep):
    """A step on the cover of the book"""

    id = "cover"
    name = "Cover"
    model = Book
    form_class = CoverForm


def keep_cover_removal(client, book, monkeypatch):
    """A book with a saved cover, the run keeps the removal of the cover"""
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, CoverStep, BookSummaryStep])
    book.cover.save("saved_cover.txt", ContentFile(b"x"))
    run = new_run(client, book.pk)
    post_step(client, run, "cover", {"cover_clean": "1", "_step_next": "summary"}, book.pk)
    return run


def test_finish_writes_a_kept_removal_of_a_saved_file(admin_client, book, monkeypatch):
    """The removal of the cover is the only change of the step: Finish writes it"""
    run = keep_cover_removal(admin_client, book, monkeypatch)

    response = finish(admin_client, run, book.pk)

    book.refresh_from_db()
    assert "_step=" not in response["Location"]
    assert not book.cover


def test_a_kept_removal_of_a_saved_file_is_never_discarded_in_silence(admin_client, book, monkeypatch):
    """The step of the removed cover became read only: Finish stops once and names it"""
    run = keep_cover_removal(admin_client, book, monkeypatch)
    monkeypatch.setattr(CoverStep, "is_readonly", lambda self: True)

    response = finish(admin_client, run, book.pk)

    book.refresh_from_db()
    assert "_notice=discarded" in response["Location"]
    assert "Cover" in admin_client.get(response["Location"]).context["webix_wizard"]["notice"]
    assert book.cover


def test_the_discarded_notice_without_steps_is_not_shown(admin_client, book):
    """Ids of steps that are not there (hidden meanwhile, a copied link) name nothing: no notice"""
    url = wizard_url(book.pk, end=True) + "?_step=title&_notice=discarded&_discarded=zzz"

    assert admin_client.get(url).context["webix_wizard"]["notice"] is None


def test_a_kept_root_step_without_change_permission_opens_from_the_database(admin_client, book, monkeypatch):
    """The change permission on the root lost after Next: the kept step on the root opens read only, as the others"""
    run = new_run(admin_client, book.pk)
    post_step(admin_client, run, "title", {"title": "Kept title", "author": book.author_id}, book.pk)
    monkeypatch.setattr(BookWizardAtEndView, "has_change_permission", lambda self, request, obj=None: False)

    page = admin_client.get(wizard_url(book.pk, end=True) + f"?_step=title&_run={run}")

    assert page.status_code == 200
    assert "Kept title" not in page.content.decode()
    assert "Il barone rampante" in page.content.decode()


def test_a_kept_step_still_shows_the_saved_file(admin_client, book, review):
    """A kept step of a book with a saved cover and no new file shows the saved cover"""
    book.cover.save("saved_cover.txt", ContentFile(b"x"))
    run = new_run(admin_client, book.pk)
    data = {"isbn": book.isbn, "published_year": "1999", "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data, book.pk)

    content = admin_client.get(wizard_url(book.pk, end=True) + f"?_step=details&_run={run}").content.decode()

    assert "saved_cover" in content


class SequelStep(WebixWizardStep):
    """A step on the model of the root that edits another book"""

    id = "sequel"
    model = Book
    form_class = BookDetailsForm

    def get_object(self):
        """The sequel of the book"""
        return Book.objects.filter(title="Sequel").first()


def test_a_step_on_the_model_of_the_root_on_another_record_is_written_on_it(admin_client, book, author, monkeypatch):
    """The step on the sequel writes the sequel: the root keeps its values"""
    sequel = baker.make(Book, title="Sequel", author=author, isbn="111", published_year=1900)
    monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, SequelStep, BookSummaryStep])
    run = new_run(admin_client, book.pk)
    page = admin_client.get(wizard_url(book.pk, end=True) + f"?_step=sequel&_run={run}").content.decode()
    data = {"isbn": "222", "published_year": "1901", "_step_next": "summary"}
    post_step(admin_client, run, "sequel", data, book.pk)

    response = finish(admin_client, run, book.pk)

    sequel.refresh_from_db()
    book.refresh_from_db()
    assert "111" in page
    assert response.status_code == 302
    assert (book.isbn, sequel.isbn) == ("9788804668282", "222")


def test_finish_checks_the_permission_on_the_root_as_in_the_database(admin_client, book, review, monkeypatch):
    """A rule on the saved title: the second step is not checked on the title kept by the first one"""

    def has_change_permission(self, request, obj=None):
        """A locked book cannot be changed"""
        return obj is None or obj.title != "Locked"

    monkeypatch.setattr(BookWizardAtEndView, "has_change_permission", has_change_permission)
    run = new_run(admin_client, book.pk)
    keep_book(admin_client, run, book.pk, "Locked")

    response = finish(admin_client, run, book.pk)

    book.refresh_from_db()
    assert response.status_code == 302
    assert book.title == "Locked"


def broken_delete_files(self, paths):
    """The storage does not answer"""
    raise OSError("storage unavailable")


@pytest.mark.django_db(transaction=True)
def test_a_storage_error_after_the_commit_keeps_the_saved_book(admin_client, author, media, monkeypatch):
    """The temporary files are removed after the commit: an error there keeps the book, its cover and ends the run"""
    run = keep_new_book(admin_client, author, details_data={"cover": cover_file(b"c")})
    monkeypatch.setattr(BookWizardAtEndView, "delete_files", broken_delete_files)

    response = finish(admin_client, run)

    book = Book.objects.get()
    assert response.status_code == 302
    assert book.cover.storage.exists(book.cover.name)
    assert not admin_client.session["django_webix_wizard"]


@pytest.mark.django_db(transaction=True)
def test_a_storage_error_after_the_commit_is_not_written_again(admin_client, book, monkeypatch):
    """Finish sent again after an error of the storage does not create the review twice"""
    url = reverse("app_name:review.wizard_end_create")
    run = admin_client.get(url).content.decode().split("_run=")[1][:32]
    admin_client.post(url + f"?_step=reviewer&_run={run}", {"book": book.pk, "reviewer": "C", "_step_next": "rating"})
    admin_client.post(url + f"?_step=rating&_run={run}", {"rating": "4", "comment": ""})
    monkeypatch.setattr(ReviewWizardAtEndView, "delete_files", broken_delete_files)
    admin_client.post(url + f"?_step=rating&_run={run}", {"_finish": "true"})
    monkeypatch.undo()

    admin_client.post(url + f"?_step=rating&_run={run}", {"_finish": "true"})

    assert Review.objects.count() == 1


def test_a_kept_file_removed_by_the_user_is_not_kept(admin_client, author, media, django_capture_on_commit_callbacks):
    """
    The user removes the kept cover: the summary does not show it, Finish saves no cover. The kept file stays aside
    until Finish, which deletes it with the other kept files
    """
    run = keep_new_book(admin_client, author, details_data={"cover": cover_file(b"c")})
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "cover_clean": "1"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)

    summary = admin_client.get(wizard_url(end=True) + f"?_step=summary&_run={run}").content.decode()
    with django_capture_on_commit_callbacks(execute=True):
        finish(admin_client, run)

    assert "cover.txt" not in summary
    assert not Book.objects.get().cover
    assert run_files(media, run) == []


@pytest.mark.parametrize(
    "file_data, to_check",
    [
        ({}, []),
        ({"cover": "new"}, ["review"]),
        ({"cover_clean": "1"}, ["review"]),
    ],
)
def test_a_kept_file_changes_its_step_only_when_sent_or_removed(
    admin_client, author, monkeypatch, file_data, to_check
):
    """Next again on a step with a kept cover: the cover changes the step only if uploaded again or removed"""
    monkeypatch.setattr(BookReviewStep, "depends_on", ["details"])
    run = new_run(admin_client)
    post_step(admin_client, run, "title", {"title": "T", "author": author.pk, "_step_next": "details"})
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "cover": cover_file(b"c")}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)
    keep_review(admin_client, run)

    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "_step_forward": "true"}
    data.update(chapters_data())
    if file_data.get("cover") == "new":
        file_data = {"cover": cover_file(b"d")}
    data.update(file_data)
    post_step(admin_client, run, "details", data)

    response = admin_client.get(wizard_url(end=True) + f"?_step=review&_run={run}")
    assert [s["id"] for s in response.context["webix_wizard"]["steps"] if s["to_check"]] == to_check


def test_a_lost_connection_while_writing_goes_up(admin_client, author, media, monkeypatch):
    """An error of the database that is not a conflict of values: rollback, saved cover removed, it goes up"""
    run = keep_new_book(admin_client, author, details_data={"cover": cover_file(b"c")})

    def lose_connection(self, *args, **kwargs):
        """The connection drops while saving the review"""
        raise OperationalError("connection lost")

    monkeypatch.setattr(Review, "save", lose_connection)

    with pytest.raises(OperationalError):
        finish(admin_client, run)

    assert not Book.objects.exists()
    assert list((Path(media) / "covers").glob("*")) == []
    assert len(run_files(media, run)) == 1


def test_a_validation_error_of_a_root_step_hook_is_shown_on_its_step(admin_client, author, monkeypatch):
    """pre_forms_valid of a step on the root refuses the values at Finish: the step opens with the error"""

    def refuse(self, view, form, inlines):
        """The details are refused by the step"""
        raise ValidationError("Details refused by the step")

    run = keep_new_book(admin_client, author)
    monkeypatch.setattr(BookDetailsStep, "pre_forms_valid", refuse)

    response = finish(admin_client, run)
    content = response.content.decode()

    assert response.status_code == 200
    assert "value: 'details'" in content
    assert "Details refused by the step" in content
    assert not Book.objects.exists()


def test_a_kept_file_is_closed_before_it_is_deleted(admin_client, author, media, monkeypatch):
    """Some systems do not delete an open file: the kept cover read again by the step is closed before its delete"""
    run = keep_new_book(admin_client, author, details_data={"cover": cover_file(b"old")})
    opened = []
    closed = []
    open_file = FileSystemStorage.open
    delete = FileSystemStorage.delete

    def spy_open(self, name, mode="rb"):
        """Records the files opened from the storage"""
        file = open_file(self, name, mode)
        opened.append(file)
        return file

    def spy_delete(self, name):
        """Records whether the opened files are closed"""
        closed.append(all(file.closed for file in opened))
        delete(self, name)

    monkeypatch.setattr(FileSystemStorage, "open", spy_open)
    monkeypatch.setattr(FileSystemStorage, "delete", spy_delete)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "cover": cover_file(b"new")}
    data.update(chapters_data())

    post_step(admin_client, run, "details", data)

    assert len(opened) > 0
    assert closed == [True]
    assert len(run_files(media, run)) == 1


# ########## post_finish_valid ##########


def test_post_finish_valid_sees_every_step_written(admin_client, author, monkeypatch):
    """post_finish_valid runs once after the steps are written, with their forms and their records"""
    seen = []

    def spy(self, forms):
        """Records what Finish gives to the hook"""
        seen.append((sorted(forms), forms["details"][0].cleaned_data["isbn"], self.root.pk, self.objects["review"].pk))

    monkeypatch.setattr(BookWizardAtEndView, "post_finish_valid", spy)
    run = keep_new_book(admin_client, author)

    finish(admin_client, run)

    assert seen == [(["details", "review", "title"], "555", Book.objects.get().pk, Review.objects.get().pk)]


def test_an_error_of_post_finish_valid_writes_nothing(admin_client, author, monkeypatch):
    """A ValidationError of post_finish_valid undoes every step: the page of Finish says it and the run stays"""

    def refuse(self, forms):
        """The book cannot be confirmed"""
        raise ValidationError("The book cannot be confirmed")

    monkeypatch.setattr(BookWizardAtEndView, "post_finish_valid", refuse)
    run = keep_new_book(admin_client, author)

    response = finish(admin_client, run)

    content = response.content.decode()
    assert response.status_code == 200
    assert "value: 'summary'" in content
    assert "text: 'The book cannot be confirmed'" in content
    assert response.context["webix_wizard"]["steps"][0]["failed"] is False
    assert not Book.objects.exists()
    assert not Review.objects.exists()
    # the run is still there: Finish again writes it
    monkeypatch.setattr(BookWizardAtEndView, "post_finish_valid", lambda self, forms: None)
    finish(admin_client, run)
    assert Book.objects.count() == 1


def test_post_finish_valid_without_steps_to_write(admin_client, book, review, monkeypatch):
    """Finish of a saved book with nothing kept: the hook runs with no form, its error is the notice of the page"""
    seen = []

    def refuse(self, forms):
        """Records the forms, then refuses"""
        seen.append(forms)
        raise ValidationError("Nothing to confirm")

    monkeypatch.setattr(BookWizardAtEndView, "post_finish_valid", refuse)
    run = new_run(admin_client, book.pk)

    response = finish(admin_client, run, book.pk)

    content = response.content.decode()
    assert seen == [{}]
    assert response.status_code == 200
    assert "value: 'summary'" in content
    assert "text: 'Nothing to confirm'" in content
