"""The same book wizard saving at every step: Next writes its step, the book exists from the first one"""

from django.utils.decorators import method_decorator
from django_webix.utils.decorators import script_login_required
from library.examples.wizard_book import BookWizardView


# [start-wizard]
@method_decorator(script_login_required, name="dispatch")
class BookEachStepWizardView(BookWizardView):
    """The first step creates the book, so it holds every required field; Save stops halfway and goes to the list"""

    save_each_step = True
    url_pattern_create = "library.book.wizard_each_create"
    url_pattern_update = "library.book.wizard_each_update"


# [end-wizard]
