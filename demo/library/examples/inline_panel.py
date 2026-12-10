"""Long rows and many rows: a field moved into a panel of the row, the rows shown a page at a time"""

from django.utils.decorators import method_decorator
from django_webix.forms import WebixModelForm, WebixTabularInlineFormSet
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixUpdateView
from library.forms import BookHeaderForm
from library.models import Book, Chapter


# [start-inline]
class ChapterSummaryForm(WebixModelForm):
    """Number, title and the summary that goes into the panel"""

    label_width = 120

    class Meta:
        model = Chapter
        fields = ["number", "title", "summary"]
        localized_fields = "__all__"


class ChapterSummaryInline(WebixTabularInlineFormSet):
    """The summary opens under its row with the button at the end; five rows on screen, all of them posted"""

    model = Chapter
    form_class = ChapterSummaryForm
    panel_fields = ["summary"]
    rows_per_page = 5
    factory_kwargs = {"extra": 0}


# [end-inline]


# [start-view]
@method_decorator(script_login_required, name="dispatch")
class BookSummariesView(WebixUpdateView):
    """The book with its chapters in pages of five"""

    model = Book
    form_class = BookHeaderForm
    inlines = [ChapterSummaryInline]
    url_pattern_update = "library.book.inline_panel"
    enable_button_save_addanother = False


# [end-view]
