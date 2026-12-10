Validator
=========

The ``django_webix.contrib.validator`` module provides ``ImportValidator``, a utility class for
validating and importing data from Excel (``.xlsx``, ``.xls``), CSV, text, and shapefile (``.zip``)
files into Django models. It uses Django forms for row-by-row validation and pandas for file
parsing.


Installation
------------

.. image:: /static/screens/contrib_validator.png
   :alt: The import page of the demo: links to the sample files, the file upload, the choice between Check only and Check and import


.. code-block:: bash

    $ pip install "django-webix[validator]"

The ``validator`` extra installs ``pandas`` and ``numpy`` (every file), ``openpyxl`` (``.xlsx``), ``xlrd`` (``.xls``)
and ``geopandas`` (shapefiles).


Configuration
-------------

Add to ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix.contrib.validator',
        # ...
    ]

Run migrations (creates the ``ImportFile`` model used for storing files with warnings):

.. code-block:: bash

    $ python manage.py migrate


Supported File Formats
----------------------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Format
     - MIME Types
   * - ``.xlsx``
     - ``application/vnd.openxmlformats-officedocument.spreadsheetml.sheet``
   * - ``.xls``
     - ``application/vnd.ms-excel`` and variants
   * - ``.csv``
     - ``text/csv``, ``application/csv`` and variants
   * - ``.txt``
     - ``text/plain``, ``text/tab-separated-values``
   * - ``.zip``
     - Shapefile archives (must contain ``.shp``, ``.dbf``, ``.prj``, ``.shx``)


Basic Usage
-----------

Using a Form
~~~~~~~~~~~~

Define a Django form that maps to the columns in your file. Each form field corresponds to a
column. The ``ImportValidator`` matches columns by label (or field name).

.. code-block:: python

    from django import forms
    from django_webix.contrib.validator.utils import ImportValidator


    class ProductImportForm(forms.Form):
        name = forms.CharField(max_length=100)
        price = forms.DecimalField(max_digits=10, decimal_places=2)
        category = forms.ModelChoiceField(queryset=Category.objects.all())
        is_active = forms.BooleanField(required=False, initial=True)

        def save(self):
            return Product.objects.create(
                name=self.cleaned_data['name'],
                price=self.cleaned_data['price'],
                category=self.cleaned_data['category'],
                is_active=self.cleaned_data['is_active'],
            )


    validator = ImportValidator('products.xlsx', ProductImportForm)
    result = validator.validate(save='FULL')

    if result['valid']:
        print(f"Import successful: {result['meta']}")
    else:
        for error in result['errors']:
            print(f"Row {error['pos']}, field '{error['field']}': {error['mess']}")

Using a ModelForm
~~~~~~~~~~~~~~~~~

You can use a ``ModelForm`` for automatic field mapping:

.. code-block:: python

    from django import forms
    from myapp.models import Product


    class ProductImportForm(forms.ModelForm):
        class Meta:
            model = Product
            fields = ['name', 'price', 'category', 'is_active']

        def clean_price(self):
            value = self.cleaned_data['price']
            if value < 0:
                raise forms.ValidationError("Price must be positive")
            return value


    validator = ImportValidator('products.xlsx', ProductImportForm)
    result = validator.validate(save='FULL')

Using a Model Directly
~~~~~~~~~~~~~~~~~~~~~~

You can pass a Django ``Model`` class directly. The validator will auto-generate a ``ModelForm``:

.. code-block:: python

    from myapp.models import Product

    # All fields
    validator = ImportValidator('products.xlsx', Product)

    # Specific fields only
    validator = ImportValidator('products.xlsx', Product, field_names=['name', 'price'])


Constructor Parameters
----------------------

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Parameter
     - Default
     - Description
   * - ``filepath_or_buffer``
     -
     - File path string, file-like buffer, or Django ``InMemoryUploadedFile``.
   * - ``template``
     -
     - A ``Form``, ``ModelForm``, or ``Model`` class used for validation.
   * - ``field_names``
     - ``None``
     - List of field names for auto-generated ``ModelForm`` (when passing a ``Model``).
       Defaults to ``'__all__'``.
   * - ``fixpos``
     - ``False``
     - If ``True``, columns must match the form fields in exact position and order.
       If ``False``, columns are matched by name regardless of position.
   * - ``initial_as_default``
     - ``True``
     - Use field ``initial`` values as defaults for non-required fields when the cell
       is empty.
   * - ``label_as_colname``
     - ``True``
     - Match columns by field ``label`` (slugified). If ``False``, match by field name.
   * - ``pass_warning``
     - ``False``
     - If ``True``, warnings do not prevent validation from being considered valid.
   * - ``check_mimetype``
     - ``True``
     - Validate file MIME type using ``python-magic``. Set to ``False`` to skip
       MIME type validation.
   * - ``**kw_pandas_read``
     -
     - Additional keyword arguments passed to ``pandas.read_excel()`` or
       ``pandas.read_csv()``. Common options: ``sheet_name``, ``header``,
       ``skiprows``, ``sep``.


Configuration Methods
---------------------

All configuration methods must be called **before** ``validate()``.

``set_filters(**kwargs)``
~~~~~~~~~~~~~~~~~~~~~~~~~

Filter rows before validation. Only rows matching the filter are processed.

.. code-block:: python

    # Simple value match
    validator.set_filters(region='IT')

    # Multiple values (OR)
    validator.set_filters(region=['IT', 'DE', 'FR'])

    # Regex match
    validator.set_filters(code={'regex': r'^PRD-\d+'})

    # Exact match (bypass list logic)
    validator.set_filters(status={'plain': 'active'})

``set_constant_fields(**kwargs)``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Set constant values injected into every row. These fields are not expected as columns in the
file.

.. code-block:: python

    # Set the import user and year for all rows
    validator.set_constant_fields(
        imported_by=request.user,
        year=2024,
    )

``set_extra_options(**kwargs)``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pass extra data to the form. Accessible inside the form as ``self.extra_options``.

.. code-block:: python

    validator.set_extra_options(
        campaign=campaign_instance,
        default_warehouse=warehouse,
    )

    # In the form:
    class MyForm(forms.Form):
        # ...
        def save(self):
            campaign = self.extra_options['campaign']
            # ...

``set_unique_together(unique_together)``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Define uniqueness constraints checked across all rows in the file.

.. code-block:: python

    validator.set_unique_together({
        'errors': [
            ['code', 'year'],           # Duplicate code+year raises error
        ],
        'warnings': [
            ['name', 'category'],       # Duplicate name+category raises warning
        ],
    })


Save Modes
----------

The ``validate(save)`` method accepts three save modes:

.. list-table::
   :header-rows: 1
   :widths: 15 85

   * - Mode
     - Behavior
   * - ``None``
     - Validate only. No data is saved. Default.
   * - ``'ROW'``
     - Save each valid row immediately after validation. Invalid rows are skipped.
   * - ``'FULL'``
     - Validate all rows first. If all rows are valid, run a second pass that saves.
       If any row has errors, nothing is saved.


Return Value
------------

``validate()`` returns a dictionary:

.. code-block:: python

    {
        'valid': True,              # Boolean: overall validation result
        'errors': [...],            # List of error dicts
        'nerrors': 0,               # Number of errors
        'warnings': [...],          # List of warning dicts
        'nwarnings': 0,             # Number of warnings
        'meta': {
            'filename': 'file.xlsx',
            'sheet': 1,
        },
        'id_file': None,            # UUID of saved ImportFile (when warnings exist)
    }

When the file itself is refused (wrong type, unreadable, missing columns), the dictionary has no
``id_file`` key: read it with ``result.get('id_file')``.

Each error/warning dict has the structure:

.. code-block:: python

    {
        'pos': 3,                   # Row number in the file, 'GENERALE' for file-level errors
        'field': 'price',           # Field name ('File' for file-level errors)
        'value': '-5',              # The invalid value
        'mess': 'Price must be positive',  # Error message
    }


Postprocessing
--------------

Override ``postprocess_record()`` to execute logic after each row is validated/saved:

.. code-block:: python

    class MyValidator(ImportValidator):
        def postprocess_record(self, instance, save):
            if instance and save:
                instance.update_computed_fields()


Collecting Saved Instances
--------------------------

``ImportValidatorAppendOut`` collects in ``buffer`` every instance returned by the rows, saved or
not. With a ``ModelForm`` the validation pass returns unsaved instances (``save(commit=False)``),
so with ``save='FULL'`` the buffer holds the unsaved instances of the first pass followed by the
saved ones of the second. To keep only the saved instances, collect them when ``save`` is true:

.. code-block:: python

    from django_webix.contrib.validator.utils import ImportValidatorAppendOut

    class SavedProductsValidator(ImportValidatorAppendOut):
        def postprocess_record(self, instance, save):
            if save:
                super().postprocess_record(instance, save)

    validator = SavedProductsValidator('products.xlsx', ProductForm)
    result = validator.validate(save='FULL')

    if result['valid']:
        for product in validator.buffer:
            print(f"Saved: {product}")


Shapefile Import
----------------

ZIP files containing shapefiles (``.shp``, ``.dbf``, ``.prj``, ``.shx``) are automatically
detected and read using ``geopandas``. The geometry column is converted to EWKT format with
the SRID from the ``.prj`` file.

Only the files of the shapefile (``.shp``, ``.dbf``, ``.prj``, ``.shx``, ``.cpg``) are extracted, the
other files of the archive are ignored. When they exceed ``WEBIX_VALIDATOR_ZIP_MAX_SIZE`` bytes once
extracted (default 500 MB) the file is refused before anything is written on disk. The shapefile is
read where the extraction wrote it, inside a temporary directory, whatever the names of the members
(``../`` included). A file that is not a zip, or a member whose content does not match its CRC, is a
validation error of the file.

Use a form with a ``GeometryField`` to import spatial data:

.. code-block:: python

    from django.contrib.gis import forms

    class ParcelImportForm(forms.Form):
        code = forms.CharField(max_length=20)
        area = forms.DecimalField()
        geometry = forms.GeometryField(required=False)

        def save(self):
            return Parcel.objects.create(**self.cleaned_data)

    validator = ImportValidator(uploaded_zip_file, ParcelImportForm)
    result = validator.validate(save='FULL')


Complete Example
----------------

.. code-block:: python

    from django import forms
    from django_webix.contrib.validator.utils import ImportValidator
    from myapp.models import Employee


    class EmployeeImportForm(forms.ModelForm):
        # Extra field (not in model) used for filtering
        department_code = forms.CharField(required=False, label='Department')

        class Meta:
            model = Employee
            fields = ['first_name', 'last_name', 'email', 'hire_date']

        def clean_email(self):
            email = self.cleaned_data['email']
            if Employee.objects.filter(email=email).exists():
                raise forms.ValidationError("Employee with this email already exists")
            return email

        def save(self, commit=True):
            instance = super().save(commit=False)
            instance.company = self.extra_options.get('company')
            if commit:
                instance.save()
            return instance


    def import_employees(filepath, company, year):
        validator = ImportValidator(
            filepath,
            EmployeeImportForm,
            sheet_name=0,
            skiprows=1,
        )

        # Filter only rows for this year
        validator.set_filters(department_code={'regex': r'^[A-Z]{3}$'})

        # Inject company into every form
        validator.set_extra_options(company=company)

        # Set constant values
        validator.set_constant_fields(department_code='')

        # Check uniqueness
        validator.set_unique_together({
            'errors': [['email']],
        })

        # Validate first, then save if all valid
        result = validator.validate(save='FULL')
        return result
