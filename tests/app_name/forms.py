#!/usr/bin/env python

from django import forms
from django_webix.forms import WebixForm, WebixModelForm, WebixStackedInlineFormSet, WebixTabularInlineFormSet
from django_webix.forms.formsets import BaseWebixInlineFormSet

from .models import Book, Chapter, InlineEmptyModel, InlineModel, InlineStackedModel, MyModel, Review


class MyLoginForm(WebixForm):
    username = forms.CharField(required=True)
    password = forms.CharField(widget=forms.PasswordInput(), required=True)


class InlineModelInline(WebixTabularInlineFormSet):
    model = InlineModel
    fields = "__all__"

    def get_queryset(self):
        return self.inline_model.objects.all()


class InlineStackedModelForm(WebixModelForm):
    min_count_suggest = 0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.autocomplete_fields = ["inlinemodel"]

    class Meta:
        model = InlineStackedModel
        fields = "__all__"


class InlineStackedModelInline(WebixStackedInlineFormSet):
    model = InlineStackedModel
    fields = "__all__"
    form_class = InlineStackedModelForm


class InlineEmptyModelForm(WebixModelForm):
    factory_kwargs = {"extra": 0}


class InlineEmptyModelFormSet(BaseWebixInlineFormSet):
    def get_queryset(self):
        return self.queryset


class InlineEmptyModelInline(WebixTabularInlineFormSet):
    model = InlineEmptyModel
    fields = "__all__"
    form_class = InlineEmptyModelForm
    custom_formset_class = InlineEmptyModelFormSet


class MyModelForm(WebixModelForm):
    readonly_fields = [
        "readonly",
        "raise_error",
        "datetimefield",
        "datefield",
        "booleanfield",
        "datefield_empty",
        "datetimefield_empty",
    ]

    class Meta:
        model = MyModel
        fields = "__all__"


class BookForm(WebixModelForm):
    """Form per Book usato dalle BookCreateView/BookUpdateView nei test portati.
    Mirror minimal di dj/testapp/forms.py:16-19.
    """

    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "published_year", "cover", "genres"]


class ChapterInline(WebixTabularInlineFormSet):
    """Inline tabular per Book.chapters. Mirror POC."""

    model = Chapter
    fields = "__all__"


class ReviewInline(WebixStackedInlineFormSet):
    """Inline stacked per Book.reviews. Mirror POC."""

    model = Review
    fields = "__all__"
