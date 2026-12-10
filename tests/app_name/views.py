#!/usr/bin/env python

import json

from django import forms
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import FormView, TemplateView
from django_webix.views import (
    WebixCreateView,
    WebixDeleteView,
    WebixDetailView,
    WebixFormView,
    WebixListView,
    WebixTemplateView,
    WebixUpdateView,
    WebixWizardStep,
    WebixWizardSummaryStep,
    WebixWizardView,
)
from django_webix.views.generic.decorators import action_config

from .forms import (
    BookDetailsForm,
    BookForm,
    BookTitleForm,
    ChapterInline,
    InlineEmptyModelInline,
    InlineModelInline,
    InlineStackedModelInline,
    MyLoginForm,
    MyModelForm,
    ReviewerForm,
    ReviewForm,
    ReviewInline,
    ReviewRatingForm,
)
from .models import Book, MyModel, Review

# ###################### FORMVIEW #######################


class MyLoginView(FormView):
    form_class = MyLoginForm
    template_name = "django_webix/generic/create.js"


# ###################### LISTVIEW #######################


class MyModelListView(TemplateView):
    template_name = "list.js"

    def get_context_data(self, **kwargs):
        context = super(MyModelListView, self).get_context_data(**kwargs)
        context["datalist"] = json.dumps([{"id": i.pk, "field": i.field} for i in MyModel.objects.all()])
        return context


# ###################### CREATEVIEW #######################


class MyModelCreateBaseView(WebixCreateView):
    model = MyModel
    form_class = MyModelForm


class MyModelCreateView(WebixCreateView):
    model = MyModel
    inlines = [InlineModelInline, InlineStackedModelInline, InlineEmptyModelInline]
    form_class = MyModelForm
    permissions = False


class MyModelCreateErrorView(WebixCreateView):
    model = MyModel
    inlines = [InlineModelInline, InlineStackedModelInline, InlineEmptyModelInline]
    form_class = MyModelForm
    style = "error"

    url_create = "app_name.mymodel.create_error"


# ###################### UPDATEVIEW #######################


class MyModelUpdateBaseView(WebixUpdateView):
    model = MyModel
    form_class = MyModelForm


class MyModelUpdateView(WebixUpdateView):
    model = MyModel
    inlines = [InlineModelInline, InlineStackedModelInline, InlineEmptyModelInline]
    form_class = MyModelForm


class MyModelUpdateErrorView(WebixUpdateView):
    model = MyModel
    inlines = [InlineModelInline, InlineStackedModelInline, InlineEmptyModelInline]
    form_class = MyModelForm
    style = "error"

    url_create = "app_name.mymodel.update_error"


# ###################### DELETEVIEW #######################


class MyModelDeleteBaseView(WebixDeleteView):
    model = MyModel


class MyModelDeleteView(WebixDeleteView):
    model = MyModel


# ###################### LISTVIEW #######################


class MyModelListBaseView(WebixListView):
    model = MyModel


# ###################### DETAILVIEW #######################


class MyModelDetailBaseView(WebixDetailView):
    model = MyModel


# ###################### EXTRA TO CHECK #######################
# class InlineModelUpdateView(WebixUpdateView):
#    model = InlineModel
#    fields = '__all__'


# class InlineStackedModelDelete(WebixDeleteView):
#    model = InlineStackedModel


# ###################### BOOK VIEWS (mirror minimal POC testapp/views.py) ######################


class SetRatingForm(forms.Form):
    """Webix-compatible form for a modal action_config.

    `action_config` instantiates it with extra kwargs (request, queryset), which are
    accepted and dropped to support plain forms.
    """

    rating = forms.IntegerField(min_value=1, max_value=5, required=True)
    note = forms.CharField(max_length=200, required=False)

    def __init__(self, *args, **kwargs):
        kwargs.pop("request", None)
        kwargs.pop("queryset", None)
        super().__init__(*args, **kwargs)


class ArchiveConfirmTemplateView(WebixTemplateView):
    template_name = "django_webix/generic/create.js"


class BookListView(WebixListView):
    model = Book
    enable_json_loading = False
    check_permissions = False

    @action_config(
        action_key="mark_as_reading",
        response_type="json",
        short_description="Mark selected as reading",
        allowed_permissions=["change_book"],
    )
    def action_mark_as_reading(self, request, qs, **kwargs):
        updated = qs.update(is_reading=True)
        return JsonResponse({"status": "ok", "updated": updated})

    @action_config(
        action_key="unmark_reading",
        response_type="json",
        short_description="Unmark reading",
    )
    def action_unmark_reading(self, request, qs, **kwargs):
        updated = qs.update(is_reading=False)
        return JsonResponse({"status": "ok", "updated": updated})

    @action_config(
        action_key="set_rating",
        response_type="json",
        short_description="Set rating with form",
        form=SetRatingForm,
        modal_header="Imposta voto",
        modal_ok="Salva",
        modal_cancel="Annulla",
    )
    def action_set_rating(self, request, qs, form=None, **kwargs):
        rating = int((form.cleaned_data if form else request.POST).get("rating", 0))
        for book in qs:
            book.published_year = rating
            book.save()
        return JsonResponse({"status": "ok", "rating": rating, "count": qs.count()})

    @action_config(
        action_key="export_titles",
        response_type="blank",
        short_description="Export titles as plain text",
    )
    def action_export_titles(self, request, qs, **kwargs):
        body = "\n".join(qs.values_list("title", flat=True))
        response = HttpResponse(body, content_type="text/plain")
        response["Content-Disposition"] = 'attachment; filename="titles.txt"'
        return response

    @action_config(
        action_key="archive_confirm",
        response_type="script",
        short_description="Archive with template confirm",
        template_view=ArchiveConfirmTemplateView,
    )
    def action_archive_confirm(self, request, qs, **kwargs):
        qs.update(is_reading=False)
        return JsonResponse({"status": "archived", "count": qs.count()})


class BookCreateView(WebixCreateView):
    model = Book
    form_class = BookForm
    check_permissions = False


class BookUpdateView(WebixUpdateView):
    model = Book
    form_class = BookForm
    check_permissions = False


class BookDeleteView(WebixDeleteView):
    model = Book
    check_permissions = False


class BookDetailView(WebixDetailView):
    model = Book
    check_permissions = False


class BookJSONListView(WebixListView):
    """List view that returns JSON for a Webix datatable."""

    model = Book
    enable_json_loading = True
    check_permissions = False


@csrf_exempt
def book_action_mark_api(request):
    """JSON endpoint invoked by Webix toolbar button to mark books as reading.

    csrf_exempt: the AJAX client of the test sends no CSRF token; in production
    the token would be added by the Webix template.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    ids = request.POST.get("ids", "")
    pks = [int(p) for p in ids.split(",") if p.strip().isdigit()]
    updated = Book.objects.filter(pk__in=pks).update(is_reading=True)
    return JsonResponse({"status": "ok", "updated": updated})


def book_json_api(request):
    """Plain JSON list of books in Webix-compatible {id, title, isbn} shape."""
    data = [
        {"id": b.pk, "title": b.title, "isbn": b.isbn, "published_year": b.published_year}
        for b in Book.objects.all().order_by("title")
    ]
    return JsonResponse({"data": data, "pos": 0, "total_count": len(data)})


class BookStatsTemplateView(WebixTemplateView):
    template_name = "app_name/stats.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["total_books"] = Book.objects.count()
        context["reading_books"] = Book.objects.filter(is_reading=True).count()
        return context


class QuickSearchForm(forms.Form):
    query = forms.CharField(max_length=200, required=True)

    def __init__(self, *args, **kwargs):
        kwargs.pop("request", None)
        super().__init__(*args, **kwargs)


class BookQuickSearchFormView(WebixFormView):
    template_name = "app_name/quick_search.html"
    form_class = QuickSearchForm
    success_url = "/books/"

    def form_valid(self, form):
        self.matches = Book.objects.filter(title__icontains=form.cleaned_data["query"]).count()
        return super().form_valid(form)


class BookCreateWithInlinesView(WebixCreateView):
    model = Book
    form_class = BookForm
    inlines = [ChapterInline, ReviewInline]
    check_permissions = False


class BookUpdateWithInlinesView(WebixUpdateView):
    model = Book
    form_class = BookForm
    inlines = [ChapterInline, ReviewInline]
    check_permissions = False


class BookNestedCreateView(WebixCreateView):
    """Book with chapters and their paragraphs: the inlines are given by the url"""

    model = Book
    form_class = BookForm
    check_permissions = False


class BookNestedUpdateView(WebixUpdateView):
    """Book with chapters and their paragraphs: the inlines are given by the url"""

    model = Book
    form_class = BookForm
    check_permissions = False


# ###################### WIZARD #######################


class BookTitleStep(WebixWizardStep):
    """First step: the book, root of the wizard"""

    id = "title"
    name = "Title"
    help = "Title and author of the book"
    model = Book
    form_class = BookTitleForm


class BookDetailsStep(WebixWizardStep):
    """The same book with other fields and its chapters"""

    id = "details"
    name = "Details"
    model = Book
    form_class = BookDetailsForm
    inlines = [ChapterInline]
    label_next = "Next: the review"


class BookReviewStep(WebixWizardStep):
    """A review of another model, linked to the book"""

    id = "review"
    name = "Review"
    model = Review
    form_class = ReviewForm

    def get_object(self) -> Review | None:
        """The review of the root, none before the book exists"""
        if self.wizard.root is None or self.wizard.root.pk is None:
            return None
        return Review.objects.filter(book=self.wizard.root).first()

    def prepare_instance(self, instance: Review) -> None:
        """The book of the review before its validation, once the book exists"""
        if self.wizard.root is not None and self.wizard.root.pk is not None:
            instance.book = self.wizard.root

    def pre_forms_valid(self, view: WebixUpdateView, form: ReviewForm, inlines: list) -> None:
        """The review belongs to the book of the wizard"""
        form.instance.book = self.wizard.root


class BookSummaryStep(WebixWizardSummaryStep):
    """Values of the steps before"""

    id = "summary"
    name = "Summary"


class BookWizardView(WebixWizardView):
    """Book wizard that saves at every step"""

    model = Book
    steps = [BookTitleStep, BookDetailsStep, BookReviewStep, BookSummaryStep]
    save_each_step = True
    check_permissions = False
    url_pattern_list = "app_name:book.list"
    url_pattern_create = "app_name:book.wizard_create"
    url_pattern_update = "app_name:book.wizard_update"
    url_pattern_delete = "app_name:book.delete"


class BookWizardAtEndView(BookWizardView):
    """Book wizard that keeps the steps in the session until Finish"""

    save_each_step = False
    label_finish = "Confirm the book"
    url_pattern_create = "app_name:book.wizard_end_create"
    url_pattern_update = "app_name:book.wizard_end_update"


class ReviewerStep(WebixWizardStep):
    """The book and who reviews it"""

    id = "reviewer"
    model = Review
    form_class = ReviewerForm


class ReviewRatingStep(WebixWizardStep):
    """The rating, required by the database, on the second step"""

    id = "rating"
    model = Review
    form_class = ReviewRatingForm


class ReviewWizardAtEndView(WebixWizardView):
    """Review wizard that writes the review only at Finish, with the fields of both steps"""

    model = Review
    steps = [ReviewerStep, ReviewRatingStep]
    save_each_step = False
    check_permissions = False
    url_pattern_list = "app_name:book.list"
    url_pattern_create = "app_name:review.wizard_end_create"
    url_pattern_update = "app_name:review.wizard_end_update"
