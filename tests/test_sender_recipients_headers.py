"""The headers of the recipients lists of the sender are the verbose names, written as Django admin writes them."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from django_webix.contrib.sender import views as sender_views
from django_webix.contrib.sender.models import Customer
from django_webix.contrib.sender.templatetags.verbose_name import get_verbose_field_name

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "field_name, header",
    [
        ("title", "Title"),
        ("author__name", "Name"),
        ("author__birth_year", "Birth year"),
        ("title__icontains", "Title"),
    ],
)
def test_column_header_is_the_verbose_name_capitalized(field_name, header):
    """Django keeps the verbose names lowercase: the header starts with a capital, as in the admin"""
    assert get_verbose_field_name({}, "app_name.book", field_name) == header


def test_list_header_is_the_verbose_name_plural_capitalized(client, settings, monkeypatch):
    """The title of the recipients list starts with a capital too"""
    conf = dict(settings.WEBIX_SENDER, recipients=[{"model": "dwsender.Customer", "datatable_fields": ["name"]}])
    monkeypatch.setattr(sender_views, "CONF", conf)
    monkeypatch.setattr(Customer._meta, "verbose_name_plural", "customers")
    client.force_login(User.objects.create_superuser("sender-admin", "admin@b.it", "x"))

    response = client.get(reverse("dwsender.list"))

    assert response.context["datatables"][0]["verbose_name_plural"] == "Customers"
