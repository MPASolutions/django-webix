"""Steps skipped by the user, with the Skip button of a step or with <prefix>wizard_skip() of a page.

A skipped step does not block the steps after it, Back and Next pass over it, Finish neither validates nor writes it
and the summary says it was skipped. The skips live in the session: under the run saving at the end, under the root
saving at every step.
"""

import pytest
from django.core.exceptions import ValidationError
from tests.app_name.forms import ReviewForm
from tests.app_name.models import Book, Review
from tests.app_name.views import BookDetailsStep, BookReviewStep, BookTitleStep, BookWizardAtEndView, BookWizardView
from tests.test_wizard import chapters_data, user_with, wizard_url
from tests.test_wizard_finish import finish, keep_book, new_run, post_step

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("english")]


@pytest.fixture(autouse=True)
def skippable(monkeypatch):
    """The details and the review can be skipped, from the page only: no Skip button"""
    for step_class in (BookDetailsStep, BookReviewStep):
        monkeypatch.setattr(step_class, "skippable", True)
        monkeypatch.setattr(step_class, "skip_button", False)


def keep_title(client, author, run, extra=None):
    """Keeps the title of a new book, with the skips of extra"""
    data = {"title": "T", "author": author.pk, "_step_next": "details"}
    data.update(extra or {})
    return post_step(client, run, "title", data)


def skipped_steps(response):
    """Ids of the steps the bar shows as skipped"""
    return [step["id"] for step in response.context["webix_wizard"]["steps"] if step["skipped"]]


def test_next_passes_over_a_step_skipped_by_the_page(admin_client, author):
    """The page skips the details with Next: the review opens, the bar marks the details skipped"""
    run = new_run(admin_client)

    response = keep_title(admin_client, author, run, {"_skip": "details", "_step_forward": "true"})

    assert response["Location"] == wizard_url(end=True) + f"?_step=review&_run={run}"
    response = admin_client.get(response["Location"])
    assert skipped_steps(response) == ["details"]
    wizard = response.context["webix_wizard"]
    assert wizard["previous_step"] == "title"
    assert "Step 2: Details (skipped)" in [step["tooltip"] for step in wizard["steps"]]
    assert "dw_wizard_step_skipped" in response.content.decode()


def test_without_forward_the_step_asked_opens_even_if_skipped(admin_client, author):
    """A click on the bar opens the skipped step: only Next and Skip pass over it"""
    run = new_run(admin_client)

    response = keep_title(admin_client, author, run, {"_skip": "details"})

    assert response["Location"] == wizard_url(end=True) + f"?_step=details&_run={run}"


def test_finish_does_not_write_a_skipped_step(admin_client, author, monkeypatch):
    """The review is skipped: Finish writes the book without it, and the run leaves its skips"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)
    post_step(admin_client, run, "review", {"_skip_only": "true", "_skip": "review", "_step_next": "summary"})

    response = finish(admin_client, run)

    assert response.status_code == 302
    assert Book.objects.count() == 1
    assert not Review.objects.exists()
    assert admin_client.session.get("django_webix_wizard_skipped", {}) == {}


def test_a_kept_step_that_is_skipped_is_not_written(admin_client, author):
    """The review was kept, then skipped: Finish does not write it"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)
    post_step(
        admin_client, run, "review", {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary"}
    )
    post_step(admin_client, run, "summary", {"_skip_only": "true", "_skip": "review", "_step_next": "summary"})

    finish(admin_client, run)

    assert Book.objects.count() == 1
    assert not Review.objects.exists()


def test_filling_a_skipped_step_asks_it_again(admin_client, author):
    """The user opens the skipped review from the bar and fills it: it is no longer skipped and Finish writes it"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run)
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    post_step(admin_client, run, "details", data)
    post_step(admin_client, run, "review", {"_skip_only": "true", "_skip": "review", "_step_next": "summary"})

    post_step(
        admin_client, run, "review", {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary"}
    )

    response = admin_client.get(wizard_url(end=True) + f"?_step=summary&_run={run}")
    assert skipped_steps(response) == []
    finish(admin_client, run)
    assert Review.objects.count() == 1


def test_unskip_asks_a_step_again(admin_client, author):
    """_unskip of a page (the field that skipped it changed back) asks the step again"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run, {"_skip": "review"})

    keep_title(admin_client, author, run, {"_unskip": "review"})

    response = admin_client.get(wizard_url(end=True) + f"?_step=details&_run={run}")
    assert skipped_steps(response) == []


def test_only_the_skippable_steps_are_skipped(admin_client, author):
    """An unknown id, a step without a form or a step not skippable is not kept: a POST cannot pass over it"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run)

    post_step(admin_client, run, "details", {"_skip_only": "true", "_skip": "unknown,summary,title,review"})

    response = admin_client.get(wizard_url(end=True) + f"?_step=details&_run={run}")
    assert skipped_steps(response) == ["review"]


def test_the_summary_says_the_step_was_skipped(admin_client, author):
    """The summary has the sections of the skipped steps, without their values"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run, {"_skip": "details,review"})

    response = admin_client.get(wizard_url(end=True) + f"?_step=summary&_run={run}")

    summary = response.context["summary"]
    assert [section["id"] for section in summary if section.get("skipped")] == ["details", "review"]
    assert "Step skipped" in response.content.decode()


def test_saving_at_every_step_the_skips_belong_to_the_root(admin_client, book, review):
    """Saving at every step the skips of a book last for its next requests, and not for another book"""
    data = {"title": book.title, "author": book.author_id, "_step_next": "details", "_skip": "details"}
    data["_step_forward"] = "true"

    response = admin_client.post(wizard_url(book.pk) + "?_step=title", data)

    assert response["Location"] == wizard_url(book.pk) + "?_step=review"
    response = admin_client.get(wizard_url(book.pk) + "?_step=summary")
    assert skipped_steps(response) == ["details"]
    other = Book.objects.create(title="Other", author=book.author, isbn="1", published_year=1950)
    response = admin_client.get(wizard_url(other.pk) + "?_step=summary")
    assert skipped_steps(response) == []


def test_the_skip_button_is_only_on_a_skippable_step_that_wants_it(admin_client, book, review, monkeypatch):
    """Skip is drawn next to Next on a skippable step with skip_button, with its text"""
    content = admin_client.get(wizard_url(book.pk) + "?_step=review").content.decode()
    assert "wizard_skip'" not in content

    monkeypatch.setattr(BookReviewStep, "skip_button", True)
    monkeypatch.setattr(BookReviewStep, "label_skip", "No review")
    content = admin_client.get(wizard_url(book.pk) + "?_step=review").content.decode()

    toolbar = content[content.index("id: 'main_toolbar_form'") :]
    skip = toolbar.index("id: 'app_name_book_wizard_wizard_skip'")
    assert toolbar.index("id: 'app_name_book_wizard_wizard_back'") < skip
    assert skip < toolbar.index("id: 'app_name_book_wizard_wizard_next'")
    assert "label: 'No review'" in toolbar


def test_is_skipped_can_decide_from_the_data(admin_client, author, monkeypatch):
    """A project overrides is_skipped(): the details are skipped by a rule, without the session"""
    monkeypatch.setattr(BookDetailsStep, "is_skipped", lambda self: True)
    run = new_run(admin_client)

    response = keep_title(admin_client, author, run, {"_step_forward": "true"})

    assert response["Location"] == wizard_url(end=True) + f"?_step=review&_run={run}"


def test_the_skips_go_with_the_requests_of_the_page(admin_client, book):
    """The save of a step, Finish and the skips alone send the skips asked by the page"""
    content = admin_client.get(wizard_url(book.pk, end=True) + "?_step=title").content.decode()

    # the save of the step (wizard_save.js), then Finish and the skips alone (wizard_steps.js)
    assert "var skip_data = app_name_book_wizard_wizard_skip_data();" in content
    assert content.count("var data = app_name_book_wizard_wizard_skip_data();") == 2
    assert "function app_name_book_wizard_wizard_skip(step_id, skip)" in content


def test_an_old_page_keeps_no_skip(admin_client, author):
    """A page older than the last kept step is not kept, its skips neither"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run)

    response = post_step(admin_client, run, "details", {"_skip_only": "true", "_skip": "review", "_version": "0"})

    assert "_notice=changed" in response["Location"]
    assert admin_client.session.get("django_webix_wizard_skipped", {}) == {}


def test_the_warnings_of_a_skipped_step_leave_it_skipped(admin_client, author, monkeypatch):
    """The user fills a skipped step and closes the warnings: the step is still skipped until it is kept"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run, {"_skip": "details,review"})
    monkeypatch.setattr(ReviewForm, "warnings_clean", lambda self: [("comment", "Check")], raising=False)
    data = {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary", "warnings_enabled": "true"}

    response = post_step(admin_client, run, "review", data)

    assert response.status_code == 200
    assert "Check" in response.content.decode()
    response = admin_client.get(wizard_url(end=True) + f"?_step=summary&_run={run}")
    assert skipped_steps(response) == ["details", "review"]


def test_finish_refuses_a_creation_with_every_root_step_skipped(admin_client, author, monkeypatch):
    """The steps on the root skipped by a POST: Finish writes nothing and opens the first step on the root"""
    monkeypatch.setattr(BookTitleStep, "skippable", True)
    seen = []
    monkeypatch.setattr(BookWizardAtEndView, "post_finish_valid", lambda self, forms: seen.append(forms))
    run = new_run(admin_client)
    post_step(
        admin_client, run, "title", {"_skip_only": "true", "_skip": "title,details,review", "_step_next": "summary"}
    )

    response = finish(admin_client, run)

    assert response["Location"] == wizard_url(end=True) + f"?_step=title&_run={run}&_notice=unavailable"
    assert seen == []
    assert not Book.objects.exists()


def test_an_error_of_post_finish_valid_with_root_steps_unchanged(admin_client, book, review, monkeypatch):
    """Root steps kept unchanged write nothing: the error of post_finish_valid is the notice of the page"""

    def refuse(self, forms):
        """The book cannot be confirmed"""
        raise ValidationError("The book cannot be confirmed")

    monkeypatch.setattr(BookWizardAtEndView, "post_finish_valid", refuse)
    run = new_run(admin_client, book.pk)
    keep_book(admin_client, run, book.pk, book.title)

    response = finish(admin_client, run, book.pk)

    content = response.content.decode()
    assert response.status_code == 200
    assert "value: 'summary'" in content
    assert "text: 'The book cannot be confirmed'" in content
    assert [step["id"] for step in response.context["webix_wizard"]["steps"] if step["failed"]] == []


def test_finish_saving_each_step_opens_a_step_still_to_fill(admin_client, book, monkeypatch):
    """Finish of a book without its review: the review opens, post_finish_valid does not run"""
    seen = []
    monkeypatch.setattr(BookWizardView, "post_finish_valid", lambda self, forms: seen.append(forms))

    response = admin_client.post(wizard_url(book.pk) + "?_step=summary", {"_finish": "true"})

    assert response["Location"] == wizard_url(book.pk) + "?_step=review&_notice=unavailable"
    assert seen == []


def test_a_step_the_user_cannot_fill_does_not_block_finish(client, book, monkeypatch):
    """Without the add permission of the review the step is read only: Finish leaves the wizard, it is not asked"""
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    seen = []
    monkeypatch.setattr(BookWizardView, "post_finish_valid", lambda self, forms: seen.append(forms))
    user_with(client, "editor", "view_book", "change_book", "view_review")

    response = client.get(wizard_url(book.pk) + "?_step=summary")
    assert response.context["webix_wizard"]["step"]["id"] == "summary"
    response = client.post(wizard_url(book.pk) + "?_step=summary", {"_finish": "true"})

    assert "_notice" not in response["Location"]
    assert seen == [{}]


def test_next_from_a_skipped_step_does_not_send_it(admin_client, author):
    """A skipped step opened from the bar counts as done for Next: the page moves on without sending it"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run, {"_skip": "details,review"})

    content = admin_client.get(wizard_url(end=True) + f"?_step=review&_run={run}").content.decode()

    assert "(false && previous_steps.indexOf(step_id) == -1)" in content


def test_no_skip_button_before_the_root_saving_at_every_step(admin_client, book, monkeypatch):
    """Saving at every step a skip before the root exists would last for its request: no Skip button there"""
    monkeypatch.setattr(BookTitleStep, "skippable", True)
    monkeypatch.setattr(BookTitleStep, "skip_button", True)

    assert "wizard_skip'" not in admin_client.get(wizard_url()).content.decode()
    assert "wizard_skip'" in admin_client.get(wizard_url(book.pk) + "?_step=title").content.decode()
    assert "wizard_skip'" in admin_client.get(wizard_url(end=True)).content.decode()


def test_a_step_no_longer_skippable_is_asked_again(admin_client, author, monkeypatch):
    """The skips of the session are checked too: a step that is no longer skippable is asked again"""
    run = new_run(admin_client)
    keep_title(admin_client, author, run, {"_skip": "review"})
    monkeypatch.setattr(BookReviewStep, "skippable", False)

    response = admin_client.get(wizard_url(end=True) + f"?_step=details&_run={run}")

    assert skipped_steps(response) == []
