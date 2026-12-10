from argparse import ArgumentParser

from django.core.management.base import BaseCommand
from django.db.models import Avg, Count, Sum
from library.management.commands.demo_data import GENRES
from library.models import Book


class Command(BaseCommand):
    """
    python manage.py library_report --genre Crime --min-pages 300 --available
    """

    help = "Books, pages and average price of every author, for the books that match the options"

    def add_arguments(self, parser: ArgumentParser) -> None:
        """The commands manager builds its form from these: a choice, a number and a flag"""
        parser.add_argument("--genre", choices=GENRES, help="Only the books of this genre")
        parser.add_argument("--min-pages", type=int, default=0, help="Only the books with at least these pages")
        parser.add_argument("--available", action="store_true", help="Only the books in stock")

    def handle(self, *args, **options) -> None:
        """One line per author, then the totals"""
        books = Book.objects.filter(pages__gte=options["min_pages"])
        if options["genre"]:
            books = books.filter(genres__name=options["genre"])
        if options["available"]:
            books = books.filter(available=True)

        rows = books.values("author__name").annotate(books=Count("id"), pages=Sum("pages"), price=Avg("price"))
        # sentences, not columns: the output tab of the commands manager is not monospaced
        for row in rows.order_by("-books", "author__name"):
            self.stdout.write(
                f"{row['author__name']}: {row['books']} books, {row['pages']} pages, "
                f"average price {row['price']:.2f}"
            )
        self.stdout.write(f"Total: {books.count()} books of {rows.count()} authors")
