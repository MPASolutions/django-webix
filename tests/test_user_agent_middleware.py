"""Unit tests for django_webix.middleware helpers."""

import pytest

from django_webix.middleware import get_limit_version


@pytest.mark.parametrize(
    "family,expected",
    [
        ("chromium", 60),
        ("chrome mobile", 60),
        ("ie", 12),
        ("samsung internet", 8),
        ("safari", 11),
        ("edge", 40),
        ("firefox", 60),
        ("opera", 47),
        ("unknown browser", None),
    ],
)
def test_get_limit_version(family, expected):
    assert get_limit_version(family) == expected


def test_get_limit_version_ie_excludes_11():
    """ie family limit is 12: that excludes IE11 even if user_agent says 11."""
    assert get_limit_version("ie") == 12
