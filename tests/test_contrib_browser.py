"""The pages of the contrib applications in a browser: what the user sees and what the page sends back.

Same page of the package as tests/test_wizard_browser.py: without playwright and Webix the tests are skipped.
The urls of the contrib applications that tests/urls.py does not mount are added here with pytest.mark.urls(__name__).
"""

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.contrib.contenttypes.models import ContentType
from django.template.loader import render_to_string
from django.urls import include, path, reverse
from django.utils import translation
from django_webix.contrib.admin import AdminWebixSite, ModelWebixAdmin
from django_webix.contrib.commands_manager.forms import CommandExecutionFormUpdate
from django_webix.contrib.commands_manager.models import CommandExecution
from django_webix.contrib.extra_fields.models import ModelField, ModelFieldValue
from django_webix.contrib.tutorial.models import TutorialItem
from tests.app_name.models import Magazine
from tests.app_name.views import BookListView
from tests.test_webix_template_injection import ORIGIN, browser  # noqa: F401 (fixture)
from tests.test_wizard_browser import click, open_step, page  # noqa: F401 (fixture)


class ContribSite(AdminWebixSite):
    urls_namespace = "dwcontrib"


site = ContribSite(name="dwcontrib")
site.register(Magazine, ModelWebixAdmin)

urlpatterns = [
    path("", include("tests.urls")),
    path("cm/", include("django_webix.contrib.commands_manager.urls")),
    path("xf/", include("django_webix.contrib.extra_fields.urls")),
    path("dwcontrib/", site.urls),
    path("f/", include("django_webix.contrib.filter.urls")),
    path("tutorial/", include("django_webix.contrib.tutorial.urls")),
]

# The callbacks of playwright reach the database on a connection of their own: the data of the test must be committed
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.urls(__name__)]


@pytest.fixture(autouse=True)
def user_agent_middleware(settings):
    """The admin and the filter views read request.user_agent"""
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")


def view_id(page, suffix, container="content_right"):  # noqa: F811
    """Id of the view whose id ends with the suffix, inside the container"""
    return page.evaluate(
        "(a) => $$(a.container).queryView(function (view) {"
        " return String(view.config.id).slice(-a.suffix.length) === a.suffix; }).config.id",
        {"suffix": suffix, "container": container},
    )


def save_id(page):  # noqa: F811
    """Id of the save button of the form on the page"""
    return view_id(page, "_save")


@pytest.fixture
def echo_execution(settings, monkeypatch):
    """A saved execution of the test command echo_options, with a value in each kind of field"""
    settings.COMMANDS_MANAGER_ENABLED = ["clearsessions", "echo_options"]
    # the choices of the command are read from the setting when the classes are built: model and form offer it too
    choices = [("clearsessions", "clearsessions"), ("echo_options", "echo_options")]
    monkeypatch.setattr(CommandExecution._meta.get_field("command_name"), "choices", choices)
    monkeypatch.setattr(CommandExecutionFormUpdate.base_fields["command_name"], "choices", choices)
    return CommandExecution.objects.create(
        description="Echo",
        command_name="echo_options",
        parameters=[
            {"field_name": "names", "pos_id": 0, "data_type": "string", "value": "a"},
            {"field_name": "--days", "data_type": "string", "value": "3"},
            {"field_name": "--flag", "data_type": "bool", "value": 1},
        ],
    )


def test_commands_manager_saved_parameters_come_back_in_their_fields(page, echo_execution):  # noqa: F811
    """The saved values fill the fields built from the command, the JSON behind them stays out of sight"""
    open_step(page, reverse("dwcommands_manager.commandexecution.update", kwargs={"pk": echo_execution.pk}))

    assert page.errors == []
    assert page.evaluate("() => [$$('names').getValue(), $$('--days').getValue(), $$('--flag').getValue()]") == [
        "a",
        "3",
        1,
    ]
    assert page.evaluate("() => $$('id_parameters').isVisible()") is False


def test_commands_manager_changed_parameter_is_saved(page, echo_execution):  # noqa: F811
    """A value changed in its field reaches the database with the save of the form"""
    open_step(page, reverse("dwcommands_manager.commandexecution.update", kwargs={"pk": echo_execution.pk}))

    page.evaluate("() => $$('--days').setValue('5')")
    click(page, save_id(page))

    echo_execution.refresh_from_db()
    assert [p.get("value") for p in echo_execution.parameters] == ["a", "5", 1], page.errors


@pytest.mark.parametrize("language, day, month", [("en", 13, 2), ("en", 2, 3), ("it", 13, 2), ("it", 2, 3)])
def test_extra_fields_date_saved_as_picked(page, settings, language, day, month):  # noqa: F811
    """The day picked in the calendar of an extra date field is the day saved, in every language"""
    settings.LANGUAGE_CODE = language
    # the Webix locale is set as the include/locale.js of the projects does: static_meta.html does not set it
    page.evaluate("(locale) => webix.i18n.setLocale(locale)", {"en": "en-US", "it": "it-IT"}[language])
    magazine = Magazine.objects.create(title="Linus")
    model_field = ModelField.objects.create(
        content_type=ContentType.objects.get_for_model(Magazine),
        label="Release",
        field_name="release",
        field_type="DateField",
    )
    url = reverse("dwcontrib:app_name.magazine.update", kwargs={"pk": magazine.pk})
    open_step(page, url)
    click(page, "modelfieldvalue_set-add")
    page.evaluate("(pk) => $$('id_modelfieldvalue_set-0-model_field').setValue(String(pk))", model_field.pk)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    page.evaluate(
        "(d) => $$('id_modelfieldvalue_set-0-value').setValue(new Date(2025, d.month - 1, d.day))",
        {"day": day, "month": month},
    )
    click(page, save_id(page))

    iso = f"2025-{month:02d}-{day:02d}"
    assert ModelFieldValue.objects.filter(object_id=magazine.pk).values_list("value", flat=True)[:1].get() == iso
    assert Magazine.objects.get(pk=magazine.pk).release.isoformat() == iso
    # the saved day comes back in the calendar of the form
    open_step(page, url)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    shown = page.evaluate(
        "() => [$$('id_modelfieldvalue_set-0-value').config.view,"
        " webix.i18n.dateFormatStr(webix.i18n.parseFormatDate($$('id_modelfieldvalue_set-0-value').getValue())),"
        " $$('id_modelfieldvalue_set-0-value').getText()]"
    )
    assert shown[0] == "datepicker"
    assert shown[1] == shown[2]
    assert (
        page.evaluate("(text) => webix.Date.dateToStr('%Y-%m-%d')(webix.i18n.dateFormatDate(text))", shown[2]) == iso
    )
    assert page.errors == []


def open_sender(page, default_text):  # noqa: F811
    """Opens the window of the sender as its list does, for one user"""
    page.evaluate(
        "(url) => new Promise(function (resolve) { $.ajax({url: url, dataType: 'script', success: resolve}); })",
        reverse("dwsender.sender_window"),
    )
    page.evaluate("(text) => new DjangoWebixSender().open({'auth.user': [1]}, text)", default_text)
    page.wait_for_timeout(300)


def characters(page):  # noqa: F811
    """The counter of the characters under the text of the message"""
    return page.evaluate("() => $$('django-webix-sender-form-length').$view.innerText.trim()")


def test_sender_counter_follows_the_text(page, settings):  # noqa: F811
    """The counter starts from the text given to the window and follows what the user types or pastes"""
    settings.LANGUAGE_CODE = "en"
    open_sender(page, "Hello")
    assert characters(page) == "5 characters"

    page.locator("[view_id='django-webix-sender-form-body'] textarea").press_sequentially(" world")
    page.wait_for_timeout(300)
    assert characters(page) == "11 characters"

    # pasted with the mouse: no key is pressed
    page.locator("[view_id='django-webix-sender-form-body'] textarea").fill("Hi")
    page.wait_for_timeout(300)
    assert characters(page) == "2 characters"
    assert page.errors == []


@pytest.fixture
def query_builder(page, settings, monkeypatch):  # noqa: F811
    """The page with the query builder of the filter, as its static_meta.html loads it"""
    settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.book": {"fields": ["title", "published_year"]}}}
    # the advanced filters are offered by the lists that load their rows as JSON
    monkeypatch.setattr(BookListView, "enable_json_loading", True)
    for script in [
        "/static/django_webix/webix-filter-utils.js",
        "/static/django_webix/interactjs-1.10.28/interact.js",
        "/static/django_webix/jquery-querybuilder-2.6.0/js/query-builder.standalone.js",
        "/static/django_webix/jquery-querybuilder-2.6.0/js/change-filters.js",
        "/static/django_webix/webix-jquery-querybuilder.js",
    ]:
        page.add_script_tag(url=script)
    return page


def open_new_filter(page):  # noqa: F811
    """From the list of the books opens the advanced filters and starts a new filter on the books"""
    open_step(page, reverse("app_name:book.list"))
    click(page, view_id(page, "_filter_advanced"))
    click(page, view_id(page, "_addnew", "popup_query_builder"))
    page.evaluate("() => $$('id_model').setValue('app_name.book')")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    # the first field of the rule: the operator and the value appear
    page.evaluate(
        "() => { var field = $$(Object.keys(webix.ui.views).filter(function (id) { return /^filter_/.test(id); })[0]);"
        " field.setValue(field.getList().data.find(function (option) { return !option.$empty; })[0].id); }"
    )
    page.wait_for_timeout(300)


def rule_views(page):  # noqa: F811
    """Ids of the field and operator combos of the rules"""
    return page.evaluate(
        "() => Object.keys(webix.ui.views).filter(function (id) { return /^(filter|operator)_/.test(id); })"
    )


def test_filter_rule_labels_follow_the_language(query_builder, settings):
    """The labels of a rule are in the language of the user"""
    settings.LANGUAGE_CODE = "en"
    open_new_filter(query_builder)

    labels = query_builder.evaluate(
        "(ids) => ids.map(function (id) { return $$(id).config.label; })", rule_views(query_builder)
    )
    assert labels == ["Field", "Operator"], query_builder.errors


@pytest.mark.parametrize("height", [720, 600])
def test_filter_window_shows_the_rule_on_a_1280x720_screen(query_builder, height):
    """The window of the advanced filters fits the page and the user sees the whole first rule.

    600 is the page left by the browser on a 1280x720 screen.
    """
    query_builder.set_viewport_size({"width": 1280, "height": height})
    open_new_filter(query_builder)

    window = query_builder.locator("[view_id='popup_query_builder']").bounding_box()
    assert window["y"] >= 0 and window["y"] + window["height"] <= height
    # the element on the bottom edge of the rule is the rule: the window does not clip it
    clipped = query_builder.evaluate(
        "() => { var rule = $('.rule-container')[0]; var box = rule.getBoundingClientRect();"
        " return !rule.contains(document.elementFromPoint(box.left + box.width / 2, box.bottom - 3)); }"
    )
    assert clipped is False


def show_import_result(page, errors, warnings):  # noqa: F811
    """Shows the window with the errors and the warnings of an import, in English"""
    importer = SimpleNamespace(
        valid=False,
        nerrors=len(errors),
        nwarnings=len(warnings),
        errors=errors,
        warnings=warnings,
        meta={"filename": "books.xlsx", "sheet": "1"},
    )
    with translation.override("en"):
        page.add_script_tag(
            content=render_to_string("django_webix/validator/form_import_validation.js", {"importer": importer})
        )
    page.wait_for_timeout(300)


def problem(pos):
    """An error or a warning of the import, on a row or on the whole file"""
    return {"pos": pos, "field": "isbn", "value": "", "mess": "wrong"}


@pytest.mark.parametrize(
    "nerrors, nwarnings, title",
    [(2, 0, "2 errors and 0 warnings"), (1, 1, "1 error and 1 warning"), (0, 3, "0 errors and 3 warnings")],
)
def test_validator_counts_in_the_title(page, nerrors, nwarnings, title):  # noqa: F811
    """The title of the window counts errors and warnings with the plural of the language"""
    show_import_result(page, [problem(2)] * nerrors, [problem(3)] * nwarnings)

    text = page.locator("[view_id='err_pop'] .webix_win_head .webix_el_label").first.inner_text()
    assert " ".join(text.split()) == "Attachment: " + title


def test_validator_rows_in_order(page):  # noqa: F811
    """The problems are grouped by row, the problems of the file first, then the rows in their order"""
    show_import_result(page, [problem(10), problem(2), problem("GENERALE"), problem(3), problem(2)], [])

    units = page.locator("[view_id='err_pop'] .webix_unit_header").all_inner_texts()
    assert [unit.strip() for unit in units] == ["GENERALE", "Row 2", "Row 3", "Row 10"]
    assert page.errors == []


@pytest.mark.parametrize("height", [720, 600])
def test_validator_window_fits_the_page(page, height):  # noqa: F811
    """The window of the errors stays inside the page on a 1280x720 screen"""
    page.set_viewport_size({"width": 1280, "height": height})
    show_import_result(page, [problem(row) for row in range(2, 40)], [problem(41)])

    window = page.locator("[view_id='err_pop']").bounding_box()
    assert window["y"] >= 0 and window["y"] + window["height"] <= height, window


PDFJS = Path(__file__).resolve().parent.parent / "django_webix" / "static" / "django_webix" / "pdfjs-4.7.76"


def pdf_with_a_square():
    """A PDF of one page with a black square on it"""
    content = b"0 0 0 rg 50 50 200 200 re f"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Contents 4 0 R >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    pdf += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return pdf


def open_tutorial_pdf(page):  # noqa: F811
    """Opens a PDF tutorial from the list, as the user does, with every request outside the page refused.
    Returns the urls the page asked for"""
    TutorialItem.objects.create(name="Manual", url="/tutorial.pdf", tutorial_type="pdf", target="iframe")
    requested = []
    page.on("request", lambda request: requested.append(request.url))
    page.route(re.compile(r"^(?!" + re.escape(ORIGIN) + "/)"), lambda route: route.abort())
    page.route(ORIGIN + "/tutorial.pdf", lambda route: route.fulfill(body=pdf_with_a_square()))
    open_step(page, reverse("dwtutorial.tutorialitem.list"))
    page.locator(".webix_cell", has_text="Manual").click()
    # the viewer draws the page on a canvas, empty (transparent) until pdf.js parsed and drew the black square
    page.wait_for_function(
        "() => Array.from(document.querySelectorAll('[view_id=pdf] canvas')).some(function (canvas) {"
        " var data = canvas.width ? canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data : [];"
        " for (var i = 0; i < data.length; i += 4) { if (data[i + 3] == 255 && data[i] < 128) return true; }"
        " return false; })",
        timeout=15000,
    )
    page.wait_for_load_state("networkidle")
    return requested


def test_tutorial_pdf_viewer_uses_the_pdfjs_of_the_package(page):  # noqa: F811
    """Without WEBIX_CDN the PDF viewer of the tutorials draws the document with the pdf.js of the package,
    without the network: no request to cdn.webix.com"""
    requested = open_tutorial_pdf(page)

    assert not [url for url in requested if not url.startswith(ORIGIN + "/")], requested
    assert ORIGIN + "/static/django_webix/pdfjs-4.7.76/pdf.min.mjs" in requested
    worker = page.evaluate("() => pdfjsLib.GlobalWorkerOptions.workerSrc")
    assert worker == "/static/django_webix/pdfjs-4.7.76/pdf.worker.min.mjs"
    assert page.errors == []


@pytest.fixture
def webix_cdn(settings):
    """The extras of Webix served by the project: requested before the page, which reads it once"""
    settings.WEBIX_CDN = "/static/webix-cdn"


def test_tutorial_pdf_viewer_loads_pdfjs_from_webix_cdn(webix_cdn, page):  # noqa: F811
    """With WEBIX_CDN the PDF viewer of the tutorials asks pdf.js to that address, not to the copy of the package"""
    page.route(
        ORIGIN + "/static/webix-cdn/extras/pdfjs/4.7.76/*",
        lambda route: route.fulfill(
            body=(PDFJS / route.request.url.rsplit("/", 1)[1]).read_bytes(), content_type="text/javascript"
        ),
    )
    requested = open_tutorial_pdf(page)

    pdfjs = [url for url in requested if "pdf" in url and url != ORIGIN + "/tutorial.pdf"]
    assert pdfjs and all(url.startswith(ORIGIN + "/static/webix-cdn/extras/pdfjs/4.7.76/") for url in pdfjs), pdfjs
    assert page.errors == []


def page_title(page):  # noqa: F811
    """The title on top of the page"""
    return page.locator("[view_id='main_toolbar_navigation']").inner_text().strip()


def test_admin_password_change_title_and_page(page, settings):  # noqa: F811
    """The title names the user in a sentence of the language, the layout of the form fills the page under it:
    the part left to the container has its own background, a white band under the form"""
    settings.LANGUAGE_CODE = "en"
    open_step(page, reverse("dwadmin:password_change"))

    assert page_title(page) == "Password change for admin"
    heights = page.evaluate(
        "() => [$$('content_right').$height, $$('main_toolbar_navigation').$height,"
        " $$('password_change_form').getParentView().getParentView().$height]"
    )
    assert heights[1] + heights[2] == heights[0], heights


def test_admin_password_change_done_title(page, settings, admin_user):  # noqa: F811
    """The page after the change names the user in a sentence of the language"""
    settings.LANGUAGE_CODE = "en"
    open_step(page, reverse("dwadmin:password_change_done"))

    assert page_title(page) == "Password of admin changed"
