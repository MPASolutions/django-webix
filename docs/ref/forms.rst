Forms
=====

django-webix provides ``WebixForm`` and ``WebixModelForm`` classes that extend Django's standard forms
to generate `Webix <https://webix.com>`_ UI-compatible field structures. They convert standard Django
fields into Webix widget configurations (datepicker, richselect, combo, multicombo, etc.) and support
layouts with rows, cols, sections, and tabs.

.. code-block:: python

    from django_webix.forms import WebixForm, WebixModelForm


WebixForm
---------

A non-model form for custom forms that do not map directly to a Django model.

.. code-block:: python

    from django import forms
    from django_webix.forms import WebixForm

    class ContactForm(WebixForm):
        name = forms.CharField(max_length=100)
        email = forms.EmailField()
        message = forms.CharField(widget=forms.Textarea)

        class Meta:
            localized_fields = '__all__'

**Example with dynamic choices and extra kwargs:**

.. code-block:: python

    class OperatorFilterForm(WebixForm):
        operator = forms.ModelChoiceField(queryset=Operator.objects.none())
        date_from = forms.DateField(required=False)
        date_to = forms.DateField(required=False)

        class Meta:
            localized_fields = '__all__'

        def __init__(self, *args, **kwargs):
            queryset = kwargs.pop('queryset', None)
            super().__init__(*args, **kwargs)
            if queryset is not None:
                self.fields['operator'].queryset = queryset


WebixModelForm
--------------

A model-bound form that maps fields to a Django model, automatically generating Webix widgets based
on the model field types.

.. code-block:: python

    from django_webix.forms import WebixModelForm
    from myapp.models import Customer

    class CustomerForm(WebixModelForm):
        class Meta:
            model = Customer
            fields = '__all__'
            localized_fields = '__all__'

**Complete Meta options:**

.. code-block:: python

    class CustomerForm(WebixModelForm):
        class Meta:
            model = Customer
            fields = ['name', 'email', 'phone', 'address', 'category']
            # or: fields = '__all__'
            exclude = ['internal_notes']
            localized_fields = '__all__'  # use comma as decimal separator in i18n
            widgets = {
                'address': forms.Textarea(attrs={'rows': 3}),
            }
            labels = {
                'name': 'Full Name',
            }
            help_texts = {
                'email': 'Primary contact email address.',
            }


Form Parameters
---------------

These class-level attributes control the rendering behavior of the form. They are defined on
``BaseWebixMixin`` and apply to both ``WebixForm`` and ``WebixModelForm``.

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Parameter
     - Default
     - Description
   * - ``form_fix_height``
     - ``None``
     - Fix the form height (in px). When set, a vertical scroller is enabled if the form exceeds this height.
   * - ``min_count_suggest``
     - ``100``
     - Threshold for ``ModelChoiceField`` and ``ModelMultipleChoiceField``: if the queryset count exceeds
       this value, the field switches from a dropdown to an autocomplete (suggest) widget.
   * - ``style``
     - ``'stacked'``
     - Layout style. Use ``'stacked'`` for standard form layout or ``'tabular'`` when the form is
       rendered as an inline in tabular mode.
   * - ``label_width``
     - ``300``
     - Width in pixels of the label for each field.
   * - ``label_width_mobile``
     - ``120``
     - Width in pixels of the label on mobile devices (requires ``django_user_agents.middleware.UserAgentMiddleware``,
       see :doc:`/ref/configuration`).
   * - ``suggest_width``
     - ``None``
     - Width of the suggest/autocomplete dropdown. ``None`` means it inherits the parent width.
       Set to an ``int`` value to specify a fixed width.
   * - ``label_align``
     - ``'left'``
     - Alignment for field labels. Options: ``'left'``, ``'center'``, ``'right'``.
   * - ``three_state_booleans``
     - ``False``
     - Render boolean fields as a three-state radio, so an unanswered field differs from "No".
       ``True`` applies to every boolean field, a list or tuple only to the named ones. A field
       whose model field has ``blank=False`` must be answered; with ``null=True`` the empty answer
       is saved as ``None``, otherwise as ``False``.
   * - ``help_text_template``
     - an info icon
     - HTML appended to the label of every field that has a ``help_text``. The help text itself
       is shown as the tooltip of the field.

Three more attributes change the widgets of single fields: ``autocomplete_fields`` (fields that
always use an autocomplete widget), ``autocomplete_fields_exclude`` (fields that never use it,
even above ``min_count_suggest``) and ``readonly_fields`` (fields rendered disabled, whose posted
value is dropped in ``clean``). ``__init__`` resets all three to ``[]``, so a class attribute
is ignored. Set them in ``__init__`` after ``super().__init__()``, as the admin does. Without
``autocomplete_fields``, a ``ModelChoiceField`` or ``ModelMultipleChoiceField`` whose queryset
counts more than ``min_count_suggest`` rows switches to autocomplete anyway.

``readonly_fields`` is already read while ``__init__`` prepares the posted data and replaces the
read-only fields. To have it in effect during those steps too, override ``get_readonly_fields()``
instead. The base method returns every field when ``has_change_permission`` is ``False`` (see
`Permissions and Request`_).

**Example:**

.. code-block:: python

    class ProductForm(WebixModelForm):
        form_fix_height = 600
        min_count_suggest = 50
        label_width = 250
        label_align = 'left'
        three_state_booleans = ['is_organic']

        class Meta:
            model = Product
            fields = '__all__'
            localized_fields = '__all__'

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.autocomplete_fields = ['supplier']
            self.autocomplete_fields_exclude = ['category']

        def get_readonly_fields(self):
            return super().get_readonly_fields() + ['code']


``get_elements``
----------------

The ``get_elements`` property returns an ``OrderedDict`` where each key is a prefixed field name
and each value is a dictionary describing the Webix widget configuration. Override it to customize
individual fields.

.. code-block:: python

    @property
    def get_elements(self):
        elements = super().get_elements

        # Make a field readonly and disabled
        elements[self.add_prefix('serial_number')].update({
            'readonly': 'readonly',
            'disabled': True,
        })

        # Set custom width and label
        elements[self.add_prefix('quantity')].update({
            'width': 200,
            'labelWidth': 100,
            'label': 'Qty',
        })

        # Add placeholder text
        elements[self.add_prefix('search_term')].update({
            'placeholder': 'Search...',
        })

        # Hide a field (renders hidden input)
        elements[self.add_prefix('internal_code')].update({
            'hidden': True,
        })

        # Add custom CSS class
        elements[self.add_prefix('description')].update({
            'css': 'multiline',
        })

        # Set input alignment
        elements[self.add_prefix('amount')].update({
            'inputAlign': 'right',
        })

        return elements

A ``richselect``, ``combo`` or ``select`` with ``fitOptions`` is as wide as its longest option or its placeholder,
measured in the browser in the style of the field and in the language of the page, plus its label, paddings, arrow
and a margin of 8 pixels; a label on top is read whole too. The field gives that width to the layout as its
``maxWidth`` and keeps its gravity: in a row with other views it shares the row as before, up to its need. To give
it all the room it needs, put next to it a spacer with a small gravity, ``{'gravity': 0.001}``: the field takes what
it needs and the spacer the rest. A row narrower than the need narrows the field with it. Without ``fitOptions`` the
field keeps the width the layout gives it.

- It works among columns. In a layout of rows (the fields of a form one under the other) Webix gives every field the
  whole width, with or without ``fitOptions``.
- ``minWidth`` and ``maxWidth`` bound the width, also a ``maxWidth`` defined after the draw, unless it equals the
  one ``fitOptions`` wrote; a ``minWidth`` defined after the draw counts from the next fit. A field narrower than
  its text cuts it and shows the chosen option whole in its tooltip.
- A ``width`` or ``inputWidth`` of the field wins: ``fitOptions`` does nothing. It does nothing in the rows of a
  tabular inline either, whose columns are laid out by their headings; ``multicombo`` and ``multiselect`` are not
  resized.
- The width follows options loaded later, also from a ``url``. A list that searches on the server while the user
  types (``dataFeed``, the autocomplete of the package) is measured on its placeholder and first options only: give
  it a ``minWidth``. A field with nothing to measure keeps its width. The text is measured, not the HTML around it:
  an icon in the template of the options or in a label on top needs a ``minWidth``.
- A resize redraws the views of the row, so the field does not resize while the focus is on it or on a box of its
  row where the user types: what is being typed is kept. It fits when the focus leaves them, also for a click outside
  Webix or in a frame: after the end of the press that moved the focus, or half a second after the keyboard moved it.
  Any other view the resize redraws while it has the focus gets it back, with the caret.
- No field resizes while a popup is open (the list of a combo, a calendar), so a control does not move away from the
  list it opened: the fields fit when it closes. A popup or a sidemenu that holds the field does not stop it.
- A field drawn in a hidden tab fits when it is shown. The fields waiting to fit are measured together and each row
  that changes is arranged once; every fit measures all the options of the field.

.. code-block:: python

    @property
    def get_elements(self):
        elements = super().get_elements
        elements[self.add_prefix('strategy')].update({'fitOptions': True, 'maxWidth': 600})
        return elements

    def get_fieldsets(self, **kwargs):
        fs = self.get_elements
        return [{'cols': [fs['strategy'], {'gravity': 0.001}]}]

**Key:** Always use ``self.add_prefix('field_name')`` to reference fields. This ensures correct
behavior when the form is used as an inline (where each form gets a unique prefix like
``inlinemodel_set-0-field_name``).


``get_fieldsets``
-----------------

Override ``get_fieldsets`` to control the layout of the form. By default, all fields are rendered
one per row. You can organize fields into rows (``cols``), sections, and tabs.

**Basic rows/cols layout:**

.. code-block:: python

    def get_fieldsets(self, **kwargs):
        fs = self.get_elements
        return [
            {'cols': [fs[self.add_prefix('first_name')], fs[self.add_prefix('last_name')]]},
            {'cols': [fs[self.add_prefix('email')], {}]},
            {'cols': [fs[self.add_prefix('phone')], fs[self.add_prefix('mobile')]]},
        ]

**Section headers:**

Use ``"type": "section"`` for a bold section divider or ``"type": "header"`` for a smaller header. The form of the
books in the demo, with two sections and two fields per row; a file field is a block (``<name>_block``) with the
input, the link and the clear command:

.. literalinclude:: ../../demo/library/examples/form_books.py
   :language: python
   :start-after: # [start-form]
   :end-before: # [end-form]

.. image:: /static/screens/generic_create.png
   :alt: The form of a new book in the demo: the sections Book and Edition, two fields per row, the cover and the description

**Tab layout with tabbar + multiview:**

For complex forms, use the tab layout (requires ``template_style = 'tabs'`` on the view):

.. code-block:: python

    def get_fieldsets(self, **kwargs):
        fs = self.get_elements
        return [
            {'view': 'tabbar', 'id': 'main_tabbar', 'multiview': True, 'value': 'general_tab',
             'options': [
                 {'id': 'general_tab', 'value': 'General'},
                 {'id': 'details_tab', 'value': 'Details'},
             ]},
            {'cells': [
                {'id': 'general_tab', 'rows': [
                    {'cols': [fs[self.add_prefix('name')], fs[self.add_prefix('code')]]},
                    {'cols': [fs[self.add_prefix('category')], {}]},
                ]},
                {'id': 'details_tab', 'rows': [
                    {'cols': [fs[self.add_prefix('description')]]},
                    {'cols': [fs[self.add_prefix('notes')]]},
                ]},
            ]},
        ]

**Setting autocomplete_fields and readonly_fields in get_fieldsets:**

.. code-block:: python

    def get_fieldsets(self, **kwargs):
        self.autocomplete_fields_exclude = ['category']
        self.autocomplete_fields = ['supplier']
        fs = self.get_elements
        return [
            {'cols': [fs[self.add_prefix('name')], fs[self.add_prefix('category')]]},
            {'cols': [fs[self.add_prefix('supplier')], {}]},
        ]

**Conditional field visibility based on instance state:**

.. code-block:: python

    def get_fieldsets(self, **kwargs):
        fs = self.get_elements
        rows = [
            {'cols': [fs[self.add_prefix('name')], fs[self.add_prefix('status')]]},
        ]
        # Show approval fields only for existing records
        if hasattr(self, 'instance') and self.instance.pk is not None:
            rows.append(
                {'cols': [fs[self.add_prefix('approved_by')], fs[self.add_prefix('approved_date')]]}
            )
        return rows

**File and image fields:**

A ``FileField`` or ``ImageField`` is not a single widget: ``get_elements`` builds a block with the
upload button, the preview and the delete checkbox, and stores it under the field name followed by
``_block``. ``fs[self.add_prefix('cover')]`` raises ``KeyError``; use
``fs[self.add_prefix('cover') + '_block']``, which is ``fs['cover_block']`` on a form without
prefix:

.. code-block:: python

    def get_fieldsets(self, **kwargs):
        fs = self.get_elements
        return [
            {'cols': [fs[self.add_prefix('title')], fs[self.add_prefix('isbn')]]},
            {'cols': [fs[self.add_prefix('cover') + '_block'], {}]},
        ]

**Inline forms: keep the elements you do not place:**

The form of an inline row carries elements that a layout written by hand tends to forget: the
hidden ``id``, the hidden foreign key to the parent, the hidden ``DELETE`` checkbox and the delete
button stored as ``<prefix>-DELETE-icon``. Hidden is not absent: they must stay in the layout to
be posted with the row and wired by the inline template. An element left out of ``get_fieldsets``
is lost without an error: the delete button disappears, and the browser console shows
``Config field error`` for every field the template looks for and does not find. The default
``get_fieldsets`` returns every element, so the problem appears only with a custom layout, most
often on stacked inlines.

Place the visible fields, then append every element you did not place:

.. code-block:: python

    class AttachmentInlineForm(WebixModelForm):
        class Meta:
            model = Attachment
            fields = ['title', 'kind', 'file']

        def get_fieldsets(self, **kwargs):
            fs = self.get_elements
            placed = [
                self.add_prefix('title'),
                self.add_prefix('kind'),
                self.add_prefix('file') + '_block',
            ]
            rows = [
                {'cols': [fs[placed[0]], fs[placed[1]]]},
                fs[placed[2]],
            ]
            # id, the foreign key to the parent, DELETE and its delete button
            rows += [el for name, el in fs.items() if name not in placed]
            return rows

Appending what is left, instead of naming ``id`` or ``DELETE``, also keeps the layout valid when
one of them does not exist (a formset with ``can_delete=False`` has no ``DELETE``) and when the
inline adds elements of its own.


``get_tabular_fields_header``
-----------------------------

When a form is used as a tabular inline, ``get_tabular_fields_header`` generates the column headers
for the datatable. Override it to customize header text, widths, or add sorting.

.. code-block:: python

    @property
    def get_tabular_fields_header(self):
        headers = super().get_tabular_fields_header
        # Customize a column width
        if self.add_prefix('quantity') in headers:
            headers[self.add_prefix('quantity')].update({'width': 100})
        return headers


Form Validation
---------------

**Standard clean methods:**

Use Django's standard ``clean_<fieldname>()`` and ``clean()`` methods:

.. code-block:: python

    class CustomerForm(WebixModelForm):
        class Meta:
            model = Customer
            fields = '__all__'

        def clean_email(self):
            email = self.cleaned_data.get('email')
            if email and not email.endswith('@example.com'):
                raise forms.ValidationError('Only @example.com emails are allowed.')
            return email

        def clean(self):
            cleaned_data = super().clean()
            start_date = cleaned_data.get('start_date')
            end_date = cleaned_data.get('end_date')
            if start_date and end_date and start_date > end_date:
                raise forms.ValidationError('Start date must be before end date.')
            return cleaned_data

**Warnings with ``warnings_clean``:**

django-webix supports non-blocking warnings that are shown to the user before saving. The user can
choose to proceed or cancel. Define a ``warnings_clean()`` method that returns a list of tuples
``(field_name, message)``:

.. code-block:: python

    class OrderForm(WebixModelForm):
        class Meta:
            model = Order
            fields = '__all__'

        def warnings_clean(self):
            warnings = []
            if self.cleaned_data.get('quantity', 0) > 1000:
                warnings.append(('quantity', 'Large quantity: are you sure?'))
            return warnings

The view must have ``has_warning_clean`` returning ``True`` (detected automatically if the form
class defines ``warnings_clean``). When warnings are present, the user sees a confirmation dialog
before the save proceeds.


Permissions and Request
-----------------------

The form's ``__init__`` receives the ``request`` object and the permissions from the view.
They are available inside ``get_elements`` and ``get_fieldsets`` for conditional rendering:

.. code-block:: python

    # Available in form methods:
    self.request                 # The current HttpRequest
    self.has_add_permission      # user can add
    self.has_change_permission   # user can change
    self.has_delete_permission   # user can delete
    self.parent_model            # The parent model (for inlines)

The permissions do not have the same type everywhere:

- In the main form of a create or update view they are the **bound methods** of the view:
  ``has_add_permission(request)``, ``has_change_permission(request, obj=None)`` and
  ``has_delete_permission(request, obj=None)``. Call them to get the answer.
- In the forms of an inline they are **booleans**, computed by the inline.
- In a form built outside these views they are ``None``.

``get_readonly_fields()`` makes every field read-only only when ``has_change_permission is
False``. This happens in inline forms; in the main form a method is never ``False``, and the
update view refuses the save with a 403 instead.

**Example: conditionally hiding a field based on permissions:**

.. code-block:: python

    @property
    def get_elements(self):
        elements = super().get_elements
        can_change = self.has_change_permission
        if callable(can_change):  # main form: bound method of the view
            can_change = can_change(self.request, obj=self.instance)
        if can_change is False:
            elements[self.add_prefix('price')].update({'hidden': True})
        return elements

**Example: using request in get_fieldsets:**

.. code-block:: python

    def get_fieldsets(self, **kwargs):
        fs = self.get_elements
        rows = [
            {'cols': [fs[self.add_prefix('name')], fs[self.add_prefix('code')]]},
        ]
        if self.request and self.request.user.is_superuser:
            rows.append({'cols': [fs[self.add_prefix('admin_notes')]]})
        return rows


Field Type Mapping
------------------

django-webix automatically maps Django field types to Webix widgets:

.. list-table::
   :header-rows: 1
   :widths: 30 30 40

   * - Django Field
     - Webix Widget
     - Notes
   * - ``CharField``
     - ``text`` / ``textarea``
     - ``textarea`` when ``widget=Textarea``
   * - ``EmailField``
     - ``text``
     -
   * - ``IntegerField``
     - ``text``
     - With ``isInteger`` validation rule
   * - ``FloatField`` / ``DecimalField``
     - ``text``
     - With ``isNumber`` validation, localized formatting
   * - ``DateField``
     - ``datepicker``
     - Format: ``%d/%m/%Y``
   * - ``DateTimeField``
     - ``datepicker``
     - With ``timepicker: True``
   * - ``TimeField``
     - ``datepicker``
     - Type: ``time``
   * - ``BooleanField``
     - ``checkbox``
     -
   * - ``ChoiceField``
     - ``richselect``
     -
   * - ``ModelChoiceField``
     - ``richselect`` / ``combo``
     - ``combo`` when count > 6. Switches to autocomplete when count > ``min_count_suggest``
   * - ``ModelMultipleChoiceField``
     - ``multicombo``
     - Requires PRO Webix license. Auto-suggest when count > ``min_count_suggest``
   * - ``FileField``
     - ``uploader``
     - With download/delete buttons
   * - ``ImageField``
     - ``uploader``
     - With image preview
   * - ``GeometryField``
     - ``textarea`` (hidden)
     - With map integration when ``django_webix_leaflet`` is installed
   * - ``JSONField``
     - ``text`` / ``textarea``
     - PostgreSQL only
   * - ``URLField`` / ``SlugField``
     - ``text``
     -
   * - Widget ``RadioSelect``
     - ``radio``
     - Overrides the default widget
   * - Widget ``PasswordInput``
     - ``search`` with eye icon
     -
   * - Widget ``HiddenInput``
     - hidden field
     -
