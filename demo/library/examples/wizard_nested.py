"""A step with nested inlines: the chapters of the book, each with its paragraphs, and the summary of both levels"""

from django.utils.decorators import method_decorator
from django_webix.forms import WebixModelForm, WebixStackedInlineFormSet, WebixTabularInlineFormSet
from django_webix.utils.decorators import script_login_required
from library.examples.wizard_book import BookChaptersStep, BookSummaryStep, BookTitleStep, BookWizardView
from library.models import Chapter, Paragraph


# [start-inlines]
class ParagraphForm(WebixModelForm):
    """The cells of a paragraph row"""

    class Meta:
        model = Paragraph
        fields = ["title", "lines"]
        localized_fields = "__all__"


class ParagraphInline(WebixTabularInlineFormSet):
    """The paragraphs of a chapter, rows inside its panel"""

    model = Paragraph
    form_class = ParagraphForm
    factory_kwargs = {"extra": 0}


class ChapterPanelForm(WebixModelForm):
    """Number and title of a chapter on one row of its panel"""

    label_width = 80

    class Meta:
        model = Chapter
        fields = ["number", "title"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """The two fields and the delete command, with the hidden fields of the inline row"""
        fs = self.get_elements
        fs[self.add_prefix("number")].update({"width": 180})
        return [
            {
                "cols": [
                    fs[self.add_prefix("number")],
                    fs[self.add_prefix("title")],
                    fs[self.add_prefix("id")],
                    fs[self.add_prefix("book")],
                    fs[self.add_prefix("DELETE")],
                    fs[self.add_prefix("DELETE-icon")],
                ]
            },
        ]


class ChapterParagraphsInline(WebixStackedInlineFormSet):
    """One panel per chapter, with its paragraphs: inlines of an inline"""

    model = Chapter
    form_class = ChapterPanelForm
    inlines = [ParagraphInline]
    factory_kwargs = {"extra": 0}


# [end-inlines]


# [start-wizard]
class BookParagraphsStep(BookChaptersStep):
    """The chapters step with the nested inline: the paragraphs are written after their chapter"""

    inlines = [ChapterParagraphsInline]
    label_next = None  # the summary follows, there is no review in this wizard


@method_decorator(script_login_required, name="dispatch")
class BookNestedWizardView(BookWizardView):
    """The book, its chapters with their paragraphs, the summary"""

    steps = [BookTitleStep, BookParagraphsStep, BookSummaryStep]
    url_pattern_create = "library.book.wizard_nested_create"
    url_pattern_update = "library.book.wizard_nested_update"


# [end-wizard]
