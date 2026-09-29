"""Coverage push for contrib/filter/enums.py + filters/defaults.py."""

import json

import pytest
from django.test import RequestFactory
from django_filtersmerger import FilterMerger
from model_bakery import baker

from django_webix.contrib.filter.enums import FilterVisibility
from django_webix.contrib.filter.filters.defaults import (
    DjangoAdvancedOTFWebixFilter,
    DjangoAdvancedWebixFilter,
)
from django_webix.contrib.filter.models import WebixFilter
from tests.app_name.models import Author, Book


def _run_filter(filter_class, params, model):
    """Build a FilterMerger with params dict and run filter on model."""
    f = filter_class()
    fm = FilterMerger(params=params)
    f.set_params(fm.get_params_proxy())
    return f.filter_queryset(model.objects.all())


class TestFilterVisibilityEnum:
    def test_enum_values(self):
        assert FilterVisibility.PUBLIC.value == "public"
        assert FilterVisibility.PRIVATE.value == "private"
        assert FilterVisibility.RESTRICTED.value == "restricted"

    def test_enum_members(self):
        members = [m.name for m in FilterVisibility]
        assert {"PUBLIC", "PRIVATE", "RESTRICTED"}.issubset(set(members))


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


@pytest.fixture
def filter_config(settings):
    """The advanced filters apply only to the models and fields the filter builder offers"""
    settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.book": {}, "app_name.author": {}}}
    return settings


@pytest.mark.django_db
class TestDjangoAdvancedOTFWebixFilter:
    def test_no_param_returns_unmodified_queryset(self, author):
        baker.make("app_name.Book", author=author, isbn="otf-1")
        qs = _run_filter(DjangoAdvancedOTFWebixFilter, {}, Book)
        assert qs.count() == Book.objects.all().count()

    def test_with_simple_otf_filter(self, author, filter_config):
        baker.make("app_name.Book", author=author, title="MatchMe", isbn="otf-m")
        baker.make("app_name.Book", author=author, title="Other", isbn="otf-o")
        otf_payload = {
            "condition": "AND",
            "not": False,
            "rules": [
                {"id": "title", "field": "title", "type": "string", "operator": "exact", "value": "MatchMe"}
            ],
        }
        qs = _run_filter(
            DjangoAdvancedOTFWebixFilter,
            {"OTFFILTER": json.dumps(otf_payload)},
            Book,
        )
        assert qs.count() == 1
        assert qs.first().title == "MatchMe"


@pytest.mark.django_db
class TestDjangoAdvancedWebixFilter:
    def test_no_param_returns_unmodified_queryset(self, author):
        baker.make("app_name.Book", author=author, isbn="dwf-1")
        qs = _run_filter(DjangoAdvancedWebixFilter, {}, Book)
        assert qs.count() == Book.objects.all().count()

    def test_with_saved_filter(self, author, filter_config):
        baker.make("app_name.Book", author=author, title="Saved", isbn="dwf-s")
        baker.make("app_name.Book", author=author, title="NotSaved", isbn="dwf-ns")
        wf = WebixFilter.objects.create(
            title="t1",
            model="app_name.book",
            shared_edit_group=False,
            filter={
                "operator": "AND",
                "negate": False,
                "qsets": [{"path": "title", "val": "Saved"}],
            },
        )
        qs = _run_filter(
            DjangoAdvancedWebixFilter,
            {"ADVANCEDFILTER": str(wf.id)},
            Book,
        )
        assert qs.count() == 1

    def test_multiple_filter_ids_comma_separated(self, author, filter_config):
        b1 = baker.make("app_name.Book", author=author, title="C1", isbn="dwf-c1")
        wf1 = WebixFilter.objects.create(
            title="x", model="app_name.book", shared_edit_group=False,
            filter={"operator": "AND", "negate": False, "qsets": [{"path": "title", "val": "C1"}]}
        )
        wf2 = WebixFilter.objects.create(
            title="y", model="app_name.book", shared_edit_group=False,
            filter={"operator": "AND", "negate": False, "qsets": [{"path": "isbn", "val": "dwf-c1"}]}
        )
        qs = _run_filter(
            DjangoAdvancedWebixFilter,
            {"ADVANCEDFILTER": f"{wf1.id},{wf2.id}"},
            Book,
        )
        assert b1 in list(qs)
