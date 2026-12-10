"""The books in the admin of the package: list, filters and actions from a few attributes, the form with two inlines"""

from demo_project.sites import site
from django.utils.html import escapejs
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _
from django_webix.contrib import admin
from django_webix.views.generic.actions import multiple_delete_action
from library.examples.form_books import BookForm
from library.examples.inline_stacked import ReviewInline
from library.examples.inline_tabular import ChapterInline
from library.examples.list_books import mark_unavailable_action
from library.models import Book


# [start-admin]
@admin.register(Book, site=site)
class BookAdmin(admin.ModelWebixAdmin):
    """List, create, update and delete of the books from one class"""

    title = _("Books")
    # list: one column per name, each with the filter that fits its field
    list_display = ["title", "author__name", "published", "pages", "price", "available"]
    # a generated column keeps the name of the last field ("Name"): this one gets its own header
    list_display_header = {
        "author__name": {
            "field_name": "author__name",
            "datalist_column": format_lazy(
                '{{id: "author__name", serverFilterType: "iexact", adjust: "all", sort: "server", '
                'header: ["{}", {{content: "serverRichSelectFilter", options: author__name_options}}]}}',
                escapejs(_("Author")),
            ),
        },
    }
    list_select_related = ["author"]
    ordering = ["title"]
    paginate_count_default = 25
    actions = [multiple_delete_action, mark_unavailable_action]

    # form: the same form and inlines of the generic views
    form = BookForm
    inlines = [ChapterInline, ReviewInline]


# [end-admin]
