ModelWebixAdmin
===============

``ModelWebixAdmin`` is the central class for configuring how a model is displayed and managed
in the django-webix admin. It is analogous to Django's ``ModelAdmin`` but generates Webix-based
CRUD views.

For each registered model, the admin dynamically creates four views:
``WebixAdminCreateView``, ``WebixAdminUpdateView``, ``WebixAdminDeleteView``, and
``WebixAdminListView``.


Class Attributes Reference
--------------------------

View Overrides
~~~~~~~~~~~~~~

Override the entire view class for full control:

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Attribute
     - Default
     - Description
   * - ``create_view``
     - ``None``
     - Custom ``WebixCreateView`` subclass for the add page, or a ``WebixWizardView`` subclass that
       gets the url names, queryset and permissions of the admin (see :doc:`../../ref/wizard`).
   * - ``update_view``
     - ``None``
     - Custom ``WebixUpdateView`` subclass for the change page, or a ``WebixWizardView`` subclass
       as for ``create_view``.
   * - ``delete_view``
     - ``None``
     - Custom ``WebixDeleteView`` subclass for the delete page.
   * - ``list_view``
     - ``None``
     - Custom ``WebixListView`` subclass for the list page.

A ``WebixCreateView`` or ``WebixUpdateView`` subclass in ``create_view`` or ``update_view`` is used as it is: it
does not get the url names, queryset or permissions of the admin. A wizard gets them, but not ``form``,
``inlines``, the form templates, the save buttons or the form hooks of the admin: its steps declare their own. A
wizard in ``create_view`` that saves at every step needs a wizard on the update url too, otherwise the admin raises
``ImproperlyConfigured``. See :doc:`../../ref/wizard`.


Templates
~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``add_form_template``
     - ``None``
     - JavaScript template for the create form.
   * - ``change_form_template``
     - ``None``
     - JavaScript template for the update form.
   * - ``change_list_template``
     - ``None``
     - JavaScript template for the list view.
   * - ``delete_template``
     - ``None``
     - JavaScript template for the delete confirmation.


Form Configuration
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``form``
     - ``None``
     - ``WebixModelForm`` class for both create and update views. If ``None``, a form
       is auto-generated from the model fields.
   * - ``form_create``
     - ``None``
     - Form class used only for the create view. Overrides ``form``.
   * - ``form_update``
     - ``None``
     - Form class used only for the update view. Overrides ``form``.
   * - ``form_mobile``
     - ``None``
     - Form class for mobile devices.
   * - ``form_create_mobile``
     - ``None``
     - Mobile form class for create only.
   * - ``form_update_mobile``
     - ``None``
     - Mobile form class for update only.
   * - ``autocomplete_fields``
     - ``[]``
     - Fields to render as autocomplete widgets (when form is auto-generated).
   * - ``readonly_fields``
     - ``[]``
     - Fields rendered as read-only (when form is auto-generated).
   * - ``fields``
     - ``None``
     - Explicit list of fields to include (when form is auto-generated).
   * - ``exclude``
     - ``None``
     - Fields to exclude (when form is auto-generated).
   * - ``inlines``
     - ``[]``
     - List of inline formset classes (``WebixTabularInlineFormSet`` or
       ``WebixStackedInlineFormSet``). An inline can declare ``inlines`` of its own, drawn and saved with each of
       its rows: see :ref:`nested-inlines`.

Form Style
^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``template_form_style``
     - ``None``
     - Form rendering style. Set to ``'tabs'`` for tabbed layout.
   * - ``label_width``
     - ``None``
     - Label width in pixels for form fields.
   * - ``suggest_width``
     - ``None``
     - Width of autocomplete suggest popups.
   * - ``label_align``
     - ``'left'``
     - Label alignment (``'left'``, ``'right'``).
   * - ``errors_on_popup``
     - ``False``
     - If ``True``, display validation errors in a modal popup.


Save Buttons
~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 10 50

   * - Attribute
     - Default
     - Description
   * - ``enable_button_save_continue``
     - ``True``
     - Show "Save and continue editing" button.
   * - ``enable_button_save_addanother``
     - ``True``
     - Show "Save and add another" button.
   * - ``enable_button_save_gotolist``
     - ``True``
     - Show "Save and go to list" button.
   * - ``enable_button_save_continue_create``
     - ``None``
     - Override for create view only. Falls back to ``enable_button_save_continue``.
   * - ``enable_button_save_addanother_create``
     - ``None``
     - Override for create view only.
   * - ``enable_button_save_gotolist_create``
     - ``None``
     - Override for create view only.
   * - ``enable_button_save_continue_update``
     - ``None``
     - Override for update view only.
   * - ``enable_button_save_addanother_update``
     - ``None``
     - Override for update view only.
   * - ``enable_button_save_gotolist_update``
     - ``None``
     - Override for update view only.
   * - ``label_button_save_continue_create``
     - ``None``
     - Text of the "Save and continue" button in the create view. ``None`` keeps the default.
   * - ``label_button_save_continue_update``
     - ``None``
     - Text of the "Save and continue" button in the update view. ``None`` keeps the default.
   * - ``remove_disabled_buttons``
     - ``False``
     - If ``True``, disabled buttons are hidden instead of shown greyed out.


List Configuration
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``list_display``
     - ``[]``
     - Columns to show in the list. The first element decides the form of all of them: if it
       is a string, every element is a field name or a ``(pk_path, field_name)`` tuple; otherwise
       every element is a dict with ``field_name`` and ``datalist_column`` keys (see examples
       below). Do not start with a tuple, or the whole list is read as dicts.
   * - ``list_display_header``
     - ``{}``
     - Override header configuration for columns defined by field name.
   * - ``list_display_mobile``
     - ``[]``
     - Alternative column list for mobile devices, used when not empty.
   * - ``extra_header``
     - ``{}``
     - Simplified header customization dict (see Basic Usage).
   * - ``list_editable``
     - ``[]``
     - Fields editable directly in the list view.
   * - ``list_editable_mode``
     - ``'field'``
     - Declared but not read by the package.
   * - ``list_lookup_paths``
     - ``[]``
     - Extra ORM paths the client may filter and sort on, passed to the list as ``lookup_paths``.
       The columns of ``list_display`` are always allowed; a filter or a sort on an undeclared
       path gets a 400.
   * - ``list_select_related``
     - ``[]``
     - FK and one-to-one fields passed to ``select_related`` by ``get_queryset``.
   * - ``list_prefetch_related``
     - ``[]``
     - M2M and reverse FK fields passed to ``prefetch_related`` by ``get_queryset``.
   * - ``ordering``
     - ``None``
     - Default ordering for the list queryset.
   * - ``actions``
     - ``[]``
     - List of action functions for bulk operations.
   * - ``enable_actions``
     - ``True``
     - Whether to show the actions toolbar.
   * - ``enable_json_loading``
     - ``True``
     - Enable server-side pagination and filtering (AJAX data loading).
   * - ``paginate_count_default``
     - ``100``
     - Number of rows per page.
   * - ``pk_field``
     - ``None``
     - Override the primary key field name for list data.
   * - ``title``
     - ``None``
     - Custom title for the list view header.

Row and Column Behavior
^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``enable_row_click``
     - ``True``
     - Whether clicking a row opens the update view.
   * - ``type_row_click``
     - ``'single'``
     - Row click mode: ``'single'`` or ``'double'``.
   * - ``enable_column_copy``
     - ``True``
     - Show a copy button column in the list.
   * - ``model_copy_fields``
     - ``None``
     - Fields to copy when duplicating an object. If ``None``, all fields are copied.
   * - ``inlines_copy_fields``
     - ``None``
     - Inline fields to copy when duplicating.
   * - ``enable_column_delete``
     - ``True``
     - Show a delete button column in the list.
   * - ``column_delete_hidden_field``
     - ``None``
     - Row field that hides the delete button on the rows where it is true. The field must be in ``list_display``.
   * - ``enable_column_webgis``
     - ``True``
     - Show a GIS/map column in the list.


URL Configuration
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 10 60

   * - Attribute
     - Default
     - Description
   * - ``enable_url_list``
     - ``True``
     - Register the list view URL.
   * - ``enable_url_create``
     - ``True``
     - Register the create view URL.
   * - ``enable_url_update``
     - ``True``
     - Register the update view URL.
   * - ``enable_url_delete``
     - ``True``
     - Register the delete view URL.


Permission Attributes
~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Attribute
     - Default
     - Description
   * - ``only_superuser``
     - ``False``
     - If ``True``, the model is left out of the admin index for the users that are not
       superusers. It hides the entry only: the views stay open to whoever has the Django
       permissions of the model. The database menu (``WebixAdminMenu``) does not read it.
   * - ``only_superuser_views``
     - ``False``
     - If ``True``, every view of the admin is closed to the users that are not superusers, even
       with every Django permission on the model: the list (HTML, ``?json``, actions and row
       update), create, update and delete views, the custom views set with ``list_view``,
       ``create_view``, ``update_view`` or ``delete_view`` and the extra URLs added in
       ``get_urls``. They answer ``403 Forbidden`` (``PermissionDenied``) as to a user without
       permission, the anonymous user is sent to the login. An ``include()`` in ``get_urls`` is
       refused with ``ImproperlyConfigured``. Set it together with ``only_superuser`` to hide the
       entry too.


GIS Attributes
~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Attribute
     - Default
     - Description
   * - ``qxs_layers``
     - ``[]``
     - GIS layer identifiers for WebGIS/Leaflet map integration.


Methods Reference
-----------------

Queryset and Data
~~~~~~~~~~~~~~~~~

.. code-block:: python

    def get_queryset(self, view=None, request=None):
        """Override to filter the queryset. The `view` parameter tells you which
        view type is requesting data (use issubclass to check)."""
        return self.model._default_manager.all()

    def get_prefix(self):
        """Return the registration prefix (for multiple registrations)."""
        return getattr(self, 'prefix', None)

    def get_extra_context(self, view=None, request=None):
        """Return extra template context for all views."""
        return {}

Form and Inlines
~~~~~~~~~~~~~~~~

.. code-block:: python

    def get_form(self, view, form_class):
        """Customize the form instance after creation. Use this to modify
        querysets on form fields based on the request."""
        pass

    def get_form_kwargs(self, view):
        """Add extra kwargs passed to the form constructor."""
        pass

    def get_initial(self, view):
        """Return initial data for the form."""
        pass

    def get_inlines(self, view, object, request):
        """Return inline formset classes. Use `issubclass(type(view), WebixCreateView)`
        to vary by view type."""
        pass

    def get_actions(self, view):
        """Return the actions dict for the list view."""
        pass

List hooks, forwarded to the list view only when defined on the admin:

.. code-block:: python

    def get_footer(self, view):
        """Return the footer values, {'<field_name>_footer': value}."""

    def get_choices_filters(self, view, empty=False):
        """Return the options of the select filters of the columns."""

    def get_adjust_row_height(self, view, request):
        """Return True to fit the row height to its content."""

**Example - Filter form fields based on session:**

.. code-block:: python

    def get_form(self, view, form_class=None):
        form = super(view.__class__, view).get_form(form_class)
        company = get_company(view.request)
        form.fields['department'].queryset = Department.objects.filter(company=company)
        return form

**Example - Pass session data to form:**

.. code-block:: python

    def get_form_kwargs(self, view=None):
        kwargs = super(view.__class__, view).get_form_kwargs()
        kwargs.update({
            'year': view.request.session['year'],
            'company_id': view.request.session['company_pk'],
        })
        return kwargs


Lifecycle Hooks
~~~~~~~~~~~~~~~

These methods are called during the create/update save sequence:

.. code-block:: python

    def pre_forms_valid(self, view, form, inlines, **kwargs):
        """Called BEFORE the form is saved. Use this to set fields on the
        instance that aren't in the form (e.g., from session data)."""
        pass

    def post_form_save(self, view, form, inlines, **kwargs):
        """Called AFTER the main form is saved but BEFORE inlines are saved."""
        pass

    def post_forms_valid(self, view, form, inlines, **kwargs):
        """Called AFTER all forms (main + inlines) are saved."""
        pass

    def forms_valid(self, view, form, inlines, **kwargs):
        """Replaces the whole save sequence (warnings, hooks above, save, response)."""
        pass

    def inlines_save(self, view, inlines):
        """Saves the inlines. Return a response to stop the save and send it."""
        pass

The admin forwards each hook only if you define it. The view versions send the view signals
and write the ``LogEntry``, so call them with ``super(view.__class__, view)`` as in the example.

**Example - Set fields from session on create:**

.. code-block:: python

    from django_webix.views import WebixCreateView

    def pre_forms_valid(self, view, form=None, inlines=None, **kwargs):
        if issubclass(type(view), WebixCreateView):
            form.instance.year = view.request.session['year']
            form.instance.company_id = view.request.session['company_pk']
            form.instance.user_id = view.request.session['user_pk']
        return super(view.__class__, view).pre_forms_valid(form, inlines, **kwargs)

The admin does not forward any delete hook: ``pre_delete_valid`` or ``post_delete_valid``
defined on the admin are never called. To run code around a delete, set ``delete_view`` to a
``WebixDeleteView`` subclass. Like the other views in `View Overrides`_, it is used as it is: it
does not get the url names, queryset, permissions or login check of the admin, so give them to it:

.. code-block:: python

    from django.utils.decorators import method_decorator
    from django_webix.utils.decorators import script_login_required
    from django_webix.views import WebixDeleteView

    @method_decorator(script_login_required, name='dispatch')
    class OrderDeleteView(WebixDeleteView):
        model = Order
        url_pattern_list = 'dwadmin:myapp.order.list'
        url_pattern_update = 'dwadmin:myapp.order.update'

        def pre_delete_valid(self, **kwargs):
            """Called before the object is deleted."""
            super().pre_delete_valid(**kwargs)

        def post_delete_valid(self, **kwargs):
            """Called after the delete; the deleted data is in self.copied_object."""
            super().post_delete_valid(**kwargs)

    @admin.register(Order, site=site)
    class OrderAdmin(admin.ModelWebixAdmin):
        delete_view = OrderDeleteView


Permission Methods
~~~~~~~~~~~~~~~~~~

.. code-block:: python

    def has_add_permission(self, view, request):
        """Return True if the user can create objects."""

    def has_change_permission(self, view, request, obj=None):
        """Return True if the user can edit the object."""

    def has_delete_permission(self, view, request, obj=None):
        """Return True if the user can delete the object."""

    def has_view_permission(self, view, request, obj=None):
        """Return True if the user can view the object."""

    def has_module_permission(self, request):
        """Return True if the model should appear in the admin menu."""

    def has_only_superuser_views_permission(self, request):
        """Return False if only_superuser_views is set and the user is not a superuser.
        The generated views check it before every other permission."""

    def get_model_perms(self, request):
        """Return a dict of all permissions: {'add': bool, 'change': bool,
        'delete': bool, 'view': bool}."""

**Example - Conditional delete permission:**

.. code-block:: python

    def has_delete_permission(self, view, request, obj=None):
        if obj is not None:
            if obj.is_used():
                return False
        if view is not None:
            return super(view.__class__, view).has_delete_permission(request=request, obj=obj)
        return False

    def get_info_no_delete_permission(self, view, has_permission, request, obj=None):
        if obj is not None and obj.is_used():
            return ['Cannot delete: this item is referenced by other records.']
        if view is not None:
            return super(view.__class__, view).get_info_no_delete_permission(
                has_permission, request, obj=obj
            )
        return ['Cannot delete this item.']

Permission info methods return messages displayed to the user when permission is denied:

.. code-block:: python

    def get_info_no_add_permission(self, view, has_permission, request):
    def get_info_no_change_permission(self, view, has_permission, request, obj=None):
    def get_info_no_delete_permission(self, view, has_permission, request, obj=None):
    def get_info_no_view_permission(self, view, has_permission, request, obj=None):

Failure related objects methods return instances that prevent an operation:

.. code-block:: python

    def get_failure_add_related_objects(self, request):
    def get_failure_change_related_objects(self, request, obj=None):
    def get_failure_delete_related_objects(self, request, obj=None):
    def get_failure_view_related_objects(self, request, obj=None):

Unlike the other admin methods they receive no ``view``: the views call the admin method
directly.


URL Methods
~~~~~~~~~~~

Override to customize URL generation:

.. code-block:: python

    def get_url_create(self, view=None):
    def get_url_update(self, view=None, obj=None):
    def get_url_delete(self, view=None, obj=None):
    def get_url_list(self, view=None):
    def get_url_create_kwargs(self, view=None):

**Example - Add query parameters to URLs:**

.. code-block:: python

    def get_url_create(self, view):
        url = super(view.__class__, view).get_url_create()
        if url is not None and view.persona_id is not None:
            return url + '?persona_pk={}'.format(view.persona_id)
        return url

    def get_url_list(self, view):
        url = super(view.__class__, view).get_url_list()
        if url is not None and view.persona_id is not None:
            return url + '?persona_pk={}'.format(view.persona_id)
        return url


View Generation Methods
~~~~~~~~~~~~~~~~~~~~~~~

These methods generate the actual Django view classes. Override them for deep customization:

.. code-block:: python

    def get_add_view(self):
        """Return the create view class."""

    def get_change_view(self):
        """Return the update view class."""

    def get_delete_view(self):
        """Return the delete view class."""

    def get_list_view(self):
        """Return the list view class."""


Dispatch
~~~~~~~~

The ``dispatch`` method receives the ``view`` instance via ``kwargs``. Use it to set
per-request state on the view:

.. code-block:: python

    def dispatch(self, request, *args, **kwargs):
        view = kwargs.pop('view')
        # Set custom attributes on the view
        view.url_name = resolve(request.path_info).url_name
        pk = request.GET.get('parent_pk')
        if pk is not None:
            view.parent = MyModel.objects.filter(pk=pk).first()
        else:
            view.parent = None
        return super(view.__class__, view).dispatch(request, *args, **kwargs)


Response and Navigation
~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

    def response_valid(self, view=None, success_url=None, **kwargs):
        """Customize the response after a successful save or delete."""

    def get_success_url(self, view=None, next_step=None):
        """Return the URL to redirect to after a successful operation."""

    def get_container_id(self, view, request):
        """Return the Webix container ID where the view is rendered.
        Override this to render views in different containers."""

**Example - Redirect to parent after save:**

.. code-block:: python

    from django.urls import reverse
    from django_webix.views import WebixCreateView, WebixUpdateView

    def get_success_url(self, view=None, next_step=None):
        if issubclass(type(view), (WebixCreateView, WebixUpdateView)):
            return reverse(
                'dwadmin:myapp.parent.update',
                kwargs={'pk': view.object.parent.pk}
            )
        return super(view.__class__, view).get_success_url()

**Example - Render in a sub-container:**

.. code-block:: python

    def get_container_id(self, view, request):
        if view.parent is not None:
            return 'child_items_container'
        return super(view.__class__, view).get_container_id(request=request)


URL Generation
~~~~~~~~~~~~~~

The ``get_urls()`` method generates URL patterns for all enabled views:

.. code-block:: python

    def get_urls(self):
        _prefix = self.get_prefix()
        if _prefix not in [None, '']:
            _prefix += '/'
        else:
            _prefix = ''

        _urls = []
        if self.enable_url_list:
            _urls.append(path(
                _prefix + '',
                self.get_list_view().as_view(),
                name=self.get_url_pattern_list()
            ))
        if self.enable_url_create:
            _urls.append(path(
                _prefix + 'create/',
                self.get_add_view().as_view(),
                name=self.get_url_pattern_create()
            ))
        if self.enable_url_delete:
            _urls.append(path(
                _prefix + '<str:pk>/delete/',
                self.get_delete_view().as_view(),
                name=self.get_url_pattern_delete()
            ))
        if self.enable_url_update:
            _urls.append(path(
                _prefix + '<str:pk>/update/',
                self.get_change_view().as_view(),
                name=self.get_url_pattern_update()
            ))
        return _urls

URL patterns follow the convention: ``dwadmin:<app_label>.<model_name>.<action>[.<prefix>]``

For example, with ``myapp.Product`` registered with prefix ``active``:

- ``dwadmin:myapp.product.list.active``
- ``dwadmin:myapp.product.create.active``
- ``dwadmin:myapp.product.update.active``
- ``dwadmin:myapp.product.delete.active``


Complete Example
-----------------

A comprehensive admin registration showing common patterns:

.. code-block:: python

    from django.utils.translation import gettext_lazy as _
    from django_webix.contrib import admin
    from django_webix.forms import WebixModelForm, WebixTabularInlineFormSet
    from django_webix.views import WebixCreateView, WebixListView, WebixUpdateView
    from django_webix.views.generic.actions import multiple_delete_action

    from myproject.dwadmin import site
    from myapp.models import Order, OrderItem


    class OrderItemForm(WebixModelForm):
        class Meta:
            model = OrderItem
            fields = ['product', 'quantity', 'unit_price']
            localized_fields = '__all__'


    class OrderItemInline(WebixTabularInlineFormSet):
        model = OrderItem
        form_class = OrderItemForm


    class OrderForm(WebixModelForm):
        class Meta:
            model = Order
            fields = ['customer', 'status', 'notes']
            localized_fields = '__all__'

        def get_fieldsets(self, **kwargs):
            fs = self.get_elements
            if self.instance.pk is not None:
                fs['customer'].update({'disabled': True})
            return [
                {
                    'rows': [
                        {'view': 'template', 'template': _('Order Details'), 'type': 'header'},
                        {'cols': [fs['customer'], fs['status']]},
                        {'cols': [fs['notes']]},
                    ]
                }
            ]


    @admin.register(Order, site=site)
    class OrderAdmin(admin.ModelWebixAdmin):
        # Form
        form = OrderForm
        template_form_style = 'tabs'
        errors_on_popup = True

        # Buttons
        enable_button_save_addanother = False

        # Inlines (dynamic)
        def get_inlines(self, view, object, request):
            if issubclass(type(view), WebixCreateView):
                return []
            return [OrderItemInline]

        # Templates
        change_list_template = 'myapp/order_list.js'
        change_form_template = 'myapp/order_form.js'

        # List
        list_display = ['number', 'customer__name', 'status', 'total', 'created_date']
        enable_json_loading = True
        paginate_count_default = 50
        enable_column_copy = False
        ordering = ['-created_date']
        actions = [multiple_delete_action]

        # Copy
        model_copy_fields = ['customer', 'status', 'notes']

        # Queryset
        def get_queryset(self, view=None, request=None):
            qs = super().get_queryset(view=view, request=request)
            qs = qs.filter(company_id=request.session['company_pk'])
            if issubclass(type(view), WebixListView):
                qs = qs.select_related('customer')
            return qs

        # Form kwargs
        def get_form_kwargs(self, view=None):
            kwargs = super(view.__class__, view).get_form_kwargs()
            kwargs['company_id'] = view.request.session['company_pk']
            return kwargs

        # Lifecycle
        def pre_forms_valid(self, view, form=None, inlines=None, **kwargs):
            if issubclass(type(view), WebixCreateView):
                form.instance.company_id = view.request.session['company_pk']
                form.instance.created_by = view.request.user
            return super(view.__class__, view).pre_forms_valid(form, inlines, **kwargs)

        # Permissions
        def has_delete_permission(self, view, request, obj=None):
            if obj is not None and obj.status == 'completed':
                return False
            if view is not None:
                return super(view.__class__, view).has_delete_permission(
                    request=request, obj=obj
                )
            return False

        def get_info_no_delete_permission(self, view, has_permission, request, obj=None):
            if obj is not None and obj.status == 'completed':
                return [_('Completed orders cannot be deleted.')]
            if view is not None:
                return super(view.__class__, view).get_info_no_delete_permission(
                    has_permission, request, obj=obj
                )
            return [_('Cannot delete this order.')]
