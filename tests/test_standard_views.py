"""Tests for WebixTemplateView and WebixFormView standard variants."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from model_bakery import baker


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_user("sv-user", password="x")
    client.force_login(user)
    return client


@pytest.fixture
def books_with_reading(db):
    author = baker.make("app_name.Author", name="Sv")
    baker.make("app_name.Book", author=author, isbn="sv-1", is_reading=True)
    baker.make("app_name.Book", author=author, isbn="sv-2", is_reading=True)
    baker.make("app_name.Book", author=author, isbn="sv-3", is_reading=False)


@pytest.mark.django_db
def test_stats_template_view_renders(auth_client, books_with_reading):
    response = auth_client.get(reverse("app_name:stats"))
    assert response.status_code == 200
    body = response.content.decode()
    assert "Totali: 3" in body
    assert "In lettura: 2" in body


@pytest.mark.django_db
def test_stats_template_view_empty_db(auth_client):
    response = auth_client.get(reverse("app_name:stats"))
    assert response.status_code == 200
    assert "Totali: 0" in response.content.decode()


@pytest.mark.django_db
def test_quick_search_form_view_get(auth_client):
    response = auth_client.get(reverse("app_name:quick_search"))
    assert response.status_code == 200
    assert b"Cerca" in response.content


@pytest.mark.django_db
def test_quick_search_form_view_post_valid(auth_client):
    response = auth_client.post(reverse("app_name:quick_search"), {"query": "Calvino"})
    assert response.status_code == 302
    assert response.url == "/books/"


@pytest.mark.django_db
def test_quick_search_form_view_post_invalid(auth_client):
    """Empty query: form invalid. WebixFormView re-renders OR returns errors."""
    response = auth_client.post(reverse("app_name:quick_search"), {"query": ""})
    assert response.status_code in (200, 400)
