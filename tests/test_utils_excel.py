"""Tests for django_webix.utils.excel."""

import pytest
from django_webix.utils.excel import column_letter


@pytest.mark.parametrize(
    "index, letter",
    [(0, "A"), (25, "Z"), (26, "AA"), (51, "AZ"), (52, "BA"), (701, "ZZ"), (702, "AAA"), (18277, "ZZZ")],
)
def test_column_letter(index, letter):
    assert column_letter(index) == letter


def test_column_letter_matches_xlrd_colname_where_xlrd_works():
    """xlrd.colname, which it replaces, only writes two letters: up to ZZ (701)."""
    from xlrd import colname

    assert [column_letter(index) for index in range(702)] == [colname(index) for index in range(702)]
