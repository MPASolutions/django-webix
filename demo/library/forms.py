from django_webix.forms import WebixModelForm
from library.models import Book


class BookHeaderForm(WebixModelForm):
    """Title and author only: the pages of the inline examples keep the inline in sight"""

    label_width = 120

    class Meta:
        model = Book
        fields = ["title", "author"]
        localized_fields = "__all__"

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """The two fields on one row"""
        fs = self.get_elements
        return [{"cols": [fs["title"], fs["author"]]}]
