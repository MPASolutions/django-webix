from django_webix.contrib import admin
from django_webix.forms import WebixModelForm
from tests.app_name.models import Author, Book, Genre, MyModel


class MyModelForm(WebixModelForm):
    class Meta:
        localized_fields = "__all__"
        model = MyModel
        fields = [
            "field",
            "email",
            "floatfield",
            "decimalfield",
            "integerfield",
            "integerfield_null",
            "integerfield_default",
            "readonly",
            "boolean",
            "datefield",
            "datefield_empty",
            "datefield_2",
            "datetimefield",
            "datetimefield_empty",
            "datetimefield_2",
            "booleanfield",
            "datetimefield_null",
            "filepathfield_default",
        ]


@admin.register(MyModel)
class MyModelAdmin(admin.ModelWebixAdmin):
    form = MyModelForm
    list_display = [
        "field",
        "email",
        "floatfield",
        "decimalfield",
        "integerfield",
        "integerfield_null",
        "integerfield_default",
        "readonly",
        "boolean",
        "datefield",
        "datefield_empty",
        "datefield_2",
        "datetimefield",
        "datetimefield_empty",
        "datetimefield_2",
        "booleanfield",
        "datetimefield_null",
        "filepathfield_default",
    ]


class AuthorForm(WebixModelForm):
    class Meta:
        model = Author
        fields = ["name", "birth_year", "bio"]


@admin.register(Author)
class AuthorAdmin(admin.ModelWebixAdmin):
    form = AuthorForm
    list_display = ["name", "birth_year"]
    autocomplete_search_fields = ("name__icontains",)


class BookForm(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "published_year", "genres", "is_reading"]


@admin.register(Book)
class BookAdmin(admin.ModelWebixAdmin):
    form = BookForm
    list_display = ["title", "author", "published_year", "is_reading"]


class GenreForm(WebixModelForm):
    class Meta:
        model = Genre
        fields = ["name"]


@admin.register(Genre)
class GenreAdmin(admin.ModelWebixAdmin):
    form = GenreForm
    list_display = ["name"]
