"""Saved filters on the list of the books: django_webix.contrib.filter adds the Advanced filter button by itself

The list is the one of the generic views: with the app installed and library.book in DJANGO_WEBIX_FILTER (see
settings_contrib.py) every list of the model gets the button, the query builder and the saved filters.
"""

from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django_webix.utils.decorators import script_login_required
from library.examples.list_books import BookListView


# [start-list]
@method_decorator(script_login_required, name="dispatch")
class BookSavedFiltersListView(BookListView):
    """The list of the books, reloaded from its own url when a saved filter is checked"""

    title = _("Books with saved filters")
    url_pattern_list = "library.book.saved_filters"


# [end-list]
