"""A step that depends on a step before it: the chapters are checked again when the pages of the book change"""

from django.utils.decorators import method_decorator
from django_webix.utils.decorators import script_login_required
from library.examples.wizard_book import (
    BookChaptersStep,
    BookDetailsStep,
    BookSummaryStep,
    BookTitleStep,
    BookWizardView,
)


# [start-steps]
class BookChaptersPagesStep(BookChaptersStep):
    """The chapters must fit the pages: a change of the pages on Details asks to look at them again"""

    depends_on = {"details": ["pages"]}
    label_next = None  # the summary follows, there is no review in this wizard


# [end-steps]


# [start-wizard]
@method_decorator(script_login_required, name="dispatch")
class BookDependsWizardView(BookWizardView):
    """The steps of the book wizard, the chapters with their dependency"""

    steps = [BookTitleStep, BookDetailsStep, BookChaptersPagesStep, BookSummaryStep]
    url_pattern_create = "library.book.wizard_depends_create"
    url_pattern_update = "library.book.wizard_depends_update"


# [end-wizard]
