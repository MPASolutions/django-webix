import datetime
import io
import random
import shutil

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand
from django.db import transaction
from django_webix.contrib.commands_manager.models import CommandExecution
from django_webix.contrib.extra_fields.models import ModelField, ModelFieldChoice, ModelFieldValue
from django_webix.contrib.filter.models import WebixFilter
from django_webix.contrib.tutorial.models import TutorialArea, TutorialItem
from library.management.commands.demo_data import GENRES
from library.models import Member
from PIL import Image, ImageDraw, ImageFont

# Invented members: name, city; the address is on the reserved domain .invalid, no mail can reach it
MEMBERS = [
    ("Alba Rinaldi", "Bolzano"),
    ("Bruno Keller", "Merano"),
    ("Chiara Dalla Torre", "Trento"),
    ("Daniel Hofer", "Bolzano"),
    ("Elena Wieser", "Bressanone"),
    ("Fabio Moser", "Trento"),
    ("Greta Pichler", "Merano"),
    ("Hannes Gruber", "Brunico"),
    ("Irene Costa", "Rovereto"),
    ("Jonas Mair", "Bolzano"),
    ("Katia Ferrari", "Trento"),
    ("Lukas Egger", "Bressanone"),
]

# The extra fields of the members: name, label, type, choices
EXTRA_FIELDS = [
    ("card_number", "Card number", "IntegerField", []),
    ("favourite_genre", "Favourite genre", "CharField", GENRES),
    ("newsletter", "Newsletter", "BooleanField", []),
]

# The saved filters: title, description, model, conditions (path with its lookup, value)
FILTERS = [
    ("Long books", "At least 500 pages", "library.book", [{"path": "pages__gte", "val": "500"}]),
    (
        "Cheap and in stock",
        "Up to 15.00 and available",
        "library.book",
        [{"path": "price__lte", "val": "15"}, {"path": "available__exact", "val": "True"}],
    ),
]

# The manuals of the tutorial list: name, description, area, target, pages of the PDF
MANUALS = [
    (
        "Getting started",
        "The library in five minutes: lists, forms and the menu.",
        "Library",
        "iframe",
        ["Getting started", "Open a list from the menu", "Filter, sort and select rows", "Save a form"],
    ),
    (
        "Importing books",
        "Prepare the Excel file, check it, then import it.",
        "Import",
        "iframe",
        ["Importing books", "One book per row", "Check the file first", "Import when every row is valid"],
    ),
    (
        "Writing to the members",
        "Choose the members, write the message, read the outbox.",
        "Members",
        "_blank",
        ["Writing to the members", "Check the recipients", "Mail or online message", "The outbox"],
    ),
]


class Command(BaseCommand):
    """
    python manage.py demo_data_contrib
    """

    help = "Deletes and creates again the sample data of the contrib section (run by demo_data after the books)"

    def handle(self, *args, **options) -> None:
        """Members with extra fields, saved filters, a configured command and the manuals of the tutorial"""
        rnd = random.Random(2024)  # the same data at every run
        with transaction.atomic():
            members = self.create_members(rnd)
            self.stdout.write(f"{len(members)} members with {len(EXTRA_FIELDS)} extra fields")
            self.create_filters()
            self.stdout.write(f"{len(FILTERS)} saved filters")
            self.create_commands()
            self.create_manuals()
            self.stdout.write(f"{len(MANUALS)} manuals")

    def create_filters(self) -> None:
        """Public filters of the user demo, as the query builder saves them"""
        WebixFilter.objects.all().delete()
        user = get_user_model().objects.filter(username="demo").first()
        for title, description, model, qsets in FILTERS:
            WebixFilter.objects.create(
                title=title,
                description=description,
                model=model,
                filter={"operator": "AND", "negate": False, "qsets": qsets},
                insert_user=user,
                visibility="public",
                shared_edit_group=False,
            )

    def create_commands(self) -> None:
        """The report of library_report already configured, as the form of the commands manager saves it"""
        CommandExecution.objects.all().delete()
        CommandExecution.objects.create(
            description="Crime books of at least 300 pages",
            command_name="library_report",
            parameters=[
                {
                    "field_name": "--genre",
                    "data_type": "choice",
                    "options": [{"id": genre, "value": genre} for genre in GENRES],
                    "value": "Crime",
                },
                {"field_name": "--min-pages", "data_type": "string", "value": "300"},
                {"field_name": "--available", "data_type": "bool", "value": 0},
            ],
        )

    def create_members(self, rnd: random.Random) -> list[Member]:
        """The members, the definitions of their extra fields and a value of each field for most of them"""
        Member.objects.all().delete()
        content_type = ContentType.objects.get_for_model(Member)
        ModelFieldValue.objects.filter(content_type=content_type).delete()
        # the definitions keep their pk: the server reads them at startup; the ones added from the admin go away
        ModelField.objects.filter(content_type=content_type).exclude(
            field_name__in=[field_name for field_name, label, field_type, choices in EXTRA_FIELDS]
        ).delete()
        fields = {}
        for field_name, label, field_type, choices in EXTRA_FIELDS:
            field, created = ModelField.objects.update_or_create(
                content_type=content_type, field_name=field_name, defaults={"label": label, "field_type": field_type}
            )
            ModelFieldChoice.objects.filter(model_field=field).exclude(key__in=choices).delete()
            for choice in choices:
                ModelFieldChoice.objects.update_or_create(model_field=field, key=choice, defaults={"value": choice})
            fields[field_name] = field

        members = []
        for i, (name, city) in enumerate(MEMBERS):
            member = Member.objects.create(
                name=name,
                email=f"{name.lower().replace(' ', '.')}@demo.invalid",
                phone=f"+39 333 {rnd.randint(1000000, 9999999)}",
                city=city,
                joined=datetime.date(2018, 1, 1) + datetime.timedelta(days=rnd.randint(0, 2500)),
            )
            values = {"card_number": str(1001 + i), "favourite_genre": rnd.choice(GENRES), "newsletter": "1"}
            if i % 3 == 2:
                values["newsletter"] = "0"
            for field_name, value in values.items():
                if i % 4 == 3 and field_name == "favourite_genre":
                    continue  # a value can be missing
                ModelFieldValue.objects.create(
                    model_field=fields[field_name], content_type=content_type, object_id=member.pk, value=value
                )
            members.append(member)
        return members

    def create_manuals(self) -> None:
        """Three manuals in three areas, each a small PDF written in the media folder"""
        TutorialItem.objects.all().delete()
        TutorialArea.objects.all().delete()
        folder = settings.MEDIA_ROOT / "tutorial"
        if folder.is_dir():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        for name, description, area, target, pages in MANUALS:
            file_name = name.lower().replace(" ", "_") + ".pdf"
            (folder / file_name).write_bytes(self.get_pdf(pages))
            TutorialItem.objects.create(
                name=name,
                description=description,
                url=f"{settings.MEDIA_URL}tutorial/{file_name}",
                tutorial_type="pdf",
                target=target,
                area=TutorialArea.objects.get_or_create(name=area)[0],
            )

    def get_pdf(self, pages: list[str]) -> bytes:
        """A PDF with a title page and one page per line: enough to see the viewer turn the pages"""
        images = []
        for number, text in enumerate(pages):
            image = Image.new("RGB", (595, 842), "#ffffff")
            draw = ImageDraw.Draw(image)
            draw.rectangle([0, 0, 595, 90], fill="#1ca1c1")
            draw.text((40, 30), "django-webix demo", fill="#ffffff", font=ImageFont.load_default(size=26))
            font = ImageFont.load_default(size=40 if number == 0 else 30)
            draw.text((40, 160), text, fill="#2c3e50", font=font)
            for line in range(6):
                draw.rectangle([40, 260 + line * 40, 555 - (line % 3) * 60, 272 + line * 40], fill="#e3e8ee")
            draw.text((40, 790), f"{number + 1} / {len(pages)}", fill="#7a8b99", font=ImageFont.load_default(size=16))
            images.append(image)
        buffer = io.BytesIO()
        images[0].save(buffer, format="PDF", save_all=True, append_images=images[1:])
        return buffer.getvalue()
