"""Minimal urls of the Book CRUD views used by the tests.

Namespace ``app_name:book.*`` (the app_label of Book in the tests is ``app_name``).
"""

from django.urls import path

from .forms import (
    ChapterStackedStackedInline,
    ChapterStackedTabularInline,
    ChapterTabularStackedInline,
    ChapterTabularTabularInline,
)
from .views import (
    BookCreateView,
    BookCreateWithInlinesView,
    BookDeleteView,
    BookDetailView,
    BookJSONListView,
    BookListView,
    BookNestedCreateView,
    BookNestedUpdateView,
    BookQuickSearchFormView,
    BookStatsTemplateView,
    BookUpdateView,
    BookUpdateWithInlinesView,
    BookWizardAtEndView,
    BookWizardView,
    ReviewWizardAtEndView,
    book_action_mark_api,
    book_json_api,
)

app_name = "app_name"

urlpatterns = [
    path("", BookListView.as_view(), name="book.list"),
    path("create/", BookCreateView.as_view(), name="book.create"),
    path("<int:pk>/update/", BookUpdateView.as_view(), name="book.update"),
    path("<int:pk>/delete/", BookDeleteView.as_view(), name="book.delete"),
    path("<int:pk>/", BookDetailView.as_view(), name="book.detail"),
    path("create-inlines/", BookCreateWithInlinesView.as_view(), name="book.create_inlines"),
    path("<int:pk>/update-inlines/", BookUpdateWithInlinesView.as_view(), name="book.update_inlines"),
    path(
        "nested-a/create/",
        BookNestedCreateView.as_view(inlines=[ChapterStackedTabularInline]),
        name="book.nested_a_create",
    ),
    path(
        "<int:pk>/nested-a/update/",
        BookNestedUpdateView.as_view(inlines=[ChapterStackedTabularInline]),
        name="book.nested_a_update",
    ),
    path(
        "nested-b/create/",
        BookNestedCreateView.as_view(inlines=[ChapterTabularTabularInline]),
        name="book.nested_b_create",
    ),
    path(
        "<int:pk>/nested-b/update/",
        BookNestedUpdateView.as_view(inlines=[ChapterTabularTabularInline]),
        name="book.nested_b_update",
    ),
    path(
        "nested-c/create/",
        BookNestedCreateView.as_view(inlines=[ChapterTabularStackedInline]),
        name="book.nested_c_create",
    ),
    path(
        "<int:pk>/nested-c/update/",
        BookNestedUpdateView.as_view(inlines=[ChapterTabularStackedInline]),
        name="book.nested_c_update",
    ),
    path(
        "nested-d/create/",
        BookNestedCreateView.as_view(inlines=[ChapterStackedStackedInline]),
        name="book.nested_d_create",
    ),
    path(
        "<int:pk>/nested-d/update/",
        BookNestedUpdateView.as_view(inlines=[ChapterStackedStackedInline]),
        name="book.nested_d_update",
    ),
    path("api/list.json", BookJSONListView.as_view(), name="book.json_list"),
    path("api/list-plain.json", book_json_api, name="book.api"),
    path("api/action-mark/", book_action_mark_api, name="book.api_mark"),
    path("stats/", BookStatsTemplateView.as_view(), name="stats"),
    path("quick-search/", BookQuickSearchFormView.as_view(), name="quick_search"),
    path("wizard/create/", BookWizardView.as_view(), name="book.wizard_create"),
    path("wizard/<int:pk>/update/", BookWizardView.as_view(), name="book.wizard_update"),
    path("wizard-end/create/", BookWizardAtEndView.as_view(), name="book.wizard_end_create"),
    path("wizard-end/<int:pk>/update/", BookWizardAtEndView.as_view(), name="book.wizard_end_update"),
    path("review-wizard/create/", ReviewWizardAtEndView.as_view(), name="review.wizard_end_create"),
    path("review-wizard/<int:pk>/update/", ReviewWizardAtEndView.as_view(), name="review.wizard_end_update"),
]
