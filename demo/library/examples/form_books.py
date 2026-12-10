"""Add, change and delete a book: a model form with its own layout and the three generic views"""

from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django_webix.forms import WebixModelForm
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixCreateView, WebixDeleteView, WebixUpdateView
from library.models import Book


# [start-form]
class BookForm(WebixModelForm):
    """The book on two columns, the description at full width"""

    label_width = 120

    class Meta:
        model = Book
        fields = [
            "title",
            "author",
            "genres",
            "isbn",
            "published",
            "pages",
            "price",
            "available",
            "cover",
            "description",
        ]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Sections and columns of the form"""
        fs = self.get_elements
        return [
            {"template": _("Book"), "type": "section"},
            {"cols": [fs["title"], fs["author"]]},
            {"cols": [fs["genres"], fs["isbn"]]},
            {"template": _("Edition"), "type": "section"},
            {"cols": [fs["published"], fs["pages"]]},
            {"cols": [fs["price"], fs["available"]]},
            {"cols": [fs["cover_block"], {}]},  # a file field is a block: input, link and clear
            {"cols": [fs["description"]]},
        ]


# [end-form]


# [start-views]
@method_decorator(script_login_required, name="dispatch")
class BookCreateView(WebixCreateView):
    """Empty form; Save goes back to the list, the other buttons stay on the book"""

    model = Book
    form_class = BookForm


@method_decorator(script_login_required, name="dispatch")
class BookUpdateView(WebixUpdateView):
    """The same form on a saved book, with the Delete button"""

    model = Book
    form_class = BookForm


@method_decorator(script_login_required, name="dispatch")
class BookDeleteView(WebixDeleteView):
    """Asks for a confirmation and lists the chapters and reviews deleted with the book"""

    model = Book


# [end-views]
