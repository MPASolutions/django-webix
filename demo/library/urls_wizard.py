from django.urls import path
from library.examples.wizard_book import BookWizardView
from library.examples.wizard_book_each import BookEachStepWizardView
from library.examples.wizard_depends import BookDependsWizardView
from library.examples.wizard_nested import BookNestedWizardView

# A wizard answers on two urls, the create and the update of its root: ?_step=<id> chooses the step
urlpatterns = [
    path("books/", BookWizardView.as_view(), name="library.book.wizard_create"),
    path("books/<int:pk>/", BookWizardView.as_view(), name="library.book.wizard_update"),
    path("books-each/", BookEachStepWizardView.as_view(), name="library.book.wizard_each_create"),
    path("books-each/<int:pk>/", BookEachStepWizardView.as_view(), name="library.book.wizard_each_update"),
    path("books-depends/", BookDependsWizardView.as_view(), name="library.book.wizard_depends_create"),
    path("books-depends/<int:pk>/", BookDependsWizardView.as_view(), name="library.book.wizard_depends_update"),
    path("books-nested/", BookNestedWizardView.as_view(), name="library.book.wizard_nested_create"),
    path("books-nested/<int:pk>/", BookNestedWizardView.as_view(), name="library.book.wizard_nested_update"),
]
