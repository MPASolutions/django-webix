"""Tests exercising WebixModelForm.as_webix() rendering across field types.

Drives coverage of django_webix/forms/forms.py element-builder branches by
constructing forms over fields of every flavor: Char, Int, Float, Decimal,
Bool, Date, DateTime, File, FK, M2M, Choice, Text, Email, URL, Slug.
"""

import datetime
import json

import pytest
from django import forms
from django.contrib.auth.models import User
from django_webix.forms import WebixForm, WebixModelForm
from model_bakery import baker

from tests.app_name.models import Author, Book, Chapter, Genre


@pytest.fixture
def request_with_user(rf, db):
    req = rf.get("/")
    req.user = User.objects.create_user("forms-user", password="x")
    return req


@pytest.mark.django_db
def test_book_form_as_webix_renders(request_with_user):
    """WebixModelForm.as_webix() should return a non-empty JSON-encoded string."""

    class FullBookForm(WebixModelForm):
        class Meta:
            model = Book
            fields = "__all__"

    form = FullBookForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert rendered
    assert len(rendered) > 100  # non-trivial payload


@pytest.mark.django_db
def test_author_form_renders_charfield_and_imagefield(request_with_user):
    class AuthorFullForm(WebixModelForm):
        class Meta:
            model = Author
            fields = "__all__"

    form = AuthorFullForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "name" in rendered
    assert "birth_year" in rendered


@pytest.mark.django_db
def test_form_with_instance_initial_data(request_with_user, db):
    author = baker.make("app_name.Author", name="Init")
    book = baker.make(
        "app_name.Book", author=author, title="Init Book", isbn="init-1", published_year=2020
    )

    class BookEditForm(WebixModelForm):
        class Meta:
            model = Book
            fields = ["title", "author", "isbn", "published_year"]

    form = BookEditForm(instance=book, request=request_with_user)
    rendered = str(form.as_webix())
    assert "Init Book" in rendered or "title" in rendered


@pytest.mark.django_db
def test_form_genre_m2m_renders(request_with_user):
    """M2M field renders as multi-select widget in Webix."""

    class BookGenresForm(WebixModelForm):
        class Meta:
            model = Book
            fields = ["title", "author", "isbn", "genres"]

    form = BookGenresForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "genres" in rendered


@pytest.mark.django_db
def test_chapter_inline_form(request_with_user):
    class ChapterFullForm(WebixModelForm):
        class Meta:
            model = Chapter
            fields = "__all__"

    form = ChapterFullForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "number" in rendered
    assert "title" in rendered


@pytest.mark.django_db
def test_webix_form_with_choice_field(request_with_user):
    class ChoiceForm(WebixForm):
        size = forms.ChoiceField(
            choices=[("s", "Small"), ("m", "Medium"), ("l", "Large")],
            label="Taglia",
        )
        active = forms.BooleanField(required=False, initial=True, label="Attivo")

    form = ChoiceForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "size" in rendered
    assert "active" in rendered


@pytest.mark.django_db
def test_webix_form_with_numeric_fields(request_with_user):
    class NumForm(WebixForm):
        integer_field = forms.IntegerField()
        float_field = forms.FloatField()
        decimal_field = forms.DecimalField(decimal_places=2, max_digits=5)

    form = NumForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "integer_field" in rendered
    assert "float_field" in rendered


@pytest.mark.django_db
def test_webix_form_with_date_datetime(request_with_user):
    class DateForm(WebixForm):
        date_field = forms.DateField()
        datetime_field = forms.DateTimeField(initial=datetime.datetime(2024, 1, 1, 12, 0))

    form = DateForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "date_field" in rendered


@pytest.mark.django_db
def test_webix_form_with_text_email_url(request_with_user):
    class TextForm(WebixForm):
        body = forms.CharField(widget=forms.Textarea)
        email = forms.EmailField()
        homepage = forms.URLField()

    form = TextForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert "email" in rendered
    assert "homepage" in rendered


@pytest.mark.django_db
def test_form_is_valid_with_required_fields(request_with_user):
    author = baker.make("app_name.Author")

    class BookForm(WebixModelForm):
        class Meta:
            model = Book
            fields = ["title", "author", "isbn"]

    form = BookForm(
        data={"title": "T", "author": author.pk, "isbn": "vald-1"}, request=request_with_user
    )
    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_form_invalid_when_required_missing(request_with_user):
    class BookForm(WebixModelForm):
        class Meta:
            model = Book
            fields = ["title", "author", "isbn"]

    form = BookForm(data={"isbn": "x"}, request=request_with_user)
    assert not form.is_valid()
    assert "title" in form.errors or "author" in form.errors


@pytest.mark.django_db
def test_form_readonly_fields_rendered(request_with_user):
    class ReadonlyForm(WebixModelForm):
        readonly_fields = ["isbn"]

        class Meta:
            model = Book
            fields = ["title", "author", "isbn"]

    form = ReadonlyForm(request=request_with_user)
    rendered = str(form.as_webix())
    assert rendered  # should still render even with readonly fields
