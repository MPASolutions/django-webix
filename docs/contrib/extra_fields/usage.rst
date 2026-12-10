Extra fields
============

The ``django_webix.contrib.extra_fields`` module lets an administrator add fields to a model from
the admin, without a migration. The definition of a field is a row of ``ModelField``; the value of a
field for a record is a row of ``ModelFieldValue``, kept as text and joined to the record with a
generic relation. Querysets, admin forms and admin lists of the model then work with the extra
fields as with its own.


Configuration
-------------

Add the app after ``django.contrib.contenttypes`` and run its migrations (app label
``dwextra_fields``):

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django.contrib.contenttypes',
        'django_webix',
        'django_webix.contrib.admin',
        'django_webix.contrib.extra_fields',
        # ...
    ]

.. code-block:: bash

    $ python manage.py migrate

Include its URLs without a namespace: the inline of the values asks ``dwextra_fields.modelfield.config``
for the widget of each field.

.. code-block:: python

    from django.urls import include, path

    urlpatterns = [
        # ...
        path('django-webix-extra-fields/', include('django_webix.contrib.extra_fields.urls')),
    ]

The models are built on ``DALModel`` when ``django_dal`` is installed, on Django's ``Model``
otherwise.

``WEBIX_EXTRA_FIELDS_ENABLE_CACHE`` keeps the definitions in the cache (see `Cache`_).


Enabling a model
----------------

A model accepts extra fields when it inherits ``ExtraFieldsModel``:

.. code-block:: python

    from django.db import models
    from django_webix.contrib.extra_fields.models_mixin import ExtraFieldsModel


    class Magazine(ExtraFieldsModel):
        title = models.CharField(max_length=255)

``ExtraFieldsModel`` is abstract and adds two attributes:

* ``objects``, an ``ExtraFieldsManager``: its querysets carry the extra fields (see
  `Querying`_). A model that declares its own ``objects`` must derive that manager from
  ``ExtraFieldsManager``, or the extra fields disappear from its querysets;
* ``extra_fields``, the ``GenericRelation`` to the values of the record.


Defining a field
----------------

A field is a ``ModelField``:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Field
     - Description
   * - ``content_type``
     - The model. The admin form offers only the models that inherit ``ExtraFieldsModel``.
   * - ``label``
     - Name shown to the user: it becomes the ``verbose_name`` of the field.
   * - ``field_name``
     - Name of the field in querysets and lists. It starts with a letter and holds letters, digits,
       ``_`` and ``-``. It is unique for the model, and ``save()`` raises ``Exception`` when the
       model already has a real field with that name.
   * - ``field_type``
     - ``IntegerField``, ``FloatField``, ``BooleanField``, ``CharField`` or ``DateField``. It
       chooses the cast in the queryset, the validation of the value and the widget of the inline.
   * - ``related_to``
     - Model of a ``ForeignKey`` field. ``ForeignKey`` is not among the types offered, so the field
       stays empty.
   * - ``locked``
     - Stored and returned by the config view; the package does not act on it.

A field can have a list of choices: one ``ModelFieldChoice`` per choice, with a ``key`` and a
``value``, unique by ``key`` within the field. With choices the inline shows a combo instead of the
widget of the type: the combo shows the ``key`` and stores the ``value``. The filter of the list
column offers the choices the other way round, showing the ``value`` and filtering on the ``key``,
so it finds the stored values only when ``key`` and ``value`` are equal.

``ModelFieldAdmin`` edits the fields, with the choices in a tabular inline. The package does not
register it: register it on the admin site that should show it.

In the demo (menu Contrib, Extra field definitions):

.. literalinclude:: ../../../demo/library/examples/contrib_extra_fields.py
   :language: python
   :start-after: # [start-fields]
   :end-before: # [end-fields]

.. image:: /static/screens/contrib_extra_fields_definitions.png
   :alt: The definitions of the extra fields in the demo: three fields of library | member with their names and types

``ModelFieldAdmin`` is open only to superusers and has no delete. On an existing field the update
form disables the model, the name, the type and ``related_to`` in the page, so that the values
already stored keep their meaning. The form fields stay editable on the server: a request built by
hand changes them.


Where the fields appear
-----------------------

Model ``_meta``
    At startup ``ExtraFieldsConfig.ready()`` adds every ``ModelField`` to its model as a private,
    non concrete field: the class of its type mixed with ``NotDbColumnField``, ``blank`` and
    ``null``, with the label as ``verbose_name``. Lists and forms find label and type there, and
    ``makemigrations`` does not see them. The step is skipped while ``makemigrations`` or a
    ``migrate`` command runs and while the table of ``ModelField`` does not exist yet. A field
    defined after startup reaches ``_meta`` only when the processes restart.

Querysets
    Every queryset of ``objects`` annotates each extra field of the model under its
    ``field_name`` (see `Querying`_). This part reads the definitions at every queryset, or from
    the cache, so a new field is there at once.

Admin forms
    ``ModelWebixAdmin.get_inlines()`` adds ``ModelFieldValueInline`` to the inlines of a model that
    inherits ``ExtraFieldsModel``, when at least one ``ModelField`` exists for it. Each row picks a
    field and its value; the inline asks the config view for the widget of the field and replaces
    the text input with it (a text input for numbers and text, a datepicker, a checkbox, a combo
    when the field has choices). The value is required and is validated with the Django form field
    of its type, then stored as typed, without normalization: the cast of the queryset reads that
    text. To empty a value delete its row. The same field can be filled only once per record. A view that is not an admin adds the inline
    itself; ``has_model_fields(model)`` tells whether the model has any field to fill.

Admin lists
    ``ModelWebixAdmin.get_list_display()`` appends one column per extra field after the columns
    of ``list_display``, ordered by ``field_name``, hidden until the user shows it and sized on its
    content.

The members of the demo (menu Contrib, Extra fields) are an ordinary registration; their extra fields are columns
hidden at first, shown from the menu of the header of the checkbox column:

.. literalinclude:: ../../../demo/library/examples/contrib_extra_fields.py
   :language: python
   :start-after: # [start-member]
   :end-before: # [end-member]

.. image:: /static/screens/contrib_extra_fields.png
   :alt: The members in the admin of the demo: name, email, city and date joined, the extra fields hidden until shown from the column menu


Querying
--------

``ExtraFieldsManager.get_queryset()`` annotates each field with the value of the record, cast to
the Django field of its type:

.. code-block:: python

    Cast(Min("extra_fields__value", filter=Q(extra_fields__model_field_id=<pk>)), IntegerField())

The extra fields are then used like the others:

.. code-block:: python

    Magazine.objects.filter(pages__gte=100).order_by("pages")
    Magazine.objects.values("title", "pages")

The annotation is an aggregate, so every queryset of ``objects`` groups by the record.
``Magazine.objects.no_extra_fields()`` returns the queryset without the annotations, for the
queries that do not need them. ``add_extra_fields_to_queryset(queryset)`` adds the annotations to
a queryset built another way.

``ExtraFieldsQuerySet`` lets an annotation take the name of a non concrete field of the model;
Django refuses it on every field. The name of a real field is still refused.


Cache
-----

With ``WEBIX_EXTRA_FIELDS_ENABLE_CACHE = True`` the definitions of every model live in the cache
key ``django_webix_extra_fields``: pk, name, type, label, ``related_to``, ``locked`` and the
choices of each field.
The queryset annotations, the list columns, the list filters and ``ready()`` read them from there.
``ready()`` fills the key when it is empty; saving or deleting a ``ModelField`` or a
``ModelFieldChoice`` rebuilds it. The signals that rebuild it exist only when the setting is on at
startup.

The key is written with the default timeout of the cache backend (300 seconds unless ``TIMEOUT``
says otherwise), and nothing fills it again when it expires: from then on the querysets lose the
extra fields, and the lists lose their columns and filter choices, until a ``ModelField`` or a
``ModelFieldChoice`` is saved or the processes restart. With the cache on, give the backend
``'TIMEOUT': None``.

The rebuild reaches the other processes only through a cache they share: with a per process cache
such as ``LocMemCache`` each process keeps the definitions it read first.


Config view
-----------

``GET <prefix>extra_fields/model_field/<pk>/config`` (name ``dwextra_fields.modelfield.config``)
needs a logged in user and returns the widget of a field:

.. code-block:: json

    {"widget": "IntegerField", "locked": false, "options": [{"id": "...", "value": "..."}]}

``options`` lists the choices of the field, with the ``value`` of the choice as ``id`` and its
``key`` as ``value``; it is empty for a field without choices.
