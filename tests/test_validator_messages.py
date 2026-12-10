"""The messages of the validator name rows and columns by their number, as every language writes it."""

import pytest
from django.utils import translation
from django_webix.contrib.validator.utils import ERR_MSG


@pytest.mark.parametrize(
    "key, arguments, message",
    [
        ("HEADER", (1,), "Column headers (row 1) are incorrect"),
        ("COL_POS", (2, "B", "isbn", "code"), "The name of column 2 (B) must be 'isbn' (instead of 'code')"),
    ],
)
def test_row_and_column_numbers(key, arguments, message):
    """No "2^ row": the number goes in the sentence"""
    with translation.override("en"):
        assert str(ERR_MSG[key]).format(*arguments) == message
