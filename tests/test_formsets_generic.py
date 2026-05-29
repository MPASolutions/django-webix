"""Coverage push for forms/formsets_generic.py.

Uses ModelFieldValue from django_webix.contrib.extra_fields, which exposes a
GenericForeignKey to any model : perfect for testing WebixGenericInlineFormSet
without adding a custom GFK model to testapp."""

import pytest
from django.contrib.auth.models import AnonymousUser
from model_bakery import baker

from django_webix.contrib.extra_fields.models import ModelField, ModelFieldValue
from django_webix.forms import WebixModelForm
from django_webix.forms.formsets_generic import (
    BaseGenericWebixInlineFormSet,
    WebixGenericInlineFormSet,
    WebixGenericStackedInlineFormSet,
    WebixGenericTabularInlineFormSet,
)
from tests.app_name.models import Book


class _ValueModelForm(WebixModelForm):
    class Meta:
        model = ModelFieldValue
        fields = ["value"]


class BookValueFormSet(WebixGenericInlineFormSet):
    model = ModelFieldValue
    fields = ["value"]
    form_class = _ValueModelForm


class BookValueStackedFormSet(WebixGenericStackedInlineFormSet):
    model = ModelFieldValue
    fields = ["value"]
    form_class = _ValueModelForm


class BookValueTabularFormSet(WebixGenericTabularInlineFormSet):
    model = ModelFieldValue
    fields = ["value"]
    form_class = _ValueModelForm


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


@pytest.fixture
def book_inst(db, author):
    return Book.objects.create(title="X", author=author, isbn="X-1")


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.mark.django_db
class TestWebixGenericInlineFormSet:
    def test_init_resets_mutables(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        assert f.formset_kwargs == {}
        assert f.factory_kwargs == {}
        assert f.form_kwargs == {}
        assert f.initial == []

    def test_init_accepts_initial(self, book_inst, request_obj):
        initial = [{"value": "v1"}]
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst, initial=initial)
        assert f.initial == initial

    def test_get_form_class_defaults(self, book_inst, request_obj):
        from django_webix.forms import WebixModelForm
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        f.form_class = None
        cls = f.get_form_class()
        assert issubclass(cls, WebixModelForm)

    def test_get_formset_class_returns_webix(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        cls = f.get_formset_class()
        assert cls.__name__ == "WebixInlineFormSet"
        assert issubclass(f.formset_class, BaseGenericWebixInlineFormSet)

    def test_get_formset_class_custom(self, book_inst, request_obj):
        class CustomFS(BaseGenericWebixInlineFormSet):
            pass

        class CustomFactory(BookValueFormSet):
            custom_formset_class = CustomFS

        f = CustomFactory(parent_model=Book, request=request_obj, instance=book_inst)
        cls = f.get_formset_class()
        assert issubclass(f.formset_class, CustomFS)

    def test_get_formset_kwargs_has_permissions(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        kwargs = f.get_formset_kwargs()
        assert kwargs["parent_model"] == Book
        assert kwargs["has_add_permission"] is True
        assert kwargs["has_change_permission"] is True
        assert kwargs["has_delete_permission"] is True
        assert kwargs["request"] is request_obj
        assert kwargs["initial"] == []

    def test_get_factory_kwargs_extra_default(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        fk = f.get_factory_kwargs()
        assert fk["extra"] == 3
        assert fk["min_num"] == 0

    def test_get_factory_kwargs_no_add_permission(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        f.has_add_permission = lambda: False
        fk = f.get_factory_kwargs()
        assert fk["extra"] == 0
        assert fk["min_num"] == 0

    def test_get_factory_kwargs_initial_extends_extra(self, book_inst, request_obj):
        initial = [{"value": "a"}, {"value": "b"}, {"value": "c"}, {"value": "d"}, {"value": "e"}]
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst, initial=initial)
        fk = f.get_factory_kwargs()
        assert fk["extra"] >= len(initial)

    def test_permission_defaults_true(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        assert f.has_add_permission() is True
        assert f.has_change_permission() is True
        assert f.has_delete_permission() is True

    def test_get_queryset_override_used(self, book_inst, request_obj):
        f = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        custom_qs = ModelFieldValue.objects.none()
        f.get_queryset = lambda: custom_qs
        kwargs = f.get_formset_kwargs()
        assert kwargs["queryset"] is custom_qs


@pytest.mark.django_db
class TestWebixGenericStackedInlineFormSet:
    def test_template_and_style(self, book_inst, request_obj):
        f = BookValueStackedFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        assert f.template_name == "django_webix/include/edit_inline/stacked.js"
        assert f.style == "stacked"
        assert f.form_class.style == "stacked"


@pytest.mark.django_db
class TestWebixGenericTabularInlineFormSet:
    def test_template_and_style(self, book_inst, request_obj):
        f = BookValueTabularFormSet(parent_model=Book, request=request_obj, instance=book_inst)
        assert f.template_name == "django_webix/include/edit_inline/tabular.js"
        assert f.style == "tabular"
        assert f.form_class.style == "tabular"


@pytest.mark.django_db
class TestBaseGenericWebixInlineFormSetMethods:
    def _make_formset_class(self):
        f = BookValueFormSet(parent_model=Book, request=None, instance=None)
        return f.get_formset_class()

    def test_get_name_from_model(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(
            request=request_obj,
            parent_model=Book,
            instance=book_inst,
            has_add_permission=True,
            has_change_permission=True,
            has_delete_permission=True,
        )
        name = inst.get_name()
        assert name  # non empty

    def test_get_name_override(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(
            request=request_obj,
            parent_model=Book,
            instance=book_inst,
            name="CustomName",
        )
        assert inst.get_name() == "CustomName"

    def test_webix_id_and_container_id_default(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(request=request_obj, parent_model=Book, instance=book_inst)
        wid = inst.webix_id()
        cid = inst.get_container_id()
        assert wid.endswith("-group")
        assert cid == wid + "-container"

    def test_container_id_override(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(
            request=request_obj,
            parent_model=Book,
            instance=book_inst,
            container_id="my-container",
        )
        assert inst.get_container_id() == "my-container"

    def test_management_form_unbound(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(request=request_obj, parent_model=Book, instance=book_inst)
        mf = inst.management_form
        assert mf is not None
        assert not mf.is_bound

    def test_get_rules_empty_initial(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(request=request_obj, parent_model=Book, instance=book_inst)
        rules = inst.get_rules()
        assert isinstance(rules, dict)

    def test_get_form_kwargs_includes_request_and_perms(self, book_inst, request_obj):
        FormSet = BookValueFormSet(parent_model=Book, request=request_obj, instance=book_inst).get_formset()
        inst = FormSet(
            request=request_obj,
            parent_model=Book,
            instance=book_inst,
            has_add_permission=True,
            has_change_permission=False,
            has_delete_permission=True,
        )
        fk = inst.get_form_kwargs(0)
        assert fk["request"] is request_obj
        assert fk["parent_model"] is Book
        assert fk["inline_id"] == 0
        assert fk["has_add_permission"] is True
        assert fk["has_change_permission"] is False
        assert fk["has_delete_permission"] is True
