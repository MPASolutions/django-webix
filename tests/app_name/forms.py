#!/usr/bin/env python

from django import forms
from django_webix.forms import WebixForm, WebixModelForm, WebixStackedInlineFormSet, WebixTabularInlineFormSet
from django_webix.forms.formsets import BaseWebixInlineFormSet

from .models import (
    Attachment,
    Book,
    Chapter,
    InlineEmptyModel,
    InlineModel,
    InlineStackedModel,
    MyModel,
    Paragraph,
    Review,
)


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
    """Form of Book used by BookCreateView/BookUpdateView in the tests."""

    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "published_year", "cover", "genres"]


class ChapterInline(WebixTabularInlineFormSet):
    """Tabular inline of Book.chapters."""

    model = Chapter
    fields = "__all__"


class ReviewInline(WebixStackedInlineFormSet):
    """Stacked inline of Book.reviews."""

    model = Review
    fields = "__all__"


# ########## NESTED INLINES: chapters with their paragraphs ##########


class ParagraphTabularInline(WebixTabularInlineFormSet):
    """Paragraphs of a chapter in rows"""

    model = Paragraph
    fields = ["title", "lines"]


class ParagraphStackedInline(WebixStackedInlineFormSet):
    """Paragraphs of a chapter in panels"""

    model = Paragraph
    fields = ["title", "lines"]


class ParagraphSortableInline(ParagraphTabularInline):
    """Paragraphs of a chapter in rows dragged into place, the position in the lines, two rows per page"""

    sortable_field = "lines"
    rows_per_page = 2
    factory_kwargs = {"extra": 0}


class ChapterStackedTabularInline(WebixStackedInlineFormSet):
    """A: chapters in panels, paragraphs in rows inside the panel"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [ParagraphTabularInline]


class ChapterTabularTabularInline(WebixTabularInlineFormSet):
    """B: chapters in rows, paragraphs in rows in a window"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [ParagraphTabularInline]
    nested_position = "window"


class ChapterTabularStackedInline(WebixTabularInlineFormSet):
    """C: chapters in rows, paragraphs in panels in a window"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [ParagraphStackedInline]
    nested_position = "window"


class ChapterStackedStackedInline(WebixStackedInlineFormSet):
    """D: chapters in panels, paragraphs in panels inside the panel"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [ParagraphStackedInline]


class BookTitleForm(WebixModelForm):
    """First step of the book wizard"""

    class Meta:
        model = Book
        fields = ["title", "author", "is_reading"]


class BookDetailsForm(WebixModelForm):
    """Second step of the book wizard: the same record, other fields"""

    class Meta:
        model = Book
        fields = ["isbn", "published_year", "cover"]


class ReviewForm(WebixModelForm):
    """Third step of the book wizard: a record of another model linked to the book"""

    class Meta:
        model = Review
        fields = ["reviewer", "rating", "comment"]


class ReviewerForm(WebixModelForm):
    """First step of the review wizard: the review is born at Finish, its rating is on the second step"""

    class Meta:
        model = Review
        fields = ["book", "reviewer"]


class ReviewRatingForm(WebixModelForm):
    """Second step of the review wizard: rating is NOT NULL without a default"""

    class Meta:
        model = Review
        fields = ["rating", "comment"]


# ########## FILES: rows with a file, nested too ##########


class AttachmentInline(WebixTabularInlineFormSet):
    """Attachments of a book, with a default file"""

    model = Attachment
    fields = ["label", "file"]
    factory_kwargs = {"extra": 0}


class ParagraphFileInline(WebixTabularInlineFormSet):
    """Paragraphs of a chapter with their attachment"""

    model = Paragraph
    fields = ["title", "lines", "attachment"]


class ChapterParagraphFilesInline(WebixStackedInlineFormSet):
    """Chapters in panels, their paragraphs with an attachment inside the panel"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [ParagraphFileInline]
