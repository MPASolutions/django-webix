"""Tests for django_webix.contrib.validator.utils.ImportValidator."""

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django_webix.contrib.validator.utils import ImportValidator, ValidationError
from tests.app_name.models import Author


def test_validation_error_is_exception_subclass():
    assert issubclass(ValidationError, Exception)


@pytest.mark.django_db
def test_import_validator_init_with_model():
    """Construct an ImportValidator with a Django Model as template."""
    csv_buf = io.BytesIO(b"name,birth_year\nCalvino,1923\nLevi,1919\n")
    csv_file = SimpleUploadedFile("authors.csv", csv_buf.read(), content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name", "birth_year"],
        check_mimetype=False,
    )
    assert validator is not None
    assert validator.form_class is not None
    assert validator.fixpos is False
    assert validator.errors is None


@pytest.mark.django_db
def test_import_validator_state_initialized():
    """Initial state: filter_cols, constants_fields, extra_options are empty dicts."""
    csv_file = SimpleUploadedFile("x.csv", b"a,b\n1,2\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
    )
    assert validator.filter_cols == {}
    assert validator.constants_fields == {}
    assert validator.extra_options == {}
    assert validator.is_initialized is False


@pytest.mark.django_db
def test_import_validator_reads_header_kwarg():
    """header kwarg passes through to pandas read_csv/read_excel."""
    csv_file = SimpleUploadedFile("x.csv", b"a,b\n1,2\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
        header=0,
        skiprows=0,
    )
    assert validator.header == 0
    assert validator.skiprows == 0


@pytest.mark.django_db
def test_import_validator_with_form_template():
    """Template can also be a Form class (not only a Model)."""
    from django import forms

    class TestForm(forms.Form):
        name = forms.CharField()
        year = forms.IntegerField()

    csv_file = SimpleUploadedFile("x.csv", b"name,year\nA,1\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=TestForm,
        check_mimetype=False,
    )
    assert validator.form_class is TestForm


@pytest.mark.django_db
def test_import_validator_pass_warning_flag():
    csv_file = SimpleUploadedFile("x.csv", b"name\nA\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
        pass_warning=True,
    )
    assert validator.pass_warning is True


@pytest.mark.django_db
def test_import_validator_label_as_colname_default():
    csv_file = SimpleUploadedFile("x.csv", b"name\nA\n", content_type="text/csv")
    validator = ImportValidator(
        filepath_or_buffer=csv_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
    )
    assert validator.label_as_colname is True
    assert validator.initial_as_default is True


@pytest.mark.django_db
def test_import_validator_subclass_append_out_importable():
    from django_webix.contrib.validator.utils import ImportValidatorAppendOut

    assert issubclass(ImportValidatorAppendOut, ImportValidator)


@pytest.mark.django_db
def test_import_validator_reads_a_zipped_shapefile(tmp_path):
    """A zip with shp, dbf, prj and shx becomes rows with the geometry as EWKT in the srid of the prj."""
    import zipfile

    import geopandas
    from shapely.geometry import Point

    gdf = geopandas.GeoDataFrame({"name": ["Calvino", "Levi"]}, geometry=[Point(1, 2), Point(3, 4)], crs="EPSG:32632")
    gdf.to_file(tmp_path / "authors.shp")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path in tmp_path.glob("authors.*"):
            archive.write(path, path.name)
    zip_file = SimpleUploadedFile("authors.zip", buffer.getvalue(), content_type="application/zip")
    validator = ImportValidator(
        filepath_or_buffer=zip_file,
        template=Author,
        field_names=["name"],
        check_mimetype=False,
    )
    validator.get_dataframe()
    assert validator.file_err == []
    assert validator.srid == 32632
    assert list(validator.df_rows["name"]) == ["Calvino", "Levi"]
    assert list(validator.df_rows["geometry"]) == ["SRID=32632;POINT (1 2)", "SRID=32632;POINT (3 4)"]


def test_importing_the_validator_does_not_load_geopandas_nor_xlrd():
    """
    The validator is imported at boot by every process, while only the zipped shapefile needs geopandas and only
    pandas reading a .xls needs xlrd.

    A fresh interpreter, because the rest of the suite has already loaded both.
    """
    code = (
        "import sys, django; django.setup(); import django_webix.contrib.validator.utils; "
        "print('geopandas' in sys.modules or 'xlrd' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        cwd=Path(__file__).resolve().parent.parent,
        env={**os.environ, "DJANGO_SETTINGS_MODULE": "tests.settings"},
    )
    assert result.stdout.strip().splitlines()[-1] == "False"
