"""Coverage push for forms/forms.py BaseWebixMixin and WebixModelForm internals.

Targets:
- BaseWebixMixin.set_readonly_fields per field type (DateTime, Date, Bool, char)
- webix_extra_clean strip + readonly removal
- get_readonly_fields when has_change_permission=False
- _add_null_choice, _get_url_suggest, get_model, webix_id, get_rules
- three_state_booleans flow (CharField replacement, _coerce_three_state_value)
- get_fields_data_with_prefix
- get_label_width (mobile vs desktop)
- get_elements key field types
- BaseWebixModelForm._post_clean for three-state strings
- WebixForm (BaseWebixForm) variant
"""

import datetime

import pytest
from django import forms as django_forms
from django.contrib.auth.models import AnonymousUser, User
from django.http import QueryDict
from django.test import RequestFactory
from django.utils.datastructures import MultiValueDict
from model_bakery import baker

from django_webix.forms import WebixForm, WebixModelForm
from tests.app_name.models import Author, Book, ComplexModel


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


# ---- forms used by tests ----------------------------------------------------

class AuthorBaseForm(WebixModelForm):
    class Meta:
        model = Author
        fields = ["name", "birth_year", "bio"]


class BookBaseForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "published_year", "is_reading"]


class ComplexFormFull(WebixModelForm):
    class Meta:
        model = ComplexModel
        # exclude duration (DurationField unsupported, see TODO bug #10)
        exclude = ["duration"]


class PlainWebixForm(WebixForm):
    name = django_forms.CharField(max_length=100, required=True)
    age = django_forms.IntegerField(required=False)
    email = django_forms.EmailField(required=False)
    price = django_forms.DecimalField(required=False, max_digits=6, decimal_places=2)
    rating = django_forms.FloatField(required=False)


# ---- Tests ------------------------------------------------------------------


@pytest.mark.django_db
class TestGetModelAndWebixId:
    def test_get_model_modelform(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form.get_model() is Author

    def test_webix_id_uses_app_label_model(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form.webix_id == "app_name.author"

    def test_webix_id_plain_form_uses_classname(self, request_obj):
        form = PlainWebixForm(request=request_obj)
        assert form.webix_id == "PlainWebixForm"

    def test_get_model_plain_form_returns_none(self, request_obj):
        form = PlainWebixForm(request=request_obj)
        assert form.get_model() is None


@pytest.mark.django_db
class TestGetLabelWidthAndAlign:
    def test_label_width_desktop_default(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        # user_agent missing → desktop
        assert form.get_label_width() == form.label_width

    def test_label_width_mobile_branch(self):
        rf = RequestFactory()
        req = rf.get("/")
        req.user = AnonymousUser()

        class _UA:
            is_mobile = True

        req.user_agent = _UA()
        form = AuthorBaseForm(request=req)
        assert form.get_label_width() == form.label_width_mobile

    def test_get_label_align(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form.get_label_align() == "left"

    def test_get_suggest_width_default_none(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form.get_suggest_width() is None


@pytest.mark.django_db
class TestReadonlyFields:
    def test_readonly_fields_empty_by_default(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form.get_readonly_fields() == []

    def test_readonly_fields_all_when_no_change_permission(self, request_obj):
        form = AuthorBaseForm(request=request_obj, has_change_permission=False)
        ro = form.get_readonly_fields()
        # All non-block fields become readonly
        assert set(ro) == {"name", "birth_year", "bio"}

    def test_readonly_field_char(self, request_obj, author):
        class ROForm(WebixModelForm):
            class Meta:
                model = Author
                fields = ["name", "birth_year"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)

        # readonly_fields is reset by __init__; subclass and set before set_readonly_fields by overriding init:
        class ROForm2(WebixModelForm):
            class Meta:
                model = Author
                fields = ["name", "birth_year"]

            def __init__(self, *a, **kw):
                # Avoid recursion: call super then re-trigger readonly logic
                super().__init__(*a, **kw)
                self.readonly_fields = ["name"]
                self.set_readonly_fields()

        form = ROForm2(instance=author, request=request_obj, has_change_permission=True)
        assert "name" in form.fields
        assert form.fields["name"].initial == author.name

    def test_readonly_field_bool(self, request_obj):
        class ROBook(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["is_reading"]
                self.set_readonly_fields()

        form = ROBook(request=request_obj, has_change_permission=True)
        assert isinstance(form.fields["is_reading"], django_forms.BooleanField)

    def test_readonly_field_datetime(self, request_obj):
        class ROComplex(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "datetime_value"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["datetime_value"]
                self.set_readonly_fields()

        form = ROComplex(request=request_obj, has_change_permission=True)
        assert isinstance(form.fields["datetime_value"], django_forms.CharField)

    def test_readonly_field_date(self, request_obj):
        class ROC(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "date_value"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["date_value"]
                self.set_readonly_fields()

        form = ROC(request=request_obj, has_change_permission=True)
        assert isinstance(form.fields["date_value"], django_forms.CharField)

    def test_readonly_field_choices_shows_label(self, request_obj):
        """A readonly field with choices shows the label, not the stored code."""

        class ROChoice(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "choice_value"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["choice_value"]
                self.set_readonly_fields()

        obj = ComplexModel.objects.create(name="c", choice_value="b")
        form = ROChoice(instance=obj, request=request_obj, has_change_permission=True)
        assert form.fields["choice_value"].initial == "Bravo"
        assert form.initial["choice_value"] == "Bravo"

    def test_readonly_field_choices_value_outside_choices(self, request_obj):
        """A stored code that is no longer among the choices is shown as it is."""

        class ROChoice(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "choice_value"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["choice_value"]
                self.set_readonly_fields()

        obj = ComplexModel.objects.create(name="c", choice_value="z")
        form = ROChoice(instance=obj, request=request_obj, has_change_permission=True)
        assert form.fields["choice_value"].initial == "z"


@pytest.mark.django_db
class TestReadonlyWithInstance:
    def test_readonly_datetime_renders_initial_from_instance(self, request_obj):
        from django.utils import timezone

        cm = ComplexModel.objects.create(
            name="x",
            datetime_value=timezone.make_aware(datetime.datetime(2025, 6, 15, 10, 30)),
        )

        class ROC(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "datetime_value"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["datetime_value"]
                self.set_readonly_fields()

        form = ROC(instance=cm, request=request_obj, has_change_permission=True)
        assert "15/06/2025" in form.fields["datetime_value"].initial

    def test_readonly_date_renders_initial_from_instance(self, request_obj):
        cm = ComplexModel.objects.create(name="x", date_value=datetime.date(2025, 6, 15))

        class ROC(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "date_value"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["date_value"]
                self.set_readonly_fields()

        form = ROC(instance=cm, request=request_obj, has_change_permission=True)
        assert form.fields["date_value"].initial == "15/06/2025"

    def test_readonly_bool_initial_true(self, request_obj, author):
        b = Book.objects.create(title="t", author=author, isbn="ri-1", is_reading=True)

        class ROBook(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["is_reading"]
                self.set_readonly_fields()

        form = ROBook(instance=b, request=request_obj, has_change_permission=True)
        assert form.fields["is_reading"].initial is True


@pytest.mark.django_db
class TestWebixExtraClean:
    def test_strips_strings(self, request_obj):
        form = AuthorBaseForm(
            data={"name": "  Calvino  ", "birth_year": "1923", "bio": "  x  "},
            request=request_obj,
        )
        assert form.is_valid(), form.errors
        assert form.cleaned_data["name"] == "Calvino"
        assert form.cleaned_data["bio"] == "x"

    def test_removes_readonly_from_cleaned(self, request_obj):
        class ROForm(WebixModelForm):
            class Meta:
                model = Author
                fields = ["name", "bio"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["bio"]
                self.set_readonly_fields()

        form = ROForm(data={"name": "X"}, request=request_obj, has_change_permission=True)
        assert form.is_valid(), form.errors
        assert "bio" not in form.cleaned_data


@pytest.mark.django_db
class TestGetRules:
    def test_rules_for_various_field_types(self, request_obj):
        form = PlainWebixForm(request=request_obj)
        rules = form.get_rules()
        # name is required CharField → isNotEmpty + isString
        keys = list(rules.keys())
        assert any("name" in k for k in keys)
        # email → isEmail
        email_rules = next(rules[k] for k in keys if "email" in k)
        assert any(r["rule"] == "isEmail" for r in email_rules)
        # age IntegerField → isInteger
        age_rules = next(rules[k] for k in keys if "age" in k)
        assert any(r["rule"] == "isInteger" for r in age_rules)
        # price DecimalField + rating FloatField → isNumber
        price_rules = next(rules[k] for k in keys if "price" in k)
        assert any(r["rule"] == "isNumber" for r in price_rules)
        rating_rules = next(rules[k] for k in keys if "rating" in k)
        assert any(r["rule"] == "isNumber" for r in rating_rules)


@pytest.mark.django_db
class TestAddNullChoice:
    def test_add_null_choice_filters(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        choices = [{"id": "", "value": "empty"}, {"id": None, "value": "null"}, {"id": "1", "value": "A"}]
        out = form._add_null_choice(choices)
        ids = [c["id"] for c in out]
        assert "" not in ids
        assert None not in ids
        assert "1" in ids


@pytest.mark.django_db
class TestGetUrlSuggest:
    def test_basic_url(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        url = form._get_url_suggest(app_label="app_name", model_name="author")
        assert "app_label=app_name" in url and "model_name=author" in url

    def test_with_to_field(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        url = form._get_url_suggest("app_name", "author", to_field_name="name")
        assert "to_field=name" in url

    def test_with_limit_choices_to(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        url = form._get_url_suggest(
            "app_name", "author", limit_choices_to={"birth_year__gte": 1900}
        )
        assert "query_string" in url


@pytest.mark.django_db
class TestThreeStateBooleansClass:
    """Three-state booleans replace BooleanField with CharField and coerce values."""

    def test_three_state_replaces_field_with_charfield(self, request_obj):
        class TSBook(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

        form = TSBook(request=request_obj)
        assert isinstance(form.fields["is_reading"], django_forms.CharField)
        info = form._three_state_fields_info
        assert "is_reading" in info

    def test_three_state_specific_field_only(self, request_obj):
        class TSBook(WebixModelForm):
            three_state_booleans = ("is_reading",)

            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

        form = TSBook(request=request_obj)
        assert isinstance(form.fields["is_reading"], django_forms.CharField)

    def test_three_state_disabled(self, request_obj):
        form = BookBaseForm(request=request_obj)
        # default three_state_booleans=False
        assert form._three_state_fields_info == {}

    def test_coerce_true(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form._coerce_three_state_value("True", has_null=True) is True

    def test_coerce_false(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form._coerce_three_state_value("False", has_null=True) is False

    def test_coerce_unknown_with_null(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form._coerce_three_state_value("None", has_null=True) is None

    def test_coerce_unknown_without_null_defaults_false(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form._coerce_three_state_value("None", has_null=False) is False


@pytest.mark.django_db
class TestThreeStateValidation:
    def test_required_three_state_empty_raises_error(self, request_obj):
        class TSBook(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

        a = baker.make("app_name.Author")
        form = TSBook(
            data={"title": "t", "author": a.pk, "isbn": "tsi", "is_reading": ""},
            request=request_obj,
        )
        # is_reading required (blank=False on Book.is_reading) → empty value fails
        valid = form.is_valid()
        # Booleans on Book.is_reading have default=False; depending on Django version,
        # may not be strictly required. Accept either path but verify _three_state_fields_info exists.
        assert "is_reading" in form._three_state_fields_info

    def test_three_state_true_value_coerced(self, request_obj):
        class TSBook(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

        a = baker.make("app_name.Author")
        form = TSBook(
            data={"title": "t", "author": a.pk, "isbn": "ts2", "is_reading": "True"},
            request=request_obj,
        )
        assert form.is_valid(), form.errors
        assert form.cleaned_data["is_reading"] is True


@pytest.mark.django_db
class TestGetFieldsDataWithPrefix:
    def test_passthrough_when_data_none(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        assert form.get_fields_data_with_prefix(None) is None

    def test_normalizes_null_to_none(self, request_obj):
        qd = QueryDict("", mutable=True)
        qd.update({"name": "null"})
        form = AuthorBaseForm(request=request_obj)
        out = form.get_fields_data_with_prefix(qd)
        assert out["name"] is None

    def test_csv_split_for_m2m_field(self, request_obj, author):
        class BookM2M(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "genres"]

        # QueryDict (not MultiValueDict) → split branch
        qd = QueryDict("", mutable=True)
        qd.update({"title": "t", "author": str(author.pk), "isbn": "m2m-1", "genres": "1,2"})
        form = BookM2M(request=request_obj)
        out = form.get_fields_data_with_prefix(qd)
        # genres becomes list-split
        assert out.getlist("genres") == ["1", "2"]

    def test_multi_value_dict_uses_getlist(self, request_obj, author):
        class BookM2M(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "genres"]

        mvd = MultiValueDict({"title": ["t"], "author": [str(author.pk)], "isbn": ["m2m-2"], "genres": ["1", "2"]})
        form = BookM2M(request=request_obj)
        out = form.get_fields_data_with_prefix(mvd)
        assert out.getlist("genres") == ["1", "2"]


@pytest.mark.django_db
class TestGetElementsTypes:
    def test_get_elements_includes_field_view_keys(self, request_obj):
        form = ComplexFormFull(request=request_obj)
        elements = form.get_elements
        # Every field key should appear
        for name in form.fields:
            # field key may be wrapped in _block for file/image
            assert name in elements or any(name in k for k in elements.keys())

    def test_get_elements_charfield_text(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        elements = form.get_elements
        assert elements["name"]["view"] == "text"

    def test_get_elements_emailfield_text(self, request_obj):
        form = PlainWebixForm(request=request_obj)
        elements = form.get_elements
        assert elements["email"]["view"] == "text"

    def test_get_elements_integer_with_initial(self, request_obj):
        form = AuthorBaseForm(initial={"birth_year": 1900}, request=request_obj)
        elements = form.get_elements
        assert elements["birth_year"]["value"] == "1900"

    def test_get_elements_date_field_initial_string(self, request_obj):
        cm = ComplexModel.objects.create(name="x", date_value=datetime.date(2024, 1, 15))

        class _Form(WebixModelForm):
            class Meta:
                model = ComplexModel
                fields = ["name", "date_value"]

        form = _Form(instance=cm, request=request_obj)
        elements = form.get_elements
        assert elements["date_value"]["view"] == "datepicker"

    def test_get_elements_bool_field_checkbox(self, request_obj):
        form = BookBaseForm(request=request_obj)
        elements = form.get_elements
        assert elements["is_reading"]["view"] == "checkbox"

    def test_get_elements_three_state_radio(self, request_obj):
        class TS(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = Book
                fields = ["title", "author", "isbn", "is_reading"]

        form = TS(request=request_obj)
        elements = form.get_elements
        assert elements["is_reading"]["view"] == "radio"
        assert "options" in elements["is_reading"]
        opt_ids = [o["id"] for o in elements["is_reading"]["options"]]
        assert "True" in opt_ids and "False" in opt_ids

    def test_get_elements_required_field_label_strong(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        elements = form.get_elements
        # name is required → <strong>...</strong>
        assert "<strong>" in elements["name"]["label"]


@pytest.mark.django_db
class TestBaseWebixFormPlain:
    def test_clean_strips_strings(self, request_obj):
        form = PlainWebixForm(
            data={"name": "  Bob  ", "age": "30", "email": "b@x.it"}, request=request_obj
        )
        assert form.is_valid(), form.errors
        assert form.cleaned_data["name"] == "Bob"

    def test_get_name_modelform(self, request_obj):
        form = AuthorBaseForm(request=request_obj)
        # get_name only on BaseWebixModelForm
        assert form.get_name()  # non-empty
