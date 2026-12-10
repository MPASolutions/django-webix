"""Every page of the demo menu answers, with its Code window: the sample data, the shell and each example"""

import pytest
from demo_project.menu import ENTRIES, get_menu
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from library.models import Book, Chapter

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_client(client, settings, tmp_path):
    """The sample data, covers in a temporary folder, and the demo user logged in"""
    settings.MEDIA_ROOT = tmp_path
    call_command("demo_data")
    client.force_login(get_user_model().objects.get(username="demo"))
    return client


def test_the_sample_data_can_be_loaded_twice(demo_client):
    """demo_data deletes and creates again: a second run gives the same rows"""
    books = Book.objects.count()
    chapters = Chapter.objects.count()
    call_command("demo_data")

    assert Book.objects.count() == books
    assert Chapter.objects.count() == chapters


def test_the_shell_and_the_home_page_answer(demo_client):
    """Index with the side menu, and the home page loaded inside it"""
    index = demo_client.get(reverse("dwadmin:index"))
    home = demo_client.get(reverse("dwadmin:dashboard"))

    assert index.status_code == 200
    assert home.status_code == 200
    for entry in ENTRIES:
        assert entry.key in index.content.decode()


def test_every_entry_is_in_the_menu(demo_client):
    """With the sample data no entry is left out for lack of an object"""
    keys = [item["entry"].key for group in get_menu() for item in group["entries"]]

    assert keys == [entry.key for entry in ENTRIES]


@pytest.mark.parametrize("entry", ENTRIES, ids=[entry.key for entry in ENTRIES])
def test_the_page_of_an_entry_answers(demo_client, entry):
    """The page the menu opens"""
    response = demo_client.get(entry.get_url())

    assert response.status_code == 200, response.content.decode()[:2000]


@pytest.mark.parametrize("entry", ENTRIES, ids=[entry.key for entry in ENTRIES])
def test_the_code_window_shows_the_files_of_an_entry(demo_client, entry):
    """Every file of the entry, without the markers of the documentation"""
    response = demo_client.get(reverse("demo.code", kwargs={"key": entry.key}))
    content = response.content.decode()

    assert response.status_code == 200
    for path in entry.files:
        assert path in content
    assert "[start-" not in content
    assert "[end-" not in content


def test_the_code_window_refuses_an_unknown_key(demo_client):
    """The key only picks an entry: anything else is a 404, never a path"""
    response = demo_client.get(reverse("demo.code", kwargs={"key": "settings.py"}))

    assert response.status_code == 404
