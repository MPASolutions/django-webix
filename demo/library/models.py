from django.db import models
from django.utils.translation import gettext_lazy as _


# [start-genre]
class Genre(models.Model):
    """A literary genre; a book can have several"""

    name = models.CharField(_("name"), max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("genre")
        verbose_name_plural = _("genres")

    def __str__(self) -> str:
        return self.name


# [end-genre]


# [start-author]
class Author(models.Model):
    """Who wrote the books"""

    name = models.CharField(_("name"), max_length=200)
    birth_year = models.PositiveIntegerField(_("birth year"), blank=True, null=True)
    country = models.CharField(_("country"), max_length=100, blank=True, default="")
    bio = models.TextField(_("biography"), blank=True, default="")

    class Meta:
        ordering = ["name"]
        verbose_name = _("author")
        verbose_name_plural = _("authors")

    def __str__(self) -> str:
        return self.name

    @staticmethod
    def autocomplete_search_fields() -> tuple[str, ...]:
        """Lookups of the autocomplete of the author fields"""
        return ("name__icontains",)


# [end-author]


# [start-book]
class Book(models.Model):
    """A book of the library: the record of most examples"""

    title = models.CharField(_("title"), max_length=300)
    author = models.ForeignKey(Author, verbose_name=_("author"), on_delete=models.CASCADE, related_name="books")
    genres = models.ManyToManyField(Genre, verbose_name=_("genres"), blank=True, related_name="books")
    isbn = models.CharField(_("ISBN"), max_length=13, unique=True)
    published = models.DateField(_("published"), blank=True, null=True)
    pages = models.PositiveIntegerField(_("pages"), blank=True, null=True)
    price = models.DecimalField(_("price"), max_digits=6, decimal_places=2, blank=True, null=True)
    available = models.BooleanField(_("available"), default=True)
    cover = models.ImageField(_("cover"), upload_to="covers/", blank=True, null=True)
    description = models.TextField(_("description"), blank=True, default="")

    class Meta:
        ordering = ["title"]
        verbose_name = _("book")
        verbose_name_plural = _("books")

    def __str__(self) -> str:
        return self.title

    @staticmethod
    def autocomplete_search_fields() -> tuple[str, ...]:
        """Lookups of the autocomplete of the book fields"""
        return ("title__icontains", "isbn__icontains")


# [end-book]


# [start-chapter]
class Chapter(models.Model):
    """A chapter of a book, the row of the tabular inlines"""

    book = models.ForeignKey(Book, verbose_name=_("book"), on_delete=models.CASCADE, related_name="chapters")
    number = models.PositiveIntegerField(_("number"))
    title = models.CharField(_("title"), max_length=200)
    summary = models.TextField(_("summary"), blank=True, default="")
    # position of the row, rewritten by the drag and drop of the inline (sortable_field)
    position = models.PositiveIntegerField(_("position"), default=0)

    class Meta:
        ordering = ["position", "number"]
        verbose_name = _("chapter")
        verbose_name_plural = _("chapters")

    def __str__(self) -> str:
        return f"{self.number}. {self.title}"


# [end-chapter]


# [start-paragraph]
class Paragraph(models.Model):
    """A paragraph of a chapter, the row of the nested inlines"""

    chapter = models.ForeignKey(
        Chapter, verbose_name=_("chapter"), on_delete=models.CASCADE, related_name="paragraphs"
    )
    title = models.CharField(_("title"), max_length=200)
    lines = models.PositiveIntegerField(_("lines"))

    class Meta:
        ordering = ["id"]
        verbose_name = _("paragraph")
        verbose_name_plural = _("paragraphs")

    def __str__(self) -> str:
        return self.title


# [end-paragraph]


# [start-review]
class Review(models.Model):
    """A review of a book, the row of the stacked inline"""

    book = models.ForeignKey(Book, verbose_name=_("book"), on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.CharField(_("reviewer"), max_length=200)
    rating = models.PositiveSmallIntegerField(_("rating"), choices=[(i, str(i)) for i in range(1, 6)])
    date = models.DateField(_("date"))
    comment = models.TextField(_("comment"), blank=True, default="")

    class Meta:
        ordering = ["-date"]
        verbose_name = _("review")
        verbose_name_plural = _("reviews")

    def __str__(self) -> str:
        return f"{self.reviewer} ({self.rating}/5)"


# [end-review]

# the models of the contrib section, in a module of their own
from library.models_contrib import Member  # noqa: E402, F401
