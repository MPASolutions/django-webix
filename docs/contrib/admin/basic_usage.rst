Basic Usage
===========

This guide covers common patterns for registering models with the django-webix admin.


Quick Start
-----------

1. Install dependencies:

.. code-block:: bash

    $ pip install django-webix

2. Create a site instance (``myproject/dwadmin.py``):

.. code-block:: python

    from django_webix.contrib.admin import AdminWebixSite

    site = AdminWebixSite(name='dwadmin')

3. Register models (``myapp/dwadmin.py``):

.. code-block:: python

    from django_webix.contrib import admin
    from myproject.dwadmin import site
    from myapp.models import Product

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        list_display = ['name', 'price', 'is_active']
        enable_json_loading = True

4. Include URLs (``myproject/urls.py``):

.. code-block:: python

    from django.urls import path
    from myproject.dwadmin import site

    urlpatterns = [
        path('admin/', site.urls),
    ]


The ``@register`` Decorator
----------------------------

The ``@admin.register()`` decorator registers a model with the admin site. It accepts:

.. code-block:: python

    @admin.register(Model, site=site)
    @admin.register(Model, site=site, prefix='custom_prefix')

- **Model**: The Django model class to register.
- **site**: The ``AdminWebixSite`` instance.
- **prefix**: Optional prefix for multiple registrations of the same model (see below).

You can also register without the decorator:

.. code-block:: python

    site.register(Product, admin_class=ProductAdmin)
    site.register(Product, admin_class=ProductAdmin, prefix='archived')


Simple List View
-----------------

The simplest admin registration with a list view:

.. code-block:: python

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        list_display = ['name', 'price', 'category__name']
        enable_json_loading = True
        paginate_count_default = 100

With ``enable_json_loading = True``, data is loaded asynchronously with server-side
pagination and filtering.

.. image:: /static/screens/admin_list.png
   :alt: The list of the books in the admin of the demo: a filter under every column header, paging, Advanced filter and the actions of the selected rows


Custom Form
-----------

Define a custom ``WebixModelForm`` for the create/update views:

.. code-block:: python

    from django_webix.forms import WebixModelForm
    from myapp.models import Product

    class ProductForm(WebixModelForm):
        class Meta:
            model = Product
            fields = ['name', 'price', 'category', 'description', 'is_active']
            localized_fields = '__all__'

        def get_fieldsets(self, **kwargs):
            fs = self.get_elements
            fs['price'].update({'inputAlign': 'right'})
            return [
                {
                    'rows': [
                        {'view': 'template', 'template': 'Product Info', 'type': 'header'},
                        {'cols': [fs['name'], fs['price']]},
                        {'cols': [fs['category'], fs['is_active']]},
                        {'cols': [fs['description']]},
                    ]
                }
            ]

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        form = ProductForm
        list_display = ['name', 'price', 'category']


Different Forms for Create and Update
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        form_create = ProductCreateForm
        form_update = ProductUpdateForm

To split the add or change page into steps, set ``create_view``, ``update_view`` or both to a ``WebixWizardView``
subclass: see :doc:`/ref/wizard`.


Custom List Columns
-------------------

For full control over list columns, use dictionaries with ``datalist_column``:

.. code-block:: python

    from django.utils.text import format_lazy
    from django.utils.html import escapejs
    from django.utils.translation import gettext_lazy as _
    from django.db.models import Sum

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        list_display = [
            {
                'field_name': 'name',
                'datalist_column': format_lazy(
                    """{{
                    id: "name",
                    serverFilterType: "icontains",
                    header: ["{}", {{content: "serverFilter"}}],
                    fillspace: true,
                    sort: "server"
                    }}""",
                    escapejs(_('Name')),
                ),
            },
            {
                'field_name': 'price',
                'footer': Sum('price'),
                'datalist_column': format_lazy(
                    """{{
                    id: "price",
                    serverFilterType: "numbercompare",
                    header: ["{}", {{content: "serverFilter"}}],
                    adjust: "all",
                    sort: "server",
                    css: {{"text-align": "right"}},
                    footer: {{css: {{'text-align': 'right', 'font-weight': 'bold'}},
                              format: i18nNumberFormat(2)}}
                    }}""",
                    escapejs(_('Price')),
                ),
            },
            {
                'field_name': 'category__name',
                'datalist_column': format_lazy(
                    """{{
                    id: "category__name",
                    serverFilterType: "exact",
                    header: ["{}", {{content: "serverSelectFilter",
                             options: category__name_options}}],
                    adjust: "all",
                    sort: "server"
                    }}""",
                    escapejs(_('Category')),
                ),
            },
        ]

A column that is not a field of the model, computed by the queryset of the admin, gets its header in
``list_display_header`` and its path in ``list_lookup_paths``, so that it can be filtered and sorted:

.. literalinclude:: ../../../demo/library/examples/admin_authors.py
   :language: python
   :start-after: # [start-author]
   :end-before: # [end-author]

.. image:: /static/screens/admin_authors.png
   :alt: The authors in the admin of the demo, with the column Books computed by the queryset

Values as text, HTML on purpose
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The lists of the package show every value as text: a column without ``template`` gets a template that escapes the
value, or the text of its option when the column has ``options`` or ``collection``. The data stay the real values,
so filters, sort, list editing and export work on them. A value like ``<img src=x onerror=...>`` is shown as typed
and runs nothing.

A column keeps its HTML in two ways:

* its own ``template``: the column is under the control of the project, which escapes the values it writes
  (``webix.template.escape(obj.name)``);
* ``html: true``, when the values are HTML built on purpose (for example by the queryset):

.. code-block:: python

    {
        'field_name': 'badge',
        'datalist_column': '{id: "badge", header: ["Badge"], html: true, adjust: "all"}',
    }

A datatable that a project writes on its own gets the same default with
``columns: escape_datatable_columns([...])``.

The options of the dropdowns (``richselect``, ``combo``, ``multicombo``, ``multiselect``, ``select``, the list
filters with options, the ``select`` list editor and the autocomplete) are text in the same way: the option list of
every suggest uses ``#!value#``. A suggest with its own ``body: {template: ...}`` keeps its HTML. A combo writes the
text of the chosen option in its input without tags, as Webix does.

The ``extra_header`` attribute provides a simpler alternative for customizing column headers:

.. code-block:: python

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        list_display = ['is_active', 'name', 'price']
        extra_header = {
            'is_active': {
                'width_adapt': 'adjust: "all"',
                'header_title': _('Active'),
                'filter_option': 'serverSelectFilter',
                'extra_filter_options': (
                    "options:[{id: 'True', value: 'Yes'}, {id: 'False', value: 'No'}]"
                ),
                'column_template': 'template: custom_checkbox_pointer',
                'extra': "css: {'text-align': 'center'}",
            },
            'name': {
                'width_adapt': 'fillspace: true',
                'filter_option': 'serverFilter',
            },
        }


Inlines
-------

Add inline formsets for related models in ``inlines``. The books of the demo (:doc:`/demo_and_tests`, menu Admin,
Books) use the form and the inlines of its generic views:

.. literalinclude:: ../../../demo/library/examples/admin_books.py
   :language: python
   :start-after: # [start-admin]
   :end-before: # [end-admin]

.. image:: /static/screens/admin_form.png
   :alt: A book in the admin of the demo: the fields of the book, then the chapters and the reviews as inlines in two tabs

Dynamic inlines based on view type or instance state:

.. code-block:: python

    from django_webix.views import WebixCreateView

    @admin.register(Order, site=site)
    class OrderAdmin(admin.ModelWebixAdmin):
        form = OrderForm

        def get_inlines(self, view, object, request):
            if issubclass(type(view), WebixCreateView):
                return []  # No inlines on create
            return [OrderItemInline, OrderNoteInline]


Queryset Filtering
------------------

Override ``get_queryset`` to filter data based on the current user or session:

.. code-block:: python

    from django_webix.views import WebixListView

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        def get_queryset(self, view=None, request=None):
            qs = super().get_queryset(view=view, request=request)
            # Filter by session
            qs = qs.filter(company_id=request.session['company_pk'])
            # Add annotations only for list view
            if issubclass(type(view), WebixListView):
                qs = qs.annotate(order_count=Count('orders'))
            return qs


Actions
-------

Add list actions (see :doc:`/ref/actions` for full action documentation):

.. code-block:: python

    from django_webix.views.generic.actions import multiple_delete_action
    from myapp.actions import export_csv_action

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        actions = [multiple_delete_action, export_csv_action]

Dynamically add or remove actions:

.. code-block:: python

    from django_webix.views.generic.list import get_action_dict

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        actions = [multiple_delete_action]

        def get_actions(self, view):
            _actions = super(view.__class__, view).get_actions()
            if view.request.user.has_perm('myapp.export_product'):
                _actions[export_csv_action.action_key] = get_action_dict(
                    view.request, export_csv_action
                )
            return _actions


Permissions
-----------

Control access with permission methods:

.. code-block:: python

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        only_superuser = False  # Set True to hide the menu entry to the users that are not superusers
        only_superuser_views = False  # Set True to close every view to the users that are not superusers

        def has_add_permission(self, view, request):
            if not request.user.has_perm('myapp.add_product'):
                return False
            return super(view.__class__, view).has_add_permission(request)

        def has_delete_permission(self, view, request, obj=None):
            if obj is not None and obj.is_locked:
                return False
            return super(view.__class__, view).has_delete_permission(request, obj=obj)

        def get_info_no_delete_permission(self, view, has_permission, request, obj=None):
            if obj is not None and obj.is_locked:
                return ['This item is locked and cannot be deleted.']
            return super(view.__class__, view).get_info_no_delete_permission(
                has_permission, request, obj=obj
            )


Lifecycle Hooks
---------------

Hook into the create/update save process:

.. code-block:: python

    from django_webix.views import WebixCreateView

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        def pre_forms_valid(self, view, form=None, inlines=None, **kwargs):
            # Set fields before save (e.g., from session)
            if issubclass(type(view), WebixCreateView):
                form.instance.created_by_id = view.request.user.pk
                form.instance.company_id = view.request.session['company_pk']
            return super(view.__class__, view).pre_forms_valid(form, inlines, **kwargs)

        def post_form_save(self, view, form, inlines, **kwargs):
            # After the main form is saved, before inlines
            super(view.__class__, view).post_form_save(form=form, inlines=inlines, **kwargs)

        def post_forms_valid(self, view, form=None, inlines=None, **kwargs):
            # After all forms (main + inlines) are saved
            super(view.__class__, view).post_forms_valid(form, inlines, **kwargs)
            # Trigger recalculation, send notifications, etc.


Multiple Model Registration
----------------------------

Register the same model multiple times with different configurations using ``prefix``:

.. code-block:: python

    @admin.register(Order, site=site, prefix='pending')
    class PendingOrderAdmin(admin.ModelWebixAdmin):
        list_display = ['number', 'customer', 'total']

        def get_queryset(self, view=None, request=None):
            return super().get_queryset(view=view, request=request).filter(status='pending')

    @admin.register(Order, site=site, prefix='completed')
    class CompletedOrderAdmin(admin.ModelWebixAdmin):
        list_display = ['number', 'customer', 'total', 'completed_date']

        def get_queryset(self, view=None, request=None):
            return super().get_queryset(view=view, request=request).filter(status='completed')

Or register without the decorator:

.. code-block:: python

    site.register(Order, admin_class=PendingOrderAdmin, prefix='pending')
    site.register(Order, admin_class=CompletedOrderAdmin, prefix='completed')

Each registration gets its own URL namespace:
``dwadmin:myapp.order.list.pending`` and ``dwadmin:myapp.order.list.completed``.


Organizing Registration Files
-------------------------------

A recommended pattern for large projects is to use a main ``dwadmin.py`` file that imports
individual registration modules:

.. code-block:: python

    # myapp/dwadmin.py
    from myapp.dwadmin_product import ProductAdmin      # noqa: F401
    from myapp.dwadmin_category import CategoryAdmin    # noqa: F401
    from myapp.dwadmin_order import OrderAdmin          # noqa: F401

Each sub-module handles the registration:

.. code-block:: python

    # myapp/dwadmin_product.py
    from django_webix.contrib import admin
    from myproject.dwadmin import site
    from myapp.models import Product

    @admin.register(Product, site=site)
    class ProductAdmin(admin.ModelWebixAdmin):
        # ...
        pass
