"""Branches of BaseWebixMixin.get_elements and of the form helpers not reached by the other suites:
suggest width of every select, many to many values, read only fields, dates and times written as text,
three state booleans, upload fields, unsupported fields, tabular headers and hidden labels."""

import pytest
from django import forms
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.forms import formset_factory
from django.utils.translation import gettext as _
from django_webix.forms import WebixForm, WebixModelForm, forms as forms_module
from tests.app_name.models import Author, Book, ComplexModel, Genre

pytestmark = pytest.mark.django_db

SUGGEST_WIDTH = 250


@pytest.fixture
def request_obj(rf):
    request = rf.get("/")
    request.user = AnonymousUser()
    return request


def suggests(node):
    """Every suggest configuration in an element tree."""
    if isinstance(node, dict):
        if isinstance(node.get("suggest"), dict):
            yield node["suggest"]
        for value in node.values():
            yield from suggests(value)
    elif isinstance(node, list):
        for value in node:
            yield from suggests(value)


def find(node, **match):
    """First element of the tree with all the given keys and values."""
    if isinstance(node, dict):
        if all(node.get(k) == v for k, v in match.items()):
            return node
        for value in node.values():
            found = find(value, **match)
            if found is not None:
                return found
    elif isinstance(node, list):
        for value in node:
            found = find(value, **match)
            if found is not None:
                return found
    return None


class BookSelectsForm(WebixModelForm):
    choice = forms.ChoiceField(choices=[("a", "A"), ("b", "B")])

    class Meta:
        model = Book
        fields = ["author", "genres"]


class TestSuggestWidth:
    @pytest.mark.parametrize(
        "autocomplete,authors",
        [
            ([], 1),  # small queryset: richselect
            ([], 7),  # more than six records: combo
            (["author", "genres"], 1),  # autocomplete
        ],
    )
    def test_every_select_takes_the_suggest_width(self, request_obj, autocomplete, authors):
        for i in range(authors):
            Author.objects.create(name="Autore {}".format(i))
        Genre.objects.create(name="Giallo")

        class Form(BookSelectsForm):
            suggest_width = SUGGEST_WIDTH

            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.autocomplete_fields = autocomplete

        elements = Form(request=request_obj).get_elements
        for name in ("author", "genres", "choice"):
            found = list(suggests(elements[name]))
            assert found, name
            assert all(s["fitMaster"] is False and s["width"] == SUGGEST_WIDTH for s in found), name

    def test_without_suggest_width_the_suggest_fits_the_field(self, request_obj):
        Author.objects.create(name="Autore")
        elements = BookSelectsForm(request=request_obj).get_elements
        assert all("width" not in s for name in elements for s in suggests(elements[name]))


class GenresForm(WebixForm):
    genres = forms.ModelMultipleChoiceField(queryset=Genre.objects.all(), required=False)


class TestManyToManyValue:
    @pytest.mark.parametrize("raw", ["[{a},{b}]", "{a},{b}", "{a},{b},"])
    def test_string_initial_becomes_the_list_of_ids(self, request_obj, raw):
        first, second = Genre.objects.create(name="Giallo"), Genre.objects.create(name="Noir")
        initial = raw.format(a=first.pk, b=second.pk)
        element = GenresForm(initial={"genres": initial}, request=request_obj).get_elements["genres"]
        assert element["value"] == "{},{}".format(first.pk, second.pk)

    def test_single_id_string(self, request_obj):
        genre = Genre.objects.create(name="Giallo")
        element = GenresForm(initial={"genres": str(genre.pk)}, request=request_obj).get_elements["genres"]
        assert element["value"] == str(genre.pk)

    def test_required_with_one_record_preselects_it(self, request_obj):
        genre = Genre.objects.create(name="Giallo")

        class Form(WebixForm):
            genres = forms.ModelMultipleChoiceField(queryset=Genre.objects.all(), required=True)

        assert Form(request=request_obj).get_elements["genres"]["value"] == str(genre.pk)

    def test_free_license_refuses_the_multiple_select(self, request_obj, settings):
        settings.WEBIX_LICENSE = "FREE"
        with pytest.raises(ImproperlyConfigured):
            GenresForm(request=request_obj).get_elements


class TestDictData:
    class Form(WebixForm):
        tags = forms.MultipleChoiceField(choices=[("a", "A"), ("b", "B")], required=False)

    @pytest.mark.parametrize("tags", [["a", "b"], "a,b"])
    def test_plain_dict_data_with_a_multiple_field(self, request_obj, tags):
        form = self.Form(data={"tags": tags}, request=request_obj)
        assert form.is_valid()
        assert form.cleaned_data["tags"] == ["a", "b"]


class BookReadonlyForm(WebixModelForm):
    note = forms.CharField(required=False)

    class Meta:
        model = Book
        fields = ["title", "author", "genres"]

    def get_readonly_fields(self):
        return ["genres", "note"]


class TestReadonlyFields:
    def test_many_to_many_shows_the_related_records(self, request_obj):
        book = Book.objects.create(title="T", author=Author.objects.create(name="A"))
        book.genres.add(Genre.objects.create(name="Giallo"), Genre.objects.create(name="Noir"))
        form = BookReadonlyForm(instance=book, request=request_obj)
        assert sorted(form.initial["genres"].split(", ")) == ["Giallo", "Noir"]
        assert form.get_elements["genres"]["disabled"] is True

    def test_many_to_many_of_a_new_object_is_empty(self, request_obj):
        assert BookReadonlyForm(request=request_obj).initial["genres"] == ""

    def test_field_outside_the_model_stays_and_is_disabled(self, request_obj):
        form = BookReadonlyForm(request=request_obj)
        assert isinstance(form.fields["note"], forms.CharField)
        assert form.get_elements["note"]["disabled"] is True


class DateTimeForm(WebixForm):
    d = forms.DateField(required=False)
    t = forms.TimeField(required=False)


class TestDatesAsText:
    def test_date_in_a_later_input_format(self, request_obj, settings):
        settings.DATE_INPUT_FORMATS = ["%Y-%m-%d", "%d/%m/%Y"]
        element = DateTimeForm(initial={"d": "15/01/2025"}, request=request_obj).get_elements["d"]
        assert element["value"] == "2025,01,15"

    def test_unparsable_date_is_kept_as_text(self, request_obj):
        element = DateTimeForm(initial={"d": "domani"}, request=request_obj).get_elements["d"]
        assert element["value"] == "domani"

    def test_time_text_on_webix_7(self, request_obj, settings):
        settings.WEBIX_VERSION = "7.0.0"
        element = DateTimeForm(initial={"t": "10:30"}, request=request_obj).get_elements["t"]
        assert element["value"] == "2020,01,01,10,30"


class ThreeStateForm(WebixForm):
    three_state_booleans = True
    required_null = forms.NullBooleanField(required=True)
    optional = forms.BooleanField(required=False)


class TestThreeState:
    def test_form_without_model_renders_radios(self, request_obj):
        elements = ThreeStateForm(request=request_obj).get_elements
        assert (elements["required_null"]["view"], elements["required_null"]["value"]) == ("radio", "")
        assert (elements["optional"]["view"], elements["optional"]["value"]) == ("radio", "False")
        posted = ThreeStateForm(initial={"required_null": "None"}, request=request_obj).get_elements
        assert posted["required_null"]["value"] == "None"

    def test_delete_flag_of_a_formset_stays_a_checkbox(self, request_obj):
        formset = formset_factory(ThreeStateForm, can_delete=True)(form_kwargs={"request": request_obj})
        element = formset.forms[0].get_elements["form-0-DELETE"]
        assert element["view"] == "checkbox"

    def test_model_boolean_not_blank_is_required_in_the_rules(self, request_obj):
        class Form(WebixModelForm):
            three_state_booleans = ["boolean_value"]
            extra = forms.CharField(required=False)

            class Meta:
                model = ComplexModel
                fields = ["name", "boolean_value"]

        form = Form(request=request_obj)
        assert {"rule": "isNotEmpty"} in form.get_rules()["boolean_value"]
        assert form.get_elements["boolean_value"]["view"] == "radio"
        assert form.get_elements["extra"]["view"] == "text"


class TestUploads:
    def test_single_file_upload_label(self, request_obj):
        class Form(WebixForm):
            doc = forms.FileField(required=False)

        uploader = find(Form(request=request_obj).get_elements, view="uploader")
        assert uploader["label"] == _("Upload file")

    def test_directory_upload_label(self, request_obj):
        class Form(WebixForm):
            folder = forms.FileField(required=False, widget=forms.ClearableFileInput(attrs={"directory": True}))

        uploader = find(Form(request=request_obj).get_elements, view="uploader")
        assert uploader["label"] == _("Upload folder")

    def test_image_without_thumbnails_shows_the_file(self, request_obj, monkeypatch, settings, tmp_path):
        """Without sorl the saved image in its storage is shown as it is"""
        monkeypatch.setattr(forms_module, "get_thumbnail", None)
        settings.MEDIA_ROOT = tmp_path

        class Form(WebixForm):
            photo = forms.ImageField(required=False)

        author = Author(name="A")
        author.photo.save("a.png", ContentFile(b"png"), save=False)
        elements = Form(initial={"photo": author.photo}, request=request_obj).get_elements
        assert find(elements, template=f'<img src="{author.photo.url}" style="height: 150px; width: 100px;" >')


class TestUnsupportedField:
    def test_plain_field_is_refused(self, request_obj):
        class Form(WebixForm):
            raw = forms.Field()

        with pytest.raises(Exception, match="django.forms.fields.Field object"):
            Form(request=request_obj).get_elements


class TestTabular:
    def test_header_and_width_from_the_element(self, request_obj):
        class Form(WebixForm):
            name = forms.CharField(required=False)

            @property
            def get_elements(self):
                elements = super().get_elements
                elements["name"].update({"header": "Nome", "width": 120})
                return elements

        header = Form(request=request_obj).get_tabular_fields_header["name"]
        assert header["header"] == ["Nome"]
        assert header["width"] == 120

    def test_hidden_labels_of_nested_blocks(self, request_obj):
        hidden = {"tabular": False}

        class Form(WebixForm):
            style = "tabular"

            @property
            def get_elements(self):
                return {
                    "a_block": {
                        "cols": [
                            {"labelVisibility": hidden, "label": "L", "labelWidth": 80},
                            {"labelVisibility": hidden, "cols": [{"view": "text"}], "width": 50},
                            {"rows": [{"labelVisibility": hidden, "template": "T", "width": 40}]},
                        ]
                    }
                }

        cols = Form(request=request_obj).get_fieldsets()[0]["cols"]
        assert (cols[0]["label"], cols[0]["labelWidth"]) == ("", 0)
        assert (cols[1]["cols"], cols[1]["width"]) == ([], 0)
        assert (cols[2]["rows"][0]["template"], cols[2]["rows"][0]["width"]) == ("", 0)

    def test_hidden_label_on_an_element_without_label_is_refused(self, request_obj):
        class Form(WebixForm):
            style = "tabular"

            @property
            def get_elements(self):
                return {"a_block": {"cols": [{"labelVisibility": {"tabular": False}, "view": "spacer"}]}}

        with pytest.raises(Exception, match="labelVisibility"):
            Form(request=request_obj).get_fieldsets()
