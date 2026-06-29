"""Coverage push for contrib.admin.templatetags.django_webix_admin_utils."""

import pytest
from django.template import Context, Template, TemplateSyntaxError

from django_webix.contrib.admin.templatetags.django_webix_admin_utils import (
    SetVarNode,
    getattr as tt_getattr,
    is_app_installed,
    split,
)


def _render(src, ctx=None):
    return Template(src).render(Context(ctx or {}))


class TestFilters:
    def test_is_app_installed_true(self):
        assert is_app_installed("django_webix") is True

    def test_is_app_installed_false(self):
        assert is_app_installed("nonexistent_app") is False

    def test_split(self):
        assert split("a,b,c", ",") == ["a", "b", "c"]
        assert split("hello world", " ") == ["hello", "world"]


class TestGetattrFilter:
    class _Dummy:
        x = 5

        def m(self):
            return "called"

    def test_get_attr(self):
        assert tt_getattr(self._Dummy(), "x,0") == 5

    def test_get_default(self):
        assert tt_getattr(self._Dummy(), "missing,fallback") == "fallback"

    def test_no_default(self):
        result = tt_getattr(self._Dummy(), "missing")
        assert result == ""

    def test_callable(self):
        assert tt_getattr(self._Dummy(), "m,") == "called"


@pytest.mark.django_db
class TestOrderByFilter:
    def test_order_by_filter(self):
        from model_bakery import baker
        from tests.app_name.models import Book

        author = baker.make("app_name.Author")
        baker.make("app_name.Book", author=author, title="C", isbn="oc-1")
        baker.make("app_name.Book", author=author, title="A", isbn="oa-1")
        out = _render(
            "{% load django_webix_admin_utils %}{% for b in books|order_by:'title' %}{{ b.title }}|{% endfor %}",
            {"books": Book.objects.all()},
        )
        assert "A|" in out and "C|" in out


class TestHeaderWebgis:
    def test_returns_empty_when_leaflet_not_installed(self):
        out = _render("{% load django_webix_admin_utils %}{% header_webgis %}")
        # django_webix_leaflet not installed in testproject
        assert out == ""


class TestSetVarTag:
    def test_setvar_with_quotes(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% setvar \"hello\" as g %}{{ g }}"
        )
        assert out == "hello"

    def test_setvar_missing_args_raises(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_admin_utils %}{% setvar %}")

    def test_setvar_invalid_args_no_as(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_admin_utils %}{% setvar \"x\" foo %}")

    def test_setvar_unquoted_raises(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_admin_utils %}{% setvar bareword as v %}")

    def test_setvar_render_returns_empty(self):
        node = SetVarNode("v", "k")
        ctx = Context()
        assert node.render(ctx) == ""
        assert ctx["k"] == "v"


class TestFriendlyLoad:
    def test_existing_lib(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% friendly_load django_webix_admin_utils %}OK"
        )
        assert "OK" in out

    def test_missing_lib_ignored(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% friendly_load nonexistent_lib %}OK"
        )
        assert "OK" in out

    def test_from_syntax_missing_lib(self):
        out = _render(
            "{% load django_webix_admin_utils %}"
            "{% friendly_load some_tag from nonexistent_lib %}OK"
        )
        assert "OK" in out


class TestIfHasTag:
    def test_true_branch(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% if_has_tag now %}YES{% else %}NO{% endif_has_tag %}"
        )
        assert "YES" in out

    def test_false_else(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% if_has_tag fake_tag %}YES{% else %}NO{% endif_has_tag %}"
        )
        assert "NO" in out

    def test_false_no_else(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% if_has_tag fake_tag %}YES{% endif_has_tag %}"
        )
        assert "YES" not in out

    def test_missing_args(self):
        with pytest.raises(TemplateSyntaxError):
            Template("{% load django_webix_admin_utils %}{% if_has_tag %}{% endif_has_tag %}")

    def test_ifnot_has_tag_true(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% ifnot_has_tag fake_tag %}YES{% else %}NO{% endifnot_has_tag %}"
        )
        assert "YES" in out

    def test_ifnot_has_tag_false(self):
        out = _render(
            "{% load django_webix_admin_utils %}{% ifnot_has_tag now %}YES{% else %}NO{% endifnot_has_tag %}"
        )
        assert "NO" in out
