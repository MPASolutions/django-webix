"""Books imported from an Excel or CSV file: django_webix.contrib.validator checks every row with a Django form

The page is a WebixFormView with the file and the mode. ImportValidator reads the file with pandas, matches the
columns with the fields of BookRowForm and validates the rows: the errors open the window of the package, a valid
file shows the books read, saved only in "Check and import".
"""

import io
from decimal import Decimal

import pandas as pd
from django import forms
from django.http import HttpRequest, HttpResponse
from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django.views import View
from django_webix.contrib.validator.utils import ImportValidatorAppendOut
from django_webix.forms import WebixForm
from django_webix.utils.decorators import script_login_required
from django_webix.views import WebixFormView
from library.models import Author, Book


# [start-row]
class BookRowForm(forms.Form):
    """One row of the file: the columns are the names of the fields (title, author, isbn, ...)"""

    title = forms.CharField(label=_("Title"), max_length=300)
    author = forms.CharField(label=_("Author"))
    isbn = forms.CharField(label=_("ISBN"), min_length=13, max_length=13)
    published = forms.DateField(label=_("Published"), required=False)
    pages = forms.IntegerField(label=_("Pages"), min_value=1, required=False)
    price = forms.DecimalField(label=_("Price"), max_digits=6, decimal_places=2, min_value=0, required=False)

    def clean_author(self) -> Author:
        """The author is written by name and must already be in the library"""
        author = Author.objects.filter(name__iexact=self.cleaned_data["author"].strip()).first()
        if author is None:
            raise forms.ValidationError(_("No author with this name in the library"))
        return author

    def clean_isbn(self) -> str:
        """Thirteen digits, not yet used by a book of the library"""
        isbn = self.cleaned_data["isbn"]
        if not isbn.isdigit():
            raise forms.ValidationError(_("An ISBN is made of digits only"))
        if Book.objects.filter(isbn=isbn).exists():
            raise forms.ValidationError(_("A book with this ISBN is already in the library"))
        return isbn

    def save(self, commit: bool = True) -> Book:
        """The book of the row; the validator asks commit=False while it only checks"""
        book = Book(**self.cleaned_data)
        if commit:
            book.save()
        return book


# [end-row]


# [start-view]
class BookImportForm(WebixForm):
    """The file to read and what to do with it"""

    file = forms.FileField(label=_("File"))
    mode = forms.ChoiceField(
        label=_("Mode"),
        choices=[("check", _("Check only")), ("import", _("Check and import"))],
        initial="check",
        widget=forms.RadioSelect,
    )

    label_width = 80

    def get_fieldsets(self, **kwargs) -> list[dict]:
        """The file and the mode on one line"""
        fs = self.get_elements
        return [{"cols": [fs["file_block"], fs["mode"]]}]


@method_decorator(script_login_required, name="dispatch")
class BookImportView(WebixFormView):
    """The form on GET; on POST the result of the validation drawn by the same template"""

    form_class = BookImportForm
    template_name = "library/contrib_validator.js"

    def form_valid(self, form: BookImportForm) -> HttpResponse:
        """Every row through BookRowForm: nothing is saved unless all the rows are valid (save="FULL")"""
        validator = ImportValidatorAppendOut(form.cleaned_data["file"], BookRowForm, label_as_colname=False)
        validator.set_unique_together({"errors": [["isbn"]]})  # twice the same ISBN in the file
        save = "FULL" if form.cleaned_data["mode"] == "import" else None
        importer = validator.validate(save=save)
        books = []
        if importer["valid"]:
            # with FULL the buffer holds the unsaved books of the check, then the saved ones
            for book in validator.buffer:
                if save is None or book.pk is not None:
                    books.append(book)
        return self.render_to_response(self.get_context_data(form=form, importer=importer, books=books, saved=save))


# [end-view]


# [start-sample]
@method_decorator(script_login_required, name="dispatch")
class BookImportSampleView(View):
    """An Excel file to try the page: new books, or the same with a mistake on every row (?errors=1)"""

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Built from the authors and the books in the database, so it fits the sample data of every run"""
        authors = list(Author.objects.values_list("name", flat=True)[:4])
        # new ISBNs at every download: the books of an import stay in the library until demo_data
        start = Book.objects.filter(isbn__startswith="979").count()
        rows = []
        for i, title in enumerate(["The Willow Atlas", "Harbour Lights", "A Winter Ledger", "The Tin Compass"]):
            rows.append(
                {
                    "title": title,
                    "author": authors[i % len(authors)],
                    "isbn": f"979{start + i:010d}",
                    "published": f"2025-0{i + 1}-15",
                    "pages": 180 + i * 45,
                    "price": Decimal("14.90") + i,
                }
            )
        name = "books.xlsx"
        if request.GET.get("errors"):
            name = "books_with_errors.xlsx"
            rows[0]["author"] = "Jane Nobody"
            rows[1]["isbn"] = Book.objects.order_by("pk").values_list("isbn", flat=True).first()
            rows[2]["pages"] = -12
            rows[2]["published"] = "2025-02-31"
            rows[3]["isbn"] = rows[0]["isbn"]
        buffer = io.BytesIO()
        pd.DataFrame(rows).to_excel(buffer, index=False)
        response = HttpResponse(
            buffer.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response


# [end-sample]
