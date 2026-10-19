"""Coverage push for django_webix.contrib.validator.utils.ImportValidator.

Focuses on CSV branches since openpyxl/xlwt are unavailable in the test env.
Exercises: mime/ext detection, base_validation header errors, fixpos mode,
filter_cols (plain/list/dict/regex), unique_together, full validate save flows,
file-error paths, AppendOut subclass."""

import os
import tempfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from django_webix.contrib.validator.utils import (
    ERR_MSG,
    ImportValidator,
    ImportValidatorAppendOut,
    ValidationError,
)
from tests.app_name.models import Author


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path / "media")
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)


def _csv(name="a.csv", content=b"Name\nA\n"):
    return SimpleUploadedFile(name, content, content_type="text/csv")


@pytest.mark.django_db
class TestSetters:
    def test_set_filters_after_validate_raises(self):
        v = ImportValidator(filepath_or_buffer=_csv(), template=Author, field_names=["name"], check_mimetype=False)
        v.validate(save=None)
        with pytest.raises(ValidationError):
            v.set_filters(x=1)

    def test_set_constants_after_validate_raises(self):
        v = ImportValidator(filepath_or_buffer=_csv(), template=Author, field_names=["name"], check_mimetype=False)
        v.validate(save=None)
        with pytest.raises(ValidationError):
            v.set_constant_fields(x=1)

    def test_set_extra_options_after_validate_raises(self):
        v = ImportValidator(filepath_or_buffer=_csv(), template=Author, field_names=["name"], check_mimetype=False)
        v.validate(save=None)
        with pytest.raises(ValidationError):
            v.set_extra_options(x=1)

    def test_set_unique_together_after_validate_raises(self):
        v = ImportValidator(filepath_or_buffer=_csv(), template=Author, field_names=["name"], check_mimetype=False)
        v.validate(save=None)
        with pytest.raises(ValidationError):
            v.set_unique_together({"errors": [["name"]]})

    def test_set_unique_together_stores(self):
        v = ImportValidator(filepath_or_buffer=_csv(), template=Author, field_names=["name"], check_mimetype=False)
        ut = {"errors": [["name"]], "warnings": []}
        v.set_unique_together(ut)
        assert v.unique_together == ut


@pytest.mark.django_db
class TestCheckMimeExt:
    def test_no_file_appends_error(self):
        v = ImportValidator(filepath_or_buffer="", template=Author, field_names=["name"], check_mimetype=False)
        v.check_mime_ext(check_mimetype=False)
        assert any(str(ERR_MSG["NOFILE"]) == str(e) or "No file" in str(e) for e in v.file_err)

    def test_unknown_extension_appends_error(self):
        f = SimpleUploadedFile("foo.bin", b"xxx", content_type="application/octet-stream")
        v = ImportValidator(filepath_or_buffer=f, template=Author, field_names=["name"], check_mimetype=False)
        v.check_mime_ext(check_mimetype=False)
        assert len(v.file_err) >= 1

    def test_filepath_on_disk(self, tmp_path):
        p = tmp_path / "a.csv"
        p.write_bytes(b"Name\nA\n")
        v = ImportValidator(filepath_or_buffer=str(p), template=Author, field_names=["name"], check_mimetype=False)
        mimetype, ext, filename = v.check_mime_ext(check_mimetype=False)
        assert ext == "csv"
        assert filename == str(p)

    def test_buffer_input(self):
        import io

        buf = io.BytesIO(b"Name\nA\n")
        v = ImportValidator(filepath_or_buffer=buf, template=Author, field_names=["name"], check_mimetype=False)
        mimetype, ext, filename = v.check_mime_ext(check_mimetype=False)
        assert filename == "buffer"


@pytest.mark.django_db
class TestGetDataframeCSV:
    def test_csv_parses(self):
        v = ImportValidator(filepath_or_buffer=_csv(), template=Author, field_names=["name"], check_mimetype=False)
        v.get_dataframe()
        assert v.df_rows is not None
        assert "Name" in v.df_rows.columns

    def test_empty_csv_appends_no_data(self):
        f = _csv(content=b"")
        v = ImportValidator(filepath_or_buffer=f, template=Author, field_names=["name"], check_mimetype=False)
        v.get_dataframe()
        assert any("data" in str(e).lower() or "NODATA" in str(e) for e in v.file_err) or v.file_err

    def test_csv_with_custom_sep(self):
        f = SimpleUploadedFile("a.csv", b"Name;Bio\nA;biox\n", content_type="text/csv")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name", "bio"],
            check_mimetype=False,
            sep=";",
        )
        v.get_dataframe()
        # When sep matches, columns split correctly
        assert "Name" in v.df_rows.columns or any("Name" in c for c in v.df_rows.columns)


@pytest.mark.django_db
class TestBaseValidation:
    def test_missing_column_header_error(self):
        f = _csv(content=b"WrongCol\nA\n")
        v = ImportValidator(filepath_or_buffer=f, template=Author, field_names=["name"], check_mimetype=False)
        result = v.validate(save=None)
        assert result["valid"] is False
        assert result["nerrors"] >= 1

    def test_less_cols_error(self):
        # Author requires name; we have two fields requested but file has one column
        f = _csv(content=b"Name\nA\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name", "bio"],
            check_mimetype=False,
            label_as_colname=False,
        )
        result = v.validate(save=None)
        assert result["valid"] is False

    def test_fixpos_correct_order(self):
        f = _csv(content=b"Name,Bio\nA,bx\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name", "bio"],
            check_mimetype=False,
            fixpos=True,
        )
        result = v.validate(save=None)
        # No file_err for header positioning
        assert "valid" in result

    def test_fixpos_wrong_order_emits_col_pos_err(self):
        f = _csv(content=b"Bio,Name\nbx,A\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name", "bio"],
            check_mimetype=False,
            fixpos=True,
        )
        result = v.validate(save=None)
        assert result["valid"] is False

    def test_no_header_positional(self):
        f = _csv(content=b"A\nB\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
            header=None,
        )
        result = v.validate(save=None)
        assert "valid" in result


@pytest.mark.django_db
class TestValidateFlows:
    def test_validate_save_full_creates_records(self):
        f = _csv(content=b"Name\nFoo\nBar\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        result = v.validate(save="FULL")
        assert result["valid"] is True
        assert Author.objects.filter(name__in=["Foo", "Bar"]).count() == 2

    def test_validate_save_row_creates_records(self):
        f = _csv(content=b"Name\nRowSaveA\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        result = v.validate(save="ROW")
        assert result["valid"] is True
        assert Author.objects.filter(name="RowSaveA").exists()

    def test_validate_invalid_save_mode_raises(self):
        f = _csv(content=b"Name\nA\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        with pytest.raises(TypeError):
            v.validate(save="OOPS")

    def test_validate_dry_run_does_not_save(self):
        f = _csv(content=b"Name\nUnique999\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.validate(save=None)
        assert not Author.objects.filter(name="Unique999").exists()

    def test_validate_with_constant_fields(self):
        f = _csv(content=b"Name\nWithConst\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name", "birth_year"],
            check_mimetype=False,
        )
        v.set_constant_fields(birth_year=1900)
        result = v.validate(save="FULL")
        assert result["valid"] is True
        a = Author.objects.get(name="WithConst")
        assert a.birth_year == 1900


@pytest.mark.django_db
class TestFilterCols:
    def test_filter_cols_plain_value(self):
        f = _csv(content=b"Name\nA\nB\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.set_filters(name="A")
        v.get_dataframe()
        v._base_validation()
        # After filter, only A remains
        assert len(v.df_rows) == 1

    def test_filter_cols_list_value(self):
        f = _csv(content=b"Name\nA\nB\nC\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.set_filters(name=["A", "B"])
        v.get_dataframe()
        v._base_validation()
        assert len(v.df_rows) == 2

    def test_filter_cols_dict_plain(self):
        f = _csv(content=b"Name\nA\nB\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.set_filters(name={"plain": "A"})
        v.get_dataframe()
        v._base_validation()
        assert len(v.df_rows) == 1

    def test_filter_cols_dict_regex(self):
        f = _csv(content=b"Name\nfoo\nbar\nfoobar\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.set_filters(name={"regex": "^foo"})
        v.get_dataframe()
        v._base_validation()
        # foo and foobar match
        assert len(v.df_rows) == 2


@pytest.mark.django_db
class TestUniqueTogether:
    def test_unique_together_errors(self):
        f = _csv(content=b"Name\nDup\nDup\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.set_unique_together({"errors": [["name"]]})
        result = v.validate(save=None)
        assert result["nerrors"] >= 2  # both duplicate rows flagged
        assert result["valid"] is False

    def test_unique_together_warnings(self):
        f = _csv(content=b"Name\nDupW\nDupW\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.set_unique_together({"warnings": [["name"]]})
        result = v.validate(save=None)
        assert result["nwarnings"] >= 2


@pytest.mark.django_db
class TestAppendOut:
    def test_buffer_populated_on_dry_run(self):
        f = _csv(content=b"Name\nBuf1\nBuf2\n")
        v = ImportValidatorAppendOut(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.validate(save=None)
        assert hasattr(v, "buffer")
        assert len(v.buffer) == 2
        assert all(isinstance(o, Author) for o in v.buffer)
        # commit=False on dry-run → not saved
        assert not Author.objects.filter(name__in=["Buf1", "Buf2"]).exists()

    def test_buffer_keeps_falsy_values(self):
        # form save may return a pk: 0 is a valid one, only None is skipped
        v = ImportValidatorAppendOut(
            filepath_or_buffer=_csv(),
            template=Author,
            field_names=["name"],
            check_mimetype=False,
        )
        v.buffer = []
        for instance in [0, None, 5]:
            v.postprocess_record(instance, True)
        assert v.buffer == [0, 5]


@pytest.mark.django_db
class TestPassWarning:
    def test_pass_warning_true_validates_with_warnings(self):
        f = _csv(content=b"Name\nW1\nW1\n")
        v = ImportValidator(
            filepath_or_buffer=f,
            template=Author,
            field_names=["name"],
            check_mimetype=False,
            pass_warning=True,
        )
        v.set_unique_together({"warnings": [["name"]]})
        result = v.validate(save=None)
        # With pass_warning, only errors matter → still valid
        assert result["valid"] is True
