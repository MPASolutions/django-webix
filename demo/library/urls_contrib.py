from django.urls import path
from library.examples.contrib_filter import BookSavedFiltersListView
from library.examples.contrib_outbox import OutboxView
from library.examples.contrib_validator import BookImportSampleView, BookImportView

# The pages of the contrib section; the urls of the contrib applications are in demo_project/urls.py
urlpatterns = [
    path("books/saved-filters/", BookSavedFiltersListView.as_view(), name="library.book.saved_filters"),
    path("books/import/", BookImportView.as_view(), name="library.book.import"),
    path("books/import/sample/", BookImportSampleView.as_view(), name="library.book.import_sample"),
    path("outbox/", OutboxView.as_view(), name="library.outbox"),
]
