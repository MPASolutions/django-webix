"""
Inlines inside the rows of an inline: the chapters of a book, each with its paragraphs.

The paragraphs of a chapter are a formset of their own, with a prefix made of the chapter row and the paragraphs
prefix. They are validated with the chapter, saved after it and follow its permissions.
"""

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.test import RequestFactory
from django.urls import reverse
from django_user_agents.utils import get_user_agent
from django_webix.contrib.admin import ModelWebixAdmin, site
from django_webix.forms import WebixModelForm, WebixStackedInlineFormSet, WebixTabularInlineFormSet
from django_webix.forms.formsets_generic import WebixGenericTabularInlineFormSet
from django_webix.views import WebixCreateView
from tests.app_name.forms import (
    BookForm,
    ChapterStackedStackedInline,
    ChapterStackedTabularInline,
    ChapterTabularStackedInline,
    ChapterTabularTabularInline,
    ParagraphTabularInline,
    ReviewInline,
)
from tests.app_name.models import Author, Book, Chapter, Paragraph, Ticket

COMBINATIONS = {
    "a": ChapterStackedTabularInline,
    "b": ChapterTabularTabularInline,
    "c": ChapterTabularStackedInline,
    "d": ChapterStackedStackedInline,
}


def build_formset(inline_class, instance, data=None):
    """Chapters formset of the book, bound to data when given"""
    if data is None:
        request = RequestFactory().get("/")
    else:
        request = RequestFactory().post("/", data)
    return inline_class(Book, request, instance, {}, None).construct_formset()


def management(prefix, total, initial=0):
    """Management form of a formset"""
    return {f"{prefix}-TOTAL_FORMS": str(total), f"{prefix}-INITIAL_FORMS": str(initial)}


def book_data(author, **data):
    """Book fields plus the given inline data"""
    return {"title": "Il visconte dimezzato", "author": author.pk, "isbn": "", "published_year": "", **data}


@pytest.fixture
def chapter(book):
    """A saved chapter with one paragraph"""
    chapter = Chapter.objects.create(book=book, number=1, title="Uno")
    Paragraph.objects.create(chapter=chapter, title="Primo", lines=10)
    return chapter


# ########## Prefixes ##########


@pytest.mark.django_db
def test_saved_rows_have_composed_prefixes(book, chapter):
    """The paragraphs of a saved chapter are bound to it, with the chapter row in their prefix"""
    formset = build_formset(ChapterStackedTabularInline, book)
    paragraphs = formset.forms[0].nested[0]

    assert formset.prefix == "chapters"
    assert paragraphs.prefix == "chapters-0-paragraphs"
    assert paragraphs.forms[0].prefix == "chapters-0-paragraphs-0"
    assert paragraphs.forms[0].instance == chapter.paragraphs.get()
    assert paragraphs.instance == chapter
    assert paragraphs.model is Paragraph
    assert paragraphs.management_form.prefix == "chapters-0-paragraphs"


@pytest.mark.django_db
def test_extra_rows_have_composed_prefixes(book, chapter):
    """A new chapter has its own empty paragraphs"""
    formset = build_formset(ChapterStackedTabularInline, book)
    extra = formset.forms[1]
    paragraphs = extra.nested[0]

    assert extra.instance.pk is None
    assert paragraphs.prefix == "chapters-1-paragraphs"
    assert paragraphs.initial_form_count() == 0
    assert paragraphs.forms[0].prefix == "chapters-1-paragraphs-0"


@pytest.mark.django_db
def test_empty_form_keeps_the_placeholder_of_the_nested_rows(book, chapter):
    """The page replaces every __prefix__ of a cloned chapter: the paragraphs placeholder must survive"""
    formset = build_formset(ChapterStackedTabularInline, book)
    empty_form = formset.empty_form
    paragraphs = empty_form.nested[0]

    assert formset.empty_placeholder == "__prefix__"
    assert empty_form.prefix == "chapters-__prefix__"
    assert paragraphs.prefix == "chapters-__prefix__-paragraphs"
    assert paragraphs.empty_placeholder == "__nested_prefix__"
    assert "__prefix__" not in paragraphs.empty_placeholder
    assert paragraphs.empty_form.prefix == "chapters-__prefix__-paragraphs-__nested_prefix__"
    assert formset.forms[0].nested[0].empty_form.prefix == "chapters-0-paragraphs-__nested_prefix__"
    # the template reads it more than once
    assert formset.empty_form is empty_form


@pytest.mark.django_db
def test_empty_form_nested_rows_are_not_bound(book, author):
    """The empty chapter has no paragraphs in the POST: a bound formset would miss its management form"""
    data = book_data(author, **management("chapters", 0))
    formset = build_formset(ChapterStackedTabularInline, book, data)

    paragraphs = formset.empty_form.nested[0]
    assert formset.is_bound
    assert not paragraphs.is_bound
    assert paragraphs.management_form.prefix == "chapters-__prefix__-paragraphs"


@pytest.mark.django_db
def test_nested_container_follows_the_row(book, chapter):
    """Every row draws its paragraphs in its own container"""
    formset = build_formset(ChapterStackedTabularInline, book)

    assert formset.forms[0].nested[0].get_container_id() == "chapters-0-paragraphs-group-container"
    assert formset.empty_form.nested[0].get_container_id() == "chapters-__prefix__-paragraphs-group-container"


@pytest.mark.django_db
def test_inline_without_nested_inlines_is_unchanged(book, chapter):
    """An inline without inlines builds no nested formsets"""
    formset = build_formset(ReviewInline, book)

    assert formset.forms[0].nested == []
    assert formset.empty_form.nested == []
    assert formset.nested_inlines == []
    assert formset.nested is False


# ########## Options ##########


@pytest.mark.django_db
def test_accordion_multi_is_resolved(book, chapter):
    """One open panel per level when there are two levels, as many as wanted otherwise"""
    formset = build_formset(ChapterStackedStackedInline, book)

    assert build_formset(ReviewInline, book).accordion_multi is True
    assert formset.accordion_multi is False
    assert formset.forms[0].nested[0].accordion_multi is False
    assert formset.nested_position == "inline"
    assert formset.forms[0].nested[0].nested is True


@pytest.mark.django_db
def test_accordion_multi_declared_is_kept(book, chapter):
    """A declared value wins over the default"""

    class MultiChapterInline(ChapterStackedStackedInline):
        """Chapters with more open panels"""

        accordion_multi = True

    assert build_formset(MultiChapterInline, book).accordion_multi is True


@pytest.mark.django_db
def test_window_position(book, chapter):
    """Paragraphs of tabular chapters in a window"""
    assert build_formset(ChapterTabularTabularInline, book).nested_position == "window"


@pytest.mark.django_db
def test_default_position_follows_the_style(book, chapter):
    """Without nested_position tabular rows open their nested rows in a window, stacked rows inside the panel"""

    class DefaultTabularChapterInline(WebixTabularInlineFormSet):
        """Tabular chapters with paragraphs, no position declared"""

        model = Chapter
        fields = ["number", "title"]
        inlines = [ParagraphTabularInline]

    class DefaultStackedChapterInline(WebixStackedInlineFormSet):
        """Stacked chapters with paragraphs, no position declared"""

        model = Chapter
        fields = ["number", "title"]
        inlines = [ParagraphTabularInline]

    assert DefaultTabularChapterInline.nested_position is None
    assert build_formset(DefaultTabularChapterInline, book).nested_position == "window"
    assert build_formset(DefaultStackedChapterInline, book).nested_position == "inline"


@pytest.mark.django_db
def test_declared_window_position_on_stacked_rows(book, chapter):
    """A declared position wins over the default of the style"""

    class WindowStackedChapterInline(ChapterStackedTabularInline):
        """Stacked chapters with the paragraphs in a window"""

        nested_position = "window"

    assert build_formset(WindowStackedChapterInline, book).nested_position == "window"


@pytest.mark.django_db
def test_third_level_is_refused(book):
    """A nested inline with inlines of its own is a configuration error"""

    class DeepParagraphInline(ParagraphTabularInline):
        """Paragraphs with inlines of their own"""

        inlines = [ParagraphTabularInline]

    class DeepChapterInline(ChapterStackedTabularInline):
        """Chapters whose paragraphs have inlines"""

        inlines = [DeepParagraphInline]

    with pytest.raises(ImproperlyConfigured):
        build_formset(DeepChapterInline, book)


@pytest.mark.django_db
def test_unknown_position_is_refused(book):
    """Only inline and window are positions"""

    class SideChapterInline(ChapterStackedTabularInline):
        """Chapters with a position that does not exist"""

        nested_position = "side"

    with pytest.raises(ImproperlyConfigured):
        build_formset(SideChapterInline, book)


@pytest.mark.django_db
def test_tabular_rows_with_inline_position_are_refused(book):
    """A row has no room for a block"""

    class InlineTabularChapterInline(ChapterTabularTabularInline):
        """Tabular chapters with the paragraphs inside the row"""

        nested_position = "inline"

    with pytest.raises(ImproperlyConfigured):
        build_formset(InlineTabularChapterInline, book)


@pytest.mark.django_db
def test_tabular_rows_without_nested_inlines_keep_the_default_position(book, chapter):
    """Without inlines a tabular inline keeps working with the default position"""

    class PlainChapterInline(WebixTabularInlineFormSet):
        """Tabular chapters without paragraphs"""

        model = Chapter
        fields = ["number", "title"]

    assert build_formset(PlainChapterInline, book).forms[0].nested == []


# ########## Validation ##########


@pytest.mark.django_db
def test_invalid_paragraph_blocks_the_chapter(book, author):
    """A chapter is refused with its paragraphs when one of them is invalid"""
    data = book_data(
        author,
        **management("chapters", 1),
        **{"chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 1),
        **{"chapters-0-paragraphs-0-title": "Senza righe"},
    )
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert not formset.is_valid()
    assert formset.forms[0].is_valid()
    assert "lines" in formset.forms[0].nested[0].forms[0].errors


@pytest.mark.django_db
def test_every_nested_formset_is_validated(book, author):
    """All the errors are shown at once, not only the first"""
    data = book_data(
        author,
        **management("chapters", 2),
        **{"chapters-0-number": "1", "chapters-0-title": "Uno", "chapters-1-number": "2", "chapters-1-title": "Due"},
        **management("chapters-0-paragraphs", 1),
        **{"chapters-0-paragraphs-0-title": "Senza righe"},
        **management("chapters-1-paragraphs", 1),
        **{"chapters-1-paragraphs-0-lines": "3"},
    )
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert not formset.is_valid()
    assert "lines" in formset.forms[0].nested[0].forms[0].errors
    assert "title" in formset.forms[1].nested[0].forms[0].errors


@pytest.mark.django_db
def test_chapter_changed_by_its_paragraphs(book, author):
    """A new chapter with only its paragraphs filled is validated, not dropped with them"""
    data = book_data(
        author,
        **management("chapters", 1),
        **management("chapters-0-paragraphs", 1),
        **{"chapters-0-paragraphs-0-title": "Primo", "chapters-0-paragraphs-0-lines": "4"},
    )
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert formset.forms[0].has_changed()
    assert not formset.is_valid()
    assert "number" in formset.forms[0].errors


@pytest.mark.django_db
def test_chapter_unchanged_with_paragraphs_is_saved(book, author):
    """A chapter left as proposed is saved when its paragraphs are filled"""

    class ProposedChapterInline(ChapterStackedTabularInline):
        """Chapters with a proposed new row"""

        initial = [{"number": 7, "title": "Proposto"}]

    data = book_data(
        author,
        **management("chapters", 1),
        **{"chapters-0-number": "7", "chapters-0-title": "Proposto"},
        **management("chapters-0-paragraphs", 1),
        **{"chapters-0-paragraphs-0-title": "Primo", "chapters-0-paragraphs-0-lines": "4"},
    )
    formset = build_formset(ProposedChapterInline, book, data)

    assert formset.forms[0].has_changed()
    assert formset.is_valid()
    formset.save()
    chapter = book.chapters.get(number=7)
    assert list(chapter.paragraphs.values_list("title", "lines")) == [("Primo", 4)]


@pytest.mark.django_db
@pytest.mark.parametrize("combination", ["a", "b"])
def test_new_chapter_with_only_a_trashed_new_paragraph_is_ignored(book, author, combination):
    """A new empty chapter whose only paragraph was added and trashed is not changed: no error, nothing saved"""
    data = book_data(
        author,
        **management("chapters", 1),
        **management("chapters-0-paragraphs", 1),
        **{
            "chapters-0-paragraphs-0-title": "Scritto e cestinato",
            "chapters-0-paragraphs-0-lines": "3",
            "chapters-0-paragraphs-0-DELETE": "on",
        },
    )
    formset = build_formset(COMBINATIONS[combination], book, data)

    assert not formset.forms[0].has_changed()
    assert formset.is_valid(), formset.errors
    formset.save()
    assert not book.chapters.exists()


@pytest.mark.django_db
def test_saved_chapter_with_a_trashed_saved_paragraph_is_changed(book, chapter):
    """Trashing a saved paragraph changes its chapter: the deletion is saved"""
    paragraph = chapter.paragraphs.get()
    data = book_data(
        book.author,
        **management("chapters", 1, 1),
        **{"chapters-0-id": str(chapter.pk), "chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 1, 1),
        **{
            "chapters-0-paragraphs-0-id": str(paragraph.pk),
            "chapters-0-paragraphs-0-title": paragraph.title,
            "chapters-0-paragraphs-0-lines": str(paragraph.lines),
            "chapters-0-paragraphs-0-DELETE": "on",
        },
    )
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert formset.forms[0].has_changed()
    assert formset.is_valid(), formset.errors
    formset.save()
    assert not chapter.paragraphs.exists()


@pytest.mark.django_db
def test_deleted_chapter_ignores_its_paragraphs(book, chapter):
    """The paragraphs of a deleted chapter are neither validated nor saved: the cascade removes them"""
    paragraph = chapter.paragraphs.get()
    data = book_data(
        book.author,
        **management("chapters", 1, 1),
        **{
            "chapters-0-id": str(chapter.pk),
            "chapters-0-number": "1",
            "chapters-0-title": "Uno",
            "chapters-0-DELETE": "on",
        },
        **management("chapters-0-paragraphs", 2, 1),
        **{
            "chapters-0-paragraphs-0-id": str(paragraph.pk),
            "chapters-0-paragraphs-0-title": "",
            "chapters-0-paragraphs-1-title": "Senza righe",
        },
    )
    formset = build_formset(ChapterStackedTabularInline, book, data)

    assert formset.is_valid()
    formset.save()
    assert not Chapter.objects.filter(pk=chapter.pk).exists()
    assert not Paragraph.objects.exists()


@pytest.mark.django_db
def test_paragraphs_read_the_data_of_the_chapters(book, author):
    """Data kept elsewhere than in the request (a wizard keeps it in the session) reaches the paragraphs too"""
    data = book_data(
        author,
        **management("chapters", 1),
        **{"chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 1),
        **{"chapters-0-paragraphs-0-title": "Primo", "chapters-0-paragraphs-0-lines": "4"},
    )
    inline = ChapterStackedTabularInline(Book, RequestFactory().get("/"), book, {}, None)
    formset = inline.get_formset()(**inline.get_formset_kwargs(), data=data)

    assert formset.forms[0].nested[0].data is formset.data
    assert formset.is_valid()
    formset.save()
    assert book.chapters.get().paragraphs.get().title == "Primo"


# ########## Saving through the views ##########


def chapter_with_paragraphs_data(author):
    """A new book with one chapter and two paragraphs"""
    return book_data(
        author,
        **management("chapters", 1),
        **{"chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 3),
        **{
            "chapters-0-paragraphs-0-title": "Primo",
            "chapters-0-paragraphs-0-lines": "10",
            "chapters-0-paragraphs-1-title": "Secondo",
            "chapters-0-paragraphs-1-lines": "20",
        },
    )


@pytest.mark.django_db
@pytest.mark.parametrize("combination", COMBINATIONS)
def test_create_saves_the_paragraphs(admin_client, author, combination):
    """Every combination of shapes and positions saves the paragraphs of a new chapter"""
    response = admin_client.post(
        reverse(f"app_name:book.nested_{combination}_create"), chapter_with_paragraphs_data(author)
    )

    assert response.status_code in (200, 302)
    chapter = Chapter.objects.get(book__title="Il visconte dimezzato")
    assert list(chapter.paragraphs.order_by("lines").values_list("title", "lines")) == [
        ("Primo", 10),
        ("Secondo", 20),
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("combination", COMBINATIONS)
def test_pages_are_drawn(admin_client, book, chapter, combination):
    """The pages render with the paragraphs, also when sent back with errors"""
    create = admin_client.get(reverse(f"app_name:book.nested_{combination}_create"))
    update = admin_client.get(reverse(f"app_name:book.nested_{combination}_update", kwargs={"pk": book.pk}))
    data = chapter_with_paragraphs_data(book.author)
    data["chapters-0-paragraphs-0-lines"] = ""
    invalid = admin_client.post(reverse(f"app_name:book.nested_{combination}_create"), data)

    assert create.status_code == 200
    assert update.status_code == 200
    assert invalid.status_code == 200


@pytest.mark.django_db
def test_update_changes_and_adds_paragraphs(admin_client, book, chapter):
    """An existing paragraph is changed and a new one added to the same chapter"""
    paragraph = chapter.paragraphs.get()
    data = book_data(
        book.author,
        isbn=book.isbn,
        **management("chapters", 1, 1),
        **{"chapters-0-id": str(chapter.pk), "chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 2, 1),
        **{
            "chapters-0-paragraphs-0-id": str(paragraph.pk),
            "chapters-0-paragraphs-0-title": "Primo rivisto",
            "chapters-0-paragraphs-0-lines": "11",
            "chapters-0-paragraphs-1-title": "Nuovo",
            "chapters-0-paragraphs-1-lines": "5",
        },
    )
    response = admin_client.post(reverse("app_name:book.nested_a_update", kwargs={"pk": book.pk}), data)

    assert response.status_code in (200, 302)
    paragraph.refresh_from_db()
    assert (paragraph.title, paragraph.lines) == ("Primo rivisto", 11)
    assert list(chapter.paragraphs.order_by("lines").values_list("title", flat=True)) == ["Nuovo", "Primo rivisto"]


@pytest.mark.django_db
def test_update_deletes_a_paragraph(admin_client, book, chapter):
    """A paragraph marked for deletion is deleted, its chapter stays"""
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
            "chapters-0-paragraphs-0-DELETE": "on",
        },
    )
    admin_client.post(reverse("app_name:book.nested_b_update", kwargs={"pk": book.pk}), data)

    assert Chapter.objects.filter(pk=chapter.pk).exists()
    assert not Paragraph.objects.exists()


@pytest.mark.django_db
def test_paragraph_errors_in_the_response(admin_client, author):
    """The server errors of a paragraph reach the page with the name of the field"""
    data = chapter_with_paragraphs_data(author)
    data["chapters-0-paragraphs-1-lines"] = ""
    response = admin_client.post(reverse("app_name:book.nested_a_create"), data)
    content = response.content.decode()

    assert response.status_code == 200
    assert not Book.objects.exists()
    assert '"name":"chapters-0-paragraphs-1-lines"' in content


@pytest.mark.django_db
def test_paragraphs_formset_errors_in_the_response(admin_client, author):
    """Errors of the paragraphs formset itself, not of a row"""

    class FewParagraphsInline(ParagraphTabularInline):
        """At most one paragraph per chapter"""

        factory_kwargs = {"max_num": 1, "validate_max": True}

    class FewParagraphsChapterInline(ChapterStackedTabularInline):
        """Chapters with at most one paragraph each"""

        inlines = [FewParagraphsInline]

    view = WebixCreateView.as_view(model=Book, form_class=BookForm, inlines=[FewParagraphsChapterInline])
    request = post_request(chapter_with_paragraphs_data(author))
    response = view(request)
    response.render()
    content = response.content.decode()

    assert not Book.objects.exists()
    # the only error that belongs to no field: too many paragraphs
    assert 'errors.push({"label":null, "error":' in content


def post_request(data):
    """POST of a superuser built by hand"""
    request = RequestFactory().post("/", data)
    request.user = User.objects.create_superuser(username="nested", password="x", email="n@b.it")
    request.user_agent = get_user_agent(request)
    return request


# ########## Permissions ##########


@pytest.mark.django_db
def test_chapter_without_change_permission_locks_its_paragraphs(book, chapter):
    """A saved chapter that cannot be changed has read only paragraphs: no Add, no delete, no extra row"""

    class LockedChapterInline(ChapterStackedTabularInline):
        """Chapters that cannot be changed"""

        def has_change_permission(self) -> bool:
            """Saved chapters are read only"""
            return False

    formset = build_formset(LockedChapterInline, book)
    saved = formset.forms[0].nested[0]
    new = formset.forms[1].nested[0]

    assert saved.has_add_permission is False
    assert saved.has_change_permission is False
    assert saved.has_delete_permission is False
    assert saved.extra == 0
    assert len(saved.forms) == 1
    # a new chapter can be written with its paragraphs
    assert new.has_add_permission is True
    assert new.has_change_permission is True
    assert len(new.forms) == 3


@pytest.mark.django_db
def test_read_only_chapters_lock_every_paragraph(book, chapter):
    """Chapters read only, as in a wizard step that cannot be sent: every paragraph is read only"""

    class ReadOnlyChapterInline(ChapterStackedTabularInline):
        """Chapters read only"""

        def has_add_permission(self) -> bool:
            """No chapter added"""
            return False

        def has_change_permission(self) -> bool:
            """No chapter changed"""
            return False

        def has_delete_permission(self) -> bool:
            """No chapter deleted"""
            return False

    formset = build_formset(ReadOnlyChapterInline, book)

    assert len(formset.forms) == 1
    assert formset.forms[0].nested[0].has_change_permission is False
    assert formset.empty_form.nested[0].has_add_permission is False


@pytest.mark.django_db
def test_new_chapter_without_add_permission_locks_its_paragraphs(book, chapter):
    """Only the empty form is a new chapter when Add is not allowed"""

    class NoAddChapterInline(ChapterStackedTabularInline):
        """Chapters that cannot be added"""

        def has_add_permission(self) -> bool:
            """No chapter added"""
            return False

    formset = build_formset(NoAddChapterInline, book)

    assert formset.forms[0].nested[0].has_add_permission is True
    assert formset.empty_form.nested[0].has_add_permission is False


# ########## Client rules ##########


@pytest.mark.django_db
def test_rules_of_the_paragraphs(book, chapter):
    """The client rules of the paragraphs, for the saved rows and for the rows added on the page"""
    formset = build_formset(ChapterStackedTabularInline, book)

    rules = formset.get_rules()
    template = formset.get_rules_template()

    assert "chapters-0-title" in rules
    assert "chapters-0-paragraphs-0-title" in rules
    assert "chapters-0-paragraphs-0-lines" in rules
    assert "chapters-__prefix__-title" in template
    assert "chapters-__prefix__-paragraphs-__prefix__-title" in template
    assert "chapters-__prefix__-paragraphs-__prefix__-lines" in template
    assert "chapters-__prefix__-paragraphs-__prefix__-chapter" not in template


# ########## Generic inlines ##########


class TicketForm(WebixModelForm):
    """Ticket with its author only"""

    class Meta:
        model = Ticket
        fields = ["author"]


class TicketInline(WebixGenericTabularInlineFormSet):
    """Tickets of a chapter"""

    model = Ticket
    form_class = TicketForm


class ChapterTicketsInline(WebixStackedInlineFormSet):
    """Chapters with their tickets"""

    model = Chapter
    fields = ["number", "title"]
    inlines = [TicketInline]


@pytest.mark.django_db
def test_generic_nested_inline_is_saved(book, author):
    """A generic inline can be nested: its rows are saved on the chapter"""
    data = book_data(
        author,
        **management("chapters", 1),
        **{"chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-app_name-ticket-content_type-object_id", 1),
        **{"chapters-0-app_name-ticket-content_type-object_id-0-author": str(author.pk)},
    )
    formset = build_formset(ChapterTicketsInline, book, data)
    tickets = formset.forms[0].nested[0]

    assert tickets.empty_placeholder == "__nested_prefix__"
    assert tickets.empty_form.prefix == "chapters-0-app_name-ticket-content_type-object_id-__nested_prefix__"
    assert formset.is_valid()
    formset.save()
    assert Ticket.objects.get().content_object == book.chapters.get()


@pytest.mark.django_db
def test_generic_inline_with_its_own_rows(author):
    """A generic inline can hold inlines too: tabular, it puts them in a window like the others"""

    class TicketChaptersInline(WebixGenericTabularInlineFormSet):
        """Tickets with paragraphs, no position declared"""

        model = Ticket
        form_class = TicketForm
        inlines = [ParagraphTabularInline]

    class InlineTicketChaptersInline(TicketChaptersInline):
        """Tickets with paragraphs inside the row"""

        nested_position = "inline"

    request = RequestFactory().get("/")
    assert TicketChaptersInline(Author, request, author, {}, None).get_nested_position() == "window"
    with pytest.raises(ImproperlyConfigured):
        InlineTicketChaptersInline(Author, request, author, {}, None).construct_formset()


# ########## Admin ##########


class BookNestedAdmin(ModelWebixAdmin):
    """Admin of the book with chapters and paragraphs, not registered on the site"""

    form = BookForm
    inlines = [ChapterStackedTabularInline]

    def get_success_url(self, view, next_step=None):
        """No url of the admin is mounted"""
        return "/"


@pytest.mark.django_db
def test_admin_create_saves_the_paragraphs(author):
    """The admin create view saves the paragraphs of its inline"""
    admin = BookNestedAdmin(Book, site)
    request = post_request(chapter_with_paragraphs_data(author))

    response = admin.get_add_view().as_view()(request)

    assert response.status_code in (200, 302)
    chapter = Chapter.objects.get()
    assert chapter.paragraphs.count() == 2


@pytest.mark.django_db
def test_admin_update_saves_the_paragraphs(book, chapter):
    """The admin update view saves the paragraphs of its inline"""
    admin = BookNestedAdmin(Book, site)
    paragraph = chapter.paragraphs.get()
    data = book_data(
        book.author,
        isbn=book.isbn,
        **management("chapters", 1, 1),
        **{"chapters-0-id": str(chapter.pk), "chapters-0-number": "1", "chapters-0-title": "Uno"},
        **management("chapters-0-paragraphs", 1, 1),
        **{
            "chapters-0-paragraphs-0-id": str(paragraph.pk),
            "chapters-0-paragraphs-0-title": "Cambiato",
            "chapters-0-paragraphs-0-lines": "10",
        },
    )
    request = post_request(data)

    response = admin.get_change_view().as_view()(request, pk=book.pk)

    assert response.status_code in (200, 302)
    paragraph.refresh_from_db()
    assert paragraph.title == "Cambiato"
