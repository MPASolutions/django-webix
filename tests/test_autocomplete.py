"""Tests for AutocompleteWebixLookup against Author."""

import json

import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from model_bakery import baker


@pytest.fixture
def auth_client(db, client):
    user = User.objects.create_user(username="searcher", password="x")
    client.force_login(user)
    return client


@pytest.fixture
def authors(db):
    return [
        baker.make("app_name.Author", name="Italo Calvino"),
        baker.make("app_name.Author", name="Italo Svevo"),
        baker.make("app_name.Author", name="Primo Levi"),
    ]


def _names_from_response(content: bytes) -> set[str]:
    """The endpoint returns a list of {id, value} dicts directly."""
    data = json.loads(content)
    if isinstance(data, dict):
        items = data.get("data", [])
    else:
        items = data
    return {item["value"] for item in items if "value" in item}


@pytest.mark.django_db
def test_autocomplete_matches_partial_name(auth_client, authors):
    url = reverse("webix_autocomplete_lookup")
    response = auth_client.get(
        url, {"filter[value]": "Italo", "app_label": "app_name", "model_name": "author"}
    )
    assert response.status_code == 200
    names = _names_from_response(response.content)
    assert "Italo Calvino" in names
    assert "Italo Svevo" in names
    assert "Primo Levi" not in names


@pytest.mark.django_db
def test_autocomplete_no_match_returns_empty(auth_client, authors):
    url = reverse("webix_autocomplete_lookup")
    response = auth_client.get(
        url, {"filter[value]": "Pirandello", "app_label": "app_name", "model_name": "author"}
    )
    assert response.status_code == 200
    assert _names_from_response(response.content) == set()


@pytest.mark.django_db
def test_autocomplete_requires_login(client, authors):
    url = reverse("webix_autocomplete_lookup")
    response = client.get(
        url, {"filter[value]": "Italo", "app_label": "app_name", "model_name": "author"}
    )
    assert response.status_code in (302, 403)
