"""The pages of the contrib section do what their hints ask: import a file, run a command, read a mail"""

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from django_webix.contrib.commands_manager.models import CommandExecution
from django_webix.contrib.filter.models import WebixFilter
from library.models import Book, Member

pytestmark = pytest.mark.django_db

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def demo_client(client, settings, tmp_path):
    """The sample data, covers and manuals in a temporary folder, and the demo user logged in"""
    settings.MEDIA_ROOT = tmp_path
    call_command("demo_data")
    client.force_login(get_user_model().objects.get(username="demo"))
    return client


def read_sample(client, errors: bool, mode: str):
    """Downloads a sample of the import page and sends it back to the page"""
    url = reverse("library.book.import_sample") + ("?errors=1" if errors else "")
    sample = SimpleUploadedFile("books.xlsx", client.get(url).content, content_type=XLSX)
    return client.post(reverse("library.book.import"), {"file": sample, "mode": mode})


def test_the_contrib_data_is_there(demo_client):
    """Members with their extra fields, saved filters that find books, a configured command"""
    member = Member.objects.get(name="Alba Rinaldi")

    assert member.card_number == 1001
    for webix_filter in WebixFilter.objects.all():
        assert webix_filter.get_queryset_filtered().exists()
    assert CommandExecution.objects.filter(command_name="library_report").exists()


def test_the_sample_with_errors_is_refused(demo_client):
    """Every row has a mistake: nothing is saved, the window of the package lists the errors"""
    books = Book.objects.count()
    response = read_sample(demo_client, errors=True, mode="import")

    assert response.status_code == 200
    assert "err_pop" in response.content.decode()
    assert "No author with this name in the library" in response.content.decode()
    assert Book.objects.count() == books


def test_the_valid_sample_is_checked_then_imported(demo_client):
    """Check only saves nothing, Check and import adds the four books"""
    books = Book.objects.count()
    read_sample(demo_client, errors=False, mode="check")
    assert Book.objects.count() == books

    response = read_sample(demo_client, errors=False, mode="import")

    assert "4 books imported." in response.content.decode()
    assert Book.objects.count() == books + 4


def test_the_command_runs_without_a_worker(demo_client):
    """The play button runs the report inside the request: Celery is eager in the demo"""
    execution = CommandExecution.objects.get(command_name="library_report")
    demo_client.post(reverse("dwcommands_manager.commandexecution.execute", kwargs={"pk": execution.pk}))
    execution.refresh_from_db()

    assert execution.last_execution_state == "finished"
    assert "Total:" in execution.output


def test_the_password_reset_mail_is_in_the_outbox(demo_client):
    """The mail of the reset does not leave the process: the Outbox page shows it with its link"""
    demo_client.post(reverse("dwauth.password_reset.form"), {"email": "demo@demo.invalid"})
    response = demo_client.get(reverse("library.outbox"))

    assert len(mail.outbox) == 1
    assert "uid=" in mail.outbox[0].body
    assert mail.outbox[0].subject in response.content.decode()
