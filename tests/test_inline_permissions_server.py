"""
Permissions of the inlines applied on the server, on both levels: a POST built by hand cannot delete, add or change
the rows that the page does not let the user touch, and a missing or tampered management form is an error of the form.
"""

import pytest
from django.db.models.signals import post_save
from django.test import RequestFactory
from django.urls import reverse
from django_webix.forms import WebixModelForm, WebixTabularInlineFormSet
from django_webix.forms.formsets_generic import WebixGenericStackedInlineFormSet, WebixGenericTabularInlineFormSet
from django_webix.views import WebixUpdateView
from model_bakery import baker
from tests.app_name.forms import BookForm, ChapterStackedTabularInline, ParagraphTabularInline
from tests.app_name.models import Author, Book, Chapter, InlineModel, MyModel, Paragraph, Ticket
from tests.test_inline_nested import book_data, build_formset, management, post_request


class LockedChapterInline(ChapterStackedTabularInline):
    """Saved chapters cannot be changed nor deleted: their paragraphs are read only"""

    def has_change_permission(self) -> bool:
        """Saved chapters are read only"""
        return False

    def has_delete_permission(self) -> bool:
        """No chapter deleted"""
        return False


class NoAddChapterInline(ChapterStackedTabularInline):
    """Chapters that cannot be added"""

    def has_add_permission(self) -> bool:
        """No chapter added"""
        return False


class KeptParagraphInline(ParagraphTabularInline):
    """Paragraphs that cannot be deleted nor added"""

    def has_add_permission(self) -> bool:
        """No paragraph added"""
        return False

    def has_delete_permission(self) -> bool:
        """No paragraph deleted"""
        return False


class KeptParagraphsChapterInline(ChapterStackedTabularInline):
    """Chapters that can be written, with paragraphs that cannot be deleted nor added"""

    inlines = [KeptParagraphInline]


@pytest.fixture
def chapter(book):
    """A saved chapter with one paragraph"""
    chapter = Chapter.objects.create(book=book, number=1, title="Uno")
    Paragraph.objects.create(chapter=chapter, title="Primo", lines=10)
    return chapter


def saved_data(book, chapter, **extra):
    """POST of the saved chapter with its saved paragraph, unchanged"""
    paragraph = chapter.paragraphs.get()
    data = book_data(
        book.author,
        isbn=book.isbn,
        **management("chapters", 1, 1),
        **{"chapters-0-id": str(chapter.pk), "chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 1, 1),
        **{
            "chapters-0-paragraphs-0-id": str(paragraph.pk),
            "chapters-0-paragraphs-0-title": "Primo",
            "chapters-0-paragraphs-0-lines": "10",
        },
    )
    data.update(extra)
    return data


def save(inline_class, book, data):
    """Validates and saves the chapters formset of the book on the data"""
    formset = build_formset(inline_class, book, data)
    valid = formset.is_valid()
    if valid:
        formset.save()
    return formset, valid


# ########## Rows of the first level ##########


@pytest.mark.django_db
def test_forged_delete_of_a_chapter_without_delete_permission(book, chapter):
    """A DELETE sent without the permission leaves the chapter in place"""
    formset, valid = save(LockedChapterInline, book, saved_data(book, chapter, **{"chapters-0-DELETE": "on"}))

    assert valid
    assert formset.deleted_forms == []
    assert Chapter.objects.filter(pk=chapter.pk).exists()


@pytest.mark.django_db
def test_new_chapter_marked_deleted_without_delete_permission_is_dropped(book, chapter):
    """A new row marked for deletion is only dropped: nothing is deleted and nothing is created"""
    data = saved_data(book, chapter, **{"chapters-TOTAL_FORMS": "2"})
    data.update(
        {
            "chapters-1-number": "2",
            "chapters-1-title": "Due",
            "chapters-1-DELETE": "on",
            **management("chapters-1-paragraphs", 0),
        }
    )
    formset, valid = save(LockedChapterInline, book, data)

    assert valid
    assert list(Chapter.objects.values_list("title", flat=True)) == ["Uno"]


@pytest.mark.django_db
def test_forged_add_of_a_chapter_without_add_permission(book, chapter):
    """Rows beyond the saved ones are neither built nor saved without the permission"""
    data = saved_data(book, chapter, **{"chapters-TOTAL_FORMS": "2"})
    data.update({"chapters-1-number": "2", "chapters-1-title": "Due", **management("chapters-1-paragraphs", 0)})
    formset, valid = save(NoAddChapterInline, book, data)

    assert valid
    assert len(formset.forms) == 1
    assert Chapter.objects.count() == 1


@pytest.mark.django_db
def test_forged_initial_count_without_add_permission(book, chapter):
    """A new row passed off as a saved one is not created"""
    data = saved_data(book, chapter, **{"chapters-TOTAL_FORMS": "2", "chapters-INITIAL_FORMS": "2"})
    data.update({"chapters-1-number": "2", "chapters-1-title": "Due", **management("chapters-1-paragraphs", 0)})
    save(NoAddChapterInline, book, data)

    assert Chapter.objects.count() == 1


@pytest.mark.django_db
def test_forged_change_of_a_chapter_without_change_permission(book, chapter):
    """A saved chapter that cannot be changed keeps its values"""
    formset, valid = save(LockedChapterInline, book, saved_data(book, chapter, **{"chapters-0-title": "Cambiato"}))

    assert valid
    chapter.refresh_from_db()
    assert chapter.title == "Uno"


@pytest.mark.django_db
def test_rows_without_change_permission_are_not_written(book, chapter):
    """A forged change does not save the rows again, not even with their values: no save, no signal"""
    saved = []

    def receiver(sender: type, **kwargs) -> None:
        """Records the model of every row saved"""
        saved.append(sender)

    post_save.connect(receiver, weak=False, dispatch_uid="test_rows_without_change_permission")
    try:
        data = saved_data(book, chapter, **{"chapters-0-title": "Cambiato", "chapters-0-paragraphs-0-title": "Altro"})
        formset, valid = save(LockedChapterInline, book, data)
    finally:
        post_save.disconnect(dispatch_uid="test_rows_without_change_permission")

    assert valid
    assert saved == []


@pytest.mark.django_db
@pytest.mark.parametrize("change", [False, True])
def test_file_cleared_only_with_change_permission(change):
    """The request to clear the file of a saved row is honoured only when the row can be changed"""

    class FileInline(WebixTabularInlineFormSet):
        """Rows with a file"""

        model = InlineModel
        fields = ["inline_field", "filefield"]

        def has_change_permission(self) -> bool:
            """Change as the test asks"""
            return change

    my_model = baker.make(MyModel)
    row = InlineModel.objects.create(my_model=my_model, inline_field="a", filefield="doc.txt")
    data = {
        **management("inlinemodel_set", 1, 1),
        "inlinemodel_set-0-id": str(row.pk),
        "inlinemodel_set-0-inline_field": "a",
        "inlinemodel_set-0-filefield_clean": "1",
    }
    formset = FileInline(MyModel, RequestFactory().post("/", data), my_model, {}, None).construct_formset()

    assert formset.is_valid()
    WebixUpdateView().inline_files_clean(formset)
    row.refresh_from_db()
    assert bool(row.filefield) is not change


@pytest.mark.django_db
def test_chapters_with_every_permission_are_written(book, chapter):
    """With the permissions the same POSTs change, add and delete"""
    data = saved_data(book, chapter, **{"chapters-0-title": "Cambiato", "chapters-TOTAL_FORMS": "2"})
    data.update({"chapters-1-number": "2", "chapters-1-title": "Due", **management("chapters-1-paragraphs", 0)})
    save(ChapterStackedTabularInline, book, data)

    assert sorted(Chapter.objects.values_list("title", flat=True)) == ["Cambiato", "Due"]
    save(ChapterStackedTabularInline, book, saved_data(book, chapter, **{"chapters-0-DELETE": "on"}))
    assert not Chapter.objects.filter(pk=chapter.pk).exists()


# ########## Rows of the second level ##########


@pytest.mark.django_db
def test_forged_delete_of_a_paragraph_of_a_locked_chapter(book, chapter):
    """The paragraphs of a chapter that cannot be changed are read only: a forged DELETE does not delete them"""
    formset, valid = save(
        LockedChapterInline, book, saved_data(book, chapter, **{"chapters-0-paragraphs-0-DELETE": "on"})
    )

    assert valid
    assert Paragraph.objects.filter(chapter=chapter).count() == 1


@pytest.mark.django_db
def test_forged_delete_of_a_paragraph_without_delete_permission(book, chapter):
    """A chapter that can be written, with paragraphs that cannot be deleted"""
    formset, valid = save(
        KeptParagraphsChapterInline, book, saved_data(book, chapter, **{"chapters-0-paragraphs-0-DELETE": "on"})
    )

    assert valid
    assert Paragraph.objects.filter(chapter=chapter).count() == 1


@pytest.mark.django_db
def test_forged_add_of_a_paragraph_to_a_locked_chapter(book, chapter):
    """A paragraph added by hand to a read only chapter is neither validated nor saved"""
    data = saved_data(book, chapter, **{"chapters-0-paragraphs-TOTAL_FORMS": "2"})
    data.update({"chapters-0-paragraphs-1-title": "Nuovo", "chapters-0-paragraphs-1-lines": "3"})
    formset, valid = save(LockedChapterInline, book, data)

    assert valid
    assert len(formset.forms[0].nested[0].forms) == 1
    assert Paragraph.objects.filter(chapter=chapter).count() == 1


@pytest.mark.django_db
def test_forged_add_of_a_paragraph_without_add_permission(book, chapter):
    """The paragraphs that cannot be added stay the saved ones, also in a chapter that can be written"""
    data = saved_data(book, chapter, **{"chapters-0-paragraphs-TOTAL_FORMS": "2"})
    data.update({"chapters-0-paragraphs-1-title": "Nuovo", "chapters-0-paragraphs-1-lines": "3"})
    formset, valid = save(KeptParagraphsChapterInline, book, data)

    assert valid
    assert Paragraph.objects.filter(chapter=chapter).count() == 1


@pytest.mark.django_db
def test_forged_change_of_a_paragraph_of_a_locked_chapter(book, chapter):
    """The paragraph of a read only chapter keeps its values"""
    formset, valid = save(
        LockedChapterInline, book, saved_data(book, chapter, **{"chapters-0-paragraphs-0-title": "Cambiato"})
    )

    assert valid
    assert Paragraph.objects.get().title == "Primo"


# ########## Management form ##########


@pytest.mark.django_db
def test_missing_management_form_is_an_error_of_the_formset(book, chapter):
    """No management form: the formset is invalid with an error that belongs to no row"""
    data = saved_data(book, chapter)
    del data["chapters-TOTAL_FORMS"]
    del data["chapters-INITIAL_FORMS"]
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert not formset.is_valid()
    assert formset.non_form_errors().as_data()[0].code == "missing_management_form"
    assert formset.forms == []


@pytest.mark.django_db
def test_tampered_management_form_is_an_error_of_the_formset(book, chapter):
    """A count that is not a number: the formset is invalid, nothing raised"""
    formset = build_formset(
        ChapterStackedTabularInline, book, saved_data(book, chapter, **{"chapters-TOTAL_FORMS": "x"})
    )

    assert not formset.is_valid()
    assert formset.non_form_errors().as_data()[0].code == "missing_management_form"


@pytest.mark.django_db
def test_missing_nested_management_form_is_an_error_of_the_formset(book, chapter):
    """No management form for the paragraphs: the chapters are invalid, nothing raised"""
    data = saved_data(book, chapter)
    del data["chapters-0-paragraphs-TOTAL_FORMS"]
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert not formset.is_valid()
    assert formset.forms[0].nested[0].non_form_errors().as_data()[0].code == "missing_management_form"


@pytest.mark.django_db
@pytest.mark.parametrize("prefix", ["chapters-0-paragraphs", "chapters"])
def test_missing_management_form_in_the_view(admin_client, book, chapter, prefix):
    """The page comes back with the error, nothing is written"""
    data = saved_data(book, chapter, **{"chapters-0-title": "Cambiato"})
    for key in list(data):
        if key.startswith(f"{prefix}-") and key.endswith("_FORMS"):
            del data[key]
    response = admin_client.post(reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}), data)

    assert response.status_code == 200
    content = response.content.decode()
    # the error of Django, translated: the management fields are named TOTAL_FORMS and INITIAL_FORMS
    assert "ManagementForm" in content
    chapter.refresh_from_db()
    assert chapter.title == "Uno"


@pytest.mark.django_db
def test_forged_delete_in_the_view(book, chapter):
    """The update view keeps the chapter and its paragraph against a forged DELETE"""
    view = WebixUpdateView.as_view(model=Book, form_class=BookForm, inlines=[LockedChapterInline])
    data = saved_data(book, chapter, **{"chapters-0-DELETE": "on", "chapters-0-paragraphs-0-DELETE": "on"})
    response = view(post_request(data), pk=book.pk)

    assert response.status_code in (200, 302)
    assert Paragraph.objects.filter(chapter=chapter).count() == 1


# ########## Generic inlines ##########


class TicketForm(WebixModelForm):
    """Ticket with its author only"""

    class Meta:
        model = Ticket
        fields = ["author"]


class LockedTicketInline(WebixGenericTabularInlineFormSet):
    """Tickets of a book that cannot be added, changed nor deleted"""

    model = Ticket
    form_class = TicketForm

    def has_add_permission(self) -> bool:
        """No ticket added"""
        return False

    def has_change_permission(self) -> bool:
        """No ticket changed"""
        return False

    def has_delete_permission(self) -> bool:
        """No ticket deleted"""
        return False


TICKETS = "app_name-ticket-content_type-object_id"


@pytest.fixture
def ticket(book, author):
    """A ticket of the book"""
    return Ticket.objects.create(content_object=book, author=author)


def build_tickets(inline_class, book, data):
    """Tickets formset of the book, bound to the data"""
    return inline_class(Book, RequestFactory().post("/", data), book, {}, None).construct_formset()


def tickets_data(ticket, **extra):
    """POST of the saved ticket, unchanged"""
    return {
        **management(TICKETS, 1, 1),
        f"{TICKETS}-0-id": str(ticket.pk),
        f"{TICKETS}-0-author": str(ticket.author_id),
        **extra,
    }


@pytest.mark.django_db
def test_generic_forged_delete(book, ticket):
    """A generic row without the delete permission stays"""
    formset = build_tickets(LockedTicketInline, book, tickets_data(ticket, **{f"{TICKETS}-0-DELETE": "on"}))

    assert formset.is_valid()
    formset.save()
    assert Ticket.objects.filter(pk=ticket.pk).exists()


@pytest.mark.django_db
def test_generic_forged_add(book, ticket, author):
    """A generic row added by hand without the permission is not created"""
    data = tickets_data(ticket, **{f"{TICKETS}-TOTAL_FORMS": "2", f"{TICKETS}-1-author": str(author.pk)})
    formset = build_tickets(LockedTicketInline, book, data)

    assert formset.is_valid()
    formset.save()
    assert Ticket.objects.count() == 1


@pytest.mark.django_db
def test_generic_forged_change(book, ticket):
    """A generic row without the change permission keeps its values"""
    other = Author.objects.create(name="Cesare Pavese", birth_year=1908)
    formset = build_tickets(LockedTicketInline, book, tickets_data(ticket, **{f"{TICKETS}-0-author": str(other.pk)}))

    assert formset.is_valid()
    formset.save()
    ticket.refresh_from_db()
    assert ticket.author_id != other.pk


@pytest.mark.django_db
def test_generic_missing_management_form(book, ticket):
    """No management form on a generic inline: an error of the formset"""
    data = tickets_data(ticket)
    del data[f"{TICKETS}-TOTAL_FORMS"]
    formset = build_tickets(LockedTicketInline, book, data)

    assert not formset.is_valid()
    assert formset.non_form_errors().as_data()[0].code == "missing_management_form"


@pytest.mark.django_db
@pytest.mark.parametrize("factory", [WebixGenericTabularInlineFormSet, WebixGenericStackedInlineFormSet])
def test_generic_inline_without_form_class(book, ticket, factory):
    """Without form_class the generic inline builds its rows on WebixModelForm"""

    class PlainTicketInline(factory):
        """Tickets with the default form"""

        model = Ticket
        fields = ["author"]

    formset = PlainTicketInline(Book, RequestFactory().get("/"), book, {}, None).construct_formset()

    assert issubclass(formset.form, WebixModelForm)
    assert formset.forms[0].style == factory.style
