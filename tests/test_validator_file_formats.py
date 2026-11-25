"""Tests for the file formats read by django_webix.contrib.validator.utils.ImportValidator: Excel sheets, delimited
text that does not parse, zipped shapefiles whose geometry becomes EWKT with the SRID of the .prj."""

import io
import zipfile

import geopandas
import pandas as pd
import pytest
from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import translation
from django_webix.contrib.validator.utils import ImportValidator
from shapely.geometry import Point
from tests.app_name.models import Author

pytestmark = pytest.mark.django_db


class PlaceForm(forms.Form):
    name = forms.CharField()
    geometry = forms.CharField()


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    with translation.override("en"):
        yield


def excel_file(rows, name="autori.xlsx"):
    buffer = io.BytesIO()
    pd.DataFrame(rows).to_excel(buffer, index=False)
    return SimpleUploadedFile(
        name, buffer.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


def shapefile_zip(tmp_path, skip=None, extra=None):
    places = geopandas.GeoDataFrame({"name": ["Pozzo"]}, geometry=[Point(11.5, 45.25)], crs="EPSG:4326")
    places.to_file(tmp_path / "luoghi.shp")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path in sorted(tmp_path.glob("luoghi.*")):
            if path.suffix != skip:
                archive.write(path, path.name)
        for name, content in (extra or {}).items():
            archive.writestr(name, content)
    return SimpleUploadedFile("luoghi.zip", buffer.getvalue())


@pytest.fixture
def extracted(monkeypatch):
    """Names written on disk by the validator"""
    names = []
    extract = zipfile.ZipFile.extract

    def record(self, member, *args, **kwargs):
        names.append(member.filename if isinstance(member, zipfile.ZipInfo) else member)
        return extract(self, member, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "extract", record)
    return names


def file_errors(result):
    return [str(e["mess"]) for e in result["errors"]]


class TestExcel:
    def test_rows_of_the_sheet_are_saved(self):
        rows = {"Name": ["Calvino", "Levi"], "Birth year": [1923, 1919]}
        validator = ImportValidator(
            filepath_or_buffer=excel_file(rows), template=Author, field_names=["name", "birth_year"]
        )
        result = validator.validate(save="FULL")
        assert (result["valid"], result["nerrors"]) == (True, 0)
        assert sorted(Author.objects.values_list("name", "birth_year")) == [("Calvino", 1923), ("Levi", 1919)]

    def test_content_that_is_not_excel(self):
        upload = SimpleUploadedFile("autori.xls", b"name,birth_year\nCalvino,1923\n")
        validator = ImportValidator(
            filepath_or_buffer=upload, template=Author, field_names=["name", "birth_year"], check_mimetype=False
        )
        result = validator.validate()
        assert result["valid"] is False
        assert file_errors(result) == ["Internal file format content was not recognized"]
        assert not Author.objects.exists()


class TestDelimitedText:
    def test_rows_with_more_values_than_the_header(self):
        upload = SimpleUploadedFile("autori.csv", b"name;birth_year\nCalvino;1923\nLevi;1919;Torino;x\n")
        validator = ImportValidator(
            filepath_or_buffer=upload,
            template=Author,
            field_names=["name", "birth_year"],
            check_mimetype=False,
            sep=";",
        )
        result = validator.validate()
        assert result["valid"] is False
        assert len(file_errors(result)) == 1
        assert file_errors(result)[0].startswith(
            "Text file not recognizable as delimiter-separated values with separator ' ; '"
        )


class TestZippedShapefile:
    def test_geometry_becomes_ewkt(self, tmp_path):
        validator = ImportValidator(
            filepath_or_buffer=shapefile_zip(tmp_path),
            template=PlaceForm,
            field_names=["name", "geometry"],
            check_mimetype=False,
        )
        result = validator.validate()
        assert (result["valid"], result["nerrors"]) == (True, 0)
        assert validator.srid == 4326
        assert list(validator.df_rows["geometry"]) == ["SRID=4326;POINT (11.5 45.25)"]

    def test_shapefile_without_prj_is_refused(self, tmp_path):
        validator = ImportValidator(
            filepath_or_buffer=shapefile_zip(tmp_path, skip=".prj"),
            template=PlaceForm,
            field_names=["name", "geometry"],
            check_mimetype=False,
        )
        result = validator.validate()
        assert result["valid"] is False
        assert file_errors(result) == [
            "The zip file is supported only if the following files are contained: .shp, .dbf, .prj, .shx"
        ]

    def test_only_the_files_of_the_shapefile_are_extracted(self, tmp_path, extracted):
        """Other files of the archive never reach the disk"""
        upload = shapefile_zip(tmp_path, extra={"altro.bin": b"x" * 1000, "../fuori.txt": b"x"})
        validator = ImportValidator(
            filepath_or_buffer=upload, template=PlaceForm, field_names=["name", "geometry"], check_mimetype=False
        )
        assert validator.validate()["valid"] is True
        assert sorted(extracted) == ["luoghi.cpg", "luoghi.dbf", "luoghi.prj", "luoghi.shp", "luoghi.shx"]

    def test_too_large_once_extracted_is_refused(self, tmp_path, settings, extracted):
        """A small archive that grows past WEBIX_VALIDATOR_ZIP_MAX_SIZE is refused before anything is written"""
        settings.WEBIX_VALIDATOR_ZIP_MAX_SIZE = 100
        validator = ImportValidator(
            filepath_or_buffer=shapefile_zip(tmp_path),
            template=PlaceForm,
            field_names=["name", "geometry"],
            check_mimetype=False,
        )
        result = validator.validate()
        assert result["valid"] is False
        assert file_errors(result) == ["The files of the zip are too large once extracted, the limit is 100 bytes"]
        assert extracted == []
