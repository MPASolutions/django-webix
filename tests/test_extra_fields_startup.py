"""The extra fields reach the models at the first use of the database, never while the applications load."""

import warnings

import pytest
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.db.backends.signals import connection_created
from django.test.utils import CaptureQueriesContext
from django_webix.contrib.extra_fields.models import ModelField
from tests.app_name.models import Magazine


@pytest.fixture
def config():
    """The application config, with the extra fields it adds to Magazine taken away at the end"""
    yield apps.get_app_config("dwextra_fields")
    for field in [f for f in Magazine._meta.private_fields if f.name == "issue"]:
        Magazine._meta.private_fields.remove(field)
    Magazine._meta._expire_cache()


@pytest.mark.django_db
def test_ready_does_not_query_the_database(config):
    """Loading the application reads nothing: Django warns about queries made during the app initialization"""
    with CaptureQueriesContext(connection) as queries, warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        config.ready()
    assert len(queries) == 0
    connection_created.disconnect(dispatch_uid="dwextra_fields_contribute")


@pytest.mark.django_db
def test_extra_fields_added_at_the_first_connection(config):
    """The fields defined in the database are on the model once a connection opens"""
    ModelField.objects.create(
        content_type=ContentType.objects.get_for_model(Magazine),
        label="Issue",
        field_name="issue",
        field_type="IntegerField",
    )
    config.contribute_extra_fields(sender=connection.__class__, connection=connection)

    assert Magazine._meta.get_field("issue").verbose_name == "Issue"
    # a second connection does not add the field again
    config.contribute_extra_fields(sender=connection.__class__, connection=connection)
    assert [f.name for f in Magazine._meta.private_fields].count("issue") == 1
