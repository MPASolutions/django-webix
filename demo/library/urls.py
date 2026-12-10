from django.urls import path
from library.examples.detail_book import BookDetailView
from library.examples.form_books import BookCreateView, BookDeleteView, BookUpdateView
from library.examples.inline_panel import BookSummariesView
from library.examples.inline_stacked import BookReviewsView
from library.examples.inline_tabular import BookChaptersView
from library.examples.list_books import BookListView

# The names follow the convention of the generic views (<app_label>.<model_name>.<action>): the views find
# their list, create, update and delete urls without declaring them.
urlpatterns = [
    path("books/", BookListView.as_view(), name="library.book.list"),
    path("books/create/", BookCreateView.as_view(), name="library.book.create"),
    path("books/<int:pk>/update/", BookUpdateView.as_view(), name="library.book.update"),
    path("books/<int:pk>/delete/", BookDeleteView.as_view(), name="library.book.delete"),
    path("books/<int:pk>/", BookDetailView.as_view(), name="library.book.detail"),
    path("books/<int:pk>/chapters/", BookChaptersView.as_view(), name="library.book.inline_tabular"),
    path("books/<int:pk>/reviews/", BookReviewsView.as_view(), name="library.book.inline_stacked"),
    path("books/<int:pk>/summaries/", BookSummariesView.as_view(), name="library.book.inline_panel"),
]
