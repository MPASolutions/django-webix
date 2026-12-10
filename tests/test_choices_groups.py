"""
Choices with groups: the label of a value inside a group is found by the wizard summary and by annotate_display.
"""

import pytest
from django import forms
from django_webix.utils.annotations import annotate_display
from tests.app_name.models import Edition
from tests.app_name.views import BookSummaryStep

BINDINGS = [("Paper", [("hard", "Hardcover"), ("soft", "Paperback")]), ("ebook", "E-book")]


class BindingForm(forms.Form):
    """A choice and a multiple choice with groups"""

    binding = forms.ChoiceField(choices=BINDINGS)
    bindings = forms.MultipleChoiceField(choices=BINDINGS)


@pytest.mark.django_db
def test_annotate_display_finds_the_labels_inside_the_groups(book):
    """The label of a value in a group and of a value outside the groups"""
    Edition.objects.create(book=book, number=1, binding="hard")
    Edition.objects.create(book=book, number=2, binding="ebook")

    labels = Edition.objects.annotate(label=annotate_display(Edition, "binding")).order_by("number")

    assert list(labels.values_list("label", flat=True)) == ["Hardcover", "E-book"]


def test_summary_finds_the_labels_inside_the_groups():
    """The summary shows the labels of the values, in a group or not"""
    form = BindingForm(data={"binding": "soft", "bindings": ["hard", "ebook"]})
    summary = BookSummaryStep(None)

    assert form.is_valid()
    assert summary.get_summary_value(form, "binding") == "Paperback"
    assert summary.get_summary_value(form, "bindings") == "Hardcover, E-book"


def test_summary_of_an_invalid_form_keeps_unknown_values():
    """A value that is not a choice is shown as it was sent"""
    form = BindingForm(data={"binding": "papyrus", "bindings": ["hard"]})
    summary = BookSummaryStep(None)

    assert not form.is_valid()
    assert summary.get_summary_value(form, "binding") == "papyrus"
