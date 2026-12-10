Configuration
==============

Installation
------------

``django-webix`` is available on `PyPI <https://pypi.python.org/pypi/django-webix/>`_:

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


Setup
-----

INSTALLED_APPS
~~~~~~~~~~~~~~

Add ``django_webix`` and ``django_filtersmerger`` to your ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        'django_filtersmerger',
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
       The pages of the package need Webix PRO all the same: on Webix Standard (GPL) they stop at load, see
       :doc:`../demo_and_tests`.
   * - ``WEBIX_VERSION``
     - ``'9.4.0'``
     - The version of the Webix JS library being used. This affects date picker behavior and
       other version-specific rendering.
   * - ``WEBIX_CONTAINER_ID``
     - ``'content_right'``
     - The DOM element ID where Webix views are rendered. This must match the ``id`` of the
       container element in your base HTML template.
   * - ``WEBIX_FONTAWESOME_CSS_URL``
     - ``'fontawesome/css/all.min.css'``
     - Path to the Font Awesome CSS file (relative to ``STATIC_URL``).
   * - ``WEBIX_FONTAWESOME_VERSION``
     - ``'5.13.1'``
     - Font Awesome version string, appended to the CSS URL as ``?ver=``.

The app checks ``WEBIX_VERSION``, ``WEBIX_LICENSE`` and ``WEBIX_CONTAINER_ID`` at startup. The two
Font Awesome settings have no default either: without them ``django_webix/static_meta.html`` raises
``AttributeError`` on the first page that includes it.

A page of the project loads Webix, its skin, jQuery and the scripts of the package with
``{% include "django_webix/static_meta.html" %}`` in its ``<head>``. That template does not choose the locale of
Webix: the page includes ``django_webix/include/locale.js`` inside ``webix.ready()``, before its first ``webix.ui``.
It calls ``webix.i18n.setLocale()`` for the active language of Django (``it-IT`` for Italian, ``de-DE`` for German...),
so dates, numbers and the texts of the Webix widgets follow it; without it every page stays in ``en-US``. The admin
site (``django_webix/admin/base_site.html``) already includes it.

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
   * - ``WEBIX_HISTORY_ENABLE``
     - ``False``
     - Enable browser history integration for Webix SPA navigation. When ``True``, URL changes
       are pushed to the browser history, enabling back/forward navigation.
   * - ``DEBUG_WEBIX``
     - ``False``
     - Load the non-minified ``webix/webix.js`` instead of ``webix.min.js`` and call
       ``webix.debug({events: true})``, which logs the Webix events in the browser console.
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
   * - ``WEBIX_CDN``
     - ``None``
     - URL of the folder that holds the Webix ``extras`` (pdf.js of the PDF viewer, the libraries and fonts of
       the exports), written in ``webix.env.cdn`` by ``django_webix/static_meta.html``. ``None`` keeps
       ``cdn.webix.com`` for the extras, while the PDF viewer opened through ``load_pdfjs`` uses the pdf.js shipped
       with the package (see the tutorial documentation).
   * - ``WEBIX_PROTECTED_LOOKUPS``
     - see below
     - Models and fields that the lookups sent by the client never reach: filters and ``to_field``
       of the autocomplete, ``filters`` and ``LOCKEDFILTER`` outside a Webix list (a list allows only
       the paths it declares). The password is always refused, whatever this setting says.
   * - ``WEBIX_VALIDATOR_ZIP_MAX_SIZE``
     - ``524288000`` (500 MB)
     - Bytes that the files of a zipped shapefile can take once extracted by the import validator. A
       larger archive is refused before anything is written on disk (see the validator documentation).
   * - ``WEBIX_USER_AGENT_LIMIT_REDIRECT``
     - ``'webix_user_agent_limit'``
     - URL name where ``UserAgentLimitMiddleware`` redirects old browsers (see `Middleware`_). The
       default page comes from ``django_webix.urls``.
   * - ``WEBIX_USER_AGENT_LIMIT_VERSIONS``
     - ``{}``
     - Lowest major version per browser family for ``UserAgentLimitMiddleware``, merged over the
       defaults (see `Middleware`_). ``None`` does not check the family.
   * - ``WEBIX_EXTRA_FIELDS_ENABLE_CACHE``
     - ``False``
     - Keep the extra field definitions in the cache key ``django_webix_extra_fields`` (filled at
       startup, refreshed when a ``ModelField`` is saved or deleted) and read them from there in the
       lists, their filters and the queryset annotations, instead of querying
       ``django_webix.contrib.extra_fields`` every time.
   * - ``DJANGO_WEBIX_ADMIN_MENU_FUNCTION``
     - ``None``
     - Dotted path of the function that customizes the menu built by the ``set_admin_menu``
       command. Without it the command tries ``prjcore.settings.custom_dwadmin_menu``; a wrong
       path stops the command before the existing menu is deleted.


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


User agents
-----------

The templates of the package, ``ModelWebixAdmin`` and the forms read ``request.user_agent.is_mobile`` to choose
the mobile layout. ``request.user_agent`` is set by ``django_user_agents.middleware.UserAgentMiddleware``; without
it the mobile layout is never used and the admin list raises ``AttributeError``.

``django_user_agents`` is a module shipped with django-webix in place of the django-user-agents and user-agents
packages, which stopped in 2019 and 2020 and were not aligned with Django 6. It keeps their import paths and
results, so the settings and the code of a project that used them do not change:

- the app ``'django_user_agents'`` and ``'django_user_agents.middleware.UserAgentMiddleware'``, which sets a lazy
  ``request.user_agent``;
- ``django_user_agents.utils.get_user_agent(request)`` and ``get_and_set_user_agent(request)``, with the cache
  chosen by ``USER_AGENTS_CACHE`` (default ``'default'``, ``None`` turns it off);
- the ``UserAgent`` object with ``is_mobile``, ``is_tablet``, ``is_pc``, ``is_bot``, ``is_touch_capable``,
  ``is_email_client`` and the named tuples ``browser``, ``os`` and ``device``;
- the filters of ``{% load user_agents %}``: ``request|is_mobile``, ``is_pc``, ``is_tablet``, ``is_bot``,
  ``is_touch_capable``.

The browser, the operating system and the device come from ua-parser, the parser the original used, so every
value is the same: the tests of the package compare them with the original on real user agents of phones,
tablets, desktops, bots, TVs and apps. The cache keys start with ``django_user_agents.webix.``: the objects
cached by the original are instances of ``user_agents.parsers.UserAgent``, which cannot be read back once
user-agents is uninstalled.

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_user_agents',
    ]

    MIDDLEWARE = [
        # ...
        'django_user_agents.middleware.UserAgentMiddleware',
    ]

.. warning::

    Do not install the original ``django-user-agents`` next to django-webix: both write the ``django_user_agents``
    package and the one installed last overwrites the files of the other. The system check
    ``django_user_agents.W001`` reports it. Uninstalling the original also removes the files the two share:
    uninstall ``django-user-agents`` and ``user-agents``, then reinstall django-webix
    (``pip install --force-reinstall --no-deps django-webix``).


Middleware
----------

Two optional middlewares live in ``django_webix.middleware``:

.. code-block:: python

    MIDDLEWARE = [
        # ...
        'django.contrib.auth.middleware.AuthenticationMiddleware',
        'django_webix.middleware.WebixAjaxLoginRedirectMiddleware',
        'django_webix.middleware.UserAgentLimitMiddleware',
        # ...
    ]

``WebixAjaxLoginRedirectMiddleware``
    ``load_js`` loads views as scripts, so a redirect to the HTML login page would raise a
    ``SyntaxError`` in the browser. On an ajax request this middleware turns a redirect to
    ``LOGIN_URL`` into a script that warns the user and opens the login page. A 403 or 404 sent
    while the session has expired gets the same treatment. Calls made with ``webix.ajax``, and
    jQuery calls that do not ask for a script, receive a ``401`` with ``{"login_url": ...}``
    instead.

``UserAgentLimitMiddleware``
    Redirects browsers older than the supported versions to ``WEBIX_USER_AGENT_LIMIT_REDIRECT``,
    ajax requests included. It reads the browser with ``django_user_agents`` (see `User agents`_) and
    groups its families: every family containing ``chrom`` is ``chrome`` (Chrome Mobile, Chrome Mobile
    WebView, Chromium), then ``ie``, ``samsung internet``, ``safari``, ``edge``, ``firefox`` and
    ``opera`` in this order. On iOS every browser is WebKit, so Chrome, Firefox and Edge for iOS are
    judged as Safari with the iOS version. Bots, a missing header and the families outside these
    groups are let through. It does not need ``UserAgentMiddleware``.

    The defaults are the first versions that run ``webix.min.js`` 11.4.1 and the JavaScript of the
    package (``let`` and ``const``, arrow functions, destructuring in ``for...of``,
    ``Object.entries``, ``URLSearchParams``, ``Proxy``), according to MDN browser-compat-data:

    .. list-table::
       :header-rows: 1

       * - Family
         - Lowest version
         - Set by
       * - ``chrome`` (desktop and Android)
         - 54
         - ``Object.entries``
       * - ``edge``
         - 79
         - first Edge on Chromium: Webix does not support EdgeHTML
       * - ``opera``
         - 41
         - ``Object.entries``
       * - ``samsung internet``
         - 6
         - ``Object.entries``
       * - ``firefox``
         - 47
         - ``Object.entries``
       * - ``safari`` (macOS and iOS)
         - 11
         - ``Object.entries`` and ``URLSearchParams``, in 10.1: only the major version is compared
       * - ``ie``
         - 12
         - every Internet Explorer is redirected

    ``WEBIX_USER_AGENT_LIMIT_VERSIONS`` changes a limit or, with ``None``, turns off the check of a
    family:

    .. code-block:: python

        WEBIX_USER_AGENT_LIMIT_VERSIONS = {'chrome': 100, 'ie': None}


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
        'django_filtersmerger',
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
