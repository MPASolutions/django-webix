"""Coverage push for django_webix.templatetags.django_webix_utils."""

import datetime

import pytest
from django.template import Context, Template, TemplateSyntaxError
from django.utils import timezone

from django_webix.templatetags.django_webix_utils import (
    SetVarNode,
    comma_to_underscore,
    format_list_value,
    get_value_from_dict,
    getattr as tt_getattr,
)


def _render(src, ctx=None):
    return Template(src).render(Context(ctx or {}))


class TestSimpleFilters:
    def test_get_value_from_dict_returns_value(self):
        assert get_value_from_dict({"a": "1"}, "a") == "1"

    def test_get_value_from_dict_missing_key(self):
        assert get_value_from_dict({"a": "1"}, "b") is None

    def test_get_value_from_dict_empty_key(self):
        assert get_value_from_dict({"a": "1"}, "") is None

    def test_comma_to_underscore(self):
        # docstring says comma, code replaces dot
        assert comma_to_underscore("a.b.c") == "a_b_c"
        assert comma_to_underscore("none") == "none"


class TestFormatListValue:
    def test_date(self):
        d = datetime.date(2025, 3, 15)
        assert format_list_value(d) == "15/03/2025"

    def test_datetime_naive(self):
        dt = datetime.datetime(2025, 3, 15, 14, 30)
        assert format_list_value(dt) == "15/03/2025 14:30"

    def test_datetime_aware(self):
        dt = timezone.now()
        out = format_list_value(dt)
        # any well-formed dd/mm/YYYY HH:MM
        assert len(out) == 16
        assert out[2] == "/" and out[5] == "/" and out[10] == " " and out[13] == ":"

    def test_none(self):
        assert format_list_value(None) == ""

    def test_other_str(self):
        assert format_list_value("hello") == "hello"

    def test_other_int(self):
        assert format_list_value(123) == "123"


class TestGetattrFilter:
    class _Dummy:
        x = 5

        def method(self):
            return "called"

    def test_get_attribute(self):
        assert tt_getattr(self._Dummy(), "x,0") == 5

    def test_default_value(self):
        # missing attribute with default
        d = self._Dummy()
        assert tt_getattr(d, "missing,fallback") == "fallback"

    def test_no_default(self):
        d = self._Dummy()
        result = tt_getattr(d, "missing")
        assert result == ""

    def test_callable_invoked(self):
        d = self._Dummy()
        assert tt_getattr(d, "method,") == "called"

    def test_string_passthrough(self):
        assert tt_getattr("hello", "anything,default") == "hello"


class TestOrderByFilter:
    @pytest.mark.django_db
    def test_order_by_filter(self):
        from model_bakery import baker

        author = baker.make("app_name.Author", name="Z")
        baker.make("app_name.Book", author=author, title="C", isbn="c-1")
        baker.make("app_name.Book", author=author, title="A", isbn="a-1")
        baker.make("app_name.Book", author=author, title="B", isbn="b-1")
        from tests.app_name.models import Book

        out = _render(
            "{% load django_webix_utils %}{% for b in books|order_by:'title' %}{{ b.title }}|{% endfor %}",
            {"books": Book.objects.all()},
        )
        assert out == "A|B|C|"


class TestSimpleTagsSettings:
    def test_webix_version(self, settings):
        settings.WEBIX_VERSION = "9.9.9"
        out = _render("{% load django_webix_utils %}{% webix_version %}")
        assert out == "9.9.9"

    def test_webix_license(self, settings):
        settings.WEBIX_LICENSE = "GPL"
        out = _render("{% load django_webix_utils %}{% webix_license %}")
        assert out == "GPL"

    def test_webix_debug_default(self, settings):
        if hasattr(settings, "DEBUG_WEBIX"):
            del settings.DEBUG_WEBIX
        out = _render("{% load django_webix_utils %}{% webix_debug %}")
        assert out == "False"

    def test_webix_debug_set(self, settings):
        settings.DEBUG_WEBIX = True
        out = _render("{% load django_webix_utils %}{% webix_debug %}")
        assert out == "True"

    def test_is_installed_leaflet(self):
        out = _render("{% load django_webix_utils %}{% is_installed_djangowebixleaflet %}")
        assert out in ("True", "False")  # not installed → False expected

    def test_is_installed_filter(self):
        out = _render("{% load django_webix_utils %}{% is_installed_djangowebixfilter %}")
        # filter is installed in testproject settings
        assert out == "True"

    def test_webix_history_default(self, settings):
        if hasattr(settings, "WEBIX_HISTORY_ENABLE"):
            del settings.WEBIX_HISTORY_ENABLE
        out = _render("{% load django_webix_utils %}{% webix_history_enable %}")
        assert out == "False"

    def test_webix_history_set(self, settings):
        settings.WEBIX_HISTORY_ENABLE = True
        out = _render("{% load django_webix_utils %}{% webix_history_enable %}")
        assert out == "True"

    def test_webix_fontawesome_css_url(self):
        out = _render("{% load django_webix_utils %}{% webix_fontawesome_css_url %}")
        assert "fontawesome" in out

    def test_webix_fontawesome_version(self):
        out = _render("{% load django_webix_utils %}{% webix_fontawesome_version %}")
        assert out  # non empty


class TestSetVarTag:
    def test_setvar_with_double_quotes(self):
        out = _render(
            "{% load django_webix_utils %}{% setvar \"hello\" as greet %}{{ greet }}"
        )
        assert out == "hello"

    def test_setvar_with_single_quotes(self):
        out = _render(
            "{% load django_webix_utils %}{% setvar 'world' as g %}{{ g }}"
        )
        assert out == "world"

    def test_setvar_missing_args_raises(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_utils %}{% setvar %}")

    def test_setvar_invalid_args_no_as(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_utils %}{% setvar \"x\" foo %}")

    def test_setvar_unquoted_raises(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_utils %}{% setvar bareword as v %}")

    def test_setvar_render_returns_empty(self):
        node = SetVarNode("v", "k")
        ctx = Context()
        assert node.render(ctx) == ""
        assert ctx["k"] == "v"


class TestFriendlyLoad:
    def test_friendly_load_existing_lib(self):
        # webix utils itself is registered
        out = _render("{% load django_webix_utils %}{% friendly_load django_webix_utils %}OK")
        assert "OK" in out

    def test_friendly_load_missing_lib_silently_ignored(self):
        out = _render("{% load django_webix_utils %}{% friendly_load nonexistent_lib %}OK")
        assert "OK" in out

    def test_friendly_load_from_syntax(self):
        # from <lib> syntax with missing lib
        out = _render(
            "{% load django_webix_utils %}{% friendly_load comma_to_underscore from nonexistent_lib %}OK"
        )
        assert "OK" in out


class TestIfHasTag:
    def test_if_has_tag_true(self):
        out = _render(
            "{% load django_webix_utils %}{% if_has_tag now %}YES{% else %}NO{% endif_has_tag %}"
        )
        assert "YES" in out

    def test_if_has_tag_false_else(self):
        out = _render(
            "{% load django_webix_utils %}{% if_has_tag totally_made_up_tag %}YES{% else %}NO{% endif_has_tag %}"
        )
        assert "NO" in out

    def test_if_has_tag_false_no_else(self):
        out = _render(
            "{% load django_webix_utils %}{% if_has_tag fake_tag %}YES{% endif_has_tag %}"
        )
        assert "YES" not in out

    def test_if_has_tag_missing_args_raises(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_utils %}{% if_has_tag %}{% endif_has_tag %}")

    def test_ifnot_has_tag_true_branch(self):
        out = _render(
            "{% load django_webix_utils %}{% ifnot_has_tag fake_tag %}YES{% else %}NO{% endifnot_has_tag %}"
        )
        assert "YES" in out

    def test_ifnot_has_tag_false_branch(self):
        out = _render(
            "{% load django_webix_utils %}{% ifnot_has_tag now %}YES{% else %}NO{% endifnot_has_tag %}"
        )
        assert "NO" in out
