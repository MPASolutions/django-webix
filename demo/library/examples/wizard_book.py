"""A book filled in five steps and written at Finish: the book, its details, its chapters, a review, a summary"""

from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django_webix.forms import WebixModelForm
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixUpdateView, WebixWizardStep, WebixWizardSummaryStep, WebixWizardView
from library.examples.inline_tabular import ChapterInline
from library.models import Book, Review


# [start-forms]
class BookTitleStepForm(WebixModelForm):
    """The fields every book needs: the first step can create it"""

    label_width = 120

    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "genres"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Two fields per row"""
        fs = self.get_elements
        return [{"cols": [fs["title"], fs["author"]]}, {"cols": [fs["isbn"], fs["genres"]]}]


class BookDetailsStepForm(WebixModelForm):
    """Other fields of the same book, all optional"""

    label_width = 120

    class Meta:
        model = Book
        fields = ["published", "pages", "price", "available"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """The edition on two columns"""
        fs = self.get_elements
        return [{"cols": [fs["published"], fs["pages"]]}, {"cols": [fs["price"], fs["available"]]}]


class BookChaptersStepForm(WebixModelForm):
    """The description of the book over the inline of its chapters"""

    label_width = 120

    class Meta:
        model = Book
        fields = ["description"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """A low description, so that the chapters stay in sight"""
        fs = self.get_elements
        fs["description"].update({"height": 90})
        return [{"cols": [fs["description"]]}]


class ReviewStepForm(WebixModelForm):
    """A review of the book, a record of another model"""

    label_width = 120

    class Meta:
        model = Review
        fields = ["reviewer", "rating", "date", "comment"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """Who, how much and when on one row, the comment below"""
        fs = self.get_elements
        fs["comment"].update({"height": 120})
        return [{"cols": [fs["reviewer"], fs["rating"], fs["date"]]}, {"cols": [fs["comment"]]}]


# [end-forms]


# [start-steps]
class BookTitleStep(WebixWizardStep):
    """The book: the root of the wizard"""

    id = "book"
    name = _("Book")
    help = _("Title, author and ISBN are required; the next steps are optional")
    model = Book
    form_class = BookTitleStepForm


class BookDetailsStep(WebixWizardStep):
    """The same book with other fields"""

    id = "details"
    name = _("Details")
    help = _("The edition of the book")
    model = Book
    form_class = BookDetailsStepForm


class BookChaptersStep(WebixWizardStep):
    """The same book with its chapters: the inline of the generic views, used as it is"""

    id = "chapters"
    name = _("Chapters")
    help = _("What the book tells and its chapters: Add a row for each chapter")
    model = Book
    form_class = BookChaptersStepForm
    inlines = [ChapterInline]
    label_next = _("Next: a review")


class BookReviewStep(WebixWizardStep):
    """A review of the book: another model, linked to the book before its save"""

    id = "review"
    name = _("Review")
    help = _("A first review of the book, or No review to go on without it")
    model = Review
    form_class = ReviewStepForm
    skippable = True
    label_skip = _("No review")

    def get_object(self) -> Review | None:
        """The first review of the book, none before the book exists"""
        if self.wizard.root is None or self.wizard.root.pk is None:
            return None
        return Review.objects.filter(book=self.wizard.root).first()

    def pre_forms_valid(self, view: WebixUpdateView, form: ReviewStepForm, inlines: list) -> None:
        """The review belongs to the book of the wizard"""
        form.instance.book = self.wizard.root


class BookSummaryStep(WebixWizardSummaryStep):
    """The values of the steps before, each with its Edit button"""

    id = "summary"
    name = _("Summary")
    help = _("Check the book: Edit opens a step, the button at the bottom right writes everything")


# [end-steps]


# [start-wizard]
@method_decorator(script_login_required, name="dispatch")
class BookWizardView(WebixWizardView):
    """Nothing is written until Finish: then the book, its chapters and the review in one transaction"""

    model = Book
    steps = [BookTitleStep, BookDetailsStep, BookChaptersStep, BookReviewStep, BookSummaryStep]
    label_finish = _("Save the book")
    # the names library.book.create and .update belong to the generic views: Finish goes to library.book.list
    url_pattern_create = "library.book.wizard_create"
    url_pattern_update = "library.book.wizard_update"


# [end-wizard]
