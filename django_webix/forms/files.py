"""State of the file fields of a form, the one place that reads the files of a request and their delete toggle"""

import copy
import os
from collections.abc import Iterator

from django import forms
from django.db.models.fields.files import FieldFile


class FileState:
    """
    A file field of a form, of an inline row or of a nested row: the file saved on its record (or the default of the
    field on a new row), the files a wizard saving at the end keeps for the step (form.kept_files, read from the
    session by the wizard), the files chosen with this request and its delete toggle (<name>_clean). A name of a file
    sent with the data is never read: the page shows only the saved file and the kept ones. A disabled or read only
    field takes neither a file nor its toggle, and leaves its saved file
    """

    def __init__(self, form: forms.BaseForm, name: str) -> None:
        """The state of the field name of the form, read from its record, its files and its data"""
        self.name = name
        self.html_name = form.add_prefix(name)
        self.disabled = form.fields[name].disabled or name in getattr(form, "get_readonly_fields", list)()
        # the saved file of a model field comes from the record: initial values can come from a request
        instance = getattr(form, "instance", None)
        if instance is not None and name in [field.name for field in instance._meta.fields]:
            self.saved = getattr(instance, name) or None
        else:
            self.saved = form[name].initial or None
        self.kept = list(getattr(form, "kept_files", {}).get(self.html_name, []))
        self.chosen = []
        self.exists = None
        if form.is_bound and not self.disabled:
            files = form.files.getlist(self.html_name) if hasattr(form.files, "getlist") else []
            for file in files:
                # the wizard binds its kept files too, marked: they are not chosen now
                if getattr(file, "dw_kept", None) is None:
                    self.chosen.append(file)
        # a file chosen with the toggle replaces the removed one: the page never sends them together
        self.removed = (
            form.is_bound
            and not self.disabled
            and len(self.chosen) == 0
            and form.data.get(f"{self.html_name}_clean") == "1"
        )

    def get_saved_name(self) -> str | None:
        """Name of the saved file in its storage, or the default of the field"""
        return getattr(self.saved, "name", self.saved)

    def get_effective(self) -> tuple | None:
        """The file the save leaves on the record: the files chosen, none when removed, the kept ones, the saved one"""
        if len(self.chosen) > 0:
            return "chosen", id(self)
        if self.removed:
            return None
        # a field disabled now leaves its saved file: the form does not take the kept one
        if len(self.kept) > 0 and not self.disabled:
            return "kept", tuple(kept["path"] for kept in self.kept)
        if self.saved:
            return "saved", self.get_saved_name()
        return None

    def empties(self) -> bool:
        """The save empties the field: its toggle is on over a saved or kept file"""
        return self.removed and (bool(self.saved) or len(self.kept) > 0)

    def has_changed(self, before: "FileState | None" = None) -> bool:
        """The file the save leaves differs from the saved one, or from the one of the state before (a kept step)"""
        if before is None:
            return self.get_effective() != (("saved", self.get_saved_name()) if self.saved else None)
        return self.get_effective() != before.get_effective()

    def get_kept_state(self, kept_step: dict) -> "FileState":
        """The state of the field as a wizard kept it for the step: its kept files and its toggle, no file chosen"""
        state = copy.copy(self)
        state.chosen = []
        state.kept = kept_step["files"].get(self.html_name, [])
        state.removed = not self.disabled and kept_step["data"].get(f"{self.html_name}_clean") == ["1"]
        return state

    def get_names(self) -> list[str]:
        """Names the page shows: the kept files, otherwise the saved one"""
        if len(self.kept) > 0:
            return [kept["name"] for kept in self.kept]
        if self.saved:
            return [os.path.basename(self.get_saved_name())]
        return []

    def get_saved_url(self) -> str | None:
        """Address to download the saved file shown: a kept file has none before Finish"""
        if len(self.kept) > 0 or not isinstance(self.saved, FieldFile):
            return None
        return self.saved.url

    def get_thumbnail_file(self) -> FieldFile | None:
        """
        The saved image shown, when it exists in its storage: only it gets a thumbnail. The storage is asked once for
        the state, a remote storage answers over the network
        """
        if len(self.kept) > 0 or not isinstance(self.saved, FieldFile):
            return None
        if self.exists is None:
            self.exists = self.saved.storage.exists(self.saved.name)
        return self.saved if self.exists else None


def get_removed_files(form: forms.BaseForm) -> list[str]:
    """File fields of the form that the save empties: their delete toggle is on over a saved or kept file"""
    removed = []
    for name, state in get_file_states(form).items():
        if state.empties():
            removed.append(name)
    return removed


def get_file_states(form: forms.BaseForm) -> dict[str, FileState]:
    """States of the file fields of a form by name, built once for the form"""
    if getattr(form, "_file_states", None) is None:
        form._file_states = {}
        for name, field in form.fields.items():
            if isinstance(field, forms.FileField):
                form._file_states[name] = FileState(form, name)
    return form._file_states


def iter_forms(form: forms.BaseForm | None, inlines: list) -> Iterator[forms.BaseForm]:
    """The form, the rows of its inlines and their nested rows"""
    if form is not None:
        yield form
    for formset in inlines:
        for row in formset.forms:
            yield from iter_forms(row, getattr(row, "nested", ()))
