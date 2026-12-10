"""The German and Italian catalogs of the package: every text translated, the placeholders of every translation
the same as the ones of its text, and the compiled catalogs the ones Django serves."""

import ast
import re
from pathlib import Path

import pytest
from django.utils import translation

ROOT = Path(__file__).resolve().parent.parent
CATALOGS = sorted(
    list((ROOT / "django_webix").glob("**/locale/*/LC_MESSAGES/django.po"))
    + list((ROOT / "django_user_agents").glob("locale/*/LC_MESSAGES/django.po"))
)
LANGUAGES = ["de", "it"]
# texts left untranslated on purpose: (language, msgid)
UNTRANSLATED = set()
PLACEHOLDER = re.compile(r"%\([a-z_]+\)[sd]|%[sd]|\{[a-z_]*\}|__[a-z]+__")


def read_po(path: Path) -> list[dict]:
    """Entries of a .po file, obsolete ones and the header left out: msgid, msgid_plural, msgstr list, fuzzy"""
    entries = []
    entry = None
    key = None
    for line in path.read_text(encoding="utf-8").splitlines() + [""]:
        if line.startswith("#~"):
            continue
        if not line.strip():
            if entry is not None and entry["msgid"]:
                entries.append(entry)
            entry = None
            continue
        if entry is None:
            entry = {"msgid": "", "msgid_plural": "", "msgstr": {}, "fuzzy": False}
        if line.startswith("#,") and "fuzzy" in line:
            entry["fuzzy"] = True
        elif line.startswith("#"):
            continue
        elif line.startswith("msgid_plural "):
            key = "msgid_plural"
            entry[key] = ast.literal_eval(line[len("msgid_plural ") :])
        elif line.startswith("msgid "):
            key = "msgid"
            entry[key] = ast.literal_eval(line[len("msgid ") :])
        elif line.startswith("msgstr"):
            index = int(line[7]) if line.startswith("msgstr[") else 0
            key = index
            entry["msgstr"][index] = ast.literal_eval(line.split(" ", 1)[1])
        elif line.startswith('"'):
            if isinstance(key, int):
                entry["msgstr"][key] += ast.literal_eval(line)
            else:
                entry[key] += ast.literal_eval(line)
    return entries


def catalog_entries(language: str) -> list[tuple[Path, dict]]:
    """Entries of all the catalogs of a language, with the file they come from"""
    return [(path, entry) for path in CATALOGS if path.parent.parent.name == language for entry in read_po(path)]


def test_the_catalogs_are_found():
    """Nucleus, the seven contrib catalogs and django_user_agents, in both languages"""
    for language in LANGUAGES:
        assert len([path for path in CATALOGS if path.parent.parent.name == language]) == 9


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_text_is_translated(language):
    """No empty or fuzzy translation"""
    missing = [
        f"{path.relative_to(ROOT)}: {entry['msgid']!r}"
        for path, entry in catalog_entries(language)
        if (language, entry["msgid"]) not in UNTRANSLATED
        and (entry["fuzzy"] or any(text == "" for text in entry["msgstr"].values()))
    ]
    assert missing == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_placeholders_match(language):
    """Every translation has the placeholders of its text, in any order"""
    wrong = []
    for path, entry in catalog_entries(language):
        for index, text in entry["msgstr"].items():
            source = entry["msgid_plural"] if index > 0 and entry["msgid_plural"] else entry["msgid"]
            if text and sorted(PLACEHOLDER.findall(text)) != sorted(PLACEHOLDER.findall(source)):
                wrong.append(f"{path.relative_to(ROOT)}: {entry['msgid']!r} -> {text!r}")
    assert wrong == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_django_serves_the_translations(language):
    """With the language active every text of the catalogs comes out translated: the .mo files are compiled"""
    untranslated = []
    with translation.override(language):
        for path, entry in catalog_entries(language):
            # django.contrib.admin, listed first in INSTALLED_APPS, translates "Administration" the same as the msgid
            shadowed = language == "de" and entry["msgid"] == "Administration"
            if shadowed or (language, entry["msgid"]) in UNTRANSLATED or entry["msgstr"].get(0) == entry["msgid"]:
                continue
            if entry["msgid_plural"]:
                text = translation.ngettext(entry["msgid"], entry["msgid_plural"], 1)
            else:
                text = translation.gettext(entry["msgid"])
            if text == entry["msgid"]:
                untranslated.append(f"{path.relative_to(ROOT)}: {entry['msgid']!r}")
    assert untranslated == []
