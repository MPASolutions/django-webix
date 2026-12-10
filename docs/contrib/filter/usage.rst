Filter
======

The ``django_webix.contrib.filter`` module provides a visual query builder that allows users
to create, save, and apply complex filters to any model. Filters are stored in the database
and can be shared between users with configurable visibility.


Installation
------------

.. image:: /static/screens/contrib_filter.png
   :alt: A list of books in the demo with the Advanced filter button over the columns, which opens the query builder and the saved filters

In the demo (menu Contrib, Saved filters) the list of the books gets the filters by its own url:

.. literalinclude:: ../../../demo/library/examples/contrib_filter.py
   :language: python
   :start-after: # [start-list]
   :end-before: # [end-list]


.. code-block:: bash

    $ pip install "django-webix[filter]"

The ``filter`` extra requires ``django-dal>=26.10.0`` (its models and managers): install it first from the MPA
Solutions repository (see :doc:`/ref/configuration`), since the package with the same name on PyPI is an unrelated
older release that does not work with current Django.
``django-filtersmerger`` (the filters applied to the lists) is a dependency of ``django-webix``. Add ``'django_dal'``
and ``'django_filtersmerger'`` to ``INSTALLED_APPS``.

The filters use ``django.contrib.postgres``: the database must be PostgreSQL. The extra installs its driver,
``psycopg[binary]>=3.3``; a project that installs ``psycopg`` built from source can keep it.


Configuration
-------------

Add to ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        'django_webix.contrib.filter',
        # ...
    ]

Add URLs:

.. code-block:: python

    from django.urls import path, include

    urlpatterns = [
        # ...
        path('django-webix-filter/', include('django_webix.contrib.filter.urls')),
        # ...
    ]

Run migrations:

.. code-block:: bash

    $ python manage.py migrate


Settings
--------

Configure the filter module in your ``settings.py``:

.. code-block:: python

    from django_webix.contrib.filter.enums import FilterVisibility

    DJANGO_WEBIX_FILTER = {
        'models': {
            'myapp.product': {
                'fields': ['name', 'price', 'category', 'is_active'],
                'initial': True,
            },
            'myapp.order': {
                'fields': ['number', 'status', 'total', 'created_date'],
                'initial': True,
            },
        },
        'visibility': {
            'Admin': {
                'default': FilterVisibility.PUBLIC,
                'choices': [
                    FilterVisibility.PUBLIC,
                    FilterVisibility.PRIVATE,
                    FilterVisibility.RESTRICTED,
                ],
            },
            'Staff': {
                'default': FilterVisibility.PRIVATE,
                'choices': [
                    FilterVisibility.PRIVATE,
                    FilterVisibility.RESTRICTED,
                ],
            },
        },
        'shared_edit_groups': {
            'Admin': {
                'default': True,
            },
        },
    }


Settings Reference
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Key
     - Description
   * - ``models``
     - Dictionary of models that can be filtered. Each key is ``app_label.model_name``.
       ``fields`` lists the filterable fields, ``exclude`` the fields to leave out; with both
       or neither, every field is offered. ``initial: False`` removes the model from the list
       a new filter starts from, while it stays reachable through relations; by default it
       is listed. A relation is offered only if its target model is in ``models`` too.
   * - ``AUTOCOMPLETE_LIMITS``
     - Number of suggestions shown by the autocomplete of the filter values. Default ``30``.
   * - ``visibility``
     - Per-group configuration for filter visibility. ``default`` sets the initial visibility
       when creating a filter. ``choices`` limits the available visibility options.
   * - ``shared_edit_groups``
     - Per-group configuration for shared editing. When ``default`` is ``True``, filters
       created by users in that group can be edited by other group members.


Visibility Levels
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Level
     - Description
   * - ``public``
     - Visible to all users.
   * - ``private``
     - Visible only to the creator and users in the same group (when ``shared_edit_group``
       is enabled).
   * - ``restricted``
     - Visible only to the creator, assigned groups, and users in the same group (when
       ``shared_edit_group`` is enabled).


WebixFilter Model
-----------------

Saved filters are stored in the ``WebixFilter`` model:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Description
   * - ``title``
     - Filter name.
   * - ``description``
     - Optional description.
   * - ``model``
     - Target model as ``app_label.model_name``.
   * - ``filter``
     - JSON field containing the filter rules.
   * - ``insert_user``
     - The user who created the filter.
   * - ``visibility``
     - One of ``public``, ``private``, ``restricted``.
   * - ``assignees_groups``
     - M2M to ``auth.Group`` for restricted visibility.
   * - ``shared_edit_group``
     - Whether users in the same group can edit this filter.
   * - ``temporary``
     - Whether this is a temporary filter (auto-created, not saved by user).

Methods:

.. code-block:: python

    filter_instance.get_model_class()       # Returns the Django model class
    filter_instance.get_query()             # Returns a Q object
    filter_instance.get_queryset_filtered() # Returns the filtered queryset


Applying Filters Programmatically
----------------------------------

.. code-block:: python

    from django_webix.contrib.filter.models import WebixFilter

    # Get a saved filter
    my_filter = WebixFilter.objects.get(title='Active Products')

    # Get the filtered queryset
    queryset = my_filter.get_queryset_filtered()

    # Or get just the Q object for combining
    q = my_filter.get_query()
    queryset = Product.objects.filter(q & Q(price__gt=100))
