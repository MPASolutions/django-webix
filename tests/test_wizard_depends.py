"""Steps that depend on the steps before them: a change of a step asks to check the steps that depend on it.

The details of the book depend on its title, the review on the details. A changed title marks the details to check
when they are already filled; only Next or Finish of the details, valid, confirm them, and Finish opens a step still
to check instead of writing. The state lives in the session, under the run saving at the end and under the root
saving at every step.
"""

import pytest
from django import forms
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from model_bakery import baker
from tests.app_name.forms import ReviewForm
from tests.app_name.models import Author, Book, Review
from tests.app_name.views import (
    BookDetailsStep,
    BookReviewStep,
    BookSummaryStep,
    BookTitleStep,
    BookWizardAtEndView,
    BookWizardView,
)
from tests.test_wizard import chapters_data, wizard_url
from tests.test_wizard_finish import finish, keep_review, new_run, no_review_change, post_step

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("english")]


@pytest.fixture(autouse=True)
def depends(monkeypatch):
    """The details depend on the title field of the first step, the review on any change of the details"""
    monkeypatch.setattr(BookDetailsStep, "depends_on", {"title": ["title"]})
    monkeypatch.setattr(BookReviewStep, "depends_on", ["details"])


@pytest.fixture
def full_book(book, review, chapters):
    """A book with its review and three chapters: every step is done"""
    return book


def title_data(book, **values):
    """Data of the title step of a saved book, with the values given"""
    data = {"title": book.title, "author": book.author_id}
    data.update(values)
    return data


def details_data(book, **values):
    """Data of the details step of a saved book and its chapters, with the values given"""
    rows = []
    for chapter in book.chapters.all():
        rows.append({"id": chapter.pk, "book": book.pk, "number": chapter.number, "title": chapter.title})
    data = {"isbn": book.isbn, "published_year": str(book.published_year)}
    data.update(chapters_data(rows, initial=len(rows)))
    data.update(values)
    return data


def review_data(**values):
    """Data of the review step"""
    data = {"reviewer": "Critic A", "rating": "5", "comment": "Capolavoro"}
    data.update(values)
    return data


def send(client, book, step, data, step_next, forward=True):
    """Sends a step of the wizard that saves at every step: forward is Next, without it Back or the bar"""
    data = dict(data, _step_next=step_next)
    if forward:
        data["_step_forward"] = "true"
    return client.post(wizard_url(book.pk) + f"?_step={step}", data)


def to_check(client, url):
    """Ids of the steps the bar shows to check, on the page of url"""
    response = client.get(url)
    return [step["id"] for step in response.context["webix_wizard"]["steps"] if step["to_check"]]


# ########## Configuration ##########


@pytest.mark.parametrize(
    "step_class, depends_on",
    [
        (BookDetailsStep, {"unknown": ["title"]}),
        (BookDetailsStep, ["review"]),
        (BookDetailsStep, ["details"]),
        (BookTitleStep, {"details": ["isbn"]}),
    ],
)
def test_a_step_depends_only_on_steps_before_it(admin_client, monkeypatch, step_class, depends_on):
    """A step that is not in the wizard, the step itself or a step after it is refused"""
    monkeypatch.setattr(step_class, "depends_on", depends_on)

    with pytest.raises(ImproperlyConfigured):
        admin_client.get(wizard_url())


# ########## Save at every step ##########


def test_a_declared_field_changed_marks_the_dependent_step(admin_client, full_book):
    """The title changed: the details are to check, the review is not marked before the details are confirmed"""
    response = send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    assert response.status_code == 302
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=details") == ["details"]


def test_a_field_not_declared_does_not_mark_the_dependent_step(admin_client, full_book):
    """Only the author changed: the details depend on the title only"""
    other = baker.make(Author, name="Primo Levi")

    send(admin_client, full_book, "title", title_data(full_book, author=other.pk), "details")

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=details") == []


def test_a_step_not_changed_does_not_mark_the_dependent_step(admin_client, full_book):
    """Next on the title without changes saves nothing and asks nothing"""
    send(admin_client, full_book, "title", title_data(full_book), "details")

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=details") == []


def test_a_dependent_step_never_filled_is_not_marked(admin_client, book, monkeypatch):
    """The review does not exist yet: there is nothing to check, the user fills it anyway"""
    monkeypatch.setattr(BookReviewStep, "depends_on", {"title": ["title"]})

    send(admin_client, book, "title", title_data(book, title="Il visconte dimezzato"), "details")

    assert to_check(admin_client, wizard_url(book.pk) + "?_step=details") == ["details"]


def test_the_page_of_a_step_to_check_says_why_and_sends_next(admin_client, full_book):
    """The bar marks the step, the page names the changed step and the button to press, and Next always sends"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    response = admin_client.get(wizard_url(full_book.pk) + "?_step=details")

    content = response.content.decode()
    wizard = response.context["webix_wizard"]
    assert wizard["step"]["to_check"] is True
    assert wizard["to_check_notice"] == "The step Title changed: check this step and press Next: the review"
    assert "dw_wizard_step_to_check" in content
    assert "Step 2: Details (to check)" in [step["tooltip"] for step in wizard["steps"]]
    # the page sets wizard_changed once more than a page with nothing to check
    other = admin_client.get(wizard_url(full_book.pk) + "?_step=title").content.decode()
    assert content.count("wizard_changed = true;") == other.count("wizard_changed = true;") + 1
    # the step is still done: the steps after it stay reachable
    assert [step["reachable"] for step in wizard["steps"]] == [True, True, True, True]


def test_next_confirms_the_step_to_check(admin_client, full_book):
    """Next on the details, valid and without changes, confirms them"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    response = send(admin_client, full_book, "details", details_data(full_book), "review")

    assert response["Location"] == wizard_url(full_book.pk) + "?_step=review"
    assert to_check(admin_client, response["Location"]) == []


def test_back_does_not_confirm_the_step_to_check(admin_client, full_book):
    """Back sends the details (the page always sends a step to check) but leaves them to check"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    response = send(admin_client, full_book, "details", details_data(full_book), "title", forward=False)

    assert response["Location"] == wizard_url(full_book.pk) + "?_step=title"
    assert to_check(admin_client, response["Location"]) == ["details"]


def test_a_click_on_the_bar_does_not_confirm_the_step_to_check(admin_client, full_book):
    """The bar opens another step without the direction of Next: the step stays to check"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    send(admin_client, full_book, "details", details_data(full_book), "summary", forward=False)

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=summary") == ["details"]


def test_finish_opens_the_step_to_check(admin_client, full_book, monkeypatch):
    """Finish from the summary does not run post_finish_valid while a step is to check: it opens that step"""
    seen = []
    monkeypatch.setattr(BookWizardView, "post_finish_valid", lambda self, forms: seen.append(forms))
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    response = admin_client.post(wizard_url(full_book.pk) + "?_step=summary", {"_finish": "true"})

    assert response["Location"] == wizard_url(full_book.pk) + "?_step=details"
    assert seen == []


def test_finish_from_the_step_to_check_confirms_it(admin_client, full_book, monkeypatch):
    """Finish is a confirmation too: from the step to check, valid, the wizard ends"""
    seen = []
    monkeypatch.setattr(BookWizardView, "post_finish_valid", lambda self, forms: seen.append(list(forms)))
    monkeypatch.setattr(BookReviewStep, "depends_on", {"title": ["title"]})
    monkeypatch.setattr(BookDetailsStep, "depends_on", None)
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    response = send(admin_client, full_book, "review", review_data(), "_finish")

    assert response["Location"].startswith(reverse("app_name:book.list"))
    assert seen == [["review"]]


def test_a_chain_marks_the_next_step_only_when_the_step_before_is_confirmed_with_changes(admin_client, full_book):
    """Title, details, review: the review is marked when the details change, not when the title does"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")
    send(admin_client, full_book, "details", details_data(full_book), "review")
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == []

    send(admin_client, full_book, "title", title_data(full_book, title="Il cavaliere inesistente"), "details")
    send(admin_client, full_book, "details", details_data(full_book, isbn="111"), "review")

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == ["review"]


def test_a_changed_inline_counts_as_a_field_named_by_its_prefix(admin_client, full_book, monkeypatch):
    """The review depends on the chapters only: a renamed chapter marks it, the isbn does not"""
    monkeypatch.setattr(BookReviewStep, "depends_on", {"details": ["chapters"]})
    send(admin_client, full_book, "details", details_data(full_book, isbn="111"), "review")
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == []

    data = details_data(full_book)
    data["chapters-0-title"] = "Renamed"
    send(admin_client, full_book, "details", data, "review")

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == ["review"]


@pytest.mark.parametrize("rule", ["is_skipped", "is_hidden", "is_readonly"])
def test_a_skipped_hidden_or_read_only_step_is_not_marked(admin_client, full_book, monkeypatch, rule):
    """Nothing to check on a step that Finish does not write: it is not marked and does not block Finish"""
    monkeypatch.setattr(BookDetailsStep, rule, lambda self: True)

    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "summary")

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=summary") == []
    response = admin_client.post(wizard_url(full_book.pk) + "?_step=summary", {"_finish": "true"})
    assert response["Location"].startswith(reverse("app_name:book.list"))


@pytest.mark.parametrize("rule", ["is_skipped", "is_hidden", "is_readonly"])
def test_a_step_to_check_that_becomes_skipped_hidden_or_read_only_is_ignored(
    admin_client, full_book, monkeypatch, rule
):
    """The state stays in the session, but a step that Finish does not write no longer blocks it"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")
    monkeypatch.setattr(BookDetailsStep, rule, lambda self: True)

    response = admin_client.post(wizard_url(full_book.pk) + "?_step=summary", {"_finish": "true"})

    assert response["Location"].startswith(reverse("app_name:book.list"))


def test_a_step_to_check_the_user_can_no_longer_save_is_ignored(admin_client, full_book, monkeypatch):
    """The change permission on the review lost after it was marked: its Next is refused, it does not block Finish"""
    monkeypatch.setattr(BookReviewStep, "depends_on", {"title": ["title"]})
    monkeypatch.setattr(BookDetailsStep, "depends_on", None)
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")
    no_review_change(monkeypatch)

    response = admin_client.post(wizard_url(full_book.pk) + "?_step=summary", {"_finish": "true"})

    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=summary") == []
    assert response["Location"] != wizard_url(full_book.pk) + "?_step=review"
    assert response["Location"].startswith(reverse("app_name:book.list"))


def test_the_hook_of_the_step_receives_the_changed_fields(admin_client, full_book, monkeypatch):
    """on_dependency_changed receives the step and its changed fields; without the default nothing is marked"""
    seen = []
    monkeypatch.setattr(
        BookDetailsStep, "on_dependency_changed", lambda self, step_id, fields: seen.append((step_id, fields))
    )
    monkeypatch.setattr(BookDetailsStep, "depends_on", ["title"])

    send(admin_client, full_book, "title", title_data(full_book, title="Other", is_reading="on"), "details")

    assert seen == [("title", ["title", "is_reading"])]
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=details") == []


class ReadingReviewForm(ReviewForm):
    """The rating of a book being read goes up to 3: the choice depends on the first step"""

    rating = forms.TypedChoiceField(coerce=int)

    def __init__(self, *args, **kwargs):
        """Choices of the rating from the book of the review, as it is in the database"""
        super().__init__(*args, **kwargs)
        top = 5
        if self.instance.book_id is not None and Book.objects.get(pk=self.instance.book_id).is_reading:
            top = 3
        self.fields["rating"].choices = [(value, str(value)) for value in range(1, top + 1)]


def test_a_choice_no_longer_allowed_keeps_the_step_to_check(admin_client, full_book, monkeypatch):
    """The book is now being read: the saved rating 5 is refused, the review stays to check until it is fixed"""
    monkeypatch.setattr(BookReviewStep, "form_class", ReadingReviewForm)
    monkeypatch.setattr(BookReviewStep, "depends_on", {"title": ["is_reading"]})
    monkeypatch.setattr(BookDetailsStep, "depends_on", None)
    send(admin_client, full_book, "title", title_data(full_book, is_reading="on"), "details")
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == ["review"]

    response = send(admin_client, full_book, "review", review_data(), "summary")

    assert response.status_code == 200
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == ["review"]
    send(admin_client, full_book, "review", review_data(rating="3"), "summary")
    assert to_check(admin_client, wizard_url(full_book.pk) + "?_step=review") == []
    assert Review.objects.get().rating == 3


def test_the_state_saving_at_every_step_lives_under_the_root(admin_client, full_book):
    """The steps to check are in the session under the key of the root, as the skips"""
    send(admin_client, full_book, "title", title_data(full_book, title="Il visconte dimezzato"), "details")

    key = f"tests.app_name.views.BookWizardView.app_name.book:{full_book.pk}"
    assert admin_client.session["django_webix_wizard_to_check"] == {key: {"details": ["title"]}}


# ########## Save at the end ##########


def keep_new_book(client, author):
    """A run with every step kept: title, details, review"""
    run = new_run(client)
    post_step(client, run, "title", {"title": "T", "author": author.pk, "_step_next": "details"})
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data([{"number": "1", "title": "Uno"}]))
    post_step(client, run, "details", data)
    keep_review(client, run)
    return run


def at_end_to_check(client, run, step):
    """Ids of the steps to check, on the page of a step of the run"""
    return to_check(client, wizard_url(end=True) + f"?_step={step}&_run={run}")


def test_at_the_end_the_kept_data_is_compared_field_by_field(admin_client, author):
    """The same title sent again changes nothing; another title marks the details kept"""
    run = keep_new_book(admin_client, author)

    post_step(admin_client, run, "title", {"title": "T", "author": author.pk, "_step_next": "details"})
    assert at_end_to_check(admin_client, run, "details") == []

    post_step(admin_client, run, "title", {"title": "T2", "author": author.pk, "_step_next": "details"})
    assert at_end_to_check(admin_client, run, "details") == ["details"]
    key = f"tests.app_name.views.BookWizardAtEndView.app_name.book:{run}"
    assert admin_client.session["django_webix_wizard_to_check"] == {key: {"details": ["title"]}}


def test_at_the_end_a_step_not_kept_is_compared_with_its_record(admin_client, full_book):
    """Updating a book the title is not kept by the run: the changed title is measured on the saved book"""
    run = new_run(admin_client, full_book.pk)
    details = dict(details_data(full_book), _step_next="review")
    post_step(admin_client, run, "details", details, full_book.pk)

    post_step(
        admin_client, run, "title", dict(title_data(full_book, title="Other"), _step_next="details"), full_book.pk
    )

    url = wizard_url(full_book.pk, end=True) + f"?_step=details&_run={run}"
    assert to_check(admin_client, url) == ["details"]


def test_at_the_end_a_dependent_step_not_kept_is_not_marked(admin_client, author):
    """A new book: the details are not kept yet, so the title marks nothing"""
    run = new_run(admin_client)

    post_step(admin_client, run, "title", {"title": "T", "author": author.pk, "_step_next": "details"})
    post_step(admin_client, run, "title", {"title": "T2", "author": author.pk, "_step_next": "details"})

    assert at_end_to_check(admin_client, run, "details") == []


def test_at_the_end_finish_opens_the_step_to_check_then_writes(admin_client, author):
    """Finish writes nothing while the details are to check; confirmed by Next, Finish writes the book"""
    run = keep_new_book(admin_client, author)
    post_step(admin_client, run, "title", {"title": "T2", "author": author.pk, "_step_next": "details"})

    response = finish(admin_client, run)

    assert response["Location"] == wizard_url(end=True) + f"?_step=details&_run={run}"
    assert not Book.objects.exists()
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "_step_forward": "true"}
    data.update(chapters_data([{"number": "1", "title": "Uno"}]))
    post_step(admin_client, run, "details", data)
    response = finish(admin_client, run)
    assert response["Location"].startswith(reverse("app_name:book.list"))
    assert Book.objects.get().title == "T2"
    assert admin_client.session.get("django_webix_wizard_to_check", {}) == {}


def test_at_the_end_back_does_not_confirm_and_a_chain_waits(admin_client, author):
    """Back keeps the details changed but to check; the review is marked by their change, not by the title"""
    run = keep_new_book(admin_client, author)
    post_step(admin_client, run, "title", {"title": "T2", "author": author.pk, "_step_next": "details"})
    assert at_end_to_check(admin_client, run, "review") == ["details"]

    data = {"isbn": "556", "published_year": "1959", "_step_next": "title"}
    data.update(chapters_data([{"number": "1", "title": "Uno"}]))
    post_step(admin_client, run, "details", data)

    assert at_end_to_check(admin_client, run, "review") == ["details", "review"]


def test_at_the_end_finish_from_the_step_that_changed_opens_the_dependent_step(admin_client, author):
    """Finish from the title just changed: the title is kept, the details to check open"""
    run = keep_new_book(admin_client, author)

    response = post_step(admin_client, run, "title", {"title": "T2", "author": author.pk, "_step_next": "_finish"})

    assert response["Location"] == wizard_url(end=True) + f"?_step=details&_run={run}"
    assert not Book.objects.exists()


def test_at_the_end_the_wizard_without_depends_on_is_unchanged(admin_client, author, monkeypatch):
    """Without depends_on a changed title marks nothing and Finish writes"""
    monkeypatch.setattr(BookDetailsStep, "depends_on", None)
    monkeypatch.setattr(BookReviewStep, "depends_on", None)
    run = keep_new_book(admin_client, author)
    post_step(admin_client, run, "title", {"title": "T2", "author": author.pk, "_step_next": "details"})

    response = finish(admin_client, run)

    assert response["Location"].startswith(reverse("app_name:book.list"))


class ReviewFirstStep(BookReviewStep):
    """The review before the details"""

    depends_on = None


class DetailsAfterReviewStep(BookDetailsStep):
    """The details depend on the rating of the review"""

    depends_on = {"review": ["rating"]}


@pytest.mark.parametrize("lost", ["permission", "readonly"])
def test_at_the_end_a_step_confirmed_on_discarded_changes_is_to_check(admin_client, full_book, monkeypatch, lost):
    """
    The details confirmed after a new rating, then the review can no longer be saved: Finish discards the rating and
    opens the details to check instead of writing them as if the rating were saved
    """
    monkeypatch.setattr(
        BookWizardAtEndView, "steps", [BookTitleStep, ReviewFirstStep, DetailsAfterReviewStep, BookSummaryStep]
    )
    run = new_run(admin_client, full_book.pk)
    details = dict(details_data(full_book), _step_next="summary", _step_forward="true")
    post_step(admin_client, run, "details", details, full_book.pk)
    review = dict(review_data(rating="1"), _step_next="details", _step_forward="true")
    post_step(admin_client, run, "review", review, full_book.pk)
    post_step(admin_client, run, "details", dict(details, isbn="999"), full_book.pk)
    if lost == "permission":
        no_review_change(monkeypatch)
    else:
        monkeypatch.setattr(ReviewFirstStep, "is_readonly", lambda self: True)

    response = finish(admin_client, run, full_book.pk)

    full_book.refresh_from_db()
    assert response["Location"].startswith(wizard_url(full_book.pk, end=True) + f"?_step=details&_run={run}&")
    assert full_book.isbn == "9788804668282"
    post_step(admin_client, run, "details", dict(details, isbn="999"), full_book.pk)
    response = finish(admin_client, run, full_book.pk)
    full_book.refresh_from_db()
    assert "_step=" not in response["Location"]
    assert full_book.isbn == "999"
    assert Review.objects.get().rating == 5
