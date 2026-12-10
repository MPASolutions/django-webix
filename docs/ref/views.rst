Views
=====

django-webix provides a set of class-based views that integrate with the `Webix <https://webix.com>`_
UI library. These views extend Django's standard generic views with Webix-specific rendering,
permissions, URL management, and JavaScript template generation.

.. code-block:: python

    from django_webix.views import (
        WebixCreateView,
        WebixDeleteView,
        WebixDetailView,
        WebixListView,
        WebixTemplateListView,
        WebixUpdateView,
    )
    from django_webix.views.generic.base import WebixFormView, WebixTemplateView


WebixTemplateView
-----------------

A base template view for rendering Webix UI components. Use it for custom pages that don't map to
a Django model (dashboards, pivot tables, etc.).

.. code-block:: python

    from django_webix.views.generic.base import WebixTemplateView

    class DashboardView(WebixTemplateView):
        template_name = 'myapp/dashboard.html'

        def get_context_data(self, **kwargs):
            context = super().get_context_data(**kwargs)
            context['stats'] = compute_stats()
            return context

**Overridable methods:**

- ``get_container_id(request)`` - Returns ``settings.WEBIX_CONTAINER_ID`` by default
- ``get_overlay_container_id(request)`` - Returns ``settings.WEBIX_OVERLAY_CONTAINER_ID``


WebixFormView
-------------

A view for displaying and processing ``WebixForm`` instances (non-model forms). Renders using a
Webix JS template and handles form submission.

.. code-block:: python

    from django.utils.decorators import method_decorator
    from django_webix.utils.decorators import script_login_required
    from django_webix.views.generic.base import WebixFormView
    from myapp.forms import FilterForm

    @method_decorator(script_login_required, name='dispatch')
    class FilterView(WebixFormView):
        form_class = FilterForm
        template_name = 'django_webix/generic/form.js'

        def get_form_kwargs(self):
            kwargs = super().get_form_kwargs()
            kwargs['queryset'] = MyModel.objects.filter(active=True)
            return kwargs

        def get_url_send(self):
            return reverse('myapp.filter')

        def get_success_url(self):
            return reverse('myapp.results')

        def form_valid(self, form):
            # Process the form data
            results = process_filter(form.cleaned_data)
            return HttpResponseRedirect(self.get_success_url())

**Key attributes:**

- ``form_class`` - The form class to use
- ``template_name`` - Defaults to ``'django_webix/generic/form.js'``
- ``url_pattern_send`` - URL pattern name for form submission


WebixListView
-------------

The primary view for displaying model data in a Webix datatable with server-side filtering,
sorting, pagination, and actions.

.. code-block:: python

    from django_webix.views import WebixListView
    from myapp.models import Product

    class ProductListView(WebixListView):
        model = Product

.. image:: /static/screens/generic_list.png
   :alt: The list of the books in the demo: a filter under every column header, the total of the prices in the footer, paging and the actions of the selected rows

**Class attributes:**

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``model``
     -
     - The Django model to display
   * - ``pk_field``
     - ``None``
     - Primary key field name (defaults to ``'id'``)
   * - ``fields``
     - ``None``
     - List of field/column definitions (see below)
   * - ``order_by``
     - ``None``
     - Default ordering tuple, e.g., ``('-created_at',)``
   * - ``actions``
     - ``[]``
     - List of action functions (e.g., ``[multiple_delete_action]``)
   * - ``enable_json_loading``
     - ``False``
     - Enable server-side pagination (AJAX). Set to ``True`` for large datasets
   * - ``paginate_count_default``
     - ``100``
     - Number of rows per page
   * - ``paginate_start_default``
     - ``0``
     - Starting index
   * - ``paginate_count_key``
     - ``'count'``
     - GET/POST parameter name for page size
   * - ``paginate_start_key``
     - ``'start'``
     - GET/POST parameter name for start index
   * - ``template_name``
     - ``'django_webix/generic/list.js'``
     - The JavaScript template
   * - ``title``
     - ``None``
     - List title (defaults to model's ``verbose_name_plural``)
   * - ``enable_column_webgis``
     - ``True``
     - Show WebGIS map column (requires ``django_webix_leaflet``)
   * - ``enable_column_copy``
     - ``True``
     - Show copy/duplicate column
   * - ``enable_column_delete``
     - ``True``
     - Show delete column
   * - ``column_delete_hidden_field``
     - ``None``
     - Row field that hides the delete command on the rows where it is true; it must be among the list fields
   * - ``enable_row_click``
     - ``True``
     - Enable navigating to update view on row click
   * - ``type_row_click``
     - ``'single'``
     - Click type: ``'single'`` or ``'double'``
   * - ``enable_actions``
     - ``True``
     - Show actions toolbar
   * - ``fields_editable``
     - ``[]``
     - List of field names editable directly in the list
   * - ``update_row_after_edit``
     - ``False``
     - After an edit in the list, the server sends back the whole row, so computed columns
       follow the change
   * - ``lookup_paths``
     - ``[]``
     - Extra ORM paths the client may filter and sort on (e.g. ``['customer__city']``). The
       primary key and the paths of the columns (``field_name``, ``field_pk`` and the column
       ``id``) are always allowed; a filter or a sort on any other path gets a 400 before any
       query. Override ``lookup_allowed(lookup, lookup_paths)`` to change the rule for one list
   * - ``adjust_row_height``
     - ``False``
     - Adjust row height to content
   * - ``header_rows``
     - ``2``
     - Number of header rows (label + filter)
   * - ``errors_on_popup``
     - ``False``
     - Show errors in popup instead of inline

Fields and Filters
~~~~~~~~~~~~~~~~~~

The ``fields`` attribute defines the columns and their server-side filter behavior. Each entry is a
dict with ``field_name``, ``datalist_column``, and optionally ``footer`` and ``click_action``.

**Text filter** (``icontains``):

.. code-block:: python

    {
        'field_name': 'name',
        'datalist_column': '{id: "name", serverFilterType: "icontains", '
            'header: ["Name", {content: "serverFilter"}], fillspace: true, sort: "server"}'
    }

**Number filter** (``numbercompare`` - supports operators like ``<=5``, ``>10``):

.. code-block:: python

    {
        'field_name': 'price',
        'footer': Sum('price'),
        'datalist_column': '{id: "price", serverFilterType: "numbercompare", '
            'header: ["Price", {content: "numberFilter"}], '
            'css: {"text-align": "right"}, adjust: "all", sort: "server"}'
    }

**FK/Select filter** (``exact`` with options):

.. code-block:: python

    {
        'field_name': 'category__name',
        'field_pk': 'category__pk',
        'datalist_column': '{id: "category__name", serverFilterType: "exact", '
            'header: ["Category", {content: "serverSelectFilter", '
            'options: category__name_options}], adjust: "all", sort: "server"}'
    }

**Date range filter** (``range``):

.. code-block:: python

    {
        'field_name': 'created_at',
        'datalist_column': '{id: "created_at", serverFilterType: "range", '
            'header: ["Created", {content: "serverDateRangeFilter"}], '
            'adjust: "all", sort: "server"}'
    }

**Boolean filter** (with Yes/No options):

.. code-block:: python

    {
        'field_name': 'is_active',
        'datalist_column': '{id: "is_active", serverFilterType: "exact", '
            'template: custom_checkbox_yesnonone, '
            'header: ["Active", {content: "serverSelectFilter", '
            'options: [{id: "True", value: "Yes"}, {id: "False", value: "No"}]}], '
            'adjust: "all", sort: "server"}'
    }

**Custom click action:**

.. code-block:: python

    {
        'field_name': 'code',
        'click_action': 'open_detail(el["id"]);',
        'datalist_column': '{id: "code", header: ["Code", {content: "serverFilter"}], '
            'fillspace: true, sort: "server"}'
    }

**Footer with aggregations:**

The list has no footer attribute: the footer row appears as soon as one field has a ``footer``
key. Put a Django aggregation (``Sum``, ``Count``, ``Avg``, etc.) in it; ``get_footer()``
computes all of them in one query on the filtered queryset:

.. code-block:: python

    from django.db.models import Sum, Count

    fields = [
        {
            'field_name': 'amount',
            'footer': Sum('amount'),
            'datalist_column': '...'
        },
        {
            'field_name': 'id',
            'footer': Count('id'),
            'datalist_column': '...'
        },
    ]

Overridable Methods
~~~~~~~~~~~~~~~~~~~

**``get_initial_queryset()``** - Customize the base queryset:

.. code-block:: python

    def get_initial_queryset(self):
        return super().get_initial_queryset().filter(
            organization=self.request.user.organization
        )

**``get_objects_datatable()``** - Customize the data written into the template. It is used only
with ``enable_json_loading = False``; with JSON loading the rows come from ``json_response()``:

.. code-block:: python

    def get_objects_datatable(self):
        qs = self.get_queryset()
        # Custom processing...
        return list(qs.values('id', 'name', 'computed_value'))

**``get_fields()``** - Dynamically modify fields:

.. code-block:: python

    def get_fields(self, fields=None):
        _fields = super().get_fields(fields)
        if not self.request.user.is_superuser:
            _fields = [f for f in _fields if f['field_name'] != 'internal_code']
        return _fields

**Complete ListView example:** the list of the books of the demo (:doc:`../demo_and_tests`, menu Generic views,
List), the page in the image above. Every header is translatable: ``format_lazy`` writes the translated text, passed
through ``escapejs``, into the Webix configuration.

.. literalinclude:: ../../demo/library/examples/list_books.py
   :language: python
   :start-after: # [start-list]
   :end-before: # [end-list]

WebixTemplateListView
---------------------

A ``WebixListView`` without a model, for rows computed in Python. It shows no copy or delete
column, disables row click and grants only the view permission. Define ``fields`` and override
``get_objects_datatable()``, which must return a list of dicts whose keys are the column ids; the
base method raises ``ImproperlyConfigured``. Set ``title``, since there is no model to take it from.

.. code-block:: python

    from django_webix.views import WebixTemplateListView

    class StockSummaryView(WebixTemplateListView):
        title = 'Stock summary'
        fields = [
            {
                'field_name': 'warehouse',
                'datalist_column': '{id: "warehouse", header: ["Warehouse", {content: "textFilter"}], '
                    'fillspace: true, sort: "string"}'
            },
            {
                'field_name': 'quantity',
                'datalist_column': '{id: "quantity", header: ["Quantity"], adjust: "all", sort: "int"}'
            },
        ]

        def get_objects_datatable(self):
            return [
                {'id': i, 'warehouse': name, 'quantity': qty}
                for i, (name, qty) in enumerate(compute_stock(), start=1)
            ]


WebixCreateView and WebixUpdateView
------------------------------------

Views for creating and updating model instances with support for inline formsets. For a record filled in several
pages, one form per step, use ``WebixWizardView``: see :doc:`wizard`.

The create, update and delete views of the books in the demo:

.. literalinclude:: ../../demo/library/examples/form_books.py
   :language: python
   :start-after: # [start-views]
   :end-before: # [end-views]

.. image:: /static/screens/generic_create.png
   :alt: The form of a new book in the demo, saved empty: the required fields are red and a message lists them

The form, with its sections and columns, is in :doc:`forms`.

WebixCreateUpdateMixin
~~~~~~~~~~~~~~~~~~~~~~

Both ``WebixCreateView`` and ``WebixUpdateView`` share attributes from ``WebixCreateUpdateMixin``:

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Attribute
     - Default
     - Description
   * - ``logs_enable``
     - ``True``
     - Log create/update actions to Django's admin LogEntry
   * - ``errors_on_popup``
     - ``False``
     - Show validation errors in a popup window instead of inline
   * - ``enable_button_save_continue``
     - ``True``
     - Show "Save and Continue Editing" button
   * - ``label_button_save_continue``
     - ``None``
     - Text of the "Save and continue" button, e.g. to name the page the user lands on. ``None``
       keeps the default text
   * - ``enable_button_save_addanother``
     - ``True``
     - Show "Save and Add Another" button
   * - ``enable_button_save_gotolist``
     - ``True``
     - Show "Save and Go to List" button
   * - ``enable_button_reload``
     - ``True``
     - Show "Reload" button
   * - ``template_style``
     - ``None``
     - Form layout style: ``'standard'``, ``'tabs'``, or ``'monotabs'``
   * - ``default_id_tabbar``
     - ``None``
     - Default active tab ID when using tab layout
   * - ``template_warnings_name``
     - ``'django_webix/include/form_warnings.js'``
     - Template rendered when ``warnings_clean`` of the form or of an inline returns warnings,
       to ask the user to confirm the save

WebixCreateView
~~~~~~~~~~~~~~~

**Extra attributes:**

- ``model_copy_fields`` - List of field names to copy when duplicating (via ``?pk_copy=<pk>``).
  Defaults to all form fields if ``None``.
- ``inlines_copy_fields`` - Dict mapping inline classes to their copy fields.
- ``send_initial_data`` - Dict of initial data to pre-fill the form.

WebixUpdateView
~~~~~~~~~~~~~~~

The same attributes as ``WebixCreateView``, on the object of the ``pk`` in the url.

Form toolbar
~~~~~~~~~~~~

``create.js`` and ``update.js`` draw the buttons at the bottom in the ``toolbar_form`` block, which includes
``django_webix/include/toolbar_form.js``: Delete on the left, the save buttons on the right. To add buttons,
override ``toolbar_form`` with an include of a template that extends ``django_webix/include/toolbar_form.js`` and
fills ``extra_buttons_left`` (after Delete) or ``extra_buttons_right`` (before the save buttons). A step of a wizard
uses ``django_webix/include/toolbar_form_wizard.js`` instead, with Back, Skip and Next in ``extra_buttons_right``:
see :doc:`wizard`.

Lifecycle Hooks
~~~~~~~~~~~~~~~

Both create and update views provide hooks for custom business logic. The base hooks are not
empty: ``pre_forms_valid`` sends ``django_webix_view_pre_save``, ``post_form_save`` sends
``django_webix_view_pre_inline_save``, and ``post_forms_valid`` sends ``django_webix_view_post_save``
and writes the admin ``LogEntry`` (see `Signals`_). Always call ``super()``:

.. code-block:: python

    class ProductCreateView(WebixCreateView):
        model = Product
        form_class = ProductForm
        inlines = [ComponentInline]

        def pre_forms_valid(self, form=None, inlines=None, **kwargs):
            """Called before any data is saved. Use for validation or setup."""
            super().pre_forms_valid(form=form, inlines=inlines, **kwargs)

        def post_form_save(self, form=None, inlines=None, **kwargs):
            """Called after the main form is saved but before inlines are saved."""
            super().post_form_save(form=form, inlines=inlines, **kwargs)
            # Example: set a computed field
            self.object.total = self.object.compute_total()
            self.object.save(update_fields=['total'])

        def post_forms_valid(self, form=None, inlines=None, **kwargs):
            """Called after all data (form + inlines) is saved."""
            super().post_forms_valid(form=form, inlines=inlines, **kwargs)
            # Example: send notification
            notify_team(self.object)

Between these hooks ``forms_valid()`` calls ``form_save(form)`` and ``inlines_save(inlines)``. Both
save the data and empty the file fields the user cleared; returning a response from either stops
the save and sends that response. The file fields they clear are the ones whose state empties them.

Every file field has a state, ``FileState`` of ``django_webix.forms.files``, built once per form by
``get_file_states(form)``: the file saved on its record (on a new inline row the default of the
field), the files a wizard keeps, the files chosen with the request and its delete toggle
(``<prefix>-<field>_clean``). It is the only reader of the files of a request and of their toggles:
the page, the save and the wizard ask it, so a project that changes how a file field behaves
changes ``FileState``, never one of its readers.

- A field is cleared when its toggle is on over a file and no new file came with it: on the page
  the last gesture wins (choosing a file turns the toggle off, pressing the toggle sets the chosen
  file aside, releasing it gives the file back), and when a forged request sends both the new file
  is saved. The toggle on a required field is refused with the error of the required field.
- A disabled or read only field takes neither a file nor its toggle.
- The page shows the saved file and the kept ones, never a name sent with the data, and a read
  only field shows its record. Only the saved file has a download address, and an image a
  thumbnail when it is in its storage: the storage is asked once per field, only for an image.
- A form drawn again after an error shows the saved file with its toggle as the user left it, so a
  removal can still be taken back; a file chosen does not come back, and its field says to choose
  it again.
- A new inline row left empty is not created by the delete toggle of its default file.

**Passing extra kwargs to the form:**

.. code-block:: python

    class ProductUpdateView(WebixUpdateView):
        model = Product
        form_class = ProductForm

        def get_form_kwargs(self):
            kwargs = super().get_form_kwargs()
            kwargs['company'] = self.request.user.company
            return kwargs

**Complete create/update example with inlines:**

.. code-block:: python

    from django_webix.forms import WebixTabularInlineFormSet
    from django_webix.views import WebixCreateView, WebixUpdateView
    from myapp.forms import OrderForm, OrderItemForm
    from myapp.models import Order, OrderItem

    class OrderItemInline(WebixTabularInlineFormSet):
        model = OrderItem
        form_class = OrderItemForm
        factory_kwargs = {'extra': 1}

    class OrderCreateView(WebixCreateView):
        model = Order
        form_class = OrderForm
        inlines = [OrderItemInline]
        enable_button_save_addanother = False
        template_style = 'standard'
        model_copy_fields = ['customer', 'payment_terms']

        def post_forms_valid(self, form=None, inlines=None, **kwargs):
            super().post_forms_valid(form=form, inlines=inlines, **kwargs)
            self.object.recalculate_totals()

    class OrderUpdateView(WebixUpdateView):
        model = Order
        form_class = OrderForm
        inlines = [OrderItemInline]
        template_style = 'standard'

        def post_forms_valid(self, form=None, inlines=None, **kwargs):
            super().post_forms_valid(form=form, inlines=inlines, **kwargs)
            self.object.recalculate_totals()


WebixDeleteView
---------------

View for deleting a model instance. Shows related objects and protected relations before confirming.

.. code-block:: python

    from django_webix.views import WebixDeleteView
    from myapp.models import Product

    class ProductDeleteView(WebixDeleteView):
        model = Product

.. image:: /static/screens/generic_delete.png
   :alt: The delete page of a book in the demo: the count of the objects deleted with it and the tree of its chapters, paragraphs and reviews

**Attributes:**

- ``logs_enable`` (default ``True``) - Log deletion to admin LogEntry
- ``exclude_models`` (default ``None``) - List of models to exclude from related objects display
- ``only_models`` (default ``None``) - Only show these models in related objects display

**Lifecycle hooks:**

.. code-block:: python

    class ProductDeleteView(WebixDeleteView):
        model = Product

        def pre_delete_valid(self, **kwargs):
            """Called before the object is deleted."""
            # Example: archive instead of delete
            super().pre_delete_valid(**kwargs)

        def post_delete_valid(self, **kwargs):
            """Called after the object is deleted. self.copied_object has the deleted data."""
            super().post_delete_valid(**kwargs)
            clear_product_cache(self.copied_object.pk)

        def get_failure_delete_related_objects(self, request, obj=None):
            """Return the model instances that block the deletion."""
            blocking = list(super().get_failure_delete_related_objects(request, obj))
            if obj is not None:
                blocking += list(obj.invoiceitem_set.all())
            return blocking

``get_failure_delete_related_objects`` returns model instances, not messages. When the list is not
empty the delete is refused, and the page lists each instance with its ``verbose_name`` and its
``str()``.


WebixDetailView
---------------

A read-only view of one object. It refuses users without the view permission (403) and gives the
template the permission, URL and container context of the other views. Its template
``django_webix/generic/detail.js`` shows only the objects returned by
``get_failure_view_blocking_objects`` and ``get_failure_view_related_objects``: the page itself
goes in the ``content`` block of a template that extends it.

The detail of a book in the demo: the view adds the average of the reviews to the context, the template draws the
cover, the fields and the chapters.

.. literalinclude:: ../../demo/library/examples/detail_book.py
   :language: python
   :start-after: # [start-detail]
   :end-before: # [end-detail]

.. literalinclude:: ../../demo/library/templates/library/book_detail.js
   :language: js+django

.. image:: /static/screens/generic_detail.png
   :alt: The detail page of a book in the demo: the cover, the fields, the rating and the table of the chapters

Inline Formsets
---------------

Inline formsets allow editing related models within a create/update view.

WebixTabularInlineFormSet
~~~~~~~~~~~~~~~~~~~~~~~~~

Renders the inline as a table, one row per object. The chapters of a book in the demo, which the user sorts by
dragging the rows (``sortable_field``):

.. literalinclude:: ../../demo/library/examples/inline_tabular.py
   :language: python
   :start-after: # [start-inline]
   :end-before: # [end-inline]

The view lists the inline in ``inlines``:

.. literalinclude:: ../../demo/library/examples/inline_tabular.py
   :language: python
   :start-after: # [start-view]
   :end-before: # [end-view]

.. image:: /static/screens/inline_tabular.png
   :alt: The chapters of a book as a tabular inline: a drag handle on the left of every row, the delete icon on the right, Add under the table

``factory_kwargs`` is passed to the inline formset factory of Django: ``{"extra": 1, "min_num": 0}`` adds one empty
row and asks for no row.

WebixStackedInlineFormSet
~~~~~~~~~~~~~~~~~~~~~~~~~

Renders each inline form as a panel with the whole form. The reviews of a book in the demo; a form of an inline
row with ``get_fieldsets`` places the hidden fields of the row too:

.. literalinclude:: ../../demo/library/examples/inline_stacked.py
   :language: python
   :start-after: # [start-inline]
   :end-before: # [end-inline]

.. image:: /static/screens/inline_stacked.png
   :alt: The reviews of a book as a stacked inline: one panel per review with its header, reviewer, rating, date and comment

**Inline attributes:**

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Attribute
     - Description
   * - ``model``
     - The related model
   * - ``form_class``
     - Custom form class (defaults to ``WebixModelForm``)
   * - ``fields``
     - Fields to include (alternative to ``form_class``)
   * - ``factory_kwargs``
     - Dict with ``extra``, ``min_num``, ``max_num``, ``fk_name``, etc.
   * - ``formset_kwargs``
     - Extra kwargs passed to the formset constructor
   * - ``container_id``
     - Custom DOM container ID for the inline
   * - ``auto_position``
     - Auto-position the inline (default ``True``)
   * - ``accordion_collapsed``
     - Start collapsed (default ``False``)
   * - ``name``
     - Display name for the inline section
   * - ``sortable_field``
     - Field that stores the position of a row. The rows can then be dragged into place, the
       field is no longer shown and the drop rewrites it on every row. Tabular inline only
   * - ``panel_fields``
     - Fields moved out of the row into a panel opened by a button. They stay in the form and
       are still posted
   * - ``rows_per_page``
     - Rows shown at a time. Every row is still built and posted; ``None`` (default) shows them all
   * - ``inlines``
     - Inlines of every row (default ``[]``). See `Nested Inlines`_
   * - ``nested_position``
     - Where the rows of ``inlines`` are drawn: ``"inline"`` inside the row, ``"window"`` in a window opened from
       the row. ``None`` (default) is ``"window"`` for a tabular inline and ``"inline"`` for a stacked one. See
       `Nested Inlines`_
   * - ``has_add_permission()``, ``has_change_permission()``, ``has_delete_permission()``
     - Methods of the inline, ``True`` by default. ``False`` hides the command in the page and is applied on the
       server too: without add the rows posted beyond the saved ones are neither validated nor saved, without change
       the saved rows are not written (not even to clear a file), without delete a saved row marked for deletion
       stays
   * - ``accordion_multi``
     - Stacked inline: more than one panel open at a time. ``None`` (default) is ``True`` without nested inlines and
       ``False`` with them. See `Nested Inlines`_
   * - ``custom_formset_class``
     - Formset base class used instead of ``BaseWebixInlineFormSet`` (see below)
   * - ``get_queryset()``
     - Method returning the rows to edit on an existing object; Django still limits them to the
       parent object

**Row panel and pages**: ``panel_fields`` moves the long fields of a tabular row into a panel opened by the button
at the end of the row, ``rows_per_page`` shows a few rows at a time. The chapters of the demo with their summary:

.. literalinclude:: ../../demo/library/examples/inline_panel.py
   :language: python
   :start-after: # [start-inline]
   :end-before: # [end-inline]

.. image:: /static/screens/inline_panel.png
   :alt: A tabular inline of chapters showing rows 1 to 5 of 12: the summary of the first chapter is open in its panel under the row

Custom Formset Class
~~~~~~~~~~~~~~~~~~~~

For advanced validation or queryset filtering, provide a custom formset class:

.. code-block:: python

    from django.core.exceptions import ValidationError
    from django_webix.forms.formsets import BaseWebixInlineFormSet

    class ValidatedItemFormSet(BaseWebixInlineFormSet):

        def clean(self):
            super().clean()
            total = sum(
                form.cleaned_data.get('quantity', 0)
                for form in self.forms
                if not form.cleaned_data.get('DELETE', False)
            )
            if total <= 0:
                raise ValidationError('At least one item with quantity > 0 is required.')

    class OrderItemInline(WebixTabularInlineFormSet):
        model = OrderItem
        form_class = OrderItemForm
        custom_formset_class = ValidatedItemFormSet

**Custom queryset for inline:**

.. code-block:: python

    class ActiveItemInline(WebixStackedInlineFormSet):
        model = OrderItem
        fields = '__all__'

        def get_queryset(self):
            return self.inline_model.objects.filter(active=True)

**Multiple inlines in a single view:**

.. code-block:: python

    class OrderCreateView(WebixCreateView):
        model = Order
        form_class = OrderForm
        inlines = [OrderItemInline, OrderNoteInline, OrderAttachmentInline]
        template_style = 'tabs'

.. _nested-inlines:

Nested Inlines
~~~~~~~~~~~~~~

The rows of an inline can have inlines of their own: a book with its chapters, every chapter with its paragraphs.
The inlines of the view are the rows of the first level; the inlines of an inline are the nested rows, bound to the
row they belong to. A nested inline is an ordinary inline class, listed in ``inlines`` of the inline that holds it.
It works in ``WebixCreateView`` and ``WebixUpdateView``, in the views of ``ModelWebixAdmin`` and in the steps of a
wizard (:doc:`wizard`). A generic inline can be nested too. An inline without ``inlines`` is drawn and saved as
before.

The demo (menu Nested inlines) has the four combinations of the table below on its books. The paragraphs
(``Paragraph.chapter`` is a foreign key to ``Chapter``, ``related_name="paragraphs"``) are ordinary inlines:

.. literalinclude:: ../../demo/library/examples/nested_rows.py
   :language: python
   :start-after: # [start-paragraphs]
   :end-before: # [end-paragraphs]

The chapters list them in ``inlines``, and the view lists the chapters:

.. literalinclude:: ../../demo/library/examples/nested_stacked_tabular.py
   :language: python
   :start-after: # [start-inline]
   :end-before: # [end-inline]

.. literalinclude:: ../../demo/library/examples/nested_stacked_tabular.py
   :language: python
   :start-after: # [start-view]
   :end-before: # [end-view]

In the admin the inline with nested inlines goes in ``inlines`` of the registration, as any inline:

.. literalinclude:: ../../demo/library/examples/nested_admin.py
   :language: python
   :start-after: # [start-admin]
   :end-before: # [end-admin]

The nested inline keeps every attribute of an inline (``fields``, ``form_class``, ``factory_kwargs``, ``name``,
``get_queryset()``, the ``has_*_permission`` methods...). Its name (``name``, or the plural verbose name of its
model) is the title of its block in the row and of the window.

**Position of the nested rows**

``nested_position`` of the inline that holds the nested inlines chooses where its rows show them:

- ``"inline"``: inside the panel of a stacked row, after its fields, under a section with the name of the nested
  inline. A tabular row has no room for a block: ``"inline"`` declared on a tabular inline with ``inlines`` is a
  configuration error.
- ``"window"``: in a window opened by a button of the row. In a tabular row the button is a column before the delete
  icon, headed with the names of the nested inlines; in a stacked row it is in the body of the panel, after the
  fields. The button shows the number of nested rows. The window is as high as its rows, up to 80% of the browser
  window, then its rows scroll. The window is hidden, not destroyed, when it is closed: its fields stay in the page
  and are sent with the save of the form. The windows go away with the form.
- ``None`` (default): ``"window"`` for a tabular inline, ``"inline"`` for a stacked one. A declared value wins, so
  the nested rows of a stacked row can go in a window too.

Tabular or stacked is chosen for each level by its class, as for any inline. The four combinations:

.. list-table::
   :header-rows: 1
   :widths: 10 20 20 20 30

   * -
     - Rows
     - Nested rows
     - ``nested_position``
     - Page
   * - A
     - stacked
     - tabular
     - ``"inline"`` (default)
     - A table of paragraphs in the panel of every chapter
   * - B
     - tabular
     - tabular
     - ``"window"`` (default)
     - A table of chapters; every chapter opens a window with a table of its paragraphs
   * - C
     - tabular
     - stacked
     - ``"window"`` (default)
     - A table of chapters; every chapter opens a window with the panels of its paragraphs
   * - D
     - stacked
     - stacked
     - ``"inline"`` (default)
     - Panels of paragraphs inside the panel of every chapter, indented and with lower, lighter headers (CSS class
       ``dw_nested_stacked`` of ``django_webix/inlines.css``)

**A**, the table of the paragraphs in the panel of every chapter:

.. image:: /static/screens/nested_stacked_tabular.png
   :alt: Combination A: chapters as panels, the open panel holds the number and title of the chapter and the table of its paragraphs

**B**, the paragraphs in a window opened from the row of a chapter (``nested_position`` is the default here, the
demo writes it to show it):

.. literalinclude:: ../../demo/library/examples/nested_tabular_tabular.py
   :language: python
   :start-after: # [start-inline]
   :end-before: # [end-inline]

.. image:: /static/screens/nested_tabular_tabular.png
   :alt: Combination B: a table of chapters, the window of the first chapter is open over it with the table of its paragraphs and a Close button

**C**, the paragraphs as panels in the window of a chapter:

.. image:: /static/screens/nested_tabular_stacked.png
   :alt: Combination C: a table of chapters, the window of the first chapter shows its paragraphs as panels, one open

**D**, the paragraphs as smaller panels inside the panel of their chapter:

.. image:: /static/screens/nested_stacked_stacked.png
   :alt: Combination D: chapters as panels, the open chapter holds its paragraphs as indented panels with lower headers; closed chapters show the number of their paragraphs

The header of a stacked row shows the number of its nested rows, also when its panel is closed.

**One open panel per level**

``accordion_multi`` sets whether a stacked inline keeps more than one panel open. ``None`` (default) is ``True`` for
an inline without nested inlines and that is not nested itself, as before; ``False`` for an inline with nested
inlines and for a nested inline: one panel open per level, the first one, and a row added is opened. A declared
``True`` or ``False`` wins over the default.

**Prefixes**

The nested rows of a row are a formset of their own, with its management form, whose prefix is the prefix of the
row followed by the prefix of the nested inline. The paragraphs of the first chapter have the prefix
``chapters-0-paragraphs``, their rows ``chapters-0-paragraphs-0``, ``chapters-0-paragraphs-1``... A request that
posts a chapter with a paragraph without the page (a test, a script):

.. code-block:: python

    data = {
        "chapters-TOTAL_FORMS": "1",
        "chapters-INITIAL_FORMS": "0",
        "chapters-0-number": "1",
        "chapters-0-title": "Beginning",
        "chapters-0-paragraphs-TOTAL_FORMS": "1",
        "chapters-0-paragraphs-INITIAL_FORMS": "0",
        "chapters-0-paragraphs-0-title": "First",
        "chapters-0-paragraphs-0-lines": "12",
    }

The empty row of a nested inline uses the placeholder ``__nested_prefix__`` instead of ``__prefix__``
(``empty_placeholder`` of the formset). The empty chapter is ``chapters-__prefix__`` and holds its empty paragraph
``chapters-__prefix__-paragraphs-__nested_prefix__``: adding a chapter replaces every ``__prefix__`` with its index,
adding a paragraph replaces ``__nested_prefix__``. For JavaScript of a page:

- ``create_inline(empty_form, totalForms, form_id, placeholder)`` takes the placeholder as fourth argument
  (default ``"__prefix__"``); ``dw_nested_add(prefix)`` is the Add of a nested inline, e.g.
  ``dw_nested_add("chapters-0-paragraphs")``;
- the window of a row is ``<row prefix>-row-nested-window`` (``chapters-0-row-nested-window``), opened by
  ``dw_nested_window_open("chapters-0-row-nested")``. Its body is a form of its own: the fields of the nested rows
  in a window are not in ``elements`` of the main form. ``dw_nested_forms(form_id)`` returns the forms of the
  windows of a main form; save, validation and server errors already go through them;
- the client rules of the nested rows added in the page are keyed by ``chapters-__prefix__-paragraphs-__prefix__-``
  in ``get_rules_template()``;
- the ``trigger_<prefix>`` function of a page is called for the rows of the first level only.

**Validation**

The formset of the rows is not valid when the nested rows of a row it keeps are not, even if the row itself is
valid. Every nested formset is validated, so all the errors come back at once. The nested rows of a row marked for
deletion are not validated.

A new row with only its nested rows filled counts as changed: it is validated, so its required fields are asked
for, and saved with them. A row left as proposed (``initial``) is saved when its nested rows are filled.

In the page, an error on a nested row opens the panel of its row or its window; an error sent back by the server
does the same with the first nested field in error. The nested rows of a row marked for deletion are not checked in
the page either, and their window is not opened; unmarking the row brings their checks back.

**Saving**

``save()`` of the formset saves the rows, then the nested rows of every row saved, bound to it. The nested rows of a
deleted row are not saved: they follow the ``on_delete`` of their foreign key (``CASCADE`` deletes them with the
row). Before
saving, the file fields of the nested rows that the page asked to clear are emptied, as for the rows of the first
level (``inline_files_clean()`` of the view). ``save(commit=False)`` saves no nested rows: call ``save_nested()``
after saving the rows.

**Permissions and read only**

The nested rows can be written when their row can: a new row with the add permission of its inline, a saved row
with the change permission. Otherwise the nested inline is read only: no Add, no change, no delete, no empty rows.
When the row can be written the ``has_*_permission`` methods of the nested inline decide as usual. A wizard step
drawn read only makes its nested rows read only the same way.

The permissions are applied on the server as well, on both levels: a POST built by hand cannot add, change or
delete the rows that the page does not let the user touch (see the ``has_*_permission()`` methods in the inline
attributes). A management form missing or tampered with, of the rows or of the nested rows of a row, is an error of
its formset (``non_form_errors()``, code ``missing_management_form``), as in Django: the page comes back with the
error and nothing is saved.

**Configuration errors**

``ImproperlyConfigured`` is raised when the formset is built, that is when the page is opened:

- a nested inline with ``inlines`` of its own (a third level);
- a ``nested_position`` other than ``"inline"`` and ``"window"``;
- a tabular inline with ``inlines`` and ``nested_position = "inline"`` declared.

**Limits**

- Two levels at most.
- Every row builds the formsets of its nested inlines, also when they are empty, with their extra rows and a query
  for the nested rows of every saved row; every row with ``"window"`` has its window in the page. An inline with
  many rows multiplies this cost: ``rows_per_page`` limits the rows on screen, not the rows built.
- A nested inline with ``sortable_field`` gives a position to every row on Add, the empty extra rows included, as
  an inline of the first level does: such an inline is meant with ``factory_kwargs = {"extra": 0}``.
- The number of nested rows in a header or in a button is written again when a nested row is added or deleted and
  when the window is closed, not while typing. In the page a new nested row counts as soon as one of its visible
  fields holds a value, an initial value too, while the server counts the new rows the user changed.


Permissions
-----------

WebixPermissionsMixin
~~~~~~~~~~~~~~~~~~~~~

All views inherit ``WebixPermissionsMixin`` which provides Django's standard permission checks.

**Permission attributes (set as class attributes to override):**

.. code-block:: python

    class RestrictedListView(WebixListView):
        model = Product
        add_permission = False        # Override: disable add for everyone
        change_permission = None      # None = use Django's standard check
        delete_permission = None
        view_permission = None
        check_permissions = True      # Set to False to skip all checks
        remove_disabled_buttons = False  # True = hide buttons instead of disabling

**Overriding permission methods:**

.. code-block:: python

    class TeamProductListView(WebixListView):
        model = Product

        def has_add_permission(self, request):
            return request.user.groups.filter(name='Editors').exists()

        def has_change_permission(self, request, obj=None):
            if obj and obj.locked:
                return False
            return super().has_change_permission(request, obj)

        def has_delete_permission(self, request, obj=None):
            return request.user.is_superuser

        def has_view_permission(self, request, obj=None):
            return True  # Everyone can view

**Custom permission messages:**

.. code-block:: python

    class ProductUpdateView(WebixUpdateView):
        model = Product
        form_class = ProductForm

        def get_info_no_change_permission(self, has_permission, request, obj=None):
            if not has_permission:
                if obj and obj.locked:
                    return ['This product is locked and cannot be edited.']
                return ['You do not have permission to edit this product.']
            return []

**Failure related objects (blocking operations):**

.. code-block:: python

    class ProductDeleteView(WebixDeleteView):
        model = Product

        def get_failure_delete_related_objects(self, request, obj=None):
            """Return the model instances that block the deletion."""
            blocking = list(super().get_failure_delete_related_objects(request, obj))
            if obj is not None:
                blocking += list(obj.order_items.all())
            return blocking

        def get_failure_add_blocking_objects(self, request):
            """Return list of dicts with 'text' and 'url' to block creation."""
            if not Category.objects.exists():
                return [{'text': 'Create a category first', 'url': reverse('myapp.category.create')}]
            return []


Signals
-------

django-webix dispatches signals during create, update, and delete operations:

.. code-block:: python

    from django_webix.views.generic.signals import (
        django_webix_view_pre_save,
        django_webix_view_pre_inline_save,
        django_webix_view_post_save,
        django_webix_view_pre_delete,
        django_webix_view_post_delete,
    )

**Signal arguments:**

- ``django_webix_view_pre_save`` - ``sender``, ``instance``, ``created`` (bool), ``form``, ``inlines``
- ``django_webix_view_pre_inline_save`` - ``sender``, ``instance``, ``created``, ``form``, ``inlines``
- ``django_webix_view_post_save`` - ``sender``, ``instance``, ``created``, ``form``, ``inlines``
- ``django_webix_view_pre_delete`` - ``sender``, ``instance``
- ``django_webix_view_post_delete`` - ``sender``, ``instance``

``sender`` is the **view instance**, not a model class, so ``@receiver(..., sender=Product)`` never
matches: filter on ``instance`` instead. In a create view ``django_webix_view_pre_save`` is sent
with ``instance=None``; read the unsaved object from ``form.instance``. The delete signals carry
the object as it was before the delete. The signals come from the view hooks: an override that
does not call ``super()`` does not send them.

**Example receiver:**

.. code-block:: python

    from django.dispatch import receiver
    from django_webix.views.generic.signals import django_webix_view_post_save
    from myapp.models import Product

    @receiver(django_webix_view_post_save)
    def on_product_saved(sender, instance, created, form, inlines, **kwargs):
        if isinstance(instance, Product):
            if created:
                send_new_product_notification(instance)
            else:
                update_search_index(instance)


Decorators
----------

``@script_login_required``
~~~~~~~~~~~~~~~~~~~~~~~~~~

A Webix-aware login decorator that redirects to the login page via a JavaScript response
(instead of a standard HTTP redirect), ensuring proper behavior within the Webix SPA shell.

.. code-block:: python

    from django.utils.decorators import method_decorator
    from django_webix.utils.decorators import script_login_required

    @method_decorator(script_login_required, name='dispatch')
    class ProductListView(WebixListView):
        model = Product

This is the recommended way to protect views in django-webix, instead of Django's standard
``login_required`` decorator.
