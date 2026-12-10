"""
The management form of the webix formsets is the one of Django drawn as webix elements: same fields, same order, same
cleaning of missing or tampered counts.
"""

import re

from django.forms.formsets import ManagementForm
from django_webix.forms.formsets import WebixManagementForm


def test_is_the_management_form_of_django():
    """Fields and cleaning come from the form of Django"""
    assert issubclass(WebixManagementForm, ManagementForm)
    assert list(WebixManagementForm.base_fields) == list(ManagementForm.base_fields)


def test_fields_in_the_order_of_django():
    """The page gets the four counts in the order of Django"""
    form = WebixManagementForm(
        prefix="chapters",
        initial={"TOTAL_FORMS": 2, "INITIAL_FORMS": 1, "MIN_NUM_FORMS": 0, "MAX_NUM_FORMS": 1000},
    )

    names = re.findall(r'"name": "([^"]+)"', form.as_webix())

    assert names == [
        "chapters-TOTAL_FORMS",
        "chapters-INITIAL_FORMS",
        "chapters-MIN_NUM_FORMS",
        "chapters-MAX_NUM_FORMS",
    ]


def test_counts_are_hidden_integers():
    """Total and initial required, minimum and maximum optional"""
    form = WebixManagementForm(prefix="chapters")

    assert [(name, field.required) for name, field in form.fields.items()] == [
        ("TOTAL_FORMS", True),
        ("INITIAL_FORMS", True),
        ("MIN_NUM_FORMS", False),
        ("MAX_NUM_FORMS", False),
    ]
    assert all(field.widget.is_hidden for field in form.fields.values())


def test_tampered_counts_are_zero():
    """Counts that are not numbers: an invalid form with zero rows, as in Django"""
    form = WebixManagementForm({"chapters-TOTAL_FORMS": "x", "chapters-INITIAL_FORMS": ""}, prefix="chapters")

    assert not form.is_valid()
    assert (form.cleaned_data["TOTAL_FORMS"], form.cleaned_data["INITIAL_FORMS"]) == (0, 0)


def test_instances_do_not_share_fields():
    """Every form has its own fields, the class keeps its own"""
    first = WebixManagementForm(prefix="a")
    second = WebixManagementForm(prefix="b")

    assert first.fields["TOTAL_FORMS"] is not second.fields["TOTAL_FORMS"]
    assert first.fields["TOTAL_FORMS"] is not WebixManagementForm.base_fields["TOTAL_FORMS"]
