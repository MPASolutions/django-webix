"""Pytest configuration for django-webix test suite.

The tests/ directory is configured as both a Django settings package and a
pytest collection root. ``pyproject.toml`` points DJANGO_SETTINGS_MODULE to
``tests.settings`` and pytest discovers tests under ``tests/``.

Fixture autouse ``_reset_dal_context_params`` evita context bleed tra test:
``django_dal`` setta state thread-local durante richieste HTTP ma non lo
ripulisce a teardown. Vedi commento in dj/testapp/tests/conftest.py:5-19
del POC che adotta lo stesso pattern.
"""

import pytest
from django.contrib.auth.models import User
from model_bakery import baker


@pytest.fixture(autouse=True)
def _reset_dal_context_params():
    """Clear django_dal thread-local context params after each test.

    DAL's ContextParamsMiddleware sets thread-local state on each HTTP
    request but never clears it on teardown. When a later test that does
    not use HTTP runs, it inherits the previous test's user and may fail
    permission checks. Reset on yield to enforce isolation.

    Eccezioni durante il reset vengono loggate (non swallowed silenziosamente):
    se la API di django_dal cambia, il segnale resta visibile.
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


# -------- Auth fixtures (riusate da test portati dal POC) -------- #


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


# -------- Domain fixtures (mirror minimal di dj/testapp/tests/conftest.py) -------- #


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
