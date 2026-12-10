"""Chapters of a book in a tabular inline, ordered by dragging the rows"""

from django.utils.decorators import method_decorator
from django_webix.forms import WebixModelForm, WebixTabularInlineFormSet
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixUpdateView
from library.forms import BookHeaderForm
from library.models import Book, Chapter


# [start-inline]
class ChapterForm(WebixModelForm):
    """The cells of a chapter row; position becomes the drag handle"""

    class Meta:
        model = Chapter
        fields = ["number", "title", "position"]
        localized_fields = "__all__"


class ChapterInline(WebixTabularInlineFormSet):
    """One row per chapter: the handle on the left moves the row, the drop rewrites position on every row"""

    model = Chapter
    form_class = ChapterForm
    sortable_field = "position"
    factory_kwargs = {"extra": 0}


# [end-inline]


# [start-view]
@method_decorator(script_login_required, name="dispatch")
class BookChaptersView(WebixUpdateView):
    """The book with its chapters"""

    model = Book
    form_class = BookHeaderForm
    inlines = [ChapterInline]
    url_pattern_update = "library.book.inline_tabular"  # "Save and continue" comes back to this page
    enable_button_save_addanother = False


# [end-view]
