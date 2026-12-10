Admin Configuration
===================

.. image:: /static/django_webix_admin_list.png
  :alt: The list of the books in the admin of the demo: a filter under every column header, paging, the actions of the selected rows

.. image:: /static/django_webix_admin_form.png
  :alt: A book in the admin of the demo: its fields, then the chapters and the reviews as inlines in two tabs


Installation
------------

The admin is part of the package; the ``admin`` extra installs ``django-mptt`` and ``django-dal``:

.. code-block:: bash

    $ pip install "django-webix[admin]"


Setup
-----

INSTALLED_APPS
~~~~~~~~~~~~~~

Add ``django_webix.contrib.admin`` to your ``INSTALLED_APPS``, after Django's admin (its ``LogEntry`` records the
changes) and the apps of the core:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django.contrib.admin',
        'django_webix',
        'django_filtersmerger',
        'django_dal',
        'django_webix.contrib.admin',
        # ...
    ]

``sorl-thumbnail`` is not needed by the admin.

The admin app uses ``autodiscover_modules("dwadmin")`` to automatically find and load
``dwadmin.py`` files in each installed app, similar to how Django's admin discovers
``admin.py`` files.


URLs
~~~~

Register the admin site URLs in your project ``urls.py``:

.. code-block:: python

    from django.urls import path
    from myproject.dwadmin import site

    urlpatterns = [
        path('admin_webix/', site.urls),
    ]


Admin Site Instance
~~~~~~~~~~~~~~~~~~~

Create a site instance in your project (e.g. ``myproject/dwadmin.py``):

.. code-block:: python

    from django_webix.contrib.admin import AdminWebixSite

    site = AdminWebixSite(name='dwadmin')

Or subclass it for customization (see :doc:`site` for details):

.. code-block:: python

    from django_webix.contrib.admin import AdminWebixSite

    class MyAdminSite(AdminWebixSite):
        site_title = 'My Application'
        index_title = 'Dashboard'
        webix_menu_type = 'sidebar'

    site = MyAdminSite(name='dwadmin')


Model Registration Files
~~~~~~~~~~~~~~~~~~~~~~~~

Create ``dwadmin.py`` files in your Django apps. These are auto-discovered by the admin:

.. code-block:: python

    # myapp/dwadmin.py
    from django_webix.contrib import admin
    from myproject.dwadmin import site
    from myapp.models import Product

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        list_display = ['name', 'price', 'category']
        enable_json_loading = True


Dependencies
~~~~~~~~~~~~

The admin contrib requires:

- ``django-webix`` core (forms, views, templates)
- ``django-mptt`` (for menu tree management via ``WebixAdminMenu``), from the ``admin`` extra
- ``django-dal>=26.10.0``, required by the ``admin`` extra and installed first from the MPA Solutions repository
  (see :doc:`/ref/configuration`): the menu models
  are built on its ``DALModel`` and ``DALMPTTModel``. The ``django-dal`` on PyPI is an unrelated older
  package and does not work. Add ``'django_dal'`` to ``INSTALLED_APPS`` and
  ``'django_dal.middleware.ContextParamsMiddleware'`` to ``MIDDLEWARE``, which hands the request
  to its managers.
- ``'django_user_agents'`` in ``INSTALLED_APPS`` and ``'django_user_agents.middleware.UserAgentMiddleware'`` in
  ``MIDDLEWARE``: the admin templates and ``ModelWebixAdmin`` read ``request.user_agent`` to
  choose the mobile layout, and the admin list raises ``AttributeError`` without it. The module ships with
  django-webix in place of django-user-agents, which must not be installed (see :doc:`/ref/configuration`).
- A configured base template with Webix JS/CSS loaded


Menu Configuration
~~~~~~~~~~~~~~~~~~

The admin uses a database-driven menu system via the ``WebixAdminMenu`` model (MPTT tree).
Each menu item can be linked to a registered model or a custom URL:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Description
   * - ``label``
     - Display name (supports i18n via ``WebixAdminMenuLanguage``)
   * - ``icon``
     - Font Awesome icon class (e.g. ``'fas fa-users'``)
   * - ``url``
     - Custom URL (alternative to ``model``)
   * - ``model``
     - ForeignKey to ``ContentType`` linking to a registered model
   * - ``prefix``
     - Prefix for multiple registrations of the same model
   * - ``enabled``
     - Whether the menu item is visible to users that are not superusers
   * - ``active_all``
     - If ``True``, visible to all users; if ``False``, restricted by ``groups``
   * - ``groups``
     - M2M to ``auth.Group`` for access control (when ``active_all=False``)
   * - ``parent``
     - MPTT parent for nested menu structure

Without a ``label`` the item shows the plural ``verbose_name`` of its model; with a ``model`` the
item opens the admin list of that model, before any ``url``. A superuser sees every item, disabled
ones and those of other groups included. Other users see the enabled items for all or for one of
their groups, and an item with a ``model`` only with the Django permission
``<app_label>.view_<model>``.

The ``set_admin_menu`` command builds the whole tree from a function of the project:

.. code-block:: bash

    $ python manage.py set_admin_menu             # deletes the menu, then creates it
    $ python manage.py set_admin_menu --no_clean  # adds the items to the existing menu
    $ python manage.py set_admin_menu --debug     # prints the items and writes nothing

The function is the dotted path in ``DJANGO_WEBIX_ADMIN_MENU_FUNCTION``; without the setting the
command uses ``prjcore.settings.custom_dwadmin_menu`` if it exists. A path that does not import
stops the command before it deletes anything. Without any function the command deletes the menu
and creates nothing.

The function is called with the keywords ``menu_config`` (the list to fill) and ``debug`` (the
``--debug`` flag), and returns the list. Each item is a tuple of eight values:

.. code-block:: python

    from django.utils.translation import gettext_lazy as _


    def custom_dwadmin_menu(menu_config=None, debug=False):
        menu_config = menu_config or []
        menu_config.extend([
            # model, label, icon, url, prefix, active_all, groups, children
            ("auth.user", None, "fas fa-users", None, None, False, ["Admin"], []),
            (None, _("Reports"), "fas fa-chart-bar", None, None, True, [], [
                ("sales.order", None, "fas fa-list", None, "archived", True, [], []),
                (None, _("Charts"), "fas fa-chart-line", "reports/charts/", None, True, [], []),
            ]),
        ])
        return menu_config

* **model**: ``model_name`` or ``app_label.model_name``, lower case as in ``ContentType``. The
  first matching content type is taken, so the ``app_label`` is needed when two apps have a model
  with the same name. A name that matches nothing leaves the item without a model: if its label
  is ``None`` too, the item is created anyway and the menu raises ``Exception("Label or model
  needed")`` when it is drawn. Check the names with ``--debug`` first.
* **groups**: names of ``auth.Group``; names that do not exist are ignored.
* **children**: tuples of the same shape, created under the item.

Items are created enabled. With more than one language in ``LANGUAGES`` the command stores the
label of each item once per language, each evaluated in that language: write the labels with
``gettext_lazy``.
