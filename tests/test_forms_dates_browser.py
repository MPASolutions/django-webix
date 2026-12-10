"""The date and datetime pickers of WebixModelForm in a browser: the day picked is the day saved, in every language.

Same page of the package as tests/test_wizard_browser.py: without playwright and Webix the tests are skipped.
"""

import datetime

import pytest
from django.urls import include, path, reverse
from django.utils import timezone
from django_webix.forms import WebixModelForm
from django_webix.views import WebixUpdateView
from tests.app_name.models import ComplexModel
from tests.test_contrib_browser import save_id
from tests.test_webix_template_injection import browser  # noqa: F401 (fixture)
from tests.test_wizard_browser import click, open_step, page  # noqa: F401 (fixture)


class DatesForm(WebixModelForm):
    """A date and a datetime of the record"""

    class Meta:
        model = ComplexModel
        fields = ["name", "date_value", "datetime_value"]


class DatesUpdateView(WebixUpdateView):
    """Update of the dates: the save opens the record again"""

    model = ComplexModel
    form_class = DatesForm

    def get_success_url(self, next_step: str | None = None) -> str:
        """The form of the saved record"""
        return reverse("app_name.complexmodel.update", kwargs={"pk": self.object.pk})


urlpatterns = [
    path("", include("tests.urls")),
    path("dates/<int:pk>", DatesUpdateView.as_view(), name="app_name.complexmodel.update"),
]

# The callbacks of playwright reach the database on a connection of their own: the data of the test must be committed
pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.urls(__name__)]

DAYS = [("en", 13, 2), ("en", 2, 3), ("it", 13, 2), ("it", 2, 3)]
LOCALES = {"en": "en-US", "it": "it-IT"}


@pytest.fixture
def language(request, settings, page):  # noqa: F811
    """Language of the user: the Webix locale is set as the include/locale.js of the projects does"""
    settings.LANGUAGE_CODE = request.param
    page.evaluate("(locale) => webix.i18n.setLocale(locale)", LOCALES[request.param])
    return request.param


def open_record(page, record):  # noqa: F811
    """Opens the update form of the record and returns the locale of the page"""
    open_step(page, reverse("app_name.complexmodel.update", kwargs={"pk": record.pk}))
    return page.evaluate("() => webix.i18n.locale")


def shown(page, view_id):  # noqa: F811
    """The value of the picker read back as a date, and whether its text is that date in the language of the user"""
    return page.evaluate(
        "(id) => { var date = webix.i18n.parseFormatDate($$(id).getValue());"
        " var text = $$(id).config.timepicker ? webix.i18n.fullDateFormatStr(date) : webix.i18n.dateFormatStr(date);"
        " return [webix.Date.dateToStr('%Y-%m-%d %H:%i')(date), $$(id).getText() === text]; }",
        view_id,
    )


@pytest.mark.parametrize("language, day, month", DAYS, indirect=["language"])
def test_date_saved_as_picked(language, page, day, month):  # noqa: F811
    """The day picked in the calendar is the day saved and the day shown when the form opens again"""
    record = ComplexModel.objects.create(name="Dates")
    assert open_record(page, record) == LOCALES[language]

    page.evaluate(
        "(d) => { $$('id_date_value').setValue(new Date(2025, d.month - 1, d.day));"
        " $$('id_datetime_value').setValue(new Date(2025, d.month - 1, d.day, 14, 30)); }",
        {"day": day, "month": month},
    )
    click(page, save_id(page))

    record.refresh_from_db()
    assert record.date_value == datetime.date(2025, month, day), page.requests
    assert timezone.localtime(record.datetime_value).replace(tzinfo=None) == datetime.datetime(
        2025, month, day, 14, 30
    )
    open_record(page, record)
    assert shown(page, "id_date_value") == [f"2025-{month:02d}-{day:02d} 00:00", True]
    assert shown(page, "id_datetime_value") == [f"2025-{month:02d}-{day:02d} 14:30", True]
    assert page.errors == []


@pytest.mark.parametrize("language, day, month", DAYS, indirect=["language"])
def test_date_typed_in_the_language_of_the_user(language, page, day, month):  # noqa: F811
    """The day typed in the format the picker shows is the day saved"""
    record = ComplexModel.objects.create(name="Dates")
    open_record(page, record)

    typed = page.evaluate(
        "(d) => webix.i18n.dateFormatStr(new Date(2025, d.month - 1, d.day))", {"day": day, "month": month}
    )
    page.locator("[view_id='id_date_value'] input").fill(typed)
    page.locator("[view_id='id_date_value'] input").press("Tab")
    click(page, save_id(page))

    record.refresh_from_db()
    assert record.date_value == datetime.date(2025, month, day), (typed, page.requests)
    assert page.errors == []
