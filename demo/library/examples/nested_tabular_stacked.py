"""Chapters as rows, the paragraphs of each chapter as panels in a window of its row"""

from django.utils.decorators import method_decorator
from django_webix.forms import WebixTabularInlineFormSet
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixUpdateView
from library.examples.nested_rows import ChapterForm, ParagraphStackedInline
from library.forms import BookHeaderForm
from library.models import Book, Chapter


# [start-inline]
class ChapterPanelsWindowInline(WebixTabularInlineFormSet):
    """One row per chapter; the button of the row opens the panels of its paragraphs"""

    model = Chapter
    form_class = ChapterForm
    inlines = [ParagraphStackedInline]  # the nested inline: an ordinary inline class
    nested_position = "window"  # a table row has no room for a block: the paragraphs go in a window
    factory_kwargs = {"extra": 0}


# [end-inline]


# [start-view]
@method_decorator(script_login_required, name="dispatch")
class BookTablePanelsView(WebixUpdateView):
    """The book with its chapters; the paragraphs open in a window as panels"""

    model = Book
    form_class = BookHeaderForm
    inlines = [ChapterPanelsWindowInline]
    url_pattern_update = "library.book.nested_tabular_stacked"
    enable_button_save_addanother = False


# [end-view]
