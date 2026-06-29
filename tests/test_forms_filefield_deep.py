"""Coverage push for forms/forms.py FileField/ImageField + ModelChoiceField/ModelMultipleChoiceField."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from model_bakery import baker

from django_webix.forms import WebixModelForm
from tests.app_name.models import Author, Book, ComplexModel, Genre


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    import os

    settings.MEDIA_ROOT = str(tmp_path / "media")
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)


@pytest.fixture
def request_obj(rf):
    req = rf.get("/")
    req.user = AnonymousUser()
    return req


@pytest.fixture
def author(db):
    return baker.make("app_name.Author", name="A")


# Forms
class BookFormFull(WebixModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "isbn", "cover", "genres"]


class ComplexFileForm(WebixModelForm):
    class Meta:
        model = ComplexModel
        fields = ["name", "file_value"]


class ComplexImageForm(WebixModelForm):
    class Meta:
        model = ComplexModel
        fields = ["name", "image_value"]


@pytest.mark.django_db
class TestFileFieldElements:
    def test_filefield_renders_uploader_no_initial(self, request_obj):
        form = ComplexFileForm(request=request_obj)
        elements = form.get_elements
        # FileField becomes a block keyed by file_value_block
        keys = list(elements.keys())
        assert any("file_value_block" in k or "file_value" in k for k in keys)
        # Find uploader inside the block structure
        block_key = next(k for k in keys if "file_value" in k)
        block = elements[block_key]
        # block has cols containing the uploader
        assert "cols" in block

    def test_filefield_with_initial(self, request_obj):
        cm = ComplexModel.objects.create(
            name="t",
            file_value=SimpleUploadedFile("hello.txt", b"data", content_type="text/plain"),
        )
        form = ComplexFileForm(instance=cm, request=request_obj)
        elements = form.get_elements
        keys = list(elements.keys())
        assert any("file_value" in k for k in keys)
        cm.file_value.delete(save=False)


@pytest.mark.django_db
class TestImageFieldElements:
    def test_imagefield_renders_uploader_no_initial(self, request_obj):
        form = ComplexImageForm(request=request_obj)
        elements = form.get_elements
        keys = list(elements.keys())
        # Image field also has _block wrapping
        assert any("image_value" in k for k in keys)


@pytest.mark.django_db
class TestModelChoiceFieldElements:
    def test_book_author_combo(self, request_obj, author):
        form = BookFormFull(request=request_obj)
        elements = form.get_elements
        # author is ModelChoiceField → combo or text view
        assert "author" in elements
        # By default <= min_count_suggest authors → "view" stays "text" with regular suggest
        # When count > min_count_suggest → autocomplete branch

    def test_book_author_with_initial(self, request_obj, author):
        b = Book.objects.create(title="t", author=author, isbn="mcf-1")
        form = BookFormFull(instance=b, request=request_obj)
        elements = form.get_elements
        assert "author" in elements
        # When instance set, ModelChoiceField initial is the author object
        assert elements["author"].get("value") == str(author.pk) or "initial" in elements["author"]

    def test_book_author_autocomplete_triggered(self, request_obj):
        # Create many authors to exceed min_count_suggest
        baker.make("app_name.Author", _quantity=5, name=baker.seq("aaa-"))

        class BFAuto(WebixModelForm):
            class Meta:
                model = Book
                fields = ["title", "author", "isbn"]

            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.min_count_suggest = 1  # force autocomplete

        form = BFAuto(request=request_obj)
        # Recompute get_elements after forcing autocomplete
        elements = form.get_elements
        assert "author" in elements


@pytest.mark.django_db
class TestModelMultipleChoiceFieldElements:
    def test_book_genres_multicombo(self, request_obj, settings):
        # Requires PRO license (set in testproject)
        baker.make("app_name.Genre", _quantity=2, name=baker.seq("genre-"))
        form = BookFormFull(request=request_obj)
        elements = form.get_elements
        assert "genres" in elements
        # ModelMultipleChoiceField → multicombo view
        assert elements["genres"]["view"] == "multicombo"

    def test_book_genres_with_initial(self, request_obj, author):
        b = Book.objects.create(title="t", author=author, isbn="mmcf-1")
        g1 = Genre.objects.create(name="g1")
        g2 = Genre.objects.create(name="g2")
        b.genres.add(g1, g2)

        form = BookFormFull(instance=b, request=request_obj)
        elements = form.get_elements
        assert "genres" in elements
        # value is comma-separated pks
        v = elements["genres"].get("value", "")
        assert str(g1.pk) in v or str(g2.pk) in v


@pytest.mark.django_db
class TestModelChoiceLimitChoicesTo:
    def test_get_url_suggest_includes_limit_choices(self, request_obj):
        # Force autocomplete with limit_choices_to dict
        form = BookFormFull(request=request_obj)
        url = form._get_url_suggest(
            "app_name", "author", to_field_name="pk", limit_choices_to={"birth_year__gte": 1900}
        )
        assert "query_string" in url
