"""Tests for django_webix.contrib.tutorial."""

import pytest
from django.apps import apps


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
