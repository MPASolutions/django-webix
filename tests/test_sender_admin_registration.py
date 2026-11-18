"""The Django admin of the sender registers the recipient and attachment models named in WEBIX_SENDER."""

import importlib

import pytest
from django.contrib import admin
from django.contrib.admin import sites
from django_webix.contrib.sender import admin as sender_admin
from django_webix.contrib.sender.models import (
    Customer,
    CustomerTypology,
    ExternalSubject,
    ExternalSubjectTypology,
    MessageAttachment,
)


@pytest.fixture
def fresh_site(monkeypatch):
    site = admin.AdminSite(name="sender_registration")
    # admin.register reads sites.site, admin.site.register the attribute of the package
    monkeypatch.setattr(admin, "site", site)
    monkeypatch.setattr(sites, "site", site)
    yield site
    # the module classes are rebuilt on a throwaway site: the real site keeps its registrations
    reset = admin.AdminSite(name="sender_registration_reset")
    monkeypatch.setattr(admin, "site", reset)
    monkeypatch.setattr(sites, "site", reset)
    importlib.reload(sender_admin)


def reload_with(settings, recipients):
    conf = dict(settings.WEBIX_SENDER)
    conf["recipients"] = [{"model": model} for model in recipients]
    settings.WEBIX_SENDER = conf
    importlib.reload(sender_admin)


@pytest.mark.parametrize("label", ["dwsender.Customer", "dwsender.customer"])
def test_customer_recipients_are_registered(settings, fresh_site, label):
    reload_with(settings, [label])
    assert {Customer, CustomerTypology} <= set(fresh_site._registry)
    assert ExternalSubject not in fresh_site._registry


def test_external_subject_recipients_are_registered(settings, fresh_site):
    reload_with(settings, ["dwsender.ExternalSubject"])
    assert {ExternalSubject, ExternalSubjectTypology} <= set(fresh_site._registry)
    assert Customer not in fresh_site._registry


def test_attachment_model_is_registered(settings, fresh_site):
    reload_with(settings, ["auth.User"])
    assert MessageAttachment in fresh_site._registry
