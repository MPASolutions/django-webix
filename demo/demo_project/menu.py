"""The examples of the demo: one list that builds the side menu, the home page and the Code window.

To add an example append a MenuEntry to ENTRIES, in the position it takes inside its section:

    MenuEntry("wizard", _("Book wizard"), "library.book.wizard_create",
              _("A book filled in three steps."), _("Fill the title, then press Next."),
              ["library/examples/wizard_book.py"]),

A section shows up as soon as it has an entry. The files are paths inside the demo folder: they are the only files
the Code window reads.
"""

from django.db.models import Model
from django.urls import reverse
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from library.models import Book


class Section:
    """A group of the side menu and a card of the home page"""

    def __init__(self, key: str, title: Promise, icon: str, description: Promise) -> None:
        """Key used by the entries, title and Font Awesome icon of the menu, one line for the home page"""
        self.key = key
        self.title = title
        self.icon = icon
        self.description = description


class MenuEntry:
    """One example: the page it opens, what it shows and the source files behind it"""

    def __init__(
        self,
        section: str,
        title: Promise,
        url: str,
        description: Promise,
        hint: Promise,
        files: list[str],
        sample: type[Model] | None = None,
    ) -> None:
        """The arguments in the order a new entry is written, see the docstring of the module"""
        self.section = section
        self.title = title
        self.url = url  # url name, also the key of the entry
        self.description = description  # one line: what the page shows
        self.hint = hint  # one line: what to try on the page
        self.files = files
        self.sample = sample  # a url with <pk> opens the first object of this model

    @property
    def key(self) -> str:
        """The url name identifies the entry: the Code window receives it"""
        return self.url

    def get_url(self) -> str | None:
        """Address of the page, None when the url needs an object and there is none"""
        if self.sample is None:
            return reverse(self.url)
        obj = self.sample._default_manager.order_by("pk").first()
        if obj is None:
            return None
        return reverse(self.url, kwargs={"pk": obj.pk})


# Sections in the order of the menu: a new section goes here, it shows up with its first entry
SECTIONS = [
    Section(
        "generic",
        _("Generic views"),
        "fas fa-table",
        _("List, create, update, delete and detail views of a model, each one a class with a few attributes."),
    ),
    Section(
        "inline",
        _("Inlines"),
        "fas fa-layer-group",
        _("The related rows of an object edited in the same form, as a table or as panels."),
    ),
    Section(
        "nested",
        _("Nested inlines"),
        "fas fa-sitemap",
        _("Inlines inside the rows of an inline: two levels of related rows in one form."),
    ),
    Section(
        "admin",
        _("Admin"),
        "fas fa-cogs",
        _("Every page of a model from one registration: list, filters, actions and forms with inlines."),
    ),
    Section(
        "wizard",
        _("Wizard"),
        "fas fa-shoe-prints",
        _("A record filled in several steps, saved at every step or at the end."),
    ),
    Section(
        "contrib",
        _("Contrib"),
        "fas fa-puzzle-piece",
        _("The optional applications of the package."),
    ),
]

ENTRIES = [
    MenuEntry(
        "generic",
        _("List"),
        "library.book.list",
        _("Filters in the column headers, sort and paging on the server, a total in the footer."),
        _("Type in a filter, pick an author, select some rows and open Actions."),
        ["library/examples/list_books.py"],
    ),
    MenuEntry(
        "generic",
        _("Create and update"),
        "library.book.create",
        _("A model form with sections and columns, written in get_fieldsets."),
        _("Press Save on the empty form: the required fields turn red."),
        ["library/examples/form_books.py", "library/models.py"],
    ),
    MenuEntry(
        "generic",
        _("Delete"),
        "library.book.delete",
        _("The confirmation page lists what goes away with the object."),
        _("Look at the chapters and reviews listed: they are deleted with the book."),
        ["library/examples/form_books.py"],
        sample=Book,
    ),
    MenuEntry(
        "generic",
        _("Detail"),
        "library.book.detail",
        _("A read only page drawn by a template of the project."),
        _("Open Code: book_detail.js extends django_webix/generic/detail.js."),
        ["library/examples/detail_book.py", "library/templates/library/book_detail.js"],
        sample=Book,
    ),
    MenuEntry(
        "inline",
        _("Tabular, drag to sort"),
        "library.book.inline_tabular",
        _("Chapters as rows of a table; sortable_field keeps their order."),
        _("Drag a row by its handle, then save: the position of every chapter is rewritten."),
        ["library/examples/inline_tabular.py", "library/forms.py"],
        sample=Book,
    ),
    MenuEntry(
        "inline",
        _("Stacked"),
        "library.book.inline_stacked",
        _("Reviews as panels, each with the whole form of the review."),
        _("Add a review, collapse a panel, delete one with its checkbox and save."),
        ["library/examples/inline_stacked.py", "library/forms.py"],
        sample=Book,
    ),
    MenuEntry(
        "inline",
        _("Row panel and pages"),
        "library.book.inline_panel",
        _("panel_fields puts the summary in a panel; rows_per_page shows five rows at a time."),
        _("Open a summary with the button at the end of a row, then turn the page."),
        ["library/examples/inline_panel.py", "library/forms.py"],
        sample=Book,
    ),
    MenuEntry(
        "nested",
        _("Panels with a table"),
        "library.book.nested_stacked_tabular",
        _("Chapters as panels: the panel of a chapter holds the table of its paragraphs."),
        _("Open a chapter, add a paragraph to its table and save."),
        ["library/examples/nested_stacked_tabular.py", "library/examples/nested_rows.py"],
        sample=Book,
    ),
    MenuEntry(
        "nested",
        _("Table with a window"),
        "library.book.nested_tabular_tabular",
        _("Chapters as rows: the button of a row opens the table of its paragraphs in a window."),
        _("Press 3 Paragraphs on a row, change a title, close the window and save."),
        ["library/examples/nested_tabular_tabular.py", "library/examples/nested_rows.py"],
        sample=Book,
    ),
    MenuEntry(
        "nested",
        _("Table with panels in a window"),
        "library.book.nested_tabular_stacked",
        _("Chapters as rows: the window of a row shows its paragraphs as panels."),
        _("Press 3 Paragraphs on a row and add one: its panel opens, the others close."),
        ["library/examples/nested_tabular_stacked.py", "library/examples/nested_rows.py"],
        sample=Book,
    ),
    MenuEntry(
        "nested",
        _("Panels in panels"),
        "library.book.nested_stacked_stacked",
        _("The paragraphs as smaller panels inside the panel of their chapter, one panel open per level."),
        _("Open a chapter, then a paragraph: the closed headers count the paragraphs."),
        ["library/examples/nested_stacked_stacked.py", "library/examples/nested_rows.py"],
        sample=Book,
    ),
    MenuEntry(
        "nested",
        _("In the admin"),
        "dwadmin:library.book.list.nested",
        _("Book registered a second time with a prefix: its form has the chapters with their paragraphs."),
        _("Open a book, then press 3 Paragraphs on a chapter."),
        [
            "library/examples/nested_admin.py",
            "library/examples/nested_tabular_tabular.py",
            "library/examples/nested_rows.py",
        ],
    ),
    MenuEntry(
        "admin",
        _("Books"),
        "dwadmin:library.book.list",
        _("The books registered in the admin: the list and the form come from the attributes."),
        _("Filter by author, open a book: chapters and reviews are inlines of its form."),
        ["library/examples/admin_books.py", "library/dwadmin.py"],
    ),
    MenuEntry(
        "admin",
        _("Authors"),
        "dwadmin:library.author.list",
        _("A column computed by the queryset of the admin, a form written from the model fields."),
        _("Sort by number of books, or filter it with >3."),
        ["library/examples/admin_authors.py"],
    ),
    MenuEntry(
        "wizard",
        _("Save at the end"),
        "library.book.wizard_create",
        _("A book in five steps: two on the book, its chapters, a review of another model, a summary."),
        _("Press Next on the empty Book, then fill it and go on; on Review try No review."),
        ["library/examples/wizard_book.py"],
    ),
    MenuEntry(
        "wizard",
        _("Save at every step"),
        "library.book.wizard_each_create",
        _("The same steps, but every Next writes its step: the book exists after the first one."),
        _("Fill Book, press Next, then Save: the book is already in the list."),
        ["library/examples/wizard_book_each.py", "library/examples/wizard_book.py"],
    ),
    MenuEntry(
        "wizard",
        _("Steps that depend"),
        "library.book.wizard_depends_create",
        _("The chapters depend on the pages of Details: a change asks to check them again."),
        _("Go up to the summary, open Details in the bar, change Pages, press Next: Chapters turns orange."),
        ["library/examples/wizard_depends.py", "library/examples/wizard_book.py"],
    ),
    MenuEntry(
        "wizard",
        _("Nested inlines in a step"),
        "library.book.wizard_nested_update",
        _("A saved book opens on its summary: chapters with a table of their paragraphs."),
        _("Scroll to the paragraphs, press Edit on Chapters, add a paragraph and press Next."),
        ["library/examples/wizard_nested.py", "library/examples/wizard_book.py"],
        sample=Book,
    ),
    MenuEntry(
        "wizard",
        _("In the admin"),
        "dwadmin:library.book.list.wizard",
        _("A registration with the wizard as its add and change pages."),
        _("Press Add, or open a book: the steps replace the form of the admin."),
        ["library/examples/wizard_admin.py", "library/examples/wizard_book.py"],
    ),
    MenuEntry(
        "contrib",
        _("Saved filters"),
        "library.book.saved_filters",
        _("filter: a query builder over the list, its filters saved and shared with the other users."),
        _("Open Advanced filter, check a saved filter, then create one with Create new filter."),
        ["library/examples/contrib_filter.py", "demo_project/settings_contrib.py"],
    ),
    MenuEntry(
        "contrib",
        _("Extra fields"),
        "dwadmin:library.member.list",
        _("extra_fields: fields added to the members from the admin, without a migration."),
        _("Show Card number and Newsletter from the menu of the header, then open a member to change them."),
        ["library/examples/contrib_extra_fields.py", "library/models_contrib.py"],
    ),
    MenuEntry(
        "contrib",
        _("Extra field definitions"),
        "dwadmin:dwextra_fields.modelfield.list",
        _("extra_fields: the definitions, one row per field, with its type and its choices."),
        _("Add a text field to library | member, then fill it on a member: no migration, no restart."),
        ["library/examples/contrib_extra_fields.py"],
    ),
    MenuEntry(
        "contrib",
        _("Import with validation"),
        "library.book.import",
        _("validator: an Excel or CSV file checked row by row with a Django form."),
        _("Download the sample with errors and read it: every row says what is wrong."),
        ["library/examples/contrib_validator.py", "library/templates/library/contrib_validator.js"],
    ),
    MenuEntry(
        "contrib",
        _("Sender"),
        "dwsender.list",
        _("sender: a message to the selected members, by mail and online."),
        _("Check two members, choose Send under Action and press Go: the mail ends in the Outbox."),
        ["demo_project/settings_contrib.py", "library/models_contrib.py"],
    ),
    MenuEntry(
        "contrib",
        _("Outbox"),
        "library.outbox",
        _("The mails of the sender and of the password reset: the demo keeps them in memory."),
        _("Send a message from Sender, then reload this page."),
        ["library/examples/contrib_outbox.py", "library/templates/library/contrib_outbox.js"],
    ),
    MenuEntry(
        "contrib",
        _("Commands manager"),
        "dwcommands_manager.commandexecution.list",
        _("commands_manager: a management command configured and run from the browser, no worker needed here."),
        _("Press the play button of the report, then open it and read the Output tab."),
        ["library/management/commands/library_report.py", "demo_project/celery.py"],
    ),
    MenuEntry(
        "contrib",
        _("Tutorials"),
        "dwtutorial.tutorialitem.list",
        _("tutorial: the manuals of the application, opened in a window or in a new tab."),
        _("Click a manual: the PDF opens in the viewer of Webix."),
        ["library/management/commands/demo_data_contrib.py"],
    ),
    MenuEntry(
        "contrib",
        _("Password reset"),
        "dwauth.password_reset.form",
        _("auth: the request of a new password, the link sent by mail."),
        _("Send demo@demo.invalid, then open the link of the mail from the Outbox in a new tab."),
        ["demo_project/urls.py", "demo_project/settings_contrib.py"],
    ),
    MenuEntry(
        "contrib",
        _("Change password"),
        "dwadmin:password_change",
        _("admin: the password of the user logged in, changed by typing the old one."),
        _("Try a wrong old password first; the old one is demo, keep demo as the new one too."),
        ["demo_project/sites.py"],
    ),
]


def get_menu() -> list[dict]:
    """The sections that have entries, each with the entries whose page can be opened"""
    menu = []
    for section in SECTIONS:
        entries = []
        for entry in ENTRIES:
            if entry.section != section.key:
                continue
            url = entry.get_url()
            if url is not None:
                entries.append({"entry": entry, "url": url})
        if entries:
            menu.append({"section": section, "entries": entries})
    return menu


def get_entry(key: str) -> MenuEntry | None:
    """The entry with this key, None for an unknown key"""
    for entry in ENTRIES:
        if entry.key == key:
            return entry
    return None
