import magic
from django.core.exceptions import ValidationError
from django.core.files import File
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _


@deconstructible
class FileContentValidator:
    """
    Refuses a new file whose content, read with libmagic from its first bytes, is a type that a browser runs (HTML,
    XHTML, SVG or JavaScript), whatever the extension of its name.

    A file already in the storage (`_committed`) is not read: no request to the storage, no error for an object that
    is missing from it.
    """

    message = _("The content of the file is not allowed (%(mimetype)s)")
    code = "file_content"
    mimetypes = ["text/html", "application/xhtml+xml", "image/svg+xml", "application/javascript", "text/javascript"]
    head_size = 2048

    def __init__(
        self, mimetypes: list[str] | None = None, message: str | None = None, code: str | None = None
    ) -> None:
        """The arguments replace the refused MIME types, the message and the code of the class."""
        if mimetypes is not None:
            self.mimetypes = mimetypes
        if message is not None:
            self.message = message
        if code is not None:
            self.code = code

    def __call__(self, value: File) -> None:
        """Reads the first bytes of a new file, then puts the file back at its start for whoever reads it next."""
        if getattr(value, "_committed", False):
            return
        value.seek(0)
        head = value.read(self.head_size)
        value.seek(0)
        mimetype = self.get_mimetype(head)
        if mimetype in self.mimetypes:
            raise ValidationError(self.message, code=self.code, params={"mimetype": mimetype})

    def get_mimetype(self, head: bytes) -> str:
        """
        MIME type of the first bytes of the file. libmagic gives `text/xml` for XHTML: the XHTML namespace makes it
        `application/xhtml+xml`, since a browser renders that XML as a page and runs its scripts.
        """
        mimetype = magic.from_buffer(head, mime=True)
        if mimetype in ("text/xml", "application/xml") and b"http://www.w3.org/1999/xhtml" in head:
            return "application/xhtml+xml"
        return mimetype

    def __eq__(self, other: object) -> bool:
        """Two validators with the same arguments are equal, so a migration does not see a change."""
        return (
            isinstance(other, self.__class__)
            and self.mimetypes == other.mimetypes
            and self.message == other.message
            and self.code == other.code
        )
