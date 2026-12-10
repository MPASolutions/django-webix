.. _Webix: https://webix.com

Django Webix
============


.. image:: https://badge.fury.io/py/django-webix.svg
    :target: https://badge.fury.io/py/django-webix
    :alt: Version

.. image:: https://travis-ci.org/MPASolutions/django-webix.svg?branch=master
    :target: https://travis-ci.org/MPASolutions/django-webix
    :alt: Build

.. image:: https://readthedocs.org/projects/django-webix/badge/?version=latest
    :target: http://django-webix.readthedocs.org/en/latest/?badge=latest

.. image:: https://codecov.io/gh/MPASolutions/django-webix/branch/master/graph/badge.svg
    :target: https://codecov.io/gh/MPASolutions/django-webix
    :alt: Codecov

.. image:: https://img.shields.io/github/issues/MPASolutions/django-webix.svg
    :target: https://github.com/MPASolutions/django-webix/issues
    :alt: Issues

.. image:: https://img.shields.io/pypi/pyversions/django-webix.svg
    :target: https://img.shields.io/pypi/pyversions/django-webix.svg
    :alt: Py versions

.. image:: https://img.shields.io/badge/license-GPLv3-blue.svg
    :target: https://raw.githubusercontent.com/MPASolutions/django-webix/master/LICENSE
    :alt: License

Use the Webix_ JavaScript UI library with Django

Documentation
-------------

The full documentation is at https://django-webix.readthedocs.io.


Quickstart
----------

Create a new virtualenv:

.. code-block:: bash

    $ python -m venv django-webix
    $ source django-webix/bin/activate


Install Django Webix (it requires Python 3.12 and Django 6.0):

.. code-block:: bash

    $ pip install django-webix

``pip install django-webix`` installs what the generic views, forms, inlines and wizard need, ``django-filtersmerger``
included: the core templates load its ``filtersmerger_utils`` tag library. The package requires
``django-filtersmerger>=26.8.0`` and, in the ``admin`` and ``filter`` extras, ``django-dal>=26.10.0``. Both come from
the MPA Solutions repositories: the packages with the same names on PyPI stop at 1.0.0 and do not work with current
Django. Install them first, then the package:

.. code-block:: bash

    $ pip install "git+ssh://git@gitlab.mpasol.it:11222/devel/django-filtersmerger.git"
    $ pip install "git+ssh://git@gitlab.mpasol.it:11222/devel/django-dal.git"  # admin and filter only
    $ pip install django-webix

The contrib apps under ``django_webix.contrib`` and the optional integrations have their own extras:

- ``admin``: ``django-mptt`` and ``django-dal``, for ``django_webix.contrib.admin``
- ``filter``: ``django-dal``, for ``django_webix.contrib.filter``
- ``sender``: ``celery``, ``requests`` and ``phonenumbers``, for the scheduled sends and the Skebby SMS method of
  ``django_webix.contrib.sender``
- ``commands_manager``: ``celery``, for ``django_webix.contrib.commands_manager``
- ``validator``: ``numpy``, ``pandas``, ``geopandas``, ``xlrd`` and ``openpyxl``, for ``django_webix.contrib.validator``
- ``images``: ``sorl-thumbnail`` and ``pillow``, for the thumbnails of the ``sorl`` image fields in forms and views
- ``twofactor``, ``hijack``, ``modeltranslation``: ``django-two-factor-auth``, ``django-hijack`` and
  ``django-modeltranslation``, used when their app is in ``INSTALLED_APPS``
- ``all``: every extra above, the dependencies of the releases before the split
- ``kora``: the same as ``all``

.. code-block:: bash

    $ pip install "django-webix[admin,filter]"
    $ pip install "django-webix[all]"

``django-extra-views`` is pinned to 0.16.0: its support for Django 6.1 exists only on its unreleased main branch, so
the pin has to be checked again when moving to Django 6.1.

Add ``django-webix`` and ``django-filtersmerger`` to your ``INSTALLED_APPS``

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        'django_filtersmerger',
        # ...
    ]

Add ``django-webix`` URLconf to your project ``urls.py`` file

.. code-block:: python

    from django.urls import path, include

    urlpatterns = [
        # ...
        path('django-webix/', include('django_webix.urls')),
        # ...
    ]

Add internationalization to `TEMPLATES`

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

Include ``webix static files`` folder in your django staticfiles folder as ``webix`` and add static configuration

.. code-block:: python

    STATICFILES_FINDERS = (
        'django.contrib.staticfiles.finders.FileSystemFinder',
        'django.contrib.staticfiles.finders.AppDirectoriesFinder',
    )
    STATICFILES_DIRS = (
        os.path.join(BASE_DIR, 'staticfiles'),
    )
    STATIC_URL = '/static/'

Set the required settings. The app checks the first three at startup; without the two Font Awesome
settings the first page that loads ``django_webix/static_meta.html`` fails:

.. code-block:: python

    WEBIX_VERSION = '11.4.1'
    WEBIX_LICENSE = 'PRO'  # the pages of the package need Webix PRO: Webix Standard (GPL) lacks parts they use
    WEBIX_CONTAINER_ID = 'content_right'
    WEBIX_FONTAWESOME_CSS_URL = 'fontawesome/css/all.min.css'
    WEBIX_FONTAWESOME_VERSION = '6.4.2'

The optional settings are described in ``docs/ref/configuration.rst``.


Demo and tests
--------------

The repository has a test suite, browser tests and a demo project in which every page is an example of the package.
Each one starts with one command from the root of the repository:

.. code-block:: bash

    $ make setup        # once: .venv with the package, the test tools, sphinx and playwright
    $ make test         # the test suite
    $ make demo-setup   # once: the demo with its sample data
    $ make demo         # http://127.0.0.1:8000, user demo, password demo (needs Webix PRO)

Requirements, every command, what to expect and the usual problems are in the page "Demo and tests" of the
documentation (``docs/demo_and_tests.rst``).


Sponsors
--------

.. image:: https://mpasolutions.it/img/logo.png
    :target: https://mpasolutions.it
    :alt: MPA Solutions

.. image:: https://www.enogis.it/wp-content/uploads/2020/09/enogis_flat_logo.png
    :target: https://enogis.it
    :alt: Enogis


Contributors
------------

Here is a list of Django-Webix's contributors.

.. image:: https://contributors-img.web.app/image?repo=MPASolutions/django-webix
    :target: https://github.com/MPASolutions/django-webix/graphs/contributors
    :alt: Contributors
