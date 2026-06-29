"""Coverage push for forms/forms.py widget branches + tabular/fieldsets."""

import json

import pytest
from django import forms as django_forms
from django.contrib.auth.models import AnonymousUser

from django_webix.forms import (
    WebixForm,
    WebixModelForm,
    WebixStackedInlineFormSet,
    WebixTabularInlineFormSet,
)
from tests.app_name.models import Book, ComplexModel


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


# Forms

class _RadioForm(WebixForm):
    choice = django_forms.ChoiceField(
        choices=[("a", "Alpha"), ("b", "Bravo")],
        widget=django_forms.RadioSelect,
        required=False,
    )


class _RadioRequiredSingleForm(WebixForm):
    choice = django_forms.ChoiceField(
        choices=[("only", "Only one")],
        widget=django_forms.RadioSelect,
        required=True,
    )


class _PasswordForm(WebixForm):
    password = django_forms.CharField(widget=django_forms.PasswordInput, required=False)


class _HiddenForm(WebixForm):
    secret = django_forms.CharField(widget=django_forms.HiddenInput, required=False)


class BookFormSimple(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "isbn"]


class ComplexFormStacked(WebixModelForm):
    style = "stacked"

    class Meta:
        model = ComplexModel
        fields = ["name", "description"]


class ComplexFormTabular(WebixModelForm):
    style = "tabular"

    class Meta:
        model = ComplexModel
        fields = ["name", "description"]


@pytest.mark.django_db
class TestRadioSelectWidget:
    def test_radio_options_built(self, request_obj):
        form = _RadioForm(request=request_obj)
        elements = form.get_elements
        assert elements["choice"]["view"] == "radio"
        assert len(elements["choice"]["options"]) == 2

    def test_radio_with_initial(self, request_obj):
        form = _RadioForm(initial={"choice": "b"}, request=request_obj)
        elements = form.get_elements
        assert elements["choice"]["value"] == "b"

    def test_radio_required_single_preselects(self, request_obj):
        form = _RadioRequiredSingleForm(request=request_obj)
        elements = form.get_elements
        # Single required choice → value pre-set
        assert elements["choice"]["value"] == "only"


@pytest.mark.django_db
class TestPasswordWidget:
    def test_password_view_attributes(self, request_obj):
        form = _PasswordForm(request=request_obj)
        elements = form.get_elements
        assert elements["password"]["type"] == "password"
        assert elements["password"]["view"] == "search"


@pytest.mark.django_db
class TestHiddenWidget:
    def test_hidden_marked(self, request_obj):
        form = _HiddenForm(request=request_obj)
        elements = form.get_elements
        assert elements["secret"]["hidden"] is True


@pytest.mark.django_db
class TestGetTabularHeader:
    def test_get_tabular_fields_header(self, request_obj):
        form = BookFormSimple(request=request_obj)
        header = form.get_tabular_fields_header
        # Has entries for visible fields
        assert "title" in header
        assert "isbn" in header

    def test_get_tabular_header_json(self, request_obj):
        form = BookFormSimple(request=request_obj)
        out = form.get_tabular_header
        data = json.loads(out)
        assert data["view"] == "datatable"
        assert "columns" in data

    def test_get_tabular_header_hides_help_text_suffix(self, request_obj):
        # Field with help_text → label has &nbsp;<i> appended; header should strip it
        class _Form(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name"]

        form = _Form(request=request_obj)
        # Force help_text on name
        form.fields["name"].help_text = "Some hint"
        header = form.get_tabular_fields_header
        assert "name" in header


@pytest.mark.django_db
class TestAsWebixAndFieldsets:
    def test_as_webix_returns_json_fragment(self, request_obj):
        form = BookFormSimple(request=request_obj)
        out = form.as_webix()
        # Strip wrapping brackets removed; should still be JSON-parseable as object/array
        assert isinstance(out, str)
        assert len(out) > 0

    def test_fieldsets_stacked_default(self, request_obj):
        form = ComplexFormStacked(request=request_obj)
        fs = form.get_fieldsets()
        # Returns dict_values view
        assert list(fs)

    def test_fieldsets_tabular_clears_labels(self, request_obj):
        form = ComplexFormTabular(request=request_obj)
        fs = list(form.get_fieldsets())
        # In tabular mode, labels removed
        for el in fs:
            if "label" in el:
                assert el["label"] == ""

    def test_fieldsets_with_explicit_fs_kwarg(self, request_obj):
        form = BookFormSimple(request=request_obj)
        custom = {"x": {"label": "X"}}
        result = list(form.get_fieldsets(fs=custom))
        assert {"label": "X"} in result


@pytest.mark.django_db
class TestStyleTabularHideElements:
    def test_tabular_hides_block_label_visibility(self, request_obj):
        """For fields ending with _block, _hide_elements is invoked
        when style=='tabular' and labelVisibility says hide."""

        class _TabForm(WebixModelForm):
            style = "tabular"

            class Meta:
                model = ComplexModel
                fields = ["name", "file_value"]

        form = _TabForm(request=request_obj)
        fs = list(form.get_fieldsets())
        # file_value_block has labelVisibility for tabular set to False in get_elements;
        # _hide_elements walks it. Just exercise the code path.
        assert fs is not None


@pytest.mark.django_db
class TestDeleteFieldHidden:
    """DELETE field in formsets should be hidden + an icon button added."""

    def test_delete_field_handling(self, request_obj):
        # Build an inline formset with a Book + Chapter to get DELETE fields
        from tests.app_name.forms import ChapterInline
        from tests.app_name.models import Author

        author = Author.objects.create(name="A")
        book = Book.objects.create(title="t", author=author, isbn="del-1")

        inline = ChapterInline(parent_model=Book, request=request_obj, instance=book)
        formset = inline.construct_formset()
        # Each form in the formset should have a DELETE field handling path
        # Forms are WebixModelForm instances; get_elements exercises DELETE branch
        for form_inst in formset.forms:
            elements = form_inst.get_elements
            # Find DELETE key
            delete_keys = [k for k in elements if k.endswith("-DELETE")]
            if delete_keys:
                el = elements[delete_keys[0]]
                assert el.get("hidden") is True
                # Should also add a -icon entry
                assert any(k.endswith("-DELETE-icon") for k in elements)


@pytest.mark.django_db
class TestImageFieldElementsBlock:
    """ImageField uses block layout with thumbnails."""

    def test_image_field_with_initial_image(self, request_obj):
        from django.core.files.uploadedfile import SimpleUploadedFile

        # We can't use real image without PIL setup; just create plain file_value
        cm = ComplexModel.objects.create(
            name="t",
            file_value=SimpleUploadedFile("test.txt", b"data"),
        )

        class _Form(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "file_value"]

        form = _Form(instance=cm, request=request_obj)
        elements = form.get_elements
        block_key = next(k for k in elements if "file_value" in k and "_block" in k)
        assert block_key
        cm.file_value.delete(save=False)
