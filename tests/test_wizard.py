"""Wizard of forms in sequence: one page per step, each step with its form, model and inlines.

The book wizard of the test app has four steps: title and author of the book, details of the same book with its
chapters, a review linked to the book, the summary. `BookWizardView` saves at every step, `BookWizardAtEndView`
keeps the steps in the session and writes them with Finish.
"""

import os
import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from django import forms
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.auth.models import Permission, User
from django.contrib.messages import get_messages
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from django.utils.html import escape, escapejs
from django_webix.views import WebixCreateView, WebixWizardTemplateStep
from django_webix.views.generic.signals import django_webix_view_post_save
from django_webix.views.generic.wizard import RUN_ACTIVITY_FILE, RUN_ACTIVITY_REFRESH
from model_bakery import baker
from tests.app_name.forms import BookDetailsForm, BookTitleForm, ReviewForm
from tests.app_name.models import Book, Genre, Review
from tests.app_name.views import (
    BookCreateView,
    BookDetailsStep,
    BookReviewStep,
    BookSummaryStep,
    BookTitleStep,
    BookUpdateView,
    BookWizardAtEndView,
    BookWizardView,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("english")]


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    """Uploaded and temporary files in a folder of the test"""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def wizard_url(pk=None, end=False):
    """Url of the book wizard that saves at every step, or at the end"""
    name = "wizard_end" if end else "wizard"
    if pk is None:
        return reverse(f"app_name:book.{name}_create")
    return reverse(f"app_name:book.{name}_update", kwargs={"pk": pk})


def chapters_data(rows=(), initial=0):
    """Management form and rows of the chapters inline"""
    data = {
        "chapters-TOTAL_FORMS": str(len(rows)),
        "chapters-INITIAL_FORMS": str(initial),
        "chapters-MIN_NUM_FORMS": "0",
        "chapters-MAX_NUM_FORMS": "1000",
    }
    for index, row in enumerate(rows):
        for key, value in row.items():
            data[f"chapters-{index}-{key}"] = value
    return data


def run_of(response):
    """Id of the run in the url of a redirect"""
    return response["Location"].split("_run=")[1].split("&")[0]


# ########## Configuration ##########


@pytest.mark.parametrize("step_id", ["Title", "ti-tle", "_title", None])
def test_steps_need_a_valid_id(admin_client, monkeypatch, step_id):
    """The id goes in the url and in the Webix ids: only [a-z0-9_], not starting with _"""
    monkeypatch.setattr(BookTitleStep, "id", step_id)
    with pytest.raises(ImproperlyConfigured):
        admin_client.get(wizard_url())


def test_steps_need_a_unique_id(admin_client, monkeypatch):
    """Two steps with the same id are refused"""
    monkeypatch.setattr(BookDetailsStep, "id", "title")
    with pytest.raises(ImproperlyConfigured):
        admin_client.get(wizard_url())


def test_save_at_the_end_refuses_cookie_sessions(admin_client, settings):
    """A cookie session cannot keep the steps"""
    settings.SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
    with pytest.raises(ImproperlyConfigured):
        admin_client.get(wizard_url(end=True))


def test_steps_bar_needs_a_valid_step_label(admin_client, monkeypatch):
    """The steps bar shows the number and the name, only the number or only the name"""
    monkeypatch.setattr(BookWizardView, "step_label", "icon")
    with pytest.raises(ImproperlyConfigured):
        admin_client.get(wizard_url())


def test_steps_are_numbered_among_the_visible_ones(admin_client, book, monkeypatch):
    """A hidden step leaves no gap in the numbers of the steps bar"""
    monkeypatch.setattr(BookDetailsStep, "is_hidden", lambda self: True)
    response = admin_client.get(wizard_url(book.pk) + "?_step=review")
    steps = response.context["webix_wizard"]["steps"]

    assert [(step["id"], step["number"]) for step in steps] == [("title", 1), ("review", 2), ("summary", 3)]
    assert steps[1]["tooltip"] == "Step 2: Review"
    assert response.context["webix_wizard"]["step_label"] == "number_name"


# ########## Save at every step ##########


def test_create_opens_the_first_step(admin_client):
    """Without a root the first step opens and the steps after it are disabled"""
    response = admin_client.get(wizard_url())
    content = response.content.decode()

    assert response.status_code == 200
    assert "wizard-steps-bar" in content
    assert "value: 'title'" in content
    assert "Title and author of the book" in content
    for step_id in ("details", "review", "summary"):
        assert f"disableOption('{step_id}')" in content


def test_next_creates_the_root_and_opens_the_next_step(admin_client, author):
    """Next on the first step creates the book and goes to its update url"""
    response = admin_client.post(
        wizard_url() + "?_step=title&_continue=true",
        {"title": "Il visconte dimezzato", "author": author.pk, "_step_next": "details"},
    )

    book = Book.objects.get(title="Il visconte dimezzato")
    assert response.status_code == 302
    assert response["Location"] == wizard_url(book.pk) + "?_step=details"


def test_a_step_of_the_root_validates_only_its_fields(admin_client, book):
    """A second form on the book saves without the fields of the first"""
    data = {"isbn": "123", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data())
    response = admin_client.post(wizard_url(book.pk) + "?_step=details", data)

    book.refresh_from_db()
    assert response.status_code == 302
    assert book.isbn == "123"
    assert book.title == "Il barone rampante"


def test_a_step_links_its_record_to_the_root(admin_client, book):
    """The review of the third step belongs to the book of the wizard"""
    response = admin_client.post(
        wizard_url(book.pk) + "?_step=review",
        {"reviewer": "Critic", "rating": "4", "comment": "", "_step_next": "summary"},
    )

    assert response.status_code == 302
    assert Review.objects.get(reviewer="Critic").book == book


def test_a_step_never_takes_a_record_from_the_url(admin_client, book, author):
    """Ids of another book in the url and in the POST do not move the review"""
    other = baker.make(Book, title="Other", author=author, isbn="999")
    response = admin_client.post(
        wizard_url(book.pk) + f"?_step=review&pk={other.pk}",
        {"reviewer": "Critic", "rating": "4", "book": other.pk, "id": "1", "pk": other.pk},
    )

    assert response.status_code == 302
    assert Review.objects.get(reviewer="Critic").book == book


def test_the_root_comes_from_the_queryset(admin_client, book, monkeypatch):
    """A book outside the queryset of the wizard is a 404"""
    monkeypatch.setattr(BookWizardView, "get_queryset", lambda self: Book.objects.exclude(pk=book.pk))
    response = admin_client.get(wizard_url(book.pk))

    assert response.status_code == 404


def test_an_unreachable_step_is_refused(admin_client, author):
    """A POST to a step not reachable yet writes nothing"""
    response = admin_client.post(
        wizard_url() + "?_step=review", {"reviewer": "Critic", "rating": "4", "_step_next": "summary"}
    )

    assert response.status_code == 302
    assert "_step=title" in response["Location"]
    assert not Review.objects.exists()


def test_the_step_in_the_url_must_be_reachable(admin_client):
    """A step not reachable yet in the url opens the initial step"""
    response = admin_client.get(wizard_url() + "?_step=review")

    assert "value: 'title'" in response.content.decode()


def test_reopening_opens_the_initial_step(admin_client, book):
    """Without _step the first step not done opens"""
    response = admin_client.get(wizard_url(book.pk))
    content = response.content.decode()

    # title and details are done with the book, the review is missing
    assert "value: 'review'" in content
    assert "fa-check" in content


def test_save_and_continue_stays_on_the_step(admin_client, book):
    """Save and continue reopens the same step"""
    data = {"isbn": "123", "published_year": "1959"}
    data.update(chapters_data())
    response = admin_client.post(wizard_url(book.pk) + "?_step=details&_continue=true", data)

    assert response["Location"] == wizard_url(book.pk) + "?_step=details"


def test_finish_saving_each_step_saves_the_step_then_runs_post_finish_valid(admin_client, book, review, monkeypatch):
    """Finish from a changed step saves it as Next does, then post_finish_valid sees it saved"""
    seen = []

    def spy(self, forms):
        """Records the forms and the saved comment"""
        seen.append((list(forms), Review.objects.get().comment))

    monkeypatch.setattr(BookWizardView, "post_finish_valid", spy)
    data = {"reviewer": "Critic A", "rating": "4", "comment": "Changed", "_step_next": "_finish"}

    response = admin_client.post(wizard_url(book.pk) + "?_step=review", data)

    assert response["Location"].startswith(reverse("app_name:book.list"))
    assert seen == [(["review"], "Changed")]


def test_finish_saving_each_step_without_changes_runs_post_finish_valid(admin_client, book, review, monkeypatch):
    """Finish from a page with nothing to send runs post_finish_valid on the steps already saved"""
    seen = []
    monkeypatch.setattr(BookWizardView, "post_finish_valid", lambda self, forms: seen.append(forms))

    response = admin_client.post(wizard_url(book.pk) + "?_step=summary", {"_finish": "true"})

    assert response["Location"].startswith(reverse("app_name:book.list"))
    assert seen == [{}]


def test_an_error_of_post_finish_valid_saving_each_step_keeps_the_saved_step(admin_client, book, review, monkeypatch):
    """Saving at every step the step stays saved: the error undoes only the work of post_finish_valid"""

    def refuse(self, forms):
        """Changes the review, then refuses"""
        Review.objects.update(comment="By the hook")
        raise ValidationError("The book cannot be confirmed")

    monkeypatch.setattr(BookWizardView, "post_finish_valid", refuse)
    data = {"reviewer": "Critic A", "rating": "4", "comment": "Changed", "_step_next": "_finish"}

    response = admin_client.post(wizard_url(book.pk) + "?_step=review", data)

    content = response.content.decode()
    assert response.status_code == 200
    assert "value: 'review'" in content
    assert "text: 'The book cannot be confirmed'" in content
    assert Review.objects.get().comment == "Changed"


def test_finish_saving_each_step_is_sent_only_by_who_can_save(client, admin_client, book, review, monkeypatch):
    """Finish sends the run to the server for post_finish_valid; a user who cannot save only leaves the wizard"""
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    content = admin_client.get(wizard_url(book.pk) + "?_step=summary").content.decode()
    assert "app_name_book_wizard_wizard_send_finish();" in content

    user_with(client, "viewer", "view_book", "view_review")
    content = client.get(wizard_url(book.pk) + "?_step=summary").content.decode()
    assert "app_name_book_wizard_wizard_send_finish();" not in content


def test_save_goes_to_the_list(admin_client, book):
    """Save goes to the list as in the views of today"""
    data = {"isbn": "123", "published_year": "1959"}
    data.update(chapters_data())
    response = admin_client.post(wizard_url(book.pk) + "?_step=details&_gotolist=true", data)

    assert response["Location"].startswith(reverse("app_name:book.list"))


def test_an_unchanged_step_writes_nothing(admin_client, book):
    """Next on a step not changed: no signal, no log, the next step opens"""
    sent = []

    def receiver(sender, **kwargs):
        """Records who saved"""
        sent.append(sender)

    django_webix_view_post_save.connect(receiver)
    try:
        response = admin_client.post(
            wizard_url(book.pk) + "?_step=title",
            {"title": book.title, "author": book.author_id, "_step_next": "details"},
        )
    finally:
        django_webix_view_post_save.disconnect(receiver)

    assert response["Location"] == wizard_url(book.pk) + "?_step=details"
    assert sent == []
    assert not LogEntry.objects.exists()


def test_a_changed_step_writes_and_logs(admin_client, book):
    """Next on a changed step saves it as Save does"""
    response = admin_client.post(
        wizard_url(book.pk) + "?_step=title",
        {"title": "Nuovo titolo", "author": book.author_id, "_step_next": "details"},
    )

    book.refresh_from_db()
    assert response.status_code == 302
    assert book.title == "Nuovo titolo"
    assert LogEntry.objects.count() == 1


def test_an_unchanged_step_is_still_validated(admin_client, book):
    """A saved value not valid any more blocks Next even without changes"""
    Book.objects.filter(pk=book.pk).update(title="")
    response = admin_client.post(
        wizard_url(book.pk) + "?_step=title", {"title": "", "author": book.author_id, "_step_next": "details"}
    )

    assert response.status_code == 200
    assert "title" in response.content.decode()
    book.refresh_from_db()
    assert book.title == ""


def test_an_invalid_post_leaves_the_step_not_done(admin_client, author, monkeypatch):
    """A step on the root refused by the server is not done: the root of the bar keeps the saved values"""
    monkeypatch.setattr(BookDetailsForm.base_fields["isbn"], "required", True)
    book = baker.make(Book, title="T", author=author, isbn="")
    data = {"isbn": "12345", "published_year": "not a year", "_step_next": "review"}
    data.update(chapters_data())

    response = admin_client.post(wizard_url(book.pk) + "?_step=details", data)

    book.refresh_from_db()
    assert response.status_code == 200
    assert book.isbn == ""
    assert "disableOption('review')" in response.content.decode()


def test_a_readonly_step_refuses_the_post(admin_client, book, monkeypatch):
    """A read only step shows its fields disabled and refuses the POST"""
    monkeypatch.setattr(BookTitleStep, "is_readonly", lambda self: True)
    response = admin_client.get(wizard_url(book.pk) + "?_step=title")
    assert response.status_code == 200
    assert '"disabled": true' in response.content.decode().replace("True", "true")

    response = admin_client.post(wizard_url(book.pk) + "?_step=title", {"title": "Changed", "author": book.author_id})
    assert response.status_code == 403
    book.refresh_from_db()
    assert book.title == "Il barone rampante"


def test_finish_label_of_the_wizard(admin_client, book, review):
    """The last step shows Finish, or the label of the wizard"""
    response = admin_client.get(wizard_url(book.pk) + "?_step=summary")
    assert "label: 'Finish'" in response.content.decode()

    response = admin_client.get(wizard_url(book.pk, end=True) + "?_step=summary")
    assert "label: 'Confirm the book'" in response.content.decode()


def test_label_next_of_the_step(admin_client, book):
    """The step can name its Next button"""
    response = admin_client.get(wizard_url(book.pk) + "?_step=details")

    assert "label: 'Next: the review'" in response.content.decode()


def test_delete_only_on_the_saved_first_step(admin_client, book):
    """Delete removes the root: only on the first step of a saved book"""
    url_delete = reverse("app_name:book.delete", kwargs={"pk": book.pk})

    assert url_delete in admin_client.get(wizard_url(book.pk) + "?_step=title").content.decode()
    assert url_delete not in admin_client.get(wizard_url(book.pk) + "?_step=details").content.decode()
    assert "_delete'" not in admin_client.get(wizard_url()).content.decode()


class BookIntroStep(WebixWizardTemplateStep):
    """A first step without a form, before the book"""

    id = "intro"


def test_delete_on_the_first_step_with_a_form_on_the_root(admin_client, book, monkeypatch):
    """A first step without a form leaves Delete to the first step with a form on the root"""
    steps = [BookIntroStep, BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardView, "steps", steps)
    url_delete = reverse("app_name:book.delete", kwargs={"pk": book.pk})

    assert url_delete in admin_client.get(wizard_url(book.pk) + "?_step=title").content.decode()
    assert url_delete not in admin_client.get(wizard_url(book.pk) + "?_step=details").content.decode()
    assert url_delete not in admin_client.get(wizard_url(book.pk) + "?_step=intro").content.decode()


def test_the_first_step_on_the_root_creates_the_root_after_a_step_without_a_form(admin_client, author, monkeypatch):
    """Saving at every step the root is created by the first step on the root, not by the first step of the bar"""
    steps = [BookIntroStep, BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    monkeypatch.setattr(BookWizardView, "steps", steps)
    response = admin_client.post(
        wizard_url() + "?_step=title", {"title": "T", "author": author.pk, "_step_next": "details"}
    )

    book = Book.objects.get(title="T")
    assert response["Location"] == wizard_url(book.pk) + "?_step=details"
    assert admin_client.get(response["Location"]).context["webix_wizard"]["step"]["id"] == "details"


def user_with(client, username, *codenames):
    """Logs the client in as a new user with only the given permissions"""
    user = User.objects.create_user(username, password="x")
    for codename in codenames:
        user.user_permissions.add(Permission.objects.get(codename=codename))
    client.force_login(user)
    return client


def test_a_step_the_user_cannot_save_is_read_only_on_the_page(client, book, monkeypatch):
    """Without the permission the POST needs the page only navigates: view only, or add only on a saved root"""
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    user_with(client, "viewer", "view_book", "view_review")
    response = client.get(wizard_url(book.pk) + "?_step=title")
    assert response.context["webix_wizard"]["step"]["readonly"] is True

    user_with(client, "adder", "view_book", "add_book", "view_review", "add_review")
    response = client.post(
        wizard_url() + "?_step=title", {"title": "T", "author": book.author_id, "_step_next": "details"}
    )
    new_book = Book.objects.get(title="T")
    assert response.status_code == 302
    assert client.get(wizard_url() + "?_step=title").context["webix_wizard"]["step"]["readonly"] is False
    assert client.get(wizard_url(new_book.pk) + "?_step=details").context["webix_wizard"]["step"]["readonly"] is True


def toolbar_button(content, button_id):
    """Config of a toolbar button in the JS of a page, up to its click"""
    start = content.index(f"id: '{button_id}'")
    return content[start : content.index("click:", start)]


def test_the_save_buttons_of_a_step_the_user_cannot_save_are_disabled(client, book, monkeypatch):
    """Add only on a saved root: Save is disabled with the missing permission"""
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    user_with(client, "adder", "view_book", "add_book", "view_review", "add_review")
    client.post(wizard_url() + "?_step=title", {"title": "T", "author": book.author_id, "_step_next": "details"})
    new_book = Book.objects.get(title="T")

    response = client.get(wizard_url(new_book.pk) + "?_step=review")

    content = response.content.decode()
    assert "disabled: true" in toolbar_button(content, "app_name.review_save")
    # the missing permission is the change of the root, not the add of the review
    info = response.context["webix_wizard"]["info_no_save_permission"]
    assert info == response.context["webix_wizard"]["info_no_post_permission"] != []
    # the tooltip is HTML escaped, then escaped for JavaScript: "haven't" becomes "haven\\u0026#x27\\u003Bt"
    assert f'tooltip: "{escapejs(escape(info[0]))}"' in toolbar_button(content, "app_name.review_save")


def test_the_save_button_sends_the_save_of_the_wizard(admin_client, book):
    """Save uses the save of the wizard: the address bar follows, an error frees the page"""
    content = admin_client.get(wizard_url(book.pk) + "?_step=title").content.decode()

    start = content.index("id: 'app_name.book_save'")
    assert "app_name_book_wizard_wizard_save_gotolist();" in content[start:]
    assert "disabled: true" not in toolbar_button(content, "app_name.book_save")


IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Mobile/15E148 Safari/604.1"
)


@pytest.mark.parametrize("label_save", [None, "Save and exit"])
def test_the_save_button_shows_label_save(admin_client, book, monkeypatch, settings, label_save):
    """Save shows label_save, "Save" by default: as the label on desktop, as the title of the icons on mobile"""
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")
    monkeypatch.setattr(BookWizardView, "label_save", label_save, raising=False)
    expected = label_save or "Save"

    content = admin_client.get(wizard_url(book.pk) + "?_step=title").content.decode()
    assert f"label: '{expected}'," in toolbar_button(content, "app_name.book_save")

    content = admin_client.get(wizard_url(book.pk) + "?_step=title", HTTP_USER_AGENT=IPHONE).content.decode()
    assert f'label: \'<div title="{expected}"><i' in toolbar_button(content, "app_name.book_save")


@pytest.mark.parametrize("end", [False, True])
def test_back_and_next_are_on_the_right_before_save(admin_client, book, review, end):
    """Back, Next and Save at the bottom right, Save the last one; Delete alone on the left"""
    content = admin_client.get(wizard_url(book.pk, end=end) + "?_step=details").content.decode()

    toolbar = content[content.index("id: 'main_toolbar_form'") :]
    spacer = toolbar.index('{$template: "Spacer"}')
    back = toolbar.index("id: 'app_name_book_wizard_wizard_back'")
    next_button = toolbar.index("id: 'app_name_book_wizard_wizard_next'")
    assert spacer < back < next_button
    assert 'align: "left"' not in toolbar[back : toolbar.index("click:", next_button)]
    assert "_save_continue'" not in toolbar
    if end:
        # saving at the end there is no Save: Finish is the only write
        assert "id: 'app_name.book_save'" not in toolbar
    else:
        assert next_button < toolbar.index("id: 'app_name.book_save'")


@pytest.mark.parametrize("end", [False, True])
def test_the_last_step_has_finish_instead_of_next(admin_client, book, review, monkeypatch, end):
    """On the last step with a form Finish takes the place of Next, without Save"""
    wizard_view = BookWizardAtEndView if end else BookWizardView
    monkeypatch.setattr(wizard_view, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep])

    content = admin_client.get(wizard_url(book.pk, end=end) + "?_step=review").content.decode()

    toolbar = content[content.index("id: 'main_toolbar_form'") :]
    assert "id: 'app_name.review_save'" not in toolbar
    assert "_save_continue'" not in toolbar
    assert "wizard_goto('_finish'" in toolbar
    assert toolbar.index('{$template: "Spacer"}') < toolbar.index("id: 'app_name_book_wizard_wizard_back'")


@pytest.mark.parametrize("step_id", ["summary", "review"])
def test_finish_is_disabled_for_a_user_who_cannot_send_the_run(client, book, review, monkeypatch, step_id):
    """With the view permission only Finish would be refused: disabled on the summary and on the last form step"""
    monkeypatch.setattr(BookWizardAtEndView, "check_permissions", True)
    if step_id == "review":
        monkeypatch.setattr(BookWizardAtEndView, "steps", [BookTitleStep, BookDetailsStep, BookReviewStep])
    user_with(client, "viewer", "view_book", "view_review")

    response = client.get(wizard_url(book.pk, end=True) + f"?_step={step_id}")

    content = response.content.decode()
    button_id = "wizard_next" if step_id == "summary" else "wizard_finish_button"
    assert "Confirm the book" in toolbar_button(content, f"app_name_book_wizard_{button_id}")
    assert "disabled: true" in toolbar_button(content, f"app_name_book_wizard_{button_id}")
    assert response.context["webix_wizard"]["has_finish_permission"] is False


def test_finish_saving_at_every_step_only_leaves_the_wizard(client, book, review, monkeypatch):
    """Saving at every step Finish writes nothing: it stays active for a user who cannot save"""
    monkeypatch.setattr(BookWizardView, "check_permissions", True)
    user_with(client, "viewer", "view_book", "view_review")

    content = client.get(wizard_url(book.pk) + "?_step=summary").content.decode()

    assert "disabled: true" not in toolbar_button(content, "app_name_book_wizard_wizard_next")


def test_a_required_boolean_is_filled_only_when_true(admin_client, book, monkeypatch):
    """As Django validates: a required BooleanField only when True, a NullBooleanField always"""
    monkeypatch.setattr(BookTitleForm.base_fields["is_reading"], "required", True)
    assert "value: 'title'" in admin_client.get(wizard_url(book.pk)).content.decode()

    Book.objects.filter(pk=book.pk).update(is_reading=True)
    assert "value: 'review'" in admin_client.get(wizard_url(book.pk)).content.decode()

    monkeypatch.setitem(BookTitleForm.base_fields, "maybe", forms.NullBooleanField(required=True))
    assert "value: 'review'" in admin_client.get(wizard_url(book.pk)).content.decode()


def test_a_required_three_state_boolean_is_left_to_its_form(admin_client, book, monkeypatch):
    """A three state boolean is a free answer of the form: False is an answer, the step stays done"""
    monkeypatch.setattr(BookTitleForm.base_fields["is_reading"], "required", True)
    monkeypatch.setattr(BookTitleForm, "three_state_booleans", ["is_reading"])

    assert "value: 'review'" in admin_client.get(wizard_url(book.pk)).content.decode()


@pytest.mark.parametrize("end", [False, True])
def test_prepare_instance_sets_the_record_before_its_clean(admin_client, book, monkeypatch, end):
    """Model.clean() of the review reads its book, set by prepare_instance: saving the step and at Finish"""

    def clean(review):
        """A rule of the review on its book"""
        if review.book.title == "":
            raise ValidationError("The book has no title")

    monkeypatch.setattr(Review, "clean", clean)
    url = wizard_url(book.pk, end=end)
    response = admin_client.post(
        url + "?_step=review", {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary"}
    )
    assert response.status_code == 302
    if end:
        response = admin_client.post(url + f"?_step=summary&_run={run_of(response)}", {"_finish": "true"})
        assert response.status_code == 302

    assert Review.objects.get().book == book


# ########## Save at the end ##########


def keep_title(client, author, title="Il cavaliere inesistente"):
    """Opens the wizard that saves at the end and keeps its first step"""
    response = client.get(wizard_url(end=True))
    run = response.content.decode().split("_run=")[1][:32]
    return client.post(
        wizard_url(end=True) + f"?_step=title&_run={run}",
        {"title": title, "author": author.pk, "_step_next": "details"},
    )


def keep_details(client, run, cover=None, chapters=()):
    """Keeps the second step of a run"""
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review"}
    data.update(chapters_data(chapters))
    if cover is not None:
        data["cover"] = cover
    return client.post(wizard_url(end=True) + f"?_step=details&_run={run}", data)


def keep_review(client, run):
    """Keeps the third step of a run"""
    return client.post(
        wizard_url(end=True) + f"?_step=review&_run={run}",
        {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary"},
    )


def test_save_at_the_end_writes_nothing_before_finish(admin_client, author):
    """The steps go to the session, the database stays empty"""
    response = keep_title(admin_client, author)
    run = run_of(response)
    keep_details(admin_client, run, chapters=[{"number": "1", "title": "Uno"}])
    response = keep_review(admin_client, run)

    assert response.status_code == 302
    assert "_step=summary" in response["Location"]
    assert not Book.objects.exists()
    assert not Review.objects.exists()
    kept = list(admin_client.session["django_webix_wizard"].values())[0]
    assert sorted(kept) == ["details", "review", "title"]


def test_save_at_the_end_shows_the_kept_values(admin_client, author):
    """A kept step opens again with its values"""
    run = run_of(keep_title(admin_client, author))
    response = admin_client.get(wizard_url(end=True) + f"?_step=title&_run={run}")

    assert "Il cavaliere inesistente" in response.content.decode()
    assert not Book.objects.exists()


def test_finish_saves_every_step_in_one_transaction(admin_client, author):
    """Finish writes book, chapters and review, linked, and empties the run"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, chapters=[{"number": "1", "title": "Uno"}, {"number": "2", "title": "Due"}])
    keep_review(admin_client, run)

    response = admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    book = Book.objects.get()
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("app_name:book.list"))
    assert book.title == "Il cavaliere inesistente"
    assert book.isbn == "555"
    assert list(book.chapters.values_list("title", flat=True)) == ["Uno", "Due"]
    assert Review.objects.get().book == book
    assert admin_client.session["django_webix_wizard"] == {}


def test_finish_rolls_back_when_a_step_fails(admin_client, author):
    """A kept step no longer valid: nothing is written and that step opens"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run)
    keep_review(admin_client, run)
    # another user takes the isbn kept by the second step
    baker.make(Book, title="Other", author=author, isbn="555")

    response = admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    assert response.status_code == 200
    assert "value: 'details'" in response.content.decode()
    assert Book.objects.count() == 1
    assert not Review.objects.exists()
    assert list(admin_client.session["django_webix_wizard"].values())[0]


def test_two_runs_do_not_share_data(admin_client, author):
    """Two runs in the same session keep their own data"""
    first = run_of(keep_title(admin_client, author, title="First"))
    second = run_of(keep_title(admin_client, author, title="Second"))

    assert first != second
    response = admin_client.get(wizard_url(end=True) + f"?_step=title&_run={first}")
    assert "First" in response.content.decode()
    assert "Second" not in response.content.decode()


def cover_file(content=b"cover"):
    """A small file for the cover"""
    return SimpleUploadedFile("cover.txt", content, content_type="text/plain")


def run_files(media, run):
    """Temporary files of a run on disk, without the file that marks its activity"""
    folder = Path(media) / "django_webix_wizard" / run
    if not folder.exists():
        return []
    return sorted(path for path in folder.iterdir() if path.name != RUN_ACTIVITY_FILE)


def test_saving_at_every_step_writes_the_removal_of_a_saved_file(admin_client, book, media):
    """The removal of the cover is the only change of the step: Next writes it"""
    book.cover.save("saved_cover.txt", ContentFile(b"x"))
    data = {"isbn": book.isbn, "published_year": str(book.published_year), "cover_clean": "1"}
    data.update(chapters_data(), _step_next="review")

    admin_client.post(wizard_url(book.pk) + "?_step=details", data)

    book.refresh_from_db()
    assert not book.cover


def test_save_at_the_end_keeps_files_until_finish(admin_client, author, media):
    """The file waits in the storage under a random name, the name stays in the session"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file())

    kept = list(admin_client.session["django_webix_wizard"].values())[0]["details"]["files"]["cover"][0]
    assert not Book.objects.exists()
    assert kept["name"] == "cover.txt"
    assert "cover" not in kept["path"]
    assert len(run_files(media, run)) == 1


def test_a_kept_file_is_shown_again(admin_client, author):
    """The kept step shows the name of its file"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file())

    response = admin_client.get(wizard_url(end=True) + f"?_step=details&_run={run}")

    assert response.status_code == 200
    assert "cover.txt" in response.content.decode()


def test_a_new_file_replaces_the_kept_one(admin_client, author, media):
    """A second upload on the same field removes the first temporary file"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file(b"first"))
    keep_details(admin_client, run, cover=cover_file(b"second"))

    files = run_files(media, run)
    assert len(files) == 1
    assert files[0].read_bytes() == b"second"


def test_finish_saves_the_kept_file_and_removes_the_temporary(
    admin_client, author, media, django_capture_on_commit_callbacks
):
    """Finish gives the kept file to the book and removes the temporary one"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file(b"the cover"))
    keep_review(admin_client, run)

    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    book = Book.objects.get()
    assert book.cover.read() == b"the cover"
    assert run_files(media, run) == []


def test_a_rolled_back_finish_keeps_the_temporary_files(admin_client, author, media):
    """A refused Finish keeps the files for the next try"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file())
    keep_review(admin_client, run)
    baker.make(Book, title="Other", author=author, isbn="555")

    admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    assert len(run_files(media, run)) == 1


def test_a_missing_temporary_file_is_an_error_on_the_field(admin_client, author, media):
    """A temporary file deleted before Finish is an error, nothing is written"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file())
    keep_review(admin_client, run)
    shutil.rmtree(Path(media) / "django_webix_wizard" / run)

    response = admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    assert response.status_code == 200
    assert "The file is no longer available, upload it again" in response.content.decode()
    assert not Book.objects.exists()


def test_clean_files_removes_only_abandoned_runs(media, settings, capsys):
    """The command removes the runs older than the session, --older-than moves the limit"""
    default_storage.save("django_webix_wizard/old/a", cover_file())
    default_storage.save("django_webix_wizard/new/b", cover_file())
    old = Path(media) / "django_webix_wizard" / "old" / "a"
    delay = settings.SESSION_COOKIE_AGE // RUN_ACTIVITY_REFRESH
    past = (old.stat().st_mtime - settings.SESSION_COOKIE_AGE - delay - 60,) * 2
    os.utime(old, past)

    call_command("django_webix_wizard_clean_files")

    assert not (Path(media) / "django_webix_wizard" / "old").exists()
    assert (Path(media) / "django_webix_wizard" / "new" / "b").exists()
    assert "Deleted runs: 1, kept runs: 1" in capsys.readouterr().out

    call_command("django_webix_wizard_clean_files", "--older-than", "0")
    assert not (Path(media) / "django_webix_wizard" / "new").exists()


def test_clean_files_keeps_a_run_still_in_use(media, settings, capsys):
    """Old files and a recent activity: the session slides with the requests, the run is kept"""
    default_storage.save("django_webix_wizard/used/a", cover_file())
    default_storage.save(f"django_webix_wizard/used/{RUN_ACTIVITY_FILE}", cover_file(b""))
    old = Path(media) / "django_webix_wizard" / "used" / "a"
    past = (old.stat().st_mtime - 2 * settings.SESSION_COOKIE_AGE,) * 2
    os.utime(old, past)

    call_command("django_webix_wizard_clean_files")

    assert old.exists()
    assert "Deleted runs: 0, kept runs: 1" in capsys.readouterr().out


def test_a_request_of_the_run_refreshes_its_activity(admin_client, author, media, settings):
    """A run with kept files marks its requests, and writes the mark again only when it is old"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file())
    url = wizard_url(end=True) + f"?_step=review&_run={run}"
    activity = Path(media) / "django_webix_wizard" / run / RUN_ACTIVITY_FILE

    admin_client.get(url)
    assert activity.exists()

    recent = activity.stat().st_mtime - 60
    os.utime(activity, (recent, recent))
    admin_client.get(url)
    assert activity.stat().st_mtime == recent

    old = recent - settings.SESSION_COOKIE_AGE // RUN_ACTIVITY_REFRESH
    os.utime(activity, (old, old))
    admin_client.get(url)
    assert activity.stat().st_mtime > recent


def test_a_storage_without_the_time_of_its_files_is_not_refreshed(admin_client, author, media, monkeypatch):
    """get_modified_time not implemented: the requests of a run with files open, its activity is not written"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file())

    def get_modified_time(name):
        """A storage that does not know the time of its files"""
        raise NotImplementedError

    monkeypatch.setattr(BookWizardAtEndView.file_storage, "get_modified_time", get_modified_time)
    (Path(media) / "django_webix_wizard" / run / RUN_ACTIVITY_FILE).write_bytes(b"")

    response = admin_client.get(wizard_url(end=True) + f"?_step=review&_run={run}")

    assert response.status_code == 200


def test_a_file_uploaded_again_replaces_the_missing_one(admin_client, author, media):
    """A temporary file gone: the same step with the file uploaded again is kept"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file(b"first"))
    shutil.rmtree(Path(media) / "django_webix_wizard" / run)

    response = keep_details(admin_client, run, cover=cover_file(b"again"))

    assert response.status_code == 302
    assert [file.read_bytes() for file in run_files(media, run)] == [b"again"]


def test_the_error_that_stops_finish_is_shown_after_the_rollback(admin_client, author, monkeypatch):
    """An error found only while saving (after pre_forms_valid) is on the page of the step after the rollback"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run)
    keep_review(admin_client, run)
    validate_unique_together = WebixCreateView.validate_unique_together

    def refuse_review(self, form=None, inlines=None, exclude=None, **kwargs):
        """The review breaks a constraint that needs its book"""
        if self.model is Review:
            raise ValidationError("Review already written for this book")
        return validate_unique_together(self, form=form, inlines=inlines, exclude=exclude, **kwargs)

    monkeypatch.setattr(WebixCreateView, "validate_unique_together", refuse_review)
    response = admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})
    content = response.content.decode()

    assert not Book.objects.exists()
    assert "value: 'review'" in content
    assert "Review already written for this book" in content


def test_a_rolled_back_finish_removes_the_files_it_saved(admin_client, author, media, monkeypatch):
    """The storage is not in the transaction: the cover saved before the rollback is removed, the temporary stays"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file(b"the cover"))
    keep_review(admin_client, run)

    def refuse(self):
        """The review is no longer valid at Finish"""
        raise ValidationError("Review refused")

    monkeypatch.setattr(ReviewForm, "clean", refuse)
    admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    assert not Book.objects.exists()
    assert list((Path(media) / "covers").glob("*")) == []
    assert len(run_files(media, run)) == 1


def test_the_initial_of_the_step_never_hides_a_saved_value(admin_client, book, monkeypatch):
    """get_initial of the step fills only a record to create: the saved value is shown and decides is_done"""
    monkeypatch.setattr(BookDetailsStep, "get_initial", lambda self: {"published_year": 2000, "isbn": "DEFAULT"})
    monkeypatch.setattr(BookDetailsForm.base_fields["isbn"], "required", True)
    Book.objects.filter(pk=book.pk).update(isbn="")

    content = admin_client.get(wizard_url(book.pk)).content.decode()

    assert "value: 'details'" in content
    assert "1957" in content
    assert "DEFAULT" not in content


def test_a_readonly_step_never_blocks_the_steps_after_it(admin_client, book, monkeypatch):
    """A read only step without its record: the summary opens and Finish goes to the list"""
    monkeypatch.setattr(BookReviewStep, "is_readonly", lambda self: True)

    assert "value: 'summary'" in admin_client.get(wizard_url(book.pk) + "?_step=summary").content.decode()
    response = admin_client.post(wizard_url(book.pk, end=True) + "?_step=summary", {"_finish": "true"})
    assert response["Location"].startswith(reverse("app_name:book.list"))


def test_a_readonly_step_says_so_on_its_save_buttons(admin_client, book, monkeypatch):
    """A step read only by its rule, for a user with every permission: the save buttons name no permission"""
    monkeypatch.setattr(BookDetailsStep, "is_readonly", lambda self: True)

    content = admin_client.get(wizard_url(book.pk) + "?_step=details").content.decode()

    save = content[content.index("'app_name.book_save'") :]
    assert save.index('tooltip: "This step is read only"') < save.index("click:")


def test_a_readonly_step_draws_its_inlines_read_only(admin_client, book, chapters, monkeypatch):
    """The rows of the inline are read only, without Add, delete icon and empty rows"""
    normal = admin_client.get(wizard_url(book.pk) + "?_step=details").content.decode()
    monkeypatch.setattr(BookDetailsStep, "is_readonly", lambda self: True)

    content = admin_client.get(wizard_url(book.pk) + "?_step=details").content.decode()

    assert 'id: "chapters-add"' in normal
    assert 'id: "chapters-add"' not in content
    assert f"chapters-{len(chapters)}-title" in normal
    assert f"chapters-{len(chapters)}-title" not in content
    assert '"hidden": true, "id": "chapters-0-DELETE-icon"' in content.replace("\n", "")


def test_the_title_bar_of_every_step_shows_the_root(admin_client, book):
    """A step on another model shows the book it belongs to, as the steps on the book do"""
    title = admin_client.get(wizard_url(book.pk) + "?_step=title").content.decode()
    review = admin_client.get(wizard_url(book.pk) + "?_step=review").content.decode()
    creation = admin_client.get(wizard_url() + "?_step=title").content.decode()

    assert f"<strong>book: {book.title}</strong>" in title
    assert f"<strong>book: {book.title}</strong>" in review
    assert "review" not in review.split("<strong>")[1].split("</strong>")[0]
    assert "book</strong>" in creation


def test_a_step_without_a_form_has_the_reload_and_the_buttons_at_the_bottom(admin_client, book, review):
    """The summary has the reload of the title bar on its own url, and a space before the buttons"""
    content = admin_client.get(wizard_url(book.pk) + "?_step=summary").content.decode()

    assert "fa-undo" in content
    assert f"load_js('{escapejs(wizard_url(book.pk) + '?_step=summary')}')" in content
    assert content.index("gravity: 0.0001") < content.index("id: 'main_toolbar_form'")


def finish_review_wizard(client, book):
    """Keeps both steps of the review wizard and sends Finish"""
    url = reverse("app_name:review.wizard_end_create")
    run = client.get(url).content.decode().split("_run=")[1][:32]
    client.post(url + f"?_step=reviewer&_run={run}", {"book": book.pk, "reviewer": "Critic", "_step_next": "rating"})
    client.post(url + f"?_step=rating&_run={run}", {"rating": "4", "comment": "", "_step_next": "_finish"})
    return run


def test_finish_creates_the_root_once_with_the_fields_of_every_step(admin_client, book):
    """The root is born at Finish with the fields of all its steps: a NOT NULL field of the second step is there"""
    finish_review_wizard(admin_client, book)

    review = Review.objects.get()
    assert (review.reviewer, review.rating) == ("Critic", 4)
    assert list(LogEntry.objects.values_list("action_flag", flat=True)) == [ADDITION]


def test_finish_sends_the_signals_of_one_creation(admin_client, book):
    """One save of the root at Finish: one post save signal, as a creation"""
    created = []

    def receiver(sender, created=None, **kwargs):
        """Records the saves"""
        created_list.append(created)

    created_list = created
    django_webix_view_post_save.connect(receiver)
    try:
        finish_review_wizard(admin_client, book)
    finally:
        django_webix_view_post_save.disconnect(receiver)

    assert created == [True]


def test_finish_saves_a_change_of_an_earlier_step_on_the_root(admin_client, book, review):
    """Updating at the end: only the first step changed, the last step on the root is the same, the change is saved"""
    url = wizard_url(book.pk, end=True)
    run = admin_client.get(url + "?_step=title").content.decode().split("_run=")[1][:32]
    admin_client.post(
        url + f"?_step=title&_run={run}", {"title": "Nuovo titolo", "author": book.author_id, "_step_next": "details"}
    )
    data = {"isbn": book.isbn, "published_year": str(book.published_year), "_step_next": "review"}
    data.update(chapters_data())
    admin_client.post(url + f"?_step=details&_run={run}", data)

    response = admin_client.post(url + f"?_step=summary&_run={run}", {"_finish": "true"})

    book.refresh_from_db()
    assert response.status_code == 302
    assert book.title == "Nuovo titolo"
    assert LogEntry.objects.count() == 1


def test_the_add_permission_is_enough_to_finish_a_creation(client, author, monkeypatch):
    """Saving at the end the root is created by Finish: the add permission is enough"""
    user = User.objects.create_user("adder", password="x")
    for codename in ("view_book", "add_book", "view_review", "add_review", "view_chapter", "add_chapter"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    client.force_login(user)
    monkeypatch.setattr(BookWizardAtEndView, "check_permissions", True)
    run = run_of(keep_title(client, author))
    keep_details(client, run)
    keep_review(client, run)
    response = client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    assert response.status_code == 302
    assert Book.objects.get().isbn == "555"
    assert Review.objects.get().book == Book.objects.get()


def test_clean_files_without_runs_and_on_a_named_storage(capsys):
    """No folder of the wizard: nothing to delete, also through --storage"""
    call_command("django_webix_wizard_clean_files", "--storage", "default")

    assert "Deleted runs: 0, kept runs: 0" in capsys.readouterr().out


def test_a_rolled_back_finish_points_to_the_records_before_finish(admin_client, author):
    """After a refused Finish the page of the step points to the create url, not to the book rolled back"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run)
    keep_review(admin_client, run)
    baker.make(Book, title="Other", author=author, isbn="555")

    response = admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})
    content = response.content.decode()

    assert "/wizard-end/2/update/" not in content
    assert wizard_url(end=True) + f"?_step=details&_run={run}" in content


def test_a_kept_file_is_kept_when_the_step_is_sent_again(admin_client, author, monkeypatch, media):
    """A required file kept before: the step sent again without it is valid and the file stays"""
    monkeypatch.setattr(BookDetailsForm.base_fields["cover"], "required", True)
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run, cover=cover_file(b"kept"))

    response = keep_details(admin_client, run)

    assert response.status_code == 302
    files = run_files(media, run)
    assert len(files) == 1
    assert files[0].read_bytes() == b"kept"


def test_warnings_are_shown_on_next_when_saving_at_the_end(admin_client, author, monkeypatch):
    """Next validates the step: its warnings are shown before it is kept"""
    monkeypatch.setattr(BookTitleForm, "warnings_clean", lambda self: [("title", "Check the title")], raising=False)
    run = admin_client.get(wizard_url(end=True)).content.decode().split("_run=")[1][:32]

    response = admin_client.post(
        wizard_url(end=True) + f"?_step=title&_run={run}",
        {"title": "T", "author": author.pk, "_step_next": "details", "warnings_enabled": "true"},
    )

    assert response.status_code == 200
    assert "Check the title" in response.content.decode()
    assert "django_webix_wizard" not in admin_client.session


def test_a_kept_step_that_becomes_readonly_opens(admin_client, author, monkeypatch):
    """A kept step read only now opens from the database"""
    run = run_of(keep_title(admin_client, author))
    monkeypatch.setattr(BookTitleStep, "is_readonly", lambda self: True)

    assert admin_client.get(wizard_url(end=True) + f"?_step=title&_run={run}").status_code == 200


def test_a_step_on_the_root_is_done_with_its_required_fields(admin_client, author, monkeypatch):
    """The book exists after the first step: the second is done only when its required fields are filled"""
    monkeypatch.setattr(BookDetailsForm.base_fields["isbn"], "required", True)
    admin_client.post(wizard_url() + "?_step=title", {"title": "T", "author": author.pk, "_step_next": "details"})
    book = Book.objects.get()

    content = admin_client.get(wizard_url(book.pk)).content.decode()

    assert "value: 'details'" in content
    assert "disableOption('review')" in content


def test_finish_refuses_steps_not_done(admin_client, author):
    """Finish with a step not kept yet writes nothing and opens that step"""
    run = run_of(keep_title(admin_client, author))

    response = admin_client.post(wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true"})

    assert "_step=details" in response["Location"]
    assert "_notice=unavailable" in response["Location"]
    assert not Book.objects.exists()


def test_a_lost_run_tells_the_user_why_the_first_step_opens(admin_client, author):
    """The run left the session (Finish in another tab, new session): the first step opens and says why"""
    run = run_of(keep_title(admin_client, author))
    keep_details(admin_client, run)
    session = admin_client.session
    session["django_webix_wizard"] = {}
    session.save()

    response = admin_client.post(
        wizard_url(end=True) + f"?_step=review&_run={run}",
        {"reviewer": "Critic", "rating": "5", "comment": "", "_step_next": "summary"},
        follow=True,
    )

    content = response.content.decode()
    assert "value: 'title'" in content
    assert "This step is not available yet" in content
    assert list(get_messages(response.wsgi_request)) == []


def test_a_page_of_a_run_gone_from_the_session_is_not_an_old_page(admin_client, author):
    """A step sent with its version by a run no longer in the session: not available, never changed in another tab"""
    run = run_of(keep_title(admin_client, author))
    session = admin_client.session
    session.pop("django_webix_wizard")
    session.pop("django_webix_wizard_version")
    session.save()

    response = admin_client.post(
        wizard_url(end=True) + f"?_step=details&_run={run}",
        {"isbn": "1", "_step_next": "review", "_version": "1"},
    )

    assert "_step=title" in response["Location"]
    assert "_notice=unavailable" in response["Location"]


def kept_steps(client):
    """Ids of the steps kept in the session by every run"""
    steps = []
    for kept in client.session.get("django_webix_wizard", {}).values():
        steps += list(kept)
    return steps


def test_a_page_older_than_the_last_kept_step_is_refused(admin_client, author):
    """Two tabs on one run: what a page opened before the last kept step sends is not kept, its step opens again"""
    run = run_of(keep_title(admin_client, author))
    data = {"isbn": "555", "published_year": "1959", "_step_next": "review", "_version": "0"}
    data.update(chapters_data())
    url = wizard_url(end=True) + f"?_step=details&_run={run}"

    response = admin_client.post(url, data)

    assert response["Location"] == url + "&_notice=changed"
    assert "details" not in kept_steps(admin_client)
    content = admin_client.get(response["Location"]).content.decode()
    assert "This wizard was changed in another tab" in content
    assert "form_data.append('_version', '1')" in content

    data["_version"] = "1"
    assert "_step=review" in admin_client.post(url, data)["Location"]

    response = admin_client.post(
        wizard_url(end=True) + f"?_step=summary&_run={run}", {"_finish": "true", "_version": "1"}
    )
    assert "_notice=changed" in response["Location"]
    assert not Book.objects.exists()


def test_pk_copy_never_reads_a_record_of_another_root(admin_client, book, author):
    """A step on another model takes its record only from the root, not from pk_copy"""
    other = baker.make(Book, title="Other", author=author, isbn="777")
    secret = baker.make(Review, book=other, reviewer="SecretReviewer", rating=3)

    response = admin_client.get(wizard_url(book.pk) + f"?_step=review&pk_copy={secret.pk}")

    assert response.status_code == 404


def test_summary_shows_only_the_steps_the_user_can_view(client, book, review, monkeypatch):
    """A user without the view permission of the reviews does not read them in the summary"""
    user = User.objects.create_user("reader", password="x")
    for codename in ("view_book", "change_book", "add_book"):
        user.user_permissions.add(Permission.objects.get(codename=codename))
    client.force_login(user)
    monkeypatch.setattr(BookWizardView, "check_permissions", True)

    assert client.get(wizard_url(book.pk) + "?_step=review").status_code == 403
    assert "Critic A" not in client.get(wizard_url(book.pk) + "?_step=summary").content.decode()


# ########## Summary ##########


def test_summary_shows_readable_values(admin_client, book, review, chapters):
    """The summary shows the author by name, booleans as words and a row per chapter"""
    response = admin_client.get(wizard_url(book.pk) + "?_step=summary")
    content = response.content.decode()

    assert response.status_code == 200
    assert "Italo Calvino" in content  # the author as str, not its pk
    assert "'No'" in content  # is_reading
    assert "Critic A" in content
    assert content.count("c0: '") == 3  # one row per chapter


def test_summary_values_reach_the_page_as_text(admin_client, author):
    """A title with HTML and a trailing backslash reaches the page as text"""
    book = baker.make(Book, title="<img src=x onerror=1>\\", author=author, isbn="1")
    baker.make(Review, book=book, reviewer="r", rating=1)
    response = admin_client.get(wizard_url(book.pk) + "?_step=summary")
    content = response.content.decode()

    assert "<img" not in content
    assert "onerror=1>" not in content


class GenreChoiceForm(forms.Form):
    """Choices of records by name instead of pk"""

    genre = forms.ModelChoiceField(Genre.objects.all(), to_field_name="name")
    genres = forms.ModelMultipleChoiceField(Genre.objects.all(), to_field_name="name")
    note = forms.CharField()


def test_summary_reads_choices_by_their_to_field_name(db):
    """A choice of records keyed by name is shown by its record, also on a form that does not validate"""
    baker.make(Genre, name="Fiabe")
    baker.make(Genre, name="Saggi")
    form = GenreChoiceForm(data={"genre": "Fiabe", "genres": ["Fiabe", "Saggi"]})
    summary = BookSummaryStep(None)

    assert not form.is_valid()
    assert summary.get_summary_value(form, "genre") == "Fiabe"
    assert summary.get_summary_value(form, "genres") == "Fiabe, Saggi"


# ########## Admin and pages without wizard ##########


def test_admin_uses_its_wizard_view(admin_client, book, review, monkeypatch):
    """A wizard as create_view and update_view of an admin opens with the queryset and urls of the admin"""
    from django_webix.contrib.admin import ModelWebixAdmin, site

    class BookWizardAdmin(ModelWebixAdmin):
        """Admin of the book with the wizard"""

        create_view = BookWizardView
        update_view = BookWizardView
        calls = []

        def get_queryset(self, view=None, request=None):
            """Records the view that asks for the queryset"""
            self.calls.append(view.__class__.__name__)
            return Book.objects.all()

        # the admin is not registered on the site: its urls are the ones of the test wizard
        def get_url_create(self, view):
            """Create url of the test wizard"""
            return wizard_url()

        def get_url_update(self, view, obj=None):
            """Update url of the test wizard"""
            return wizard_url(obj.pk)

        def get_success_url(self, view, next_step=None):
            """Written for a view with one object: the wizard keeps its own"""
            return "/wrong/"

        def get_extra_context(self, view=None, request=None):
            """Context of the admin for every page"""
            return {"admin_mark": "from the admin"}

        def get_container_id(self, view, request):
            """Container of the admin"""
            return "admin_container"

    admin = BookWizardAdmin(Book, site)
    view = admin.get_change_view()
    assert view.get_success_url is BookWizardView.get_success_url
    request = admin_client.get(wizard_url(book.pk)).wsgi_request
    request.method = "GET"
    request.GET = request.GET.copy()
    response = view.as_view()(request, pk=book.pk)
    response.render()

    assert response.status_code == 200
    assert BookWizardAdmin.calls == ["WebixAdminWizardView"]
    assert admin.get_add_view() is not None
    content = response.content.decode()
    assert "wizard-steps-bar" in content
    # the step page is drawn in the container of the admin, with its context
    assert '$$("admin_container")' in content
    assert view.get_step_extra_context(view, view)["admin_mark"] == "from the admin"


def admin_with_wizard(attrs):
    """Admin of the book with the views of attrs, its urls on the ones of the test wizard"""
    from django_webix.contrib.admin import ModelWebixAdmin, site

    def get_url_create(self, view):
        """Create url of the test wizard: the admin is not registered on the site"""
        # the form of the admin asks the urls too, and it has no save mode
        return wizard_url(end=not getattr(view, "save_each_step", True))

    def get_url_update(self, view, obj=None):
        """Update url of the test wizard, none without a record"""
        if obj is None:
            return None
        return wizard_url(obj.pk, end=not getattr(view, "save_each_step", True))

    attrs = {"get_url_create": get_url_create, "get_url_update": get_url_update, **attrs}
    return type("BookWizardAdmin", (ModelWebixAdmin,), attrs)(Book, site)


def open_admin_view(admin_client, view, pk=None):
    """Page of a view of the admin, opened with the request of the admin user"""
    request = admin_client.get(wizard_url(pk)).wsgi_request
    request.GET = request.GET.copy()
    # the forms of the admin read the device, set by the middleware of django-user-agents
    request.user_agent = MagicMock(is_mobile=False)
    if pk is None:
        response = view.as_view()(request)
    else:
        response = view.as_view()(request, pk=pk)
    response.render()
    assert response.status_code == 200
    return response.content.decode()


def test_admin_wizard_on_add_only(admin_client, book):
    """A wizard that saves at the end as create_view: the add page opens it, the change page stays the admin form"""
    admin = admin_with_wizard({"create_view": BookWizardAtEndView})
    add_view = admin.get_add_view()
    assert issubclass(add_view, BookWizardAtEndView)
    # the wizard gets the url names of the admin, not its own
    assert add_view.url_pattern_update == "dwadmin:app_name.book.update"
    assert "wizard-steps-bar" in open_admin_view(admin_client, add_view)
    change_view = admin.get_change_view()
    assert change_view.__name__ == "WebixAdminUpdateView"
    assert "wizard-steps-bar" not in open_admin_view(admin_client, change_view, book.pk)


def test_admin_wizard_on_change_only(admin_client, book):
    """A wizard as update_view, in both save modes: the change page opens it, the add page stays the admin form"""
    for wizard_view in (BookWizardView, BookWizardAtEndView):
        admin = admin_with_wizard({"update_view": wizard_view})
        change_view = admin.get_change_view()
        assert issubclass(change_view, wizard_view)
        assert change_view.url_pattern_create == "dwadmin:app_name.book.create"
        assert "wizard-steps-bar" in open_admin_view(admin_client, change_view, book.pk)
        add_view = admin.get_add_view()
        assert add_view.__name__ == "WebixAdminCreateView"
        assert "wizard-steps-bar" not in open_admin_view(admin_client, add_view)


def test_admin_wizard_saving_each_step_needs_a_wizard_on_the_update_url():
    """A wizard that saves at every step opens its next steps on the update url: it must open a wizard"""
    # the update url opens the form of the admin
    with pytest.raises(ImproperlyConfigured):
        admin_with_wizard({"create_view": BookWizardView}).get_add_view()
    # the admin has no update url
    attrs = {"create_view": BookWizardView, "update_view": BookWizardView, "enable_url_update": False}
    with pytest.raises(ImproperlyConfigured):
        admin_with_wizard(attrs).get_add_view()

    # another wizard on the update url, set as update_view or by get_change_view
    class BookWizardChangeView(BookWizardView):
        """Book wizard of the change page"""

    admin = admin_with_wizard({"create_view": BookWizardView, "update_view": BookWizardChangeView})
    assert issubclass(admin.get_add_view(), BookWizardView)

    def get_change_view(self):
        """The wizard of the change page built by the admin"""
        return self.get_wizard_view(BookWizardView)

    admin = admin_with_wizard({"create_view": BookWizardView, "get_change_view": get_change_view})
    assert issubclass(admin.get_add_view(), BookWizardView)


def test_admin_keeps_a_view_that_is_not_a_wizard():
    """A create_view or update_view that is not a wizard is used as it is"""
    admin = admin_with_wizard({"create_view": BookCreateView, "update_view": BookUpdateView})
    assert admin.get_add_view() is BookCreateView
    assert admin.get_change_view() is BookUpdateView


def test_pages_without_wizard_are_unchanged(admin_client, book):
    """Create and update of a view without wizard carry nothing of it"""
    for url in (reverse("app_name:book.create"), reverse("app_name:book.update", kwargs={"pk": book.pk})):
        content = admin_client.get(url).content.decode()
        assert "wizard" not in content


def test_a_wizard_of_another_app_in_the_context_is_not_this_wizard(admin_client, book, monkeypatch):
    """A `wizard` variable of another app (formtools) does not switch the wizard templates on"""
    monkeypatch.setattr(BookUpdateView, "extra_context", {"wizard": {"steps": "formtools"}}, raising=False)

    content = admin_client.get(reverse("app_name:book.update", kwargs={"pk": book.pk})).content.decode()

    assert "wizard" not in content


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_rendered_js_compiles(admin_client, book, review, tmp_path):
    """The JavaScript of the steps is valid for node"""
    urls = [wizard_url(), wizard_url(book.pk) + "?_step=details", wizard_url(book.pk) + "?_step=summary"]
    urls.append(wizard_url(end=True))
    for index, url in enumerate(urls):
        path = tmp_path / f"page{index}.js"
        path.write_text(admin_client.get(url).content.decode())
        result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
        assert result.returncode == 0, url + "\n" + result.stderr
