"""Chapters as panels, the paragraphs of each chapter as a table inside its panel"""

from django.utils.decorators import method_decorator
from django_webix.forms import WebixStackedInlineFormSet
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixUpdateView
from library.examples.nested_rows import ChapterPanelForm, ParagraphTabularInline
from library.forms import BookHeaderForm
from library.models import Book, Chapter


# [start-inline]
class ChapterPanelInline(WebixStackedInlineFormSet):
    """One panel per chapter, with the table of its paragraphs after the fields"""

    model = Chapter
    form_class = ChapterPanelForm
    inlines = [ParagraphTabularInline]  # the nested inline: an ordinary inline class
    factory_kwargs = {"extra": 0}


# [end-inline]


# [start-view]
@method_decorator(script_login_required, name="dispatch")
class BookPanelsTableView(WebixUpdateView):
    """The book with its chapters and their paragraphs"""

    model = Book
    form_class = BookHeaderForm
    inlines = [ChapterPanelInline]
    url_pattern_update = "library.book.nested_stacked_tabular"
    enable_button_save_addanother = False


# [end-view]
