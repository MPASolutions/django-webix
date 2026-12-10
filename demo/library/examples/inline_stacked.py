"""Reviews of a book in a stacked inline: one panel with the whole form for each review"""

from django.utils.decorators import method_decorator
from django_webix.forms import WebixModelForm, WebixStackedInlineFormSet
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixUpdateView
from library.forms import BookHeaderForm
from library.models import Book, Review


# [start-inline]
class ReviewForm(WebixModelForm):
    """The form inside each panel"""

    label_width = 120

    class Meta:
        model = Review
        fields = ["reviewer", "rating", "date", "comment"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Reviewer, rating and date on one row, the comment below, the delete command at the end"""
        fs = self.get_elements
        return [
            {"cols": [fs[self.add_prefix("reviewer")], fs[self.add_prefix("rating")], fs[self.add_prefix("date")]]},
            {"cols": [fs[self.add_prefix("comment")]]},
            # an inline row needs its hidden fields too: primary key, parent and the delete checkbox with its icon
            {
                "cols": [
                    fs[self.add_prefix("id")],
                    fs[self.add_prefix("book")],
                    fs[self.add_prefix("DELETE")],
                    {},
                    fs[self.add_prefix("DELETE-icon")],
                ]
            },
        ]


class ReviewInline(WebixStackedInlineFormSet):
    """One panel per review"""

    model = Review
    form_class = ReviewForm
    factory_kwargs = {"extra": 0}


# [end-inline]


# [start-view]
@method_decorator(script_login_required, name="dispatch")
class BookReviewsView(WebixUpdateView):
    """The book with its reviews"""

    model = Book
    form_class = BookHeaderForm
    inlines = [ReviewInline]
    url_pattern_update = "library.book.inline_stacked"
    enable_button_save_addanother = False


# [end-view]
