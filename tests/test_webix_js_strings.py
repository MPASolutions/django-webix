"""Text from the database or from the request, written inside a JavaScript string of a template.

The HTML autoescape of Django leaves backslashes and line ends as they are: `\\x3c` reaches the browser, which decodes
it to `<`, and a trailing backslash swallows the closing quote. The tests decode the string literal of the rendered
JavaScript as the browser does and expect the text as it was typed.
"""

import re
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from django import forms
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.test import modify_settings
from django.urls import include, path, reverse
from django.utils.safestring import mark_safe
from tests.test_webix_template_injection import JS_STRING

pytestmark = pytest.mark.django_db

# the filter urls are not in tests/urls.py
urlpatterns = [path("", include("tests.urls")), path("f/", include("django_webix.contrib.filter.urls"))]

TEXT = "\\x3cimg src=x onerror=1\\x3e fine riga\\"


def js_text(literal):
    """The value of a JavaScript string literal, decoded as the browser does"""
    escapes = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
    body = literal[1:-1]
    text = []
    i = 0
    while i < len(body):
        if body[i] != "\\":
            text.append(body[i])
            i += 1
            continue
        char = body[i + 1]
        if char == "x":
            text.append(chr(int(body[i + 2 : i + 4], 16)))
            i += 4
        elif char == "u":
            text.append(chr(int(body[i + 2 : i + 6], 16)))
            i += 6
        elif char == "\n":
            i += 2
        else:
            text.append(escapes.get(char, char))
            i += 2
    return "".join(text)


def strings(js, before="", after=""):
    """The decoded strings of the rendered JavaScript between `before` and `after` that carry the text"""
    found = re.findall(r"%s\s*(%s)%s" % (re.escape(before), JS_STRING, re.escape(after)), js)
    return [js_text(literal) for literal in found if "fine riga" in literal]


def assert_strings(js, expected, before="", after=""):
    """At least one string carries the text and each one reads as `expected`"""
    found = strings(js, before, after)
    assert found, js
    assert found == [expected] * len(found)


# ---------- contrib.admin: errors of the password reset form ----------


class EmailForm(forms.Form):
    """A bound form to put errors on"""

    webix_id = "f"
    email = forms.EmailField()


def test_password_reset_form_errors():
    """The errors of the form can repeat what the user typed"""
    form = EmailForm(data={"email": "a@b.it"})
    form.is_valid()
    form.add_error("email", TEXT)
    form.add_error(None, TEXT)
    js = render_to_string(
        "django_webix/admin/account/password_reset_form.js",
        {"form": form, "urls_namespace": "dwadmin"},
    )
    assert_strings(js, TEXT, before='markInvalid("email",')
    assert_strings(js, TEXT, before="Math.ceil(")
    assert_strings(js, TEXT, before="text:")


# ---------- include: errors of the form drawn as HTML by the popup ----------


def test_form_errors_server_text_and_safe_html():
    """A validation error quoting stored data reaches the popup as text, one marked safe keeps its markup"""
    form = EmailForm(data={"email": "a@b.it"})
    form.is_valid()
    form.add_error("email", "<img src=x onerror=1> fine riga")
    form.add_error(None, mark_safe("<b>ok</b> fine riga"))
    js = render_to_string("django_webix/include/form_errors_server.js", {"form": form})
    errors = strings(js, before='"error":')
    assert "&lt;img src=x onerror=1&gt; fine riga" in errors
    assert "<b>ok</b> fine riga" in errors
    assert not any("<img" in error for error in errors)


# ---------- contrib.filter: model of the list, taken from the path ----------


@pytest.mark.urls(__name__)
def test_filter_list_model_from_the_path(client, settings):
    """an app_label of the url that is not a model never reaches the script"""
    settings.MIDDLEWARE = (*settings.MIDDLEWARE, "django_user_agents.middleware.UserAgentMiddleware")
    settings.DJANGO_WEBIX_FILTER = {"models": {"app_name.book": {}}}
    client.force_login(User.objects.create_superuser(username="admin", password="x", email="a@b.it"))
    response = client.get(reverse("dwfilter.webixfilter.list_model", args=[TEXT, "book"]))
    assert response.status_code == 404


# ---------- contrib.sender: parameters of the request in the invoices ----------


def test_sender_invoices_request_parameters():
    """send_method and year of the query string"""
    js = render_to_string(
        "django_webix/sender/invoices.js",
        {
            "webix_container_id": "content_right",
            "request": SimpleNamespace(GET={"send_method": TEXT, "year": TEXT}),
            "send_methods": [],
            "senders": [],
        },
    )
    assert_strings(js, TEXT, before="value:")
    assert_strings(js, TEXT, before="data['year'] =")


@modify_settings(INSTALLED_APPS={"append": "django.contrib.humanize"})  # the template loads humanize
def test_sender_chat_send_method_in_the_url():
    """send_method of the query string goes back in the url of the chat as one parameter"""
    send_method = "email.send&recipient=2 fine riga"
    js = render_to_string(
        "django_webix/sender/chat_messages.js",
        {
            "request": SimpleNamespace(user=SimpleNamespace(is_anonymous=False, webix_sender_can_send=True)),
            "recipient": SimpleNamespace(pk=1, representation="r"),
            "contenttype": "app_name.author",
            "send_method": send_method,
            "messages": [],
        },
    )
    url = urlsplit(js_text(re.search(r"load_js\((%s)" % JS_STRING, js).group(1)))
    assert parse_qs(url.query) == {
        "contenttype": ["app_name.author"],
        "recipient": ["1"],
        "send_method": [send_method],
    }


# ---------- action with a form: ids of the request ----------


def test_action_dynamic_ids():
    """The ids posted by the list"""
    js = render_to_string("django_webix/include/action_dynamic.js", {"ids": TEXT, "action_key": "a"})
    assert_strings(js, TEXT, after=".split(")
