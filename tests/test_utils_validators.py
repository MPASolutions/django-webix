"""Tests for django_webix.utils.validators."""

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.migrations.writer import MigrationWriter
from django_webix.utils.validators import FileContentValidator
from tests.app_name.models import Book

HTML = b"<!DOCTYPE html><html><body><script>alert(1)</script></body></html>"
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + b"\x00" * 64
ZIP = b"PK\x03\x04" + b"\x00" * 40


class CommittedFile:
    """File already in the storage: any read fails the test."""

    _committed = True

    def __getattr__(self, name):
        """Every attribute but `_committed` is a read of the file."""
        raise AssertionError(f"committed file read: {name}")


@pytest.mark.parametrize(
    "name, content, mimetype",
    [
        ("finto.pdf", HTML, "text/html"),
        ("finto.jpg", b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"></svg>', "image/svg+xml"),
        (
            "finto.png",
            b'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><body>x</body></html>',
            "application/xhtml+xml",
        ),
        ("finto.txt", b"#!/usr/bin/env node\nconsole.log(document.cookie)\n", "application/javascript"),
    ],
)
def test_refuses_runnable_content_whatever_the_extension(name, content, mimetype):
    """The name says pdf, jpg, png or txt: the content decides."""
    with pytest.raises(ValidationError) as error:
        FileContentValidator()(SimpleUploadedFile(name, content))
    assert error.value.code == "file_content"
    assert error.value.params == {"mimetype": mimetype}


@pytest.mark.parametrize(
    "name, content",
    [
        ("vero.pdf", PDF),
        ("vera.jpg", JPEG),
        ("allegato.zip", ZIP),
        ("note.txt", b"testo\n"),
        ("dati.csv", b"a;b\n1;2\n"),
    ],
)
def test_accepts_other_content(name, content):
    """Real documents, images, archives and text files pass."""
    FileContentValidator()(SimpleUploadedFile(name, content))


def test_rewinds_the_file_after_reading():
    """The check starts from the first byte and leaves the file at its start for the storage."""
    upload = SimpleUploadedFile("vero.pdf", PDF)
    upload.read(5)
    FileContentValidator()(upload)
    assert upload.tell() == 0
    assert upload.read() == PDF


def test_committed_file_is_never_read():
    """A file already in the storage is not opened."""
    FileContentValidator()(CommittedFile())


def test_model_field_with_new_file_is_checked():
    """A ContentFile assigned to the model field (as the mobile app does) is a FieldFile not yet committed."""
    book = Book()
    book.cover = ContentFile(HTML, name="finto.pdf")
    assert book.cover._committed is False
    with pytest.raises(ValidationError):
        FileContentValidator()(book.cover)


def test_model_field_with_saved_file_is_not_read():
    """A file name loaded from the database is a committed FieldFile: no storage access, even if it is missing."""
    book = Book(cover="covers/assente.pdf")
    assert book.cover._committed is True
    FileContentValidator()(book.cover)


def test_custom_mimetypes_message_and_code():
    """The arguments replace the refused types, the message and the code."""
    validator = FileContentValidator(mimetypes=["application/pdf"], message="no pdf", code="no_pdf")
    FileContentValidator(mimetypes=["application/pdf"])(SimpleUploadedFile("finto.pdf", HTML))
    with pytest.raises(ValidationError) as error:
        validator(SimpleUploadedFile("vero.pdf", PDF))
    assert error.value.messages == ["no pdf"]
    assert error.value.code == "no_pdf"


def test_deconstruct_is_stable():
    """Without arguments the validator is written in a migration as a bare call."""
    assert FileContentValidator().deconstruct() == ("django_webix.utils.validators.FileContentValidator", (), {})
    assert FileContentValidator(mimetypes=["text/html"]).deconstruct() == (
        "django_webix.utils.validators.FileContentValidator",
        (),
        {"mimetypes": ["text/html"]},
    )
    string, imports = MigrationWriter.serialize(FileContentValidator())
    assert string == "django_webix.utils.validators.FileContentValidator()"
    assert imports == {"import django_webix.utils.validators"}


def test_equality():
    """Equal arguments make equal validators."""
    assert FileContentValidator() == FileContentValidator()
    assert FileContentValidator() != FileContentValidator(mimetypes=["text/html"])
    assert FileContentValidator() != object()
