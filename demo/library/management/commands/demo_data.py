import datetime
import io
import random
import shutil
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from library.models import Author, Book, Chapter, Genre, Paragraph, Review
from PIL import Image, ImageDraw, ImageFont

GENRES = ["Adventure", "Crime", "Essay", "Fantasy", "History", "Mystery", "Poetry", "Science fiction", "Travel"]

# Invented authors: name, birth year, country, biography
AUTHORS = [
    (
        "Ilse Marrow",
        1961,
        "Norway",
        "Grew up on a fishing island and writes about the people who stay when the boats leave.",
    ),
    ("Tobias Fenwright", 1974, "England", "A former cartographer who turned the maps he drew into crime novels."),
    (
        "Odile Carrasco",
        1958,
        "Spain",
        "Poet and translator, she spent twenty years teaching literature in mountain schools.",
    ),
    ("Ruben Halloway", 1983, "Ireland", "Writes adventure stories set on rivers he has paddled himself."),
    ("Mira Ostend", 1990, "Netherlands", "Her science fiction imagines small towns two centuries from now."),
    ("Anselm Grieve", 1949, "Germany", "Historian of trade routes and of the markets that grew along them."),
    ("Lucia Ferrandi", 1968, "Italy", "Writes mysteries in which the detective is always the village librarian."),
    ("Henrik Solvay", 1977, "Sweden", "Travel writer who crossed three continents on regional trains."),
    ("Agathe Moreau-Lind", 1985, "France", "Essayist on food, seasons and the work of the countryside."),
    ("Caspar Wilde", 1952, "Austria", "Fantasy author known for long sagas told by minor characters."),
    ("Noor Elsayad", 1988, "Egypt", "Her novels follow families across the generations of one old house."),
    ("Pavel Drozdin", 1965, "Czech Republic", "Engineer by training, he writes precise and quiet detective stories."),
    ("Selma Quist", 1993, "Denmark", "Debuted with poems about the sea and moved on to short travel essays."),
    ("Dario Montesel", 1971, "Portugal", "Writes about sailors, harbours and the archives of shipping companies."),
    ("Wren Ashcombe", 1980, "Scotland", "Fantasy and folklore, with landscapes taken from the northern glens."),
    (
        "Yara Lindqvist",
        1996,
        "Finland",
        "Science fiction about forests, weather stations and the people who keep them.",
    ),
]

TITLE_FIRST = [
    "The Salt",
    "Winter",
    "The Last",
    "Silent",
    "The Glass",
    "Northern",
    "The Copper",
    "Hidden",
    "The Paper",
    "Distant",
    "The Iron",
    "Quiet",
    "The Amber",
    "Burning",
    "The Lantern",
    "Hollow",
]
TITLE_SECOND = ["Road", "Orchard", "Harbour", "Archive", "Lighthouse", "Garden", "River", "Station", "Atlas"]

CHAPTER_TITLES = [
    "Arrival",
    "The letter",
    "First snow",
    "A map of the valley",
    "Night train",
    "The old house",
    "Market day",
    "The storm",
    "Return to the harbour",
    "An unexpected guest",
    "The archive",
    "Crossing the bridge",
    "The lighthouse keeper",
    "A quiet morning",
    "Secrets in the attic",
    "The long walk",
    "Lanterns",
    "The second letter",
    "Under the ice",
    "The festival",
    "Departures",
    "The missing page",
    "Back home",
    "Epilogue",
]

PARAGRAPH_TITLES = ["Opening", "The scene", "A turn", "Dialogue", "Closing", "Interlude"]

REVIEWERS = ["A. Berg", "C. Duval", "F. Hale", "G. Moretti", "J. Okafor", "L. Novak", "M. Sato", "R. Kowal", "T. Ruiz"]
COMMENTS = [
    "A slow start, then impossible to put down.",
    "Beautiful language, the second half drags a little.",
    "The best book I read this year.",
    "Good characters, the ending felt rushed.",
    "Atmospheric and precise, I want to visit every place in it.",
    "Not my genre, but well written.",
]

SUMMARIES = [
    "the story changes pace and a new voice takes over.",
    "a journey begins, with more questions than luggage.",
    "an old friend comes back with news nobody expected.",
    "the weather turns and everybody stays indoors.",
    "a discovery in the archive changes the plan.",
]

COVER_COLORS = ["#1ca1c1", "#27ae60", "#8e44ad", "#d35400", "#2c3e50", "#c0392b", "#16a085", "#7f8c8d", "#b7950b"]


class Command(BaseCommand):
    """
    python manage.py demo_data
    """

    help = "Deletes and creates again the sample data of the demo, and the user demo/demo"

    def handle(self, *args, **options) -> None:
        """Everything in one transaction: a failure leaves the previous data"""
        rnd = random.Random(2024)  # the same data at every run
        covers = settings.MEDIA_ROOT / "covers"
        if covers.is_dir():
            shutil.rmtree(covers)

        with transaction.atomic():
            for model in (Paragraph, Chapter, Review, Book, Author, Genre):
                model.objects.all().delete()
            genres = [Genre.objects.create(name=name) for name in GENRES]
            authors = []
            for name, birth_year, country, bio in AUTHORS:
                authors.append(Author.objects.create(name=name, birth_year=birth_year, country=country, bio=bio))
            self.stdout.write(f"{len(genres)} genres, {len(authors)} authors")

            books = self.create_books(rnd, authors, genres)
            self.stdout.write(f"{len(books)} books")

            chapters = 0
            paragraphs = 0
            reviews = 0
            for i, book in enumerate(books):
                # the first book is the one the inline examples open: many chapters, all with a summary
                count = 12 if i == 0 else rnd.randint(4, 10)
                for number, title in enumerate(rnd.sample(CHAPTER_TITLES, count), start=1):
                    chapter = Chapter.objects.create(
                        book=book,
                        number=number,
                        title=title,
                        position=number,
                        summary=self.get_summary(rnd, title) if i == 0 or rnd.random() < 0.4 else "",
                    )
                    chapters += 1
                    if i < 5:
                        for paragraph_title in rnd.sample(PARAGRAPH_TITLES, rnd.randint(2, 4)):
                            Paragraph.objects.create(chapter=chapter, title=paragraph_title, lines=rnd.randint(8, 60))
                            paragraphs += 1
                for reviewer in rnd.sample(REVIEWERS, 4 if i == 0 else rnd.randint(0, 3)):
                    Review.objects.create(
                        book=book,
                        reviewer=reviewer,
                        rating=rnd.randint(2, 5),
                        date=datetime.date(2024, 1, 1) + datetime.timedelta(days=rnd.randint(0, 600)),
                        comment=rnd.choice(COMMENTS),
                    )
                    reviews += 1
            self.stdout.write(f"{chapters} chapters, {paragraphs} paragraphs, {reviews} reviews")

            user, created = get_user_model().objects.get_or_create(username="demo")
            user.is_staff = True
            user.is_superuser = True
            user.set_password("demo")
            user.email = "demo@demo.invalid"  # the password reset of the contrib section writes here
            user.save()

            # members, saved filters, manuals and commands of the contrib section
            call_command("demo_data_contrib", stdout=self.stdout)

        self.stdout.write(self.style.SUCCESS("Sample data ready. Log in as demo / demo"))

    def create_books(self, rnd: random.Random, authors: list[Author], genres: list[Genre]) -> list[Book]:
        """Fifty books with different authors, dates, prices and a cover on two out of three"""
        titles = [f"{first} {second}" for first in TITLE_FIRST for second in TITLE_SECOND]
        books = []
        for i, title in enumerate(rnd.sample(titles, 50)):
            book = Book.objects.create(
                title=title,
                author=authors[i % len(authors)] if i < len(authors) else rnd.choice(authors),
                isbn=self.get_isbn(978_00_0000_000 + i * 7919),
                published=datetime.date(1985, 1, 1) + datetime.timedelta(days=rnd.randint(0, 14000)),
                pages=rnd.randint(120, 640),
                price=Decimal(rnd.randint(900, 3200)) / 100,
                available=rnd.random() < 0.8,
                description=f"{title} is a story of places and of the people who keep them. "
                "Written with a patient eye for detail, it moves between memory and the present day.",
            )
            book.genres.set(rnd.sample(genres, rnd.randint(1, 3)))
            if i % 3 != 2:
                book.cover.save(f"cover_{book.pk}.png", ContentFile(self.get_cover(title, COVER_COLORS[i % 9])))
            books.append(book)
        return books

    def get_isbn(self, first_twelve: int) -> str:
        """An ISBN-13 with its check digit"""
        digits = f"{first_twelve:012d}"[-12:]
        total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits))
        return digits + str((10 - total % 10) % 10)

    def get_summary(self, rnd: random.Random, title: str) -> str:
        """A short summary that names the chapter"""
        return f"{title}: {rnd.choice(SUMMARIES)}"

    def get_cover(self, title: str, color: str) -> bytes:
        """A plain cover: a coloured page with the title written on it"""
        image = Image.new("RGB", (300, 450), color)
        draw = ImageDraw.Draw(image)
        draw.rectangle([18, 18, 281, 431], outline="#ffffff", width=3)
        font = ImageFont.load_default(size=30)
        y = 150
        for word in title.split():
            width = draw.textlength(word, font=font)
            draw.text(((300 - width) / 2, y), word, fill="#ffffff", font=font)
            y += 42
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
