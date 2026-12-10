"""
Before saving, the generic views check the unique fields and the constraints of the model on the record to save,
also on the fields that the form leaves out and that pre_forms_valid fills.
"""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django.utils import translation
from django_webix.forms import WebixModelForm
from django_webix.views import WebixCreateView, WebixUpdateView
from tests.app_name.models import Edition


class EditionForm(WebixModelForm):
    """Only the binding: book, number and pages are set by the view"""

    class Meta:
        model = Edition
        fields = ["binding"]


class EditionCreateView(WebixCreateView):
    """New edition with the binding only"""

    model = Edition
    form_class = EditionForm


class EditionUpdateView(WebixUpdateView):
    """Edition changed with the binding only"""

    model = Edition
    form_class = EditionForm


def bound_view(view_class, obj=None):
    """View with a request, as forms_valid sees it"""
    request = RequestFactory().post("/")
    request.user = AnonymousUser()
    view = view_class()
    view.request = request
    view.kwargs = {}
    view.object = obj
    return view


def valid_form(instance):
    """Form of the binding, valid, on the given record"""
    form = EditionForm(data={"binding": "hard"}, instance=instance)
    assert form.is_valid()
    return form


@pytest.mark.django_db
def test_unique_constraint_outside_the_form_is_refused(book):
    """A second edition with the same number: refused before the database raises"""
    Edition.objects.create(book=book, number=1)
    form = valid_form(Edition(book=book, number=1))

    with pytest.raises(ValidationError):
        bound_view(EditionCreateView).validate_unique_together(form=form, inlines=[])


@pytest.mark.django_db
def test_check_constraint_outside_the_form_is_refused(book):
    """Pages above the maximum, set outside the form: refused"""
    form = valid_form(Edition(book=book, number=1, pages=3000))

    with pytest.raises(ValidationError):
        bound_view(EditionCreateView).validate_unique_together(form=form, inlines=[])


@pytest.mark.django_db
def test_excluded_fields_are_not_checked(book):
    """The exclusions apply to the constraints as to the unique fields"""
    form = valid_form(Edition(book=book, number=1, pages=3000))

    bound_view(EditionCreateView).validate_unique_together(form=form, inlines=[], exclude={"pages"})


@pytest.mark.django_db
def test_update_of_the_same_record_is_accepted(book):
    """The record does not collide with itself"""
    edition = Edition.objects.create(book=book, number=1)
    form = valid_form(edition)

    bound_view(EditionUpdateView, edition).validate_unique_together(form=form, inlines=[])


@pytest.mark.django_db
def test_update_breaking_a_constraint_is_refused(book):
    """The number of another edition, set on the record before the check: refused"""
    Edition.objects.create(book=book, number=1)
    edition = Edition.objects.create(book=book, number=2)
    form = valid_form(edition)
    edition.number = 1

    with pytest.raises(ValidationError):
        bound_view(EditionUpdateView, edition).validate_unique_together(form=form, inlines=[])


@pytest.mark.django_db
def test_update_checks_the_record_once(book, monkeypatch):
    """The record to save is checked once, not once as the object and once as the instance of the form"""
    edition = Edition.objects.create(book=book, number=1)
    form = valid_form(edition)
    calls = []
    validate_unique = Edition.validate_unique

    def spy(self, exclude=None):
        """Counts the calls"""
        calls.append(self.pk)
        return validate_unique(self, exclude=exclude)

    monkeypatch.setattr(Edition, "validate_unique", spy)

    bound_view(EditionUpdateView, edition).validate_unique_together(form=form, inlines=[])

    assert calls == [edition.pk]


@pytest.mark.django_db
def test_forms_valid_shows_the_constraint_error(book, monkeypatch):
    """The refusal reaches the form as an error, nothing is saved"""
    view = bound_view(EditionCreateView)
    form = valid_form(Edition(book=book, number=1, pages=3000))
    received = []
    monkeypatch.setattr(view, "forms_invalid", lambda form, inlines, **kwargs: received.append(form.errors))

    view.forms_valid(form, [])

    assert len(received) == 1
    assert "__all__" in received[0]
    assert not Edition.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "existing, pages, message",
    [
        (True, 100, "Edition with this Book and Number already exists."),
        (False, 3000, "Constraint “edition_pages_max” is violated."),
    ],
)
def test_forms_valid_shows_the_message_of_the_constraint(book, monkeypatch, existing, pages, message):
    """The user reads the message of the constraint, not the dictionary of the errors"""
    if existing:
        Edition.objects.create(book=book, number=1)
    view = bound_view(EditionCreateView)
    form = valid_form(Edition(book=book, number=1, pages=pages))
    received = []
    monkeypatch.setattr(
        view, "forms_invalid", lambda form, inlines, **kwargs: received.append(form.non_field_errors())
    )

    with translation.override("en"):
        view.forms_valid(form, [])

    assert received == [[message]]
