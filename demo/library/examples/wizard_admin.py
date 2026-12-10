"""The book wizard in the admin: the add and change pages of a registration open the steps instead of the form"""

from demo_project.sites import site
from django.utils.translation import gettext_lazy as _
from django_webix.contrib import admin
from library.examples.wizard_book import BookWizardView
from library.models import Book


# [start-admin]
@admin.register(Book, site=site, prefix="wizard")  # the prefix lets a model have more than one registration
class BookWizardAdmin(admin.ModelWebixAdmin):
    """The list of the admin; Add and a click on a row open the wizard, with the urls and permissions of the admin"""

    title = _("Books in steps")
    list_display = ["title", "isbn", "published", "pages"]
    ordering = ["title"]

    create_view = BookWizardView
    update_view = BookWizardView


# [end-admin]
