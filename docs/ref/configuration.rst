Configuration
==============

Installation
------------

``django-webix`` is available on `PyPI <https://pypi.python.org/pypi/django-webix/>`_:

.. code-block:: bash

    $ pip install django-webix


Setup
-----

INSTALLED_APPS
~~~~~~~~~~~~~~

Add ``django_webix`` to your ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        # ...
    ]

URLs
~~~~

Add ``django-webix`` URLconf to your project ``urls.py`` file:

.. code-block:: python

    from django.urls import path, include

    urlpatterns = [
        # ...
        path('django-webix/', include('django_webix.urls')),
        # ...
    ]

Templates
~~~~~~~~~

Add internationalization to ``TEMPLATES``:

.. code-block:: python

    TEMPLATES = [
        {
            # ...
            'OPTIONS': {
                'context_processors': [
                    # ...
                    'django.template.context_processors.i18n',
                ],
            },
        },
    ]

Static Files
~~~~~~~~~~~~

Include ``webix static files`` folder in your Django staticfiles configuration:

.. code-block:: python

    STATICFILES_FINDERS = (
        'django.contrib.staticfiles.finders.FileSystemFinder',
        'django.contrib.staticfiles.finders.AppDirectoriesFinder',
    )
    STATICFILES_DIRS = (
        os.path.join(BASE_DIR, 'staticfiles'),
    )
    STATIC_URL = '/static/'


Configuration Variables
-----------------------

Required Settings
~~~~~~~~~~~~~~~~~

These settings **must** be defined in your ``settings.py``:

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Setting
     - Example
     - Description
   * - ``WEBIX_LICENSE``
     - ``'PRO'``
     - Webix license type. Set to ``'PRO'`` for Webix PRO features (required for
       ``ModelMultipleChoiceField`` / ``multicombo`` widget) or ``'FREE'`` for the open-source version.
   * - ``WEBIX_VERSION``
     - ``'9.4.0'``
     - The version of the Webix JS library being used. This affects date picker behavior and
       other version-specific rendering.
   * - ``WEBIX_CONTAINER_ID``
     - ``'content_right'``
     - The DOM element ID where Webix views are rendered. This must match the ``id`` of the
       container element in your base HTML template.

Optional Settings
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Setting
     - Default
     - Description
   * - ``WEBIX_OVERLAY_CONTAINER_ID``
     - Same as ``WEBIX_CONTAINER_ID``
     - The DOM element ID used for overlay (loading) indicators. Defaults to the same value
       as ``WEBIX_CONTAINER_ID``.
   * - ``WEBIX_FONTAWESOME_CSS_URL``
     - ``'fontawesome/css/all.min.css'``
     - Path to the Font Awesome CSS file (relative to ``STATIC_URL``).
   * - ``WEBIX_FONTAWESOME_VERSION``
     - ``'5.13.1'``
     - Font Awesome version string.
   * - ``WEBIX_HISTORY_ENABLE``
     - ``False``
     - Enable browser history integration for Webix SPA navigation. When ``True``, URL changes
       are pushed to the browser history, enabling back/forward navigation.
   * - ``DEBUG_WEBIX``
     - ``False``
     - Enable debug mode for django-webix. Shows additional logging and debug information.
   * - ``WEBIX_MULTIPLE_DELETE_CONFIRMATION``
     - ``True``
     - Whether to show a confirmation dialog before bulk delete actions. Set to ``False`` to
       skip confirmation.
   * - ``WEBIX_ESCAPE_DATATABLES``
     - ``True``
     - Every datatable and treetable, also the ones written by hand in a template, shows the values of its columns
       without ``template`` as text. A column that receives HTML written on purpose by the code is marked
       ``html: true``; older versions ignore the key, so it can be added before upgrading. ``False`` writes the values
       as HTML again, also in the lists of the package and in ``escape_datatable_columns``. The setting is read
       inside the template fragment cached as ``dwx_webix_ext`` for 86400 seconds: after changing it, clear the
       cached fragments of the package (the cache keys starting with ``template.cache.dwx_``), or the pages keep
       the previous behaviour until the fragment expires.
   * - ``WEBIX_PROTECTED_LOOKUPS``
     - see below
     - Models and fields that the lookups sent by the client never reach: filters and ``to_field``
       of the autocomplete, ``filters`` and ``LOCKEDFILTER`` outside a Webix list (a list allows only
       the paths it declares). The password is always refused, whatever this setting says.
   * - ``WEBIX_VALIDATOR_ZIP_MAX_SIZE``
     - ``524288000`` (500 MB)
     - Bytes that the files of a zipped shapefile can take once extracted by the import validator. A
       larger archive is refused before anything is written on disk (see the validator documentation).


Protected lookups
~~~~~~~~~~~~~~~~~

``WEBIX_PROTECTED_LOOKUPS`` is a dict with three keys:

- ``models``: labels of the models a lookup can never enter. Default: the OAuth2 models of
  ``django-oauth-toolkit`` (read from the ``OAUTH2_PROVIDER_*_MODEL`` settings), ``sessions.Session``
  and ``authtoken.Token``. The autocomplete never lists these models.
- ``fields``: label of a model and the fields a lookup can never reach. Default: ``email``,
  ``last_login``, ``is_superuser`` and ``is_staff`` of ``AUTH_USER_MODEL``.
- ``allowed``: label of the model of the request and the paths let through anyway, with any lookup
  after them, in the ``to_field`` and in the ``query_string`` filters of the autocomplete. The search
  by term of the autocomplete is not a client lookup: it uses the ``autocomplete_search_fields`` of the
  model and does not depend on this key. Default: none.

.. warning::

    A key you set **replaces** its default, it does not add to it; the keys you do not set keep their
    default. Setting ``fields`` for one of your models drops the protection of ``email``,
    ``last_login``, ``is_superuser`` and ``is_staff`` of the user, setting ``models`` drops the tokens
    and the sessions. To extend a key, write its default again next to your labels.

.. code-block:: python

    WEBIX_PROTECTED_LOOKUPS = {
        # the default of the key is written again: the fields of the user stay protected
        'fields': {
            'users.user': ['email', 'last_login', 'is_superuser', 'is_staff'],
            'shop.customer': ['tax_code'],
        },
        # to_field and query_string of the autocomplete of the users can use the email
        'allowed': {'users.user': ['email']},
    }

A field of ``fields`` is compared with the model that **defines** it. A field inherited from a parent
of a multi-table inheritance belongs to the parent: write it under the label of the parent, the label
of the child protects nothing. A proxy shares the table of its concrete model, so in ``models`` and in
``fields`` the label of a proxy stands for its concrete model and protects it with all its proxies.
The keys of ``allowed`` are the label of the model of the request as it is, proxy included.


Complete Minimal ``settings.py`` Example
----------------------------------------

.. code-block:: python

    import os

    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    INSTALLED_APPS = [
        'django.contrib.admin',
        'django.contrib.auth',
        'django.contrib.contenttypes',
        'django.contrib.sessions',
        'django.contrib.messages',
        'django.contrib.staticfiles',
        'django_webix',
        # your apps...
    ]

    TEMPLATES = [
        {
            'BACKEND': 'django.template.backends.django.DjangoTemplates',
            'DIRS': [os.path.join(BASE_DIR, 'templates')],
            'APP_DIRS': True,
            'OPTIONS': {
                'context_processors': [
                    'django.template.context_processors.debug',
                    'django.template.context_processors.request',
                    'django.contrib.auth.context_processors.auth',
                    'django.contrib.messages.context_processors.messages',
                    'django.template.context_processors.i18n',
                ],
            },
        },
    ]

    STATICFILES_FINDERS = (
        'django.contrib.staticfiles.finders.FileSystemFinder',
        'django.contrib.staticfiles.finders.AppDirectoriesFinder',
    )
    STATICFILES_DIRS = (
        os.path.join(BASE_DIR, 'staticfiles'),
    )
    STATIC_URL = '/static/'

    # django-webix configuration
    WEBIX_LICENSE = 'PRO'
    WEBIX_VERSION = '9.4.0'
    WEBIX_CONTAINER_ID = 'content_right'
    WEBIX_FONTAWESOME_CSS_URL = 'fontawesome/css/all.min.css'
    WEBIX_FONTAWESOME_VERSION = '5.13.1'
    WEBIX_HISTORY_ENABLE = True
