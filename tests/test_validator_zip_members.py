"""Members of a zipped shapefile read by django_webix.contrib.validator.utils.ImportValidator: names that climb out of
the extraction directory and archives that are not valid zips."""

import io
import os
import zipfile

import geopandas
import pytest
from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import translation
from django_webix.contrib.validator.utils import ImportValidator
from shapely.geometry import Point

pytestmark = pytest.mark.django_db


class PlaceForm(forms.Form):
    """Form of the rows of the shapefile"""

    name = forms.CharField()
    geometry = forms.CharField()


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    """Media in a temporary folder, messages in English"""

    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    with translation.override("en"):
        yield


def write_shapefile(folder, name):
    """Shapefile with one place called name, written in folder"""

    folder.mkdir()
    places = geopandas.GeoDataFrame({"name": [name]}, geometry=[Point(11.5, 45.25)], crs="EPSG:4326")
    places.to_file(folder / "luoghi.shp")
    return folder


def shapefile_zip(folder, prefix=""):
    """Zip of the shapefile of folder, each member named prefix + its file name"""

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path in sorted(folder.glob("luoghi.*")):
            archive.write(path, prefix + path.name)
    return SimpleUploadedFile("luoghi.zip", buffer.getvalue())


def validate(upload):
    """Validator and result of the validation of the upload"""

    validator = ImportValidator(
        filepath_or_buffer=upload, template=PlaceForm, field_names=["name", "geometry"], check_mimetype=False
    )
    return validator, validator.validate()


def file_errors(result):
    """Messages of the errors of the file"""

    return [str(e["mess"]) for e in result["errors"]]


def test_a_member_that_climbs_out_reads_the_file_written_in_the_archive(tmp_path):
    """The name '../../<dir>/luoghi.shp' must not open a shapefile already on the server at <dir>"""

    server = write_shapefile(tmp_path / "server", "Segreto")
    uploaded = write_shapefile(tmp_path / "uploaded", "Pozzo")
    prefix = "../" * 20 + str(server).lstrip(os.sep) + os.sep
    validator, result = validate(shapefile_zip(uploaded, prefix=prefix))
    assert result["valid"] is True
    assert list(validator.df_rows["name"]) == ["Pozzo"]


def test_a_shapefile_extracted_out_of_the_directory_is_refused(tmp_path, monkeypatch):
    """Whatever extract returns, a path out of the extraction directory is never read"""

    server = write_shapefile(tmp_path / "server", "Segreto")
    uploaded = write_shapefile(tmp_path / "uploaded", "Pozzo")
    extract = zipfile.ZipFile.extract

    def extract_out(self, member, path=None, pwd=None):
        """Extracts the member and returns a path out of the extraction directory"""

        written = extract(self, member, path, pwd)
        return str(server / os.path.basename(written))

    monkeypatch.setattr(zipfile.ZipFile, "extract", extract_out)
    validator, result = validate(shapefile_zip(uploaded))
    assert result["valid"] is False
    assert file_errors(result) == [
        "The zip file is supported only if the following files are contained: .shp, .dbf, .prj, .shx"
    ]


def test_a_file_that_is_not_a_zip_is_refused():
    """A .zip that is not a zip is a validation error, not a server error"""

    validator, result = validate(SimpleUploadedFile("luoghi.zip", b"not a zip"))
    assert result["valid"] is False
    assert file_errors(result) == ["The zip file is damaged or it is not a zip file"]


def test_a_member_with_a_wrong_crc_is_refused(tmp_path):
    """A member whose content does not match its CRC is a validation error, not a server error"""

    upload = shapefile_zip(write_shapefile(tmp_path / "uploaded", "Pozzo"))
    data = bytearray(upload.read())
    # the CRC-32 of the first member, in its local header (offset 14) and in the central directory (offset 16)
    data[14] ^= 0xFF
    central = data.find(b"PK\x01\x02")
    data[central + 16] ^= 0xFF
    validator, result = validate(SimpleUploadedFile("luoghi.zip", bytes(data)))
    assert result["valid"] is False
    assert file_errors(result) == ["The zip file is damaged or it is not a zip file"]
