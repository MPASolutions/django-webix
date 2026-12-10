"""Read only page of a book: a detail view with a template of the project"""

from django.db.models import Avg, Count, QuerySet
from django.utils.decorators import method_decorator
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixDetailView
from library.models import Book


# [start-detail]
@method_decorator(script_login_required, name="dispatch")
class BookDetailView(WebixDetailView):
    """The book with its chapters and the average of its reviews"""

    model = Book
    template_name = "library/book_detail.js"

    def get_queryset(self) -> QuerySet:
        """Author, genres and chapters in a few queries"""
        return super().get_queryset().select_related("author").prefetch_related("genres", "chapters")

    def get_context_data(self, **kwargs) -> dict:
        """The average rating, ready for the template"""
        context = super().get_context_data(**kwargs)
        context["rating"] = self.object.reviews.aggregate(average=Avg("rating"), count=Count("pk"))
        return context


# [end-detail]
