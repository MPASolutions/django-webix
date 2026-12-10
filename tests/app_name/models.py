#!/usr/bin/env python

from django.contrib.auth.models import User
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone
from django_webix.contrib.extra_fields.models_mixin import ExtraFieldsModel


class MyModel(models.Model):
    field = models.CharField(max_length=255)
    email = models.EmailField(max_length=255)
    floatfield = models.FloatField()
    decimalfield = models.DecimalField(decimal_places=2, max_digits=5)
    integerfield = models.IntegerField()
    integerfield_null = models.IntegerField(blank=True, null=True)
    integerfield_default = models.IntegerField(blank=True, null=True, default=43)
    readonly = models.CharField(max_length=255, blank=True, null=True)
    boolean = models.BooleanField(blank=True, null=True, default=True)
    datefield = models.DateField(blank=True, null=True, default=timezone.datetime.today)
    datefield_empty = models.DateField(blank=True, null=True)
    datefield_2 = models.DateField(blank=True, null=True, default="2018-01-01")
    datetimefield = models.DateTimeField(blank=True, null=True, default=timezone.now)
    datetimefield_empty = models.DateTimeField(blank=True, null=True)
    datetimefield_2 = models.DateTimeField(blank=True, null=True, default="2018-01-01T13:00:00+00:00")
    booleanfield = models.BooleanField(default=False)
    datetimefield_null = models.DateTimeField(blank=True, null=True)
    filepathfield_default = models.FilePathField(blank=True, null=True, path="/tmp", default="")

    class Meta:
        ordering = ["field"]

    @staticmethod
    def autocomplete_search_fields():
        return (
            "field__icontains",
            "email__icontains",
        )


class InlineModel(models.Model):
    inline_field = models.CharField(max_length=255)
    timefield = models.TimeField(blank=True, null=True, default=timezone.now)
    datefield = models.DateField(blank=True, null=True, default=timezone.datetime.today)
    datetimefield = models.DateTimeField(blank=True, null=True, default=timezone.now)
    filepathfield = models.FilePathField(blank=True, null=True, path="/tmp")
    filefield = models.FileField(blank=True, null=True)
    filefield_default = models.FileField(blank=True, null=True, default="test.txt")
    imagefield = models.ImageField(blank=True, null=True)
    imagefield_default = models.ImageField(default="image.jpg")
    booleanfield = models.BooleanField(default=False)

    my_model = models.ForeignKey(MyModel, on_delete=models.CASCADE)

    class Meta:
        ordering = ["my_model__field", "my_model"]


class InlineStackedModel(models.Model):
    textfield = models.TextField(blank=True, null=True)
    timefield = models.TimeField(blank=True, null=True)
    timefield_string = models.TimeField(blank=True, null=True, default="10:00")  # TODO: SISTEMARE
    datefield = models.DateField(blank=True, null=True)
    nullbooleanfield = models.BooleanField(blank=True, null=True)
    booleanfield = models.BooleanField(default=False)
    urlfield = models.URLField(blank=True, null=True, default="https://www.example.com")
    urlfield_2 = models.URLField(blank=True, null=True)
    slugfield = models.SlugField(blank=True, null=True, default="slug-field")
    slugfield_2 = models.SlugField(blank=True, null=True)
    choicefield = models.CharField(
        max_length=255, blank=True, null=True, choices=(("test", "Test"), ("sample", "Sample")), default="test"
    )
    inlinemodel = models.ForeignKey(
        "InlineModel", blank=True, null=True, related_name="inlinemodel_fk", on_delete=models.CASCADE
    )
    inlinemodels = models.ManyToManyField("InlineModel", blank=True, related_name="inlinemodel_m2m")
    inlinemodels_default = models.ManyToManyField(
        "InlineModel", blank=True, related_name="inlinemodel_m2m_default", default=[1]
    )
    foreign_default = models.ForeignKey("InlineModel", blank=True, null=True, default=1, on_delete=models.CASCADE)

    my_model = models.ForeignKey(MyModel, on_delete=models.CASCADE)


class InlineEmptyModel(models.Model):
    textfield = models.TextField(blank=True, null=True)
    boolean = models.BooleanField(blank=True, null=True, default=2)
    choicefield = models.CharField(max_length=255, choices=(("test", "Test"), ("sample", "Sample")))
    foreign_default = models.ForeignKey("InlineStackedModel", on_delete=models.CASCADE)
    foreign_default_2 = models.ForeignKey(
        "InlineStackedModel", blank=True, null=True, related_name="inlineeptymodel_fk2", on_delete=models.CASCADE
    )
    foreign_self = models.ForeignKey("self", on_delete=models.CASCADE)

    my_model = models.ForeignKey(MyModel, on_delete=models.CASCADE)


class SubInlineStackedModel(models.Model):
    my_model = models.ForeignKey(InlineStackedModel, on_delete=models.CASCADE)


class UrlsModel(models.Model):
    field = models.CharField(max_length=255)


# Domain-like models for the tests that use Book/Author/Genre. Do not add domain logic
# here: they only support the tests of the public contract of django_webix.
class Genre(models.Model):
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Author(models.Model):
    name = models.CharField(max_length=200)
    birth_year = models.IntegerField(null=True, blank=True)
    bio = models.TextField(blank=True, default="")
    photo = models.ImageField(upload_to="authors/", blank=True, null=True)

    def __str__(self):
        return self.name

    @staticmethod
    def autocomplete_search_fields():
        return ("name__icontains",)


class Book(models.Model):
    title = models.CharField(max_length=300)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="books")
    isbn = models.CharField(max_length=13, unique=True, blank=True)
    published_year = models.IntegerField(null=True, blank=True)
    cover = models.FileField(upload_to="covers/", blank=True, null=True)
    genres = models.ManyToManyField(Genre, blank=True, related_name="books")
    slug = models.SlugField(max_length=320, blank=True, default="")
    is_reading = models.BooleanField(default=False)

    def __str__(self):
        return self.title

    @staticmethod
    def autocomplete_search_fields():
        return ("title__icontains", "isbn__icontains")


class Chapter(models.Model):
    """Inline tabular target: child of Book. Mirror minimal POC."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="chapters")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)

    class Meta:
        ordering = ["number"]
        unique_together = ("book", "number")

    def __str__(self):
        return f"Ch. {self.number}: {self.title}"


class Paragraph(models.Model):
    """Nested inline target: child of Chapter, grandchild of Book"""

    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name="paragraphs")
    title = models.CharField(max_length=200)
    lines = models.PositiveIntegerField()
    attachment = models.FileField(upload_to="paragraphs/", blank=True, null=True)

    def __str__(self):
        """Title of the paragraph"""
        return self.title


class Attachment(models.Model):
    """Inline with a default file: child of Book"""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="attachments")
    label = models.CharField(max_length=50, blank=True, default="")
    file = models.FileField(upload_to="attachments/", blank=True, default="attachment.txt")


class Review(models.Model):
    """Inline stacked target: child of Book. Mirror minimal POC."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.CharField(max_length=200)
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True, default="")

    def __str__(self):
        return f"{self.reviewer} ({self.rating}/5)"


class ComplexModel(models.Model):
    """Stress WebixModelForm rendering across field types. Mirror POC."""

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    metadata = models.JSONField(blank=True, null=True)
    decimal_value = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    integer_value = models.IntegerField(null=True, blank=True)
    float_value = models.FloatField(null=True, blank=True)
    email_value = models.EmailField(blank=True, default="")
    url_value = models.URLField(blank=True, default="")
    slug_value = models.SlugField(blank=True, default="")
    uuid_value = models.UUIDField(null=True, blank=True)
    boolean_value = models.BooleanField(default=False)
    nullable_bool = models.BooleanField(null=True, blank=True)
    choice_value = models.CharField(
        max_length=20,
        choices=[("a", "Alpha"), ("b", "Bravo"), ("c", "Charlie")],
        default="a",
    )
    file_value = models.FileField(upload_to="complex/", blank=True, null=True)
    image_value = models.ImageField(upload_to="complex/", blank=True, null=True)
    duration = models.DurationField(null=True, blank=True)
    date_value = models.DateField(null=True, blank=True)
    datetime_value = models.DateTimeField(null=True, blank=True)
    time_value = models.TimeField(null=True, blank=True)
    big_int_value = models.BigIntegerField(null=True, blank=True)
    small_int_value = models.SmallIntegerField(null=True, blank=True)
    positive_int_value = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return self.name


class Magazine(ExtraFieldsModel):
    title = models.CharField(max_length=200)
    note = models.CharField(max_length=200, blank=True, default="")

    def __str__(self):
        return self.title


class Profile(models.Model):
    """Primary key that is a relation to the user"""

    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE)


class Staff(Profile):
    """Multi-table child of the profile: its primary key is the parent link profile_ptr"""


class AuthorProxy(Author):
    """Proxy: it shares the table of the author"""

    class Meta:
        proxy = True


class Ticket(models.Model):
    """Reaches the user through a relation primary key, an author through its proxy, and holds a generic foreign key"""

    author = models.ForeignKey(AuthorProxy, blank=True, null=True, on_delete=models.CASCADE)
    profile = models.ForeignKey(Profile, blank=True, null=True, on_delete=models.CASCADE)
    # Staff inherits the reverse accessor ticket_set of the profile: its own needs another name
    staff = models.ForeignKey(Staff, blank=True, null=True, on_delete=models.CASCADE, related_name="staff_tickets")
    content_type = models.ForeignKey(ContentType, blank=True, null=True, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField(blank=True, null=True)
    content_object = GenericForeignKey("content_type", "object_id")


class Edition(models.Model):
    """Edition of a book: constraints on fields that a form can leave out, and a choice with groups"""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="editions")
    number = models.PositiveIntegerField(default=1)
    pages = models.PositiveIntegerField(default=100)
    binding = models.CharField(
        max_length=20,
        choices=[("Paper", [("hard", "Hardcover"), ("soft", "Paperback")]), ("ebook", "E-book")],
        default="soft",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["book", "number"], name="edition_unique_number"),
            models.CheckConstraint(condition=models.Q(pages__lte=2000), name="edition_pages_max"),
        ]

    def __str__(self):
        """Book and number of the edition"""
        return f"{self.book} ({self.number})"
