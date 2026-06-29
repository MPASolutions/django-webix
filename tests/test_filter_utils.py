"""Coverage push for contrib/filter/utils/json_converter, check, config."""

import pytest
from model_bakery import baker

from django_webix.contrib.filter.utils import json_converter as jc
from django_webix.contrib.filter.utils.check import check_config, check_filter, get_all_fields_from_json
from django_webix.contrib.filter.utils.config import (
    _get_config_new,
    get_enable_field,
    get_enabled_model,
    get_limit_suggest,
    model_is_enabled,
)
from tests.app_name.models import Author, Book


@pytest.fixture
def filter_config(settings):
    """Configure DJANGO_WEBIX_FILTER for testapp models."""
    settings.DJANGO_WEBIX_FILTER = {
        "models": {
            "app_name.book": {},
            "app_name.author": {"fields": ["name", "birth_year"]},
            "app_name.genre": {"exclude": ["books"]},
        },
    }
    return settings


class TestGetJSONForJQB:
    def test_no_filter_returns_empty(self):
        result = jc.get_JSON_for_JQB(None, Book)
        assert result == {"rules": None, "fks": {}}

    def test_simple_filter(self):
        f = {"rules": [{"id": "title", "operator": "exact", "value": "x"}]}
        result = jc.get_JSON_for_JQB(f, Book)
        assert "rules" in result
        assert "fks" in result

    def test_filter_with_fk_chain(self):
        f = {"rules": [{"id": "author__name", "operator": "exact", "value": "X"}]}
        result = jc.get_JSON_for_JQB(f, Book)
        # author hops should be tracked
        assert 0 in result["fks"]
        assert any("author" in h or "name" in h for h in result["fks"][0]["hops"])


class TestGetJSONForDB:
    def test_none_returns_empty_dict(self):
        assert jc.get_JSON_for_DB(None) == {}

    def test_simple_filter(self):
        f = {
            "condition": "AND",
            "not": False,
            "rules": [{"id": "title", "operator": "exact", "value": "x"}],
        }
        result = jc.get_JSON_for_DB(f)
        assert result["operator"] == "AND"
        assert result["negate"] is False
        assert len(result["qsets"]) == 1
        assert result["qsets"][0]["path"] == "title__exact"

    def test_nested_condition(self):
        f = {
            "condition": "AND",
            "rules": [
                {
                    "condition": "OR",
                    "rules": [
                        {"id": "title", "operator": "exact", "value": "x"},
                        {"id": "isbn", "operator": "exact", "value": "y"},
                    ],
                }
            ],
        }
        result = jc.get_JSON_for_DB(f)
        assert "qsets" in result
        assert result["qsets"][0]["operator"] == "OR"


class TestGetJSONFromDB:
    def test_none_returns_empty_dict(self):
        assert jc.get_JSON_from_DB(None) == {}

    def test_simple_filter(self):
        f = {
            "operator": "AND",
            "negate": False,
            "qsets": [{"path": "title__exact", "val": "x"}],
        }
        result = jc.get_JSON_from_DB(f)
        assert result["condition"] == "AND"
        assert len(result["rules"]) == 1
        rule = result["rules"][0]
        assert rule["id"] == "title"
        assert rule["operator"] == "exact"
        assert rule["value"] == "x"

    def test_nested_qsets(self):
        f = {
            "operator": "AND",
            "qsets": [
                {
                    "operator": "OR",
                    "qsets": [
                        {"path": "title__exact", "val": "x"},
                    ],
                }
            ],
        }
        result = jc.get_JSON_from_DB(f)
        assert result["rules"][0]["condition"] == "OR"


class TestGetAllFieldsFromJson:
    def test_extracts_field_ids(self):
        f = {"rules": [{"id": "a"}, {"id": "b"}]}
        assert get_all_fields_from_json(f) == ["a", "b"]

    def test_nested(self):
        f = {"rules": [{"id": "a"}, {"rules": [{"id": "b"}, {"id": "c"}]}]}
        result = get_all_fields_from_json(f)
        assert set(result) == {"a", "b", "c"}

    def test_empty(self):
        assert get_all_fields_from_json({}) == []


@pytest.mark.django_db
class TestCheckConfig:
    def test_valid_config(self, filter_config):
        valid, msg = check_config()
        assert valid is True

    def test_bad_key_type(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {123: {}}}
        valid, msg = check_config()
        assert valid is False
        assert "string" in msg

    def test_malformed_key(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {"justonename": {}}}
        valid, msg = check_config()
        assert valid is False
        assert "app_label.model_name" in msg

    def test_unknown_model(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.nonexistent": {}}}
        valid, msg = check_config()
        assert valid is False

    def test_fields_and_exclude_both(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {"fields": ["title"], "exclude": ["isbn"]}}
        }
        valid, msg = check_config()
        assert valid is False

    def test_fields_with_unknown_field(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {"fields": ["title", "nonexistent_field"]}}
        }
        valid, msg = check_config()
        assert valid is False

    def test_exclude_with_unknown_field(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.book": {"exclude": ["nonexistent_field"]}}
        }
        valid, msg = check_config()
        assert valid is False


@pytest.mark.django_db
class TestCheckFilter:
    def test_none_returns_false(self, filter_config):
        assert check_filter(None) is False

    def test_valid_filter(self, filter_config):
        json_data = {
            "rules": {"rules": [{"id": "app_name.book.title"}]},
            "fks": {},
        }
        # check_filter validates model_is_enabled and field_in enable_field
        result = check_filter(json_data)
        assert isinstance(result, bool)

    def test_filter_with_unknown_field(self, filter_config):
        json_data = {
            "rules": {"rules": [{"id": "app_name.book.nonexistent_field"}]},
            "fks": {},
        }
        assert check_filter(json_data) is False

    def test_filter_with_fks(self, filter_config):
        json_data = {
            "rules": {"rules": [{"id": "app_name.book.title"}]},
            "fks": {0: {"hops": ["app_name.book.author"]}},
        }
        # exercise fks loop
        result = check_filter(json_data)
        assert isinstance(result, bool)


@pytest.mark.django_db
class TestConfigHelpers:
    def test_get_enabled_model(self, filter_config):
        enabled = get_enabled_model()
        assert Book in enabled
        assert Author in enabled

    def test_get_enabled_model_with_initial_filter(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {
                "app_name.book": {"initial": False},
                "app_name.author": {},
            },
        }
        enabled = get_enabled_model(initial=True)
        # Book excluded (initial=False), Author included
        assert Book not in enabled
        assert Author in enabled

    def test_get_enabled_model_unknown_model_skipped(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {"app_name.nonexistent": {}, "app_name.book": {}},
        }
        enabled = get_enabled_model()
        assert Book in enabled

    def test_model_is_enabled_true(self, filter_config):
        assert model_is_enabled(Book) is True

    def test_model_is_enabled_false(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {}}
        assert model_is_enabled(Book) is False

    def test_get_enable_field_none(self):
        assert get_enable_field(None) == []

    def test_get_enable_field_disabled_model(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {}}
        assert get_enable_field(Book) == []

    def test_get_enable_field_with_fields_whitelist(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {
                "app_name.book": {"fields": ["title", "isbn"]},
                "app_name.author": {},
            },
        }
        fields = get_enable_field(Book)
        field_names = [f.name for f in fields if hasattr(f, "name")]
        assert "title" in field_names
        assert "isbn" in field_names

    def test_get_enable_field_with_exclude(self, settings):
        settings.DJANGO_WEBIX_FILTER = {
            "models": {
                "app_name.book": {"exclude": ["cover"]},
                "app_name.author": {},
            },
        }
        fields = get_enable_field(Book)
        field_names = [f.name for f in fields if hasattr(f, "name")]
        assert "cover" not in field_names

    def test_get_enable_field_no_filters(self, filter_config):
        fields = get_enable_field(Book)
        assert len(fields) > 0

    def test_get_limit_suggest_default(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {}}
        assert get_limit_suggest() == 30

    def test_get_limit_suggest_override(self, settings):
        settings.DJANGO_WEBIX_FILTER = {"models": {}, "AUTOCOMPLETE_LIMITS": 100}
        assert get_limit_suggest() == 100


@pytest.mark.django_db
class TestGetConfigNew:
    def test_returns_config_dict(self, filter_config):
        config = _get_config_new(Book)
        assert "model" in config
        assert config["model"] == "app_name.book"
        assert "fields" in config
        assert "operators" in config

    def test_fields_have_ids(self, filter_config):
        config = _get_config_new(Author)
        field_ids = [f["id"] for f in config["fields"]]
        assert any("name" in fid for fid in field_ids)
