Admin Site
==========

The ``AdminWebixSite`` class manages the admin interface: model registration, URL generation,
menu rendering, authentication views, and the dashboard.


Creating a Site
---------------

The simplest setup uses a default instance:

.. code-block:: python

    from django_webix.contrib.admin import AdminWebixSite

    site = AdminWebixSite(name='dwadmin')

For customization, subclass ``AdminWebixSite``:

.. code-block:: python

    from django_webix.contrib.admin import AdminWebixSite

    class MyAdminSite(AdminWebixSite):
        site_title = 'My Application'
        site_header = 'My Application Administration'
        index_title = 'Dashboard'
        site_url = '/'

    site = MyAdminSite(name='dwadmin')


Site Attributes
---------------

Text Attributes
~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``site_title``
     - ``'Django Webix site admin'``
     - Text shown in the login form and browser title.
   * - ``site_header``
     - ``'Django Webix administration'``
     - Text shown in the admin header bar.
   * - ``index_title``
     - ``'Site administration'``
     - Text shown in the session/navigation bar.
   * - ``site_url``
     - ``'/'``
     - URL for the "View site" link.

Template Attributes
~~~~~~~~~~~~~~~~~~~

Override these to use custom JavaScript templates:

.. list-table::
   :header-rows: 1
   :widths: 35 20 45

   * - Attribute
     - Default
     - Description
   * - ``index_template``
     - ``None``
     - Custom template for the admin index page.
   * - ``login_template``
     - ``None``
     - Custom template for the login page.
   * - ``logout_template``
     - ``None``
     - Custom template for the logout page.
   * - ``dashboard_template``
     - ``None``
     - Custom JavaScript template for the dashboard view.
   * - ``password_change_template``
     - ``None``
     - Custom template for the password change form.
   * - ``password_change_done_template``
     - ``None``
     - Custom template for the password change confirmation.

Layout Attributes
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Attribute
     - Default
     - Description
   * - ``webix_container_id``
     - ``'content_right'``
     - The DOM element ID where content is rendered.
   * - ``webix_menu_type``
     - ``'menu'``
     - Menu style: ``'menu'`` (horizontal) or ``'sidebar'`` (vertical).
   * - ``webix_menu_width``
     - ``180``
     - Width of the sidebar menu in pixels (only for ``'sidebar'`` type).

Form Attributes
~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Attribute
     - Default
     - Description
   * - ``login_form``
     - ``None``
     - Custom form class for the login page. If ``None``, uses the default.
   * - ``label_width``
     - ``None``
     - Default label width for all admin forms.

GIS Attributes
~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Attribute
     - Default
     - Description
   * - ``webgis_template``
     - ``None``
     - Template for WebGIS (Leaflet) map initialization.

URL Configuration
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Attribute
     - Default
     - Description
   * - ``urls_namespace``
     - ``'dwadmin'``
     - The URL namespace for all admin URLs.


Customization Example
---------------------

A production-ready site configuration:

.. code-block:: python

    import datetime
    from django.conf import settings
    from django.utils.decorators import method_decorator
    from django.views.decorators.cache import never_cache
    from django_webix.contrib.admin import AdminWebixSite

    class MyAdminSite(AdminWebixSite):
        site_title = 'My Application'
        index_title = 'Dashboard'
        site_url = '/'

        # Layout
        webix_container_id = 'content_right'
        webix_menu_type = 'sidebar'
        webix_menu_width = 220

        # Templates
        dashboard_template = 'myapp/dashboard.js'

        # GIS
        webgis_template = 'webgis_leaflet/init.js'

        @method_decorator(never_cache)
        def login(self, request, extra_context=None):
            # Custom login view
            from myapp.views import CustomLoginView
            return CustomLoginView.as_view()(request)

        def extra_index_context(self, request):
            """Add extra context to the admin index page."""
            if request.session.get('year', None) is None:
                request.session['year'] = datetime.datetime.today().year
            return {
                'DEBUG': settings.DEBUG,
                'years': list(range(2020, datetime.datetime.today().year + 1)),
            }

        def each_context(self, request):
            """Add context available to every admin view."""
            context = super().each_context(request)
            # Add custom context here
            return context

        def dashboard(self, request, extra_context=None):
            """Override the dashboard view."""
            return super().dashboard(request, extra_context)

    site = MyAdminSite(name='dwadmin')


Lazy Site Pattern
-----------------

For complex projects where the site needs deferred initialization, use Django's ``LazyObject``:

.. code-block:: python

    from django.utils.functional import LazyObject
    from django.apps import apps
    from django.utils.module_loading import import_string

    class CustomSiteAdminWebixSite(LazyObject):
        def _setup(self):
            AdminWebixSiteClass = import_string(
                apps.get_app_config('dwadmin').default_site
            )
            # Configure attributes
            AdminWebixSiteClass.site_title = 'My Application'
            AdminWebixSiteClass.webix_menu_type = 'sidebar'
            AdminWebixSiteClass.dashboard_template = 'myapp/dashboard.js'

            self._wrapped = AdminWebixSiteClass()

    site = CustomSiteAdminWebixSite()


Model Registration
------------------

Register models using the ``register()`` method or the ``@register`` decorator:

.. code-block:: python

    # Using the decorator
    from django_webix.contrib import admin

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        list_display = ['name', 'price']

    # Using the method
    site.register(Product, admin_class=ProductAdmin)

    # With prefix for multiple registrations
    site.register(Product, admin_class=ActiveProductAdmin, prefix='active')
    site.register(Product, admin_class=ArchivedProductAdmin, prefix='archived')

Unregister a model:

.. code-block:: python

    site.unregister(Product)

Check if a model is registered:

.. code-block:: python

    if site.is_registered(Product):
        # ...


Built-in Views
--------------

The site provides these built-in views:

.. list-table::
   :header-rows: 1
   :widths: 30 30 40

   * - View
     - URL Name
     - Description
   * - ``index``
     - ``dwadmin:index``
     - Main admin index page with menu and content area
   * - ``login``
     - ``dwadmin:login``
     - Login page
   * - ``logout``
     - ``dwadmin:logout``
     - Logout page
   * - ``dashboard``
     - ``dwadmin:dashboard``
     - Dashboard view (loaded inside the index)
   * - ``password_change``
     - ``dwadmin:password_change``
     - Password change form
   * - ``password_change_done``
     - ``dwadmin:password_change_done``
     - Password change confirmation


Menu System
-----------

The admin generates its navigation menu from the ``WebixAdminMenu`` database model (MPTT tree).
The ``get_menu_list()`` method builds the menu, checking:

1. Whether the user has ``has_module_permission`` for each registered model
2. Whether the menu item is ``enabled``
3. Whether the user belongs to an allowed ``group`` (when ``active_all=False``)

The menu is rendered as either a horizontal menu bar (``webix_menu_type='menu'``) or a
collapsible sidebar (``webix_menu_type='sidebar'``).
