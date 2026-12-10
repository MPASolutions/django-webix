"""Pytest configuration for django-webix test suite.

The tests/ directory is configured as both a Django settings package and a
pytest collection root. ``pyproject.toml`` points DJANGO_SETTINGS_MODULE to
``tests.settings`` and pytest discovers tests under ``tests/``.

The autouse fixture ``_reset_dal_context_params`` keeps the context from bleeding
between tests: ``django_dal`` sets thread-local state during HTTP requests but does
not clear it on teardown.
"""

import os
import sys
from pathlib import Path

import pytest
from django.contrib.auth.models import User
from django.utils import translation
from model_bakery import baker


def pytest_sessionstart(session: pytest.Session) -> None:
    """With DJANGO_WEBIX_TEST_BROWSER_REQUIRED (make test-browser) a missing prerequisite of the browser tests stops
    the run with what is missing and how to fix it, instead of skipping those tests"""
    if not os.environ.get("DJANGO_WEBIX_TEST_BROWSER_REQUIRED"):
        return
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        pytest.exit("playwright is not installed in this environment. Run: make setup", returncode=1)
    webix = os.environ.get("DJANGO_WEBIX_TEST_WEBIX", "")
    for name in ["webix.min.js", "webix.min.css", "skins/compact.min.css"]:
        if not webix or not (Path(webix) / name).is_file():
            pytest.exit(
                f"DJANGO_WEBIX_TEST_WEBIX={webix!r} has no {name}. Point it to the codebase folder of Webix PRO, "
                "e.g. export DJANGO_WEBIX_TEST_WEBIX=/path/to/webix/codebase",
                returncode=1,
            )
    with sync_playwright() as p:
        try:
            p.chromium.launch().close()
        except Error as e:
            pytest.exit(
                f"playwright cannot start chromium ({e.message.splitlines()[0]}). "
                f"Run: {sys.executable} -m playwright install --only-shell chromium",
                returncode=1,
            )


@pytest.fixture(autouse=True)
def _reset_dal_context_params():
    """Clear django_dal thread-local context params after each test.

    DAL's ContextParamsMiddleware sets thread-local state on each HTTP
    request but never clears it on teardown. When a later test that does
    not use HTTP runs, it inherits the previous test's user and may fail
    permission checks. Reset on yield to enforce isolation.

    Exceptions during the reset are logged (never swallowed): if the API of
    django_dal changes, the signal stays visible.
    """
    import logging
    import warnings

    logger = logging.getLogger(__name__)
    yield
    try:
        from django_dal.params import get_context_params

        get_context_params().set_to_none()
    except Exception as exc:
        logger.warning("DAL context reset failed: %s", exc)
        warnings.warn(f"DAL context reset failed: {exc}", stacklevel=2)


@pytest.fixture
def english(settings):
    """The package in its own language: tests that read the texts of a page do not depend on LANGUAGE_CODE, the
    setting covers the thread of the live server of the browser tests"""
    settings.LANGUAGE_CODE = "en"
    with translation.override("en"):
        yield


# -------- Auth fixtures -------- #


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(username="admin", password="admin123", email="admin@test.it")


@pytest.fixture
def admin_client(client, admin_user):
    client.force_login(admin_user)
    return client


@pytest.fixture
def regular_user(db):
    return User.objects.create_user(username="regular", password="regular123", email="regular@test.it")


@pytest.fixture
def regular_client(client, regular_user):
    client.force_login(regular_user)
    return client


# -------- Domain fixtures -------- #


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="Italo Calvino", birth_year=1923)


@pytest.fixture
def book(db, author):
    return baker.make(
        "app_name.Book",
        title="Il barone rampante",
        author=author,
        isbn="9788804668282",
        published_year=1957,
    )


@pytest.fixture
def genre(db):
    return baker.make("app_name.Genre", name="Fiction")


@pytest.fixture
def chapters(db, book):
    return baker.make(
        "app_name.Chapter",
        book=book,
        number=baker.seq(1),
        _quantity=3,
        _fill_optional=True,
    )


@pytest.fixture
def review(db, book):
    return baker.make(
        "app_name.Review",
        book=book,
        reviewer="Critic A",
        rating=5,
        comment="Capolavoro",
    )


@pytest.fixture
def inline_default_target(db):
    """InlineModel row the InlineStackedModel field defaults point at.

    ``foreign_default`` defaults to 1 and ``inlinemodels_default`` to [1], so
    every form built for that model carries an initial resolved against the
    database by ``BaseWebixMixin.get_elements``. Without the row the lookup
    raises and the view answers 500. Any view wiring InlineStackedModelInline
    needs this fixture.
    """
    return baker.make("app_name.InlineModel", pk=1, inline_field="default target")
