"""URL minimi per Book CRUD usati da test portati dal POC.

Namespace ``app_name:book.*`` (l'app_label di Book nel sub-repo e' ``app_name``).
I test portati dal POC sono stati riscritti via sed per usare questo namespace
al posto dell'originale ``testapp:book.*``.
"""
from django.urls import path

from .views import (
    BookCreateView,
    BookCreateWithInlinesView,
    BookDeleteView,
    BookDetailView,
    BookJSONListView,
    BookListView,
    BookQuickSearchFormView,
    BookStatsTemplateView,
    BookUpdateView,
    BookUpdateWithInlinesView,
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
    path("api/list.json", BookJSONListView.as_view(), name="book.json_list"),
    path("api/list-plain.json", book_json_api, name="book.api"),
    path("api/action-mark/", book_action_mark_api, name="book.api_mark"),
    path("stats/", BookStatsTemplateView.as_view(), name="stats"),
    path("quick-search/", BookQuickSearchFormView.as_view(), name="quick_search"),
]
