"""More coverage for forms/forms.py three-state + model choice branches."""

import pytest
from django import forms as dj_forms
from django.contrib.auth.models import AnonymousUser
from django.db import models as dj_models
from model_bakery import baker

from django_webix.forms import WebixModelForm
from tests.app_name.models import Author, Book, ComplexModel


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.mark.django_db
class TestThreeStateWithModelChoices:
    """BooleanField with model-level choices → custom options built."""

    def test_three_state_with_choices_dict(self, request_obj, monkeypatch):
        # Add choices to is_reading temporarily via monkeypatch
        field = Book._meta.get_field("is_reading")
        original_choices = field.choices
        try:
            field.choices = [(True, "Sì"), (False, "No"), (None, "Boh")]

            class TSBook(WebixModelForm):
                three_state_booleans = True

                class Meta:
                    model = Book
                    fields = ["title", "author", "isbn", "is_reading"]

            form = TSBook(request=request_obj)
            elements = form.get_elements
            opt_ids = [o["id"] for o in elements["is_reading"]["options"]]
            # Custom choices were applied
            assert "True" in opt_ids and "False" in opt_ids
        finally:
            field.choices = original_choices

    def test_three_state_initial_none_blank_required(self, request_obj):
        # nullable_bool: null=True blank=True → has_null=True is_required=False
        class TSC(WebixModelForm):
            three_state_booleans = True

            class Meta:
                model = ComplexModel
                fields = ["name", "nullable_bool"]

        form = TSC(initial={"nullable_bool": None}, request=request_obj)
        elements = form.get_elements
        # value None on nullable + blank=True without instance → "None"
        assert elements["nullable_bool"]["value"] == "None"


@pytest.mark.django_db
class TestReadonlyFieldsDisabledMarker:
    def test_readonly_field_disabled_in_get_elements(self, request_obj, author):
        class ROBook(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author", "isbn"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.readonly_fields = ["isbn"]
                self.set_readonly_fields()

        form = ROBook(request=request_obj, has_change_permission=True)
        elements = form.get_elements
        assert elements["isbn"].get("disabled") is True


@pytest.mark.django_db
class TestNoChangePermissionReadonlyAll:
    def test_get_readonly_fields_returns_all_when_no_change_permission(self, request_obj):
        class BF(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "isbn"]

        form = BF(request=request_obj, has_change_permission=False)
        readonly = form.get_readonly_fields()
        # All non-block fields readonly
        assert "title" in readonly
        assert "isbn" in readonly


@pytest.mark.django_db
class TestModelChoiceLargeQuerysetAutocomplete:
    def test_authors_above_min_count_triggers_autocomplete(self, request_obj):
        baker.make("app_name.Author", _quantity=3, name=baker.seq("auto-"))

        class BFAuto(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author"]

            min_count_suggest = 1  # force autocomplete

        form = BFAuto(request=request_obj)
        elements = form.get_elements
        # Autocomplete mode → combo view + suggest dataFeed url
        assert elements["author"]["view"] == "combo"
        assert "suggest" in elements["author"]
        assert "dataFeed" in elements["author"]["suggest"]["body"]


@pytest.mark.django_db
class TestModelMultipleChoiceLargeQuerysetAutocomplete:
    def test_genres_autocomplete_branch(self, request_obj, author):
        baker.make("app_name.Genre", _quantity=3, name=baker.seq("g-"))

        class BFG(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "genres"]

            min_count_suggest = 1

        form = BFG(request=request_obj)
        elements = form.get_elements
        # multicombo + dataFeed
        assert elements["genres"]["view"] == "multicombo"
        assert "dataFeed" in elements["genres"]["suggest"]["body"]

    def test_genres_with_initial_loads_records(self, request_obj, author):
        from tests.app_name.models import Genre

        g1 = Genre.objects.create(name="GA")
        g2 = Genre.objects.create(name="GB")
        b = Book.objects.create(title="t", author=author, isbn="gmm-init")
        b.genres.add(g1, g2)

        # Force autocomplete + initial value
        class BFG(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "genres"]

            min_count_suggest = 1

        form = BFG(instance=b, request=request_obj)
        elements = form.get_elements
        # When autocomplete + initial set, suggest body has the records
        data = elements["genres"]["suggest"]["body"]["data"]
        ids = [d["id"] for d in data]
        assert str(g1.pk) in ids
        assert str(g2.pk) in ids
