"""The Execute buttons of the commands_manager tell when the server refuses to start the command.

The execution answers 403 to a user without change_commandexecution: the POST of the list and of the update had only
the success callback, and the user saw nothing. The browser tests run the real utils.js in Chromium, as
tests/test_ajax_errors.py, with the script of the buttons taken from the rendered templates.
"""

import re
from types import SimpleNamespace

import pytest
from django.template.loader import render_to_string
from django.urls import include, path, reverse
from tests import test_ajax_errors as ajax, test_webix_template_injection as injection

urlpatterns = [path("", include("tests.urls")), path("cm/", include("django_webix.contrib.commands_manager.urls"))]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

browser = injection.browser
ajax_page = ajax.ajax_page


def list_click():
    """command_execute of the list, called on the command 1"""
    js = render_to_string("django_webix/commands_manager/list.js", {})
    return re.search(r"function command_execute\(id\) \{.*?\n\}\n", js, re.S).group(0) + "command_execute(1);"


def update_click():
    """The request of the Execute button of the update of the command 1"""
    js = render_to_string("django_webix/commands_manager/update.js", {"object": SimpleNamespace(id=1, pk=1)})
    return re.search(r"click: function \(\) \{\s*(\$\.ajax\(.*?\n\s*\);)\n\s*\}", js, re.S).group(1)


@pytest.mark.parametrize("click", [list_click, update_click])
@pytest.mark.parametrize("status, alerts", [(403, [ajax.DENIED]), (200, [])])
def test_execute_answer(ajax_page, click, status, alerts):
    """A refused execution is told by an alert, a started one only by its message"""
    url = injection.ORIGIN + reverse("dwcommands_manager.commandexecution.execute", kwargs={"pk": 1})
    ajax_page.route(url, lambda route, request: route.fulfill(status=status, content_type="text/html", body="x"))
    ajax_page.evaluate("(code) => { window.alerts = []; (0, eval)(code); }", click())
    ajax_page.wait_for_timeout(500)
    assert ajax_page.evaluate("window.alerts") == alerts
