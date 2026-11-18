"""Tests for the set_admin_menu management command of django_webix.contrib.admin: the menu tree returned by the
function in DJANGO_WEBIX_ADMIN_MENU_FUNCTION replaces the stored one, with a label row for every language."""

from io import StringIO

import pytest
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core.management import CommandError, call_command
from django.utils.translation import gettext_lazy as _
from django_webix.contrib.admin.models import WebixAdminMenu, WebixAdminMenuLanguage

pytestmark = pytest.mark.django_db

CALLS = []


def menu_function(menu_config, debug):
    """menu used by the tests: a node with a model, a child with an url and a child with an unqualified model."""
    CALLS.append(debug)
    return menu_config + [
        (
            "auth.group",
            _("groups"),
            "fas fa-users",
            None,
            "pref",
            False,
            ["Tecnici"],
            [
                (None, "Collegamento", "fas fa-link", "/esterno/", None, True, [], []),
                ("customer", "Clienti", None, None, None, True, ["Assente"], []),
            ],
        )
    ]


def archive_menu_function(menu_config, debug):
    """menu used by the tests: a single node whose model name exists in two apps."""
    return [("archivio.group", "Archivio", None, None, None, True, [], [])]


@pytest.fixture
def menu_setting(settings):
    CALLS.clear()
    settings.DJANGO_WEBIX_ADMIN_MENU_FUNCTION = "tests.test_admin_set_admin_menu.menu_function"
    settings.LANGUAGES = [("it", "Italiano"), ("en", "English")]


@pytest.fixture
def old_menu():
    menu = WebixAdminMenu.objects.create(label="Vecchio", url="/vecchio/")
    WebixAdminMenuLanguage.objects.create(menu=menu, language="en", label="Old")
    return menu


def run(*args):
    out = StringIO()
    call_command("set_admin_menu", *args, stdout=out)
    return out.getvalue()


class TestSetAdminMenu:
    def test_tree_replaces_the_old_menu(self, menu_setting, old_menu):
        tecnici = Group.objects.create(name="Tecnici")
        Group.objects.create(name="Altri")
        out = run()
        assert out == "deleting menu\ncreation finished\n"
        assert CALLS == [False]
        assert not WebixAdminMenu.objects.filter(pk=old_menu.pk).exists()
        root = WebixAdminMenu.objects.get(parent=None)
        assert root.model == ContentType.objects.get(app_label="auth", model="group")
        assert (root.icon, root.url, root.prefix, root.active_all) == ("fas fa-users", None, "pref", False)
        assert list(root.groups.all()) == [tecnici]
        link, customers = root.get_children().order_by("pk")
        assert (link.model, link.label, link.url, link.active_all) == (None, "Collegamento", "/esterno/", True)
        assert customers.model == ContentType.objects.get(app_label="dwsender", model="customer")
        assert not customers.groups.exists()

    def test_label_is_translated_in_every_language(self, menu_setting):
        run()
        root = WebixAdminMenu.objects.get(parent=None)
        assert set(root.webixadminmenulanguage_set.values_list("language", "label")) == {
            ("it", "gruppi"),
            ("en", "groups"),
        }
        assert WebixAdminMenuLanguage.objects.count() == 6

    def test_single_language_stores_no_translation(self, menu_setting, settings):
        settings.LANGUAGES = [("it", "Italiano")]
        run()
        assert WebixAdminMenu.objects.count() == 3
        assert not WebixAdminMenuLanguage.objects.exists()

    def test_no_clean_keeps_the_old_menu(self, menu_setting, old_menu):
        out = run("--no_clean")
        assert out == "creation finished\n"
        assert WebixAdminMenu.objects.filter(pk=old_menu.pk).exists()
        assert WebixAdminMenu.objects.count() == 4

    def test_debug_prints_and_changes_nothing(self, menu_setting, old_menu, capsys):
        out = run("--debug")
        assert out == "creation finished\n"
        assert CALLS == [True]
        assert capsys.readouterr().out.splitlines() == [
            str(ContentType.objects.get(app_label="auth", model="group")),
            "Collegamento",
            str(ContentType.objects.get(app_label="dwsender", model="customer")),
        ]
        assert list(WebixAdminMenu.objects.all()) == [old_menu]

    def test_app_label_picks_the_model_among_homonyms(self, settings):
        settings.DJANGO_WEBIX_ADMIN_MENU_FUNCTION = "tests.test_admin_set_admin_menu.archive_menu_function"
        archivio = ContentType.objects.create(app_label="archivio", model="group")
        run()
        assert WebixAdminMenu.objects.get().model == archivio

    def test_wrong_setting_stops_before_deleting(self, settings, old_menu):
        settings.DJANGO_WEBIX_ADMIN_MENU_FUNCTION = "tests.test_admin_set_admin_menu.non_esiste"
        with pytest.raises(CommandError, match="DJANGO_WEBIX_ADMIN_MENU_FUNCTION='tests.test_admin_set_admin_menu"):
            run()
        assert list(WebixAdminMenu.objects.all()) == [old_menu]

    def test_without_setting_and_project_function_the_menu_is_emptied(self, old_menu):
        out = run()
        assert out == "deleting menu\ncreation finished\n"
        assert not WebixAdminMenu.objects.exists()
        assert not WebixAdminMenuLanguage.objects.exists()
