import inspect
import io
import os
import tempfile
import zipfile
from collections import OrderedDict

import magic
import numpy as np
import pandas as pd
from django.conf import settings
from django.contrib.gis import forms
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext as _, gettext_lazy
from django_webix.contrib.validator.models import ImportFile
from django_webix.utils.excel import column_letter

MIME = {
    "xlsx": ["application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "text/xml"],
    "xls": [
        "application/vnd.ms-excel",
        "application/msexcel",
        "application/x-msexcel",
        "application/x-ms-excel",
        "application/x-excel",
        "application/x-dos_ms_excel",
        "application/xls",
        "application/x-xls",
        "application/vnd.ms-office",
        "application/vnd-xls",
        "application/excel",
    ],
    "csv": [
        "text/csv",
        "text/x-csv",
        "application/csv",
        "application/x-csv",
        "text/csv",
        "text/comma-separated-values",
        "text/x-comma-separated-values",
    ],
    "txt": ["text/plain", "text/tab-separated-values"],
    "zip": ["application/zip", "text/plain"],
}

ERR_MSG = {
    "NOFILE": gettext_lazy("No file uploaded"),
    "PARSE_ERR": gettext_lazy(
        "Text file not recognizable as delimiter-separated values with separator ' {} ' (Exception:{})"
    ),
    "WRONG_FILE": gettext_lazy("Could not find file '{}' (or read from buffer)"),
    "WRONG_EXT": gettext_lazy("File format '{}' not recognized, supported formats: {}"),
    "WRONG_CONTENT_UNDETERMINED": gettext_lazy("Internal file format content was not recognized"),
    "WRONG_TYPE": gettext_lazy("File type '{}' not supported"),
    "NOFOGLI": gettext_lazy("There is no sheet"),
    "NODATA": gettext_lazy("There is no data in the sheet {}"),
    "UNAMED_COLS": gettext_lazy("There are columns with no name"),
    "UNAMED_COLS_XL": gettext_lazy("There are columns with no name: {}"),
    "LESS_COLS": gettext_lazy("There are not enough columns: there are {} columns, {} needed"),
    "HEADER": gettext_lazy("Column headers ({}^ row) are incorrect"),
    "COLUMN": gettext_lazy("There is no column '{}'"),
    "COL_POS": gettext_lazy("The name of the {}^ column ({}) must be '{}' (instead of '{}')"),
    "UNIQ_VIOLATION": gettext_lazy("A uniqueness rule has been violated in the fields {}"),
    "ZIP_SHP": gettext_lazy(
        "The zip file is supported only if the following files are contained .shp, .dbf, .prj, .shx"
    ),
    "ZIP_TOO_LARGE": gettext_lazy("The files of the zip are too large once extracted, the limit is {} bytes"),
    "ZIP_BAD": gettext_lazy("The zip file is damaged or it is not a zip file"),
}

# files of a zipped shapefile written on disk, the others in the archive are ignored
SHAPEFILE_EXTENSIONS = ["shp", "dbf", "prj", "shx", "cpg"]
# default of WEBIX_VALIDATOR_ZIP_MAX_SIZE: bytes of those files once extracted
ZIP_MAX_SIZE = 500 * 1024 * 1024


class ValidationError(Exception):
    pass


class ImportValidator:
    file_err: list[str]
    errors: list[dict[str, str]] | None
    warnings: list[dict[str, str]] | None

    def __init__(
        self,
        filepath_or_buffer: str | InMemoryUploadedFile | io.IOBase,
        template: type[forms.BaseForm] | type[models.Model],
        field_names: list[str] | None = None,
        fixpos: bool = False,
        initial_as_default: bool = True,
        label_as_colname: bool = True,
        pass_warning: bool = False,
        check_mimetype: bool = True,
        **kw_pandas_read,
    ):
        """
        Read the file (with existance/extension/type validation) and store in pandas dataframe
        (eventually build ModelForm from Model)
        :param filepath_or_buffer: filename/filepath string or file-like buffer
        :param template: Form or Model used as template to validate file
        :param field_names: list of field_names used to create ModelForm from Model (default __all__)
        :param fixpos: Boolean, True to raise better header validation, only if file columns
        are exactly the same and in the same order of the Form fields
        :param initial_as_default, default True: use field initial value as default (only if required=False)
        :param label_as_colname, default True: use field label as column name
        :param kw_pandas_read: pandas read_excel or read_csv arguments
            header : int, list of ints, default 0
                Row (0-indexed) to use for the column labels of the parsed DataFrame (and the start of the data).
                Use None if there is no header.
            skiprows : list-like or integer, default None
                Line numbers to skip (0-indexed) or number of lines to skip (int) at the start of the file.
            sheet_name : string, int, mixed list of strings/ints, or None, default 0
                Strings are used for sheet names, Integers are used in zero-indexed sheet positions.
                Lists of strings/integers are used to request multiple sheets.
                Specify None to get all sheets.
            sep : str, default ‘,’
                Delimiter to use in character (eg comma) separated files.
        """

        self.fixpos = fixpos
        self.filter_cols = {}  # initialized by set_filters
        self.constants_fields = {}  # initialized by set_constant_fields
        self.extra_options = {}  # initialized by set_extra_options
        self.is_initialized = False
        self.header = kw_pandas_read.get("header", 0)
        self.sheet_name = kw_pandas_read.get("sheet_name", 0)
        self.skiprows = kw_pandas_read.get("skiprows", 0)
        self.file_err = []
        self.errors = None
        self.warnings = None
        self.unique_together = {}
        self.initial_as_default = initial_as_default
        self.label_as_colname = label_as_colname
        self.pass_warning = pass_warning
        self.filepath_or_buffer = filepath_or_buffer
        self.srid = None
        self.check_mimetype = check_mimetype
        self.kw_pandas_read = kw_pandas_read

        if issubclass(template, forms.BaseForm):
            self.form_class = template
        elif issubclass(template, models.Model):
            self.form_class = type(
                str("ModelForm{}".format(template._meta.model_name)),
                (forms.ModelForm,),
                {
                    "Meta": type(
                        str("Meta"),
                        (),
                        {"model": template, "fields": field_names if field_names is not None else "__all__"},
                    )
                },
            )

    def __return_file_errors(self) -> list[dict]:
        return [{"pos": "GENERALE", "field": "File", "value": self.meta["filename"], "mess": m} for m in self.file_err]

    def set_filters(self, **kwargs):
        """
        :param kwargs: kwargs with field (column) to filter the data in the file (field_name=val_to_filter)
        :return:
        """

        if self.is_initialized:
            raise ValidationError(_("This operation can only be done before validating"))
        self.filter_cols = kwargs

    def set_constant_fields(self, **kwargs):
        """
        :param kwargs: kwargs with constants field to add in the form data (field_name=constant_val)
        :return:
        """

        if self.is_initialized:
            raise ValidationError(_("This operation can only be done before validating"))
        self.constants_fields = kwargs

    def set_extra_options(self, **kwargs):
        """

        :param kwargs: kwargs with extra option available inside form (as self.extra_options)
        :return:
        """
        if self.is_initialized:
            raise ValidationError(_("This operation can only be done before validating"))
        self.extra_options = kwargs

    def set_unique_together(self, unique_together: dict):
        """
        :param unique_together: dict with two keys, 'errors', with list of list of fields, that raise an
                validation error, and 'warnings', with list of list of fields, that add ad warning.
                ex: unique_together {
                    'errors': [ ['field1', 'field2'], [.....], ... ],
                    'warnings': [ ['field1', 'field2'], [.....], ... ],
                }
        :return:
        """

        if self.is_initialized:
            raise ValidationError(_("This operation can only be done before validating"))
        self.unique_together = unique_together

    def _base_validation(self):
        """
        Perform file level (mainly header) validation
        :return: return nothing, only append to errors dict the file level errors
        """

        if self.file_err:
            return

        # # read form labels and inits # #
        # field_names = list(form_class.base_fields)
        # field_label = [f.label.lower().strip() for f in self.form_class()]
        field_label = []
        field_decod = OrderedDict()  # map {field_name: field_label.strip()}
        header_encode = OrderedDict()  # map {col_slug =[slugify(field_label)]: field_name}
        field_initials = {}
        # for fname in set(self.form_class.base_fields) - set(self.constants_fields):
        # geometry_field = None

        for fname, field in self.form_class().fields.items():
            if fname not in list(self.constants_fields):
                flabel = (field.label if self.label_as_colname else None) or fname
                col_slug = slugify(flabel)
                field_label.append(col_slug)  # flabel.lower().strip()
                field_decod[fname] = flabel.strip()  # used only in error report keys/message
                header_encode[col_slug] = fname  # used to rename dataframe columns in preprocess
                if field.initial is not None and not field.required:
                    field_initials[fname] = field.initial

            # even if the column is not mandatory (required=False in form),
            # the validator expects that at least the column is present in the uploaded file
            # if you want to use the "geometry" column in the import file, just add it and insert the wkt value
            if issubclass(field.__class__, forms.GeometryField):
                if "geometry" not in self.df_rows.columns:
                    self.df_rows["geometry"] = None

        nfields = len(field_label)
        self.field_decod = field_decod

        # # check empty # #
        if self.df_rows.empty:
            self.file_err.append(ERR_MSG["NODATA"].format(self.sheet_name + 1))
        # # check headers # #
        elif self.header is not None:
            # # normalize column names (lower and strip) -> slugify
            # norm_header = map(lambda x: str(x).lower().strip(), self.df_rows.columns)
            # norm_header = OrderedDict([(h, h.lower().strip()) for h in self.df_rows.columns])
            norm_header = OrderedDict([(h, slugify(h)) for h in self.df_rows.columns])
            self.df_rows = self.df_rows.rename(columns=norm_header)

            # TODO check for unamed columns, forse non è necessario
            # unamed_cols = self.df_rows.columns.str.startswith('unnamed')
            # if any(unamed_cols):
            #     unameds = ', '.join([xlcolname(nc) for nc, u in enumerate(unamed_cols) if u])
            #     self.file_err.append(ERR_MSG['UNAMED_COLS'].format(unameds))
            # if self.file_err:
            #     return return

            # TODO check duplicated columns
            # if not selffixpos and any(df_rows.columns.duplicated())
            #     self.file_err.append(ERR_MSG['HEADER'].format(1))
            # if self.file_err:
            #     return return

            if not self.fixpos:
                if self.df_rows.shape[1] < nfields:
                    self.file_err.append(ERR_MSG["LESS_COLS"].format(self.df_rows.shape[1], nfields))
                if not set(field_label).issubset(list(norm_header.values())):
                    self.file_err.append(ERR_MSG["HEADER"].format(self.header + self.skiprows + 1))
                    col_diffs = ~pd.Series(field_label).isin(list(norm_header.values()))
                    for nc, diff in enumerate(col_diffs):
                        if diff:
                            self.file_err.append(
                                ERR_MSG["COLUMN"].format(
                                    # field_label[nc],
                                    list(field_decod.values())[nc],
                                )
                            )
            elif self.fixpos:
                if self.df_rows.shape[1] < nfields:
                    self.file_err.append(ERR_MSG["LESS_COLS"].format(self.df_rows.shape[1], nfields))
                    self.file_err.append(ERR_MSG["HEADER"].format(self.header + self.skiprows + 1))
                    col_diffs = ~pd.Series(field_label).isin(list(norm_header.values()))
                    for nc, diff in enumerate(col_diffs):
                        if diff:
                            self.file_err.append(
                                ERR_MSG["COLUMN"].format(
                                    # field_label[nc],
                                    list(field_decod.values())[nc],
                                )
                            )
                elif not field_label == list(norm_header.values())[:nfields]:
                    self.file_err.append(ERR_MSG["HEADER"].format(self.header + self.skiprows + 1))
                    col_diffs = ~(pd.Series(field_label) == list(norm_header.values())[:nfields])
                    for nc, diff in enumerate(col_diffs):
                        if diff:
                            self.file_err.append(
                                ERR_MSG["COL_POS"].format(
                                    nc + 1,
                                    column_letter(nc),
                                    # field_label[nc],
                                    list(field_decod.values())[nc],
                                    list(norm_header.keys())[nc],
                                )
                            )

        else:  # no header: positional mode
            ncols = self.df_rows.shape[1]
            if ncols < nfields:
                self.file_err.append(ERR_MSG["LESS_COLS"].format(ncols, nfields, "', '".join(field_label)))

        if self.file_err:
            return

        # #  preprocess dataframe   # #
        # # rename header
        if self.header is not None:
            # slice dataframe to form columns and rename column to fields name
            if self.fixpos:
                self.df_rows = self.df_rows.iloc[:, :nfields]
            else:
                self.df_rows = self.df_rows[field_label]
            self.df_rows = self.df_rows.rename(columns=header_encode)
        else:  # no header: positional mode
            self.df_rows = self.df_rows.iloc[:, :nfields]
            self.df_rows.columns = list(header_encode.values())

        # # insert default values
        if self.initial_as_default and field_initials:
            for col, val in field_initials.items():
                self.df_rows.fillna(value={col: val}, inplace=True)

        # # format dates
        # TODO forzare casting a date delle colonne dichiarate come date fields nel from
        # To re-infer data dtypes for object columns, use DataFrame.infer_objects()
        # For all other conversions use the data-type converters pd.to_datetime, pd.to_timedelta and pd.to_numeric.
        # pd.to_datetime(self.df_rows[date_col], infer_datetime_format=True, errors='coerce')
        for date_col in self.df_rows.infer_objects().select_dtypes(include=["datetime64"]).columns:
            self.df_rows[date_col] = (
                pd.to_datetime(self.df_rows[date_col]).dt.strftime("%Y-%m-%d").replace({"NaT": ""})
            )

        # # fill NaN (and dates NaT) with '' (otherwise initialize form with nan string)
        self.df_rows.replace([np.nan, pd.NaT], ["", ""], inplace=True)
        # could not replace with None because pandas try to change dtype to float
        # self.df_rows.replace([np.nan, pd.NaT], [None, None], inplace=True)

        # # filter dataframe by kwargs (session)
        # filter_cols = list(self.kwargs)
        # TODO check che var dichiarate il filter siano nel form: raise diretto
        # do_filter = pd.Series(filter_cols).isin(self.df_rows.columns)
        # if any(filters):
        #   for do,fcol in zip(do_filter,filter_cols):
        #     if do:
        #       self.df_rows = self.df_rows[df_rows[fcol]==self.kwargs[fcol]]
        # do_filter = pd.Series(filter_cols).isin(self.df_rows.columns)
        for fcol, fval in self.filter_cols.items():
            # self.df_rows = self.df_rows[self.df_rows[fcol] == fval]
            if isinstance(fval, dict):
                if "regex" in fval:
                    self.df_rows = self.df_rows[self.df_rows[fcol].str.match(fval["regex"])]
                    continue
                elif "plain" in fval:
                    fval = fval["plain"]

            if not isinstance(fval, list):
                fval = [fval]
            self.df_rows = self.df_rows[self.df_rows[fcol].isin(fval)]

        self.is_initialized = True

    def _validate_row(self, row_dict: dict, save: bool = False) -> models.Model | None:
        """
        Instantiate the form with the row data and validate it
        :param row_dict: dict with the fields:value to initialise the form instance
        :param save: Boolean, if True save the validated form
        :return: return nothing, only append to errors dict the specific row (form instance) errors
        """

        # inject constants_fields (set by set_constants_fields) in the dict that initialises the form values
        row_dict.update(self.constants_fields)
        # initialize the form, instantiating the class with the values
        form = self.form_class(row_dict)
        # inject extra_options (set by set_extra_options) in the form (you can access it as self.extra_options)
        if True:  # self.extra_options: I put them in the form even if empty {}, so I don't have to check if they exist
            form.extra_options = self.extra_options
        # valido e salvo il form
        if form.is_valid():
            if save and hasattr(form, "save") and callable(form.save):
                return form.save()
            elif not save and hasattr(form, "save") and callable(form.save):
                if "commit" in inspect.getfullargspec(form.save).args:
                    return form.save(commit=False)
        else:
            # row_err = {}
            # for k, v in form.errors.items():
            #     row_err[self.field_decod[k]] = v
            # self.errors.append({
            #     'pos': row_dict['Index'] + (2 if self.header is not None else 1),
            #     'err': row_err
            # })
            for field, mess in form.errors.items():
                self.errors.extend(
                    [
                        {
                            "pos": row_dict["Index"]
                            + (self.header + 2 if self.header is not None else 1)
                            + self.skiprows,
                            "field": self.field_decod.get(field, "OTHER"),
                            # 'COMPLESSIVO' if field == '__all__' else self.field_decod[field],
                            "value": form.data.get(field, None),  # if field != '__all__' else None
                            "mess": m,
                        }
                        for m in mess
                    ]
                )

    def postprocess_record(self, instance: models.Model | None, save: bool):
        """

        :param instance: is whatever returned by form save method
        :param save: Boolean is the importer save option
        """
        pass

    def _unique_together_check(self):
        if self.unique_together is not None:
            # error part
            if "errors" in self.unique_together:
                errors_unique = self.unique_together["errors"]
                for er in errors_unique:
                    if type(er) is list:
                        df_tmp = self.df_rows[er].astype(str)
                        for index, duplicated in df_tmp.duplicated(subset=er, keep=False).items():
                            if duplicated:
                                self.errors.append(
                                    {
                                        "pos": index
                                        + (self.header + 2 if self.header is not None else 1)
                                        + self.skiprows,
                                        "field": " - ".join(er),
                                        "value": "",
                                        "mess": ERR_MSG["UNIQ_VIOLATION"].format(" - ".join(er)),
                                    }
                                )
            # warning part
            if "warnings" in self.unique_together:
                warnings_unique = self.unique_together["warnings"]
                for war in warnings_unique:
                    if type(war) is list:
                        df_tmp = self.df_rows[war].astype(str)
                        for index, duplicated in df_tmp.duplicated(subset=war, keep=False).items():
                            if duplicated:
                                self.warnings.append(
                                    {
                                        "pos": index
                                        + (self.header + 2 if self.header is not None else 1)
                                        + self.skiprows,
                                        "field": " - ".join(war),
                                        "value": "",
                                        "mess": ERR_MSG["UNIQ_VIOLATION"].format(" - ".join(war)),
                                    }
                                )

    def check_mime_ext(self, check_mimetype: bool = True) -> tuple[str | None, str | None, str | None]:
        if check_mimetype:
            mime = magic.Magic(mime=True, uncompress=True)  # uncompress, otherwise xlsx is zip
        mimetype = None
        ext = None
        filename = None

        if not self.file_err:
            if not self.filepath_or_buffer:
                self.file_err.append(ERR_MSG["NOFILE"])

        if not self.file_err:
            if isinstance(self.filepath_or_buffer, InMemoryUploadedFile):
                # https://docs.djangoproject.com/en/2.1/_modules/django/core/files/uploadedfile/
                if check_mimetype:
                    mimetype = self.filepath_or_buffer.content_type
                ext = os.path.splitext(self.filepath_or_buffer.name)[-1].lower().lstrip(".")
                filename = self.filepath_or_buffer.name
            elif (
                not hasattr(self.filepath_or_buffer, "read")
                and os.path.exists(self.filepath_or_buffer)
                and os.path.isfile(self.filepath_or_buffer)
            ):
                if check_mimetype:
                    mimetype = mime.from_file(self.filepath_or_buffer)
                ext = os.path.splitext(self.filepath_or_buffer)[-1].lower().lstrip(".")
                filename = self.filepath_or_buffer
            elif hasattr(self.filepath_or_buffer, "read"):
                if check_mimetype:
                    mimetype = mime.from_buffer(self.filepath_or_buffer.read())
                filename = "buffer"
            else:
                self.file_err.append(ERR_MSG["WRONG_FILE"].format(self.filepath_or_buffer))

        self.meta = {
            "filename": filename,
            "sheet": self.sheet_name + 1 if type(self.sheet_name) is int else self.sheet_name,
        }

        if not self.file_err:
            if ext and ext not in list(MIME):
                self.file_err.append(ERR_MSG["WRONG_EXT"].format(ext, ", ".join(list(MIME))))

        return mimetype, ext, filename

    def get_dataframe(self):

        if not hasattr(self, "df_rows") or self.df_rows is None:

            mimetype, ext, filename = self.check_mime_ext()

            if not self.file_err:
                # read with dtype='object' to allow mixed dtype columns, prevent pandas to autocast
                # (eg int with NaN to float)
                if ext in ["xls", "xlsx"] and (
                    self.check_mimetype is False or (mimetype in MIME["xls"] or mimetype in MIME["xlsx"])
                ):
                    try:
                        self.df_rows = pd.read_excel(self.filepath_or_buffer, dtype="object", **self.kw_pandas_read)
                    except ValueError:
                        self.file_err.append(ERR_MSG["WRONG_CONTENT_UNDETERMINED"])
                elif ext in ["csv", "txt"] and (
                    self.check_mimetype is False or (mimetype in MIME["csv"] or mimetype in MIME["txt"])
                ):
                    try:
                        # check n rows if using skiprows, pandas fails if I use skiprows=1 but there is only one row
                        self.df_rows = pd.read_csv(self.filepath_or_buffer, dtype="object", **self.kw_pandas_read)
                    except pd.errors.EmptyDataError:
                        self.file_err.append(ERR_MSG["NODATA"].format(self.sheet_name + 1))
                    except pd.errors.ParserError as e:
                        self.file_err.append(
                            ERR_MSG["PARSE_ERR"].format(
                                self.kw_pandas_read.get("sep", self.kw_pandas_read.get("delimiter", ",")), e
                            )
                        )
                elif ext in ["zip"] and (self.check_mimetype is False or (mimetype in MIME["zip"])):
                    import geopandas

                    # decompress everything into temp dir and then read with geopandas
                    with tempfile.TemporaryDirectory() as tmpdir:
                        core_file = ""
                        files_ext_necessary = ["shp", "dbf", "prj", "shx"]
                        files_ext = []
                        all_files = True
                        bad_zip = False
                        zip_max_size = (
                            settings.WEBIX_VALIDATOR_ZIP_MAX_SIZE
                            if hasattr(settings, "WEBIX_VALIDATOR_ZIP_MAX_SIZE")
                            else ZIP_MAX_SIZE
                        )

                        # a file that is not a zip, or a member whose CRC does not match, is a validation error
                        try:
                            with zipfile.ZipFile(self.filepath_or_buffer) as zp:
                                # only the files of the shapefile reach the disk, and only if their size stays under
                                # the limit (a small archive can grow to fill the disk or the memory of the worker)
                                members = [
                                    info
                                    for info in zp.infolist()
                                    if os.path.splitext(info.filename)[-1].lower().lstrip(".") in SHAPEFILE_EXTENSIONS
                                ]
                                too_large = sum(info.file_size for info in members) > zip_max_size

                                for info in members:
                                    ext_file = os.path.splitext(info.filename)[-1].lower().lstrip(".")
                                    files_ext.append(ext_file)
                                    if too_large:
                                        continue
                                    # extract cleans the name of the member ('..', absolute paths): the shapefile
                                    # is read where it has been written, never at the raw name
                                    extracted_file = zp.extract(info, tmpdir)
                                    if ext_file == "shp":
                                        core_file = extracted_file
                        except zipfile.BadZipFile:
                            bad_zip = True

                        for ex in files_ext_necessary:
                            if ex not in files_ext:
                                all_files = False
                        root = os.path.realpath(tmpdir)
                        if core_file != "" and os.path.commonpath([os.path.realpath(core_file), root]) != root:
                            core_file = ""

                        if bad_zip:
                            self.file_err.append(ERR_MSG["ZIP_BAD"])
                        elif too_large:
                            self.file_err.append(ERR_MSG["ZIP_TOO_LARGE"].format(zip_max_size))
                        elif core_file != "" and all_files:
                            df_rows = geopandas.read_file(core_file)
                            self.srid = df_rows.crs.to_epsg()
                            str_csv = df_rows.to_csv(index=False)
                            str_csv = str_csv.replace(".0,", ",")
                            self.df_rows = pd.read_csv(io.StringIO(str_csv), dtype="object")
                            # convert wkt to ewkt
                            # self.df_rows['geometry'] = 'SRID=' + str(self.srid) + ';' +
                            #                             self.df_rows['geometry'].astype(str)
                            # FIX: changed to a LAMBDA because sometimes it requires too much ram to do the astype
                            self.df_rows["geometry"] = self.df_rows["geometry"].apply(
                                lambda x: "SRID=" + str(self.srid) + ";" + x
                            )

                        else:
                            self.file_err.append(ERR_MSG["ZIP_SHP"])
                else:
                    self.file_err.append(ERR_MSG["WRONG_TYPE"].format(mimetype))

    def _validate_rows(self, save: bool = False) -> bool:
        """
        Loop over each file/dataframe rows and run the row validation (_validate_row)
        :param save: Boolean, if True save the validated form
        :return: Boolean: False if no row has errors
        """

        self.errors = []
        self.warnings = []
        # insert unique_together as control
        self._unique_together_check()

        for row in self.df_rows.itertuples(index=True, name="Row"):
            row_dict = row._asdict()
            instance = self._validate_row(row_dict, save=save)
            self.postprocess_record(instance, save)

        if self.pass_warning or save:
            return len(self.errors) == 0
        else:
            return len(self.errors) == 0 and len(self.warnings) == 0
        # for nr,row_dict in enumerate(iter(df_rows.to_dict(orient='record'))):
        #   nr+=1
        #   errors_row = validate_row(form_class,row_dict,save)
        #   if len(errors_row)>0:
        #     errors['rows'][nr] = errors_row

    def validate(self, save: str | None = None) -> dict:
        """
        Run the file validation, file level validation (_base_validation) and then each row validation (_validate_rows)
        :param save: None|'ROW'|'FULL'
            None: default, don't save nothing
            ROW: save each valid row after the form validation
            FULL: save all at the end, only in all the rows are validated without errors
        :return: {valid:True/False, errors:[item_error_dict], nerrors: number_of_errors, meta: infile_metadata}
            con item_error_dict={pos: row_number_or_other_position, field: field_name, mess: error_message}
        """

        self.get_dataframe()

        if not self.is_initialized:
            self._base_validation()

        if self.file_err:
            self.errors = self.__return_file_errors()
            self.warnings = []
            return {
                "valid": False,
                "errors": self.errors,
                "nerrors": len(self.errors),
                "warnings": self.warnings,
                "nwarnings": len(self.warnings),
                "meta": self.meta,
            }

        if save and save not in ["ROW", "FULL"]:
            raise TypeError(_("Validate save mode are ROW | FULL"))

        if save is None:
            valid = self._validate_rows(save=False)

        elif save == "ROW":
            valid = self._validate_rows(save=True)

        elif save == "FULL":
            if self._validate_rows(save=False):
                valid = self._validate_rows(save=True)
            else:
                valid = False

        file_saved = None

        if not valid:
            if self.pass_warning and len(self.errors) == 0:
                self.warnings = []
                valid = True
            elif not self.pass_warning and len(self.warnings) > 0 and len(self.errors) == 0:
                # salvo il file
                file_saved = ImportFile(allegato=self.filepath_or_buffer)
                file_saved.save()

        return {
            "valid": valid,
            "errors": self.errors,
            "nerrors": len(self.errors),
            "warnings": self.warnings,
            "nwarnings": len(self.warnings),
            "meta": self.meta,
            "id_file": file_saved.id if file_saved is not None else None,
        }


class ImportValidatorAppendOut(ImportValidator):
    def validate(self, save: str | None = None) -> dict:
        self.buffer: list[models.Model] = []
        return super(ImportValidatorAppendOut, self).validate(save)

    def postprocess_record(self, instance: models.Model | None, save: bool):
        if instance is not None:
            self.buffer.append(instance)
