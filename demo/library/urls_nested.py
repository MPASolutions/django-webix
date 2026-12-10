from django.urls import path
from library.examples.nested_stacked_stacked import BookPanelsPanelsView
from library.examples.nested_stacked_tabular import BookPanelsTableView
from library.examples.nested_tabular_stacked import BookTablePanelsView
from library.examples.nested_tabular_tabular import BookTableWindowView

# The four combinations of rows and nested rows, included by demo_project/urls.py
urlpatterns = [
    path("<int:pk>/nested/panels-table/", BookPanelsTableView.as_view(), name="library.book.nested_stacked_tabular"),
    path("<int:pk>/nested/table-window/", BookTableWindowView.as_view(), name="library.book.nested_tabular_tabular"),
    path("<int:pk>/nested/table-panels/", BookTablePanelsView.as_view(), name="library.book.nested_tabular_stacked"),
    path("<int:pk>/nested/panels-panels/", BookPanelsPanelsView.as_view(), name="library.book.nested_stacked_stacked"),
]
