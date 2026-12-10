"""The books registered a second time in the admin, with a prefix: the form keeps the chapters and their paragraphs"""

from demo_project.sites import site
from django.utils.translation import gettext_lazy as _
from django_webix.contrib import admin
from library.examples.nested_tabular_tabular import ChapterWindowInline
from library.forms import BookHeaderForm
from library.models import Book


# [start-admin]
@admin.register(Book, site=site, prefix="nested")  # the prefix lets a model have more than one registration
class BookNestedAdmin(admin.ModelWebixAdmin):
    """The books with chapters and paragraphs: the nested inline of the admin is the one of the generic views"""

    title = _("Books with paragraphs")
    list_display = ["title", "published", "pages"]
    ordering = ["title"]

    form = BookHeaderForm
    inlines = [ChapterWindowInline]


# [end-admin]
