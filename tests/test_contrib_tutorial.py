"""Tests for django_webix.contrib.tutorial."""

import hashlib

import pytest
from django.apps import apps
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.views import serve
from django.core.management import call_command
from django.test import RequestFactory, modify_settings
from django.views import static

# pdf.js of the PDF viewer, as Webix 11.4.1 takes it from cdn.webix.com/extras/pdfjs/4.7.76/
PDFJS = {
    "django_webix/pdfjs-4.7.76/pdf.min.mjs": "f4062a4f47e15227967879a4ced196f1f9020f8f604655438f02471088d660cf",
    "django_webix/pdfjs-4.7.76/pdf.worker.min.mjs": "88595f16ab4f8bd2d4a2888b311e963b65a773c73e6af55332ca40370b2628f7",
}


def test_tutorial_app_loaded():
    assert apps.is_installed("django_webix.contrib.tutorial")


@pytest.mark.django_db
def test_tutorial_area_create():
    from django_webix.contrib.tutorial.models import TutorialArea

    area = TutorialArea.objects.create(name="Onboarding")
    assert area.pk is not None
    assert str(area) == "Onboarding"


@pytest.mark.django_db
def test_tutorial_area_name_unique():
    from django_webix.contrib.tutorial.models import TutorialArea

    TutorialArea.objects.create(name="Unique")
    with pytest.raises(Exception):
        TutorialArea.objects.create(name="Unique")


@pytest.mark.django_db
def test_tutorial_item_create_with_area():
    from django_webix.contrib.tutorial.models import TutorialArea, TutorialItem

    area = TutorialArea.objects.create(name="Videos")
    item = TutorialItem.objects.create(
        name="Intro",
        url="https://example.com/video.mp4",
        tutorial_type="video",
        target="_blank",
        area=area,
    )
    assert item.area == area
    assert "Intro" in str(item)
    assert item.get_tutorial_type_display() == "Video"


@pytest.mark.django_db
def test_tutorial_item_type_choices():
    from django_webix.contrib.tutorial.models import TutorialItem

    field = TutorialItem._meta.get_field("tutorial_type")
    choice_keys = {key for key, _ in field.choices}
    assert choice_keys == {"pdf", "video"}


@pytest.mark.django_db
def test_tutorial_item_target_choices():
    from django_webix.contrib.tutorial.models import TutorialItem

    field = TutorialItem._meta.get_field("target")
    choice_keys = {key for key, _ in field.choices}
    assert choice_keys == {"iframe", "_self", "_blank"}


@pytest.mark.parametrize("path", PDFJS)
def test_pdfjs_served_by_staticfiles_as_javascript(path):
    """The browser runs a module only with a JavaScript content type"""
    with open(finders.find(path), "rb") as file:
        assert hashlib.sha256(file.read()).hexdigest() == PDFJS[path]

    response = serve(RequestFactory().get("/static/" + path), path, insecure=True)

    assert response["Content-Type"] == "text/javascript"


def test_pdfjs_collected_as_javascript(settings, tmp_path):
    """collectstatic copies pdf.js and its license, served with the same content type"""
    settings.STATIC_ROOT = tmp_path
    # the settings of the tests do not install django.contrib.staticfiles, which brings the command
    with modify_settings(INSTALLED_APPS={"append": "django.contrib.staticfiles"}):
        call_command("collectstatic", interactive=False, verbosity=0)

    assert (tmp_path / "django_webix" / "pdfjs-4.7.76" / "LICENSE").is_file()
    for path, sha256 in PDFJS.items():
        assert hashlib.sha256((tmp_path / path).read_bytes()).hexdigest() == sha256
        response = static.serve(RequestFactory().get("/" + path), path, document_root=tmp_path)
        assert response["Content-Type"] == "text/javascript"
