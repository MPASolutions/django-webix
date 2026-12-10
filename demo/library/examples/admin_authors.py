"""Authors and genres in the admin: a column computed by the queryset, a form written from the model"""

from demo_project.sites import site
from django.db.models import Count, QuerySet
from django.http import HttpRequest
from django.utils.html import escapejs
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _
from django.views import View
from django_webix.contrib import admin
from django_webix.views import WebixListView
from library.models import Author, Genre


# [start-author]
@admin.register(Author, site=site)
class AuthorAdmin(admin.ModelWebixAdmin):
    """Authors with the number of their books"""

    title = _("Authors")
    list_display = ["name", "country", "birth_year", "books_count"]
    # a column that is not a field of the model: its header is written by hand
    list_display_header = {
        "books_count": {
            "field_name": "books_count",
            "datalist_column": format_lazy(
                '{{id: "books_count", serverFilterType: "numbercompare", header: ["{}", {{content: "serverFilter"}}], '
                'css: {{"text-align": "right"}}, adjust: "all", sort: "server"}}',
                escapejs(_("Books")),
            ),
        },
    }
    list_lookup_paths = ["books_count"]
    fields = ["name", "country", "birth_year", "bio"]

    def get_queryset(self, view: View | None = None, request: HttpRequest | None = None) -> QuerySet:
        """The number of books, only where the list shows it"""
        qs = super().get_queryset(view=view, request=request)
        if issubclass(type(view), WebixListView):
            qs = qs.annotate(books_count=Count("books"))
        return qs


# [end-author]


# [start-genre]
@admin.register(Genre, site=site)
class GenreAdmin(admin.ModelWebixAdmin):
    """The smallest registration: a list column and a form field"""

    title = _("Genres")
    list_display = ["name"]
    fields = ["name"]


# [end-genre]
