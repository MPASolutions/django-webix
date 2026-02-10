Admin Configuration
===================

.. image:: static/django_webix_admin_list.png
  :alt: Django-Webix admin list example

.. image:: static/django_webix_admin_form.png
  :alt: Django-Webix admin form example


Installation
------------

Install with the admin extra:

.. code-block:: bash

    $ pip install django-webix[admin]


Setup
-----

INSTALLED_APPS
~~~~~~~~~~~~~~

Add ``django_webix.contrib.admin`` to your ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix',
        'django_webix.contrib.admin',
        # ...
    ]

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
- ``django-mptt`` (for menu tree management via ``WebixAdminMenu``)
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
     - Whether the menu item is visible
   * - ``active_all``
     - If ``True``, visible to all users; if ``False``, restricted by ``groups``
   * - ``groups``
     - M2M to ``auth.Group`` for access control (when ``active_all=False``)
   * - ``parent``
     - MPTT parent for nested menu structure
