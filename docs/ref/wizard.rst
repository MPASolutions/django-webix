Wizard
======

A wizard is a sequence of steps. Every step is a form with its own model and inlines, opened as a page of its own:
the create or update page of django-webix, with a bar of the steps on top and Back and Next at the bottom right. A
step can work on the same record of another step with other fields, or on another record linked to it. A step can
also be a page without a form, such as a summary of the values of the steps before it.

.. code-block:: python

    from django_webix.views import (
        WebixWizardStep,
        WebixWizardSummaryStep,
        WebixWizardTemplateStep,
        WebixWizardView,
    )

Use a wizard when a record is too long for one form, when it is made of records of several models that the user
fills in order, or when nothing should be written until every part is filled. A form with tabs
(``template_style = "tabs"`` or ``"monotabs"``) is enough when the user moves freely among the parts of one record
and saves it as a whole.

The wizard needs only Django and django-webix: no other package, no other template than the ones of django-webix.

.. image:: /static/screens/wizard_step.png
   :alt: The first step of a new book in the demo: the bar of five steps with Book selected, the help line, the fields of the step and Next at the bottom right

The demo (:doc:`../demo_and_tests`, menu Wizard) has a book in five steps: the book, its details, its chapters as an
inline, a review on another model that can be skipped, and a summary. Its steps and its wizard:

.. literalinclude:: ../../demo/library/examples/wizard_book.py
   :language: python
   :start-after: # [start-steps]
   :end-before: # [end-steps]

.. literalinclude:: ../../demo/library/examples/wizard_book.py
   :language: python
   :start-after: # [start-wizard]
   :end-before: # [end-wizard]


A complete example
------------------

An order (the root of the wizard), its delivery on another model with the delivery lines as an inline, and a summary.

Steps
~~~~~

.. code-block:: python

    from django.utils.translation import gettext_lazy as _
    from django_webix.views import WebixWizardStep, WebixWizardSummaryStep


    class OrderStep(WebixWizardStep):
        """The order: the root of the wizard"""

        id = "order"
        name = _("Order")
        help = _("Customer and date of the order")
        model = Order
        form_class = OrderForm


    class DeliveryStep(WebixWizardStep):
        """The delivery of the order, a record of another model"""

        id = "delivery"
        name = _("Delivery")
        model = Delivery
        form_class = DeliveryForm
        inlines = [DeliveryLineInline]
        label_next = _("Next: check the order")

        def get_object(self):
            """The delivery of the root, none before the order exists"""
            if self.wizard.root is None or self.wizard.root.pk is None:
                return None
            return Delivery.objects.filter(order=self.wizard.root).first()

        def prepare_instance(self, instance):
            """The order of the delivery before its validation, for Delivery.clean()"""
            if self.wizard.root is not None and self.wizard.root.pk is not None:
                instance.order = self.wizard.root

        def pre_forms_valid(self, view, form, inlines):
            """The delivery belongs to the order of the wizard"""
            form.instance.order = self.wizard.root


    class OrderSummaryStep(WebixWizardSummaryStep):
        id = "summary"
        name = _("Summary")

``OrderStep`` works on the root: its record is the root of the wizard by default. ``DeliveryStep`` works on another
model, so it says which record it edits (``get_object()``) and links it to the root before the save
(``pre_forms_valid()``). ``prepare_instance()`` is needed only when ``Delivery.clean()`` reads the order: the form
does not have that field, so without it the validation would not see the order.

A step with inlines draws them under its fields, as the create and update pages do: the chapters of a book in the
demo, each with the table of its paragraphs (:ref:`nested-inlines`).

.. image:: /static/screens/wizard_inline.png
   :alt: The step Chapters of a saved book in the demo: Book and Chapters done in the bar, the description, the chapters as panels with the table of their paragraphs, Back and Next

The wizard
~~~~~~~~~~

.. code-block:: python

    from django_webix.views import WebixWizardView


    class OrderWizardView(WebixWizardView):
        model = Order
        steps = [OrderStep, DeliveryStep, OrderSummaryStep]
        label_finish = _("Confirm the order")

``model`` is the model of the root, the record of the first step. This wizard saves at the end, the default: nothing
is written until the user presses Finish on the summary, then the order, the delivery and its lines are written in
one transaction.

Urls
~~~~

.. code-block:: python

    urlpatterns = [
        path("order/create/", OrderWizardView.as_view(), name="shop.order.create"),
        path("order/<int:pk>/update/", OrderWizardView.as_view(), name="shop.order.update"),
    ]

The wizard uses the create and update urls of the root, with the names the generic views use
(``<app_label>.<model_name>.create`` and ``.update``): the list opens the wizard without changes. Other names go in
``url_pattern_create`` and ``url_pattern_update`` of the wizard, as in the generic views; ``url_pattern_list`` and
``url_pattern_delete`` give the list (where Save and Finish go) and the delete of the root. The wizard has no other
url: ``?_step=<id>`` chooses the step, ``_run`` names the run of a wizard that saves at the end.

In the admin
~~~~~~~~~~~~

A wizard goes in ``create_view``, ``update_view`` or both, the attributes that replace the add and change pages of an
admin:

.. literalinclude:: ../../demo/library/examples/wizard_admin.py
   :language: python
   :start-after: # [start-admin]
   :end-before: # [end-admin]

The admin recognizes a subclass of ``WebixWizardView`` and gives it what it gives to its own views, so the wizard needs
no url pattern of its own. Any other view in those attributes is used as it is.

- **Add and change**: the wizard in both attributes, as above (the book wizard of the demo, with a registration of its
  own: ``prefix`` lets a model have more than one).
- **Add only**: the wizard in ``create_view``. The change page stays the form of the admin, so the wizard must save at
  the end: saving at every step the first step creates the root and the next steps open on the update url, which
  would be the form of the admin. A wizard that saves at every step in ``create_view`` needs a wizard on the update
  url (``update_view``, or ``get_change_view()`` of the admin); without it, or with ``enable_url_update = False``,
  the admin raises ``ImproperlyConfigured``.
- **Change only**: the wizard in ``update_view``, in either save mode. A record is created with the form of the
  admin; its Save and continue and the list open it in the wizard.

The wizard gets the url names of the admin (its prefix too), its queryset and permissions, the login and the hooks of
the steps on the root (objects that block an operation, texts of the disabled buttons, layers): they replace the ones
written on the wizard. Every step draws in the container of the admin and receives its extra context
(``get_extra_context(view=<view of the step>, request=...)``) and ``urls_namespace``. ``get_success_url`` and
``response_valid`` of the admin are written for a view with one object: the wizard keeps its own. The options of the
admin forms (buttons, ``errors_on_popup``) do not reach the steps.

Saving at every step
~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

    class OrderWizardView(WebixWizardView):
        model = Order
        steps = [OrderStep, DeliveryStep, OrderSummaryStep]
        save_each_step = True

In the demo the same steps of the book save at every step in a subclass of the wizard:

.. literalinclude:: ../../demo/library/examples/wizard_book_each.py
   :language: python
   :start-after: # [start-wizard]
   :end-before: # [end-wizard]

Every Next saves its step: the order is born with the first step, the delivery with the second one. It is the mode
for records that the user reopens and completes over time. Two consequences for the models and the permissions:

- the root is saved by the first step on the root, so a field of the root that is on a later step must accept an
  empty value (``blank=True`` and ``null=True``) or have a default;
- the later steps on the root change a saved record: the user needs the change permission, the add permission is
  not enough.

Work at Finish
~~~~~~~~~~~~~~

``post_finish_valid(forms)`` of the wizard runs at Finish, once the steps are written: the place for the work that
needs all of them, such as a record of another model built from several steps or a notification.

.. code-block:: python

    from django.core.exceptions import ValidationError
    from django.db import transaction


    class OrderWizardView(WebixWizardView):
        model = Order
        steps = [OrderStep, DeliveryStep, OrderSummaryStep]

        def post_finish_valid(self, forms):
            """The invoice of the order, from the order and its delivery"""
            delivery = self.objects["delivery"]
            if delivery is None:
                raise ValidationError(_("The order has no delivery to invoice"))
            invoice = Invoice.objects.create(order=self.root, address=delivery.address)
            transaction.on_commit(lambda: send_invoice.delay(invoice.pk))

``forms`` holds, by id of the step, the form and the inlines sent with Finish, validated (``cleaned_data`` is
there); the records are in ``self.root`` and ``self.objects``. A ``ValidationError`` raised there undoes the work of
the hook, and the page where the user pressed Finish opens again with its messages as a notice. What it undoes
besides depends on the save mode:

- **saving at the end** the hook runs inside the transaction of Finish, after the last step: an error undoes every
  step too, the run stays and the user can press Finish again. ``forms`` holds every step kept by the run that is
  not skipped nor read only;
- **saving at every step** the steps are already saved: Finish saves the step on screen as Next does, then the hook
  runs in a transaction of its own and an error leaves the steps saved. ``forms`` holds only the step on screen,
  when the page sent it (changed, or not done yet); the other steps are read from ``self.objects``.

A user who cannot send the run (``has_post_permission()``) does not reach the hook: saving at the end Finish is
disabled, saving at every step it only leaves the wizard.

Skipping a step
~~~~~~~~~~~~~~~

A step can be skipped: it no longer blocks the steps after it, Back and Next pass over it and Finish neither
validates nor writes it. The bar still shows it, with a grey mark, and opens it: a skipped step that the user fills
is asked again.

Only a step with ``skippable = True`` can be skipped by the user: the server ignores the skip of any other step,
also the skips already in the session of a step that is no longer skippable, so a POST cannot pass over a step the
project requires. The user skips it in two ways. By default it has a Skip button next to
Next, which moves on without sending the step:

.. code-block:: python

    class NotesStep(WebixWizardStep):
        id = "notes"
        model = OrderNotes
        form_class = OrderNotesForm
        skippable = True
        label_skip = _("No notes")

A page can also skip another step from JavaScript, for example when a field makes it useless. The delivery declares
it can be skipped, without a button of its own:

.. code-block:: python

    class DeliveryStep(WebixWizardStep):
        skippable = True
        skip_button = False

A checkbox "deliver to the address of the customer" on the order skips it, in the template of the order step:

.. code-block:: django

    {% extends "django_webix/generic/create.js" %}

    {% block extrajs_post %}
        {{ block.super }}
        $$('id_same_address').attachEvent("onChange", function (value) {
            {{ webix_wizard.prefix }}wizard_skip('delivery', value == $$('id_same_address').config.checkValue);
        });
    {% endblock %}

``<prefix>wizard_skip(step_id, skip)`` skips the step (``true``) or asks it again (``false``). The change goes to the
server with the next request of the page: the step on screen when the user moves, or the skip alone from a page
with nothing to send. The skips live in the session, under the run saving at the end and under the root saving at
every step, so they last as long as the session.

A rule that must last longer, or that the server decides, goes in ``is_skipped()`` of the step, read from the data:

.. code-block:: python

    class DeliveryStep(WebixWizardStep):
        def is_skipped(self):
            """No delivery when the order goes to the address of the customer"""
            order = self.wizard.objects.get("order")
            return order is not None and order.same_address

Saving at the end the order is not in the database before Finish, so a rule on a field of a kept step reads the
kept data (``self.wizard.get_kept_step("order")``) or uses the JavaScript skip.

Steps that depend on other steps
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The values of a step can depend on a step before it: the delivery of an order depends on its customer, so a user who
goes back and changes the customer must look at the delivery again. ``depends_on`` declares it:

.. code-block:: python

    class DeliveryStep(WebixWizardStep):
        id = "delivery"
        depends_on = {"order": ["customer"]}

``depends_on`` names steps before this one, with the fields of their form and the prefixes of their inlines that
count (an inline counts as changed when a row is added, changed or deleted). ``depends_on = ["order"]`` counts any
change of the step. A step that is not in ``steps``, the step itself or a step after it raises
``ImproperlyConfigured``: a step cannot depend on what the user fills after it.

When the order is sent with one of those fields changed and the delivery is already filled, the delivery is to
check:

- the bar marks it with an orange circle and an exclamation mark (``dw_wizard_step_to_check``), its tooltip ends with
  "(to check)";
- its page has a line under the bar: "The step Order changed: check this step and press Next", with the text of the
  button that confirms it;
- Next sends the page even if the user changes nothing, and Next or Finish, valid, confirm it. Back, Save and a click
  on the bar send the step too, but leave it to check;
- Finish writes nothing while a step is to check: it opens that step, the first one in the order of the bar.

The step stays done and the steps after it stay reachable: only Finish waits. The values of the delivery are not
touched: the user decides what to change. A value of the delivery that is no longer allowed (a choice the new
customer does not have) is refused by its form when the user confirms it, as any other error.

A change is measured when the order is sent. Saving at the end the kept data of the order is compared field by field
with the data sent, with the rule of Django (``Field.has_changed``); an order not kept yet by the run is compared with
its record, as ``changed_data`` does. Saving at every step it is ``changed_data`` of the saved step, and a step not
changed is not saved, so it changes nothing. A dependent step that is not filled yet (not done), skipped, read only or
hidden is not marked: the user fills it anyway or Finish does not write it. A step marked and then skipped, hidden or
made read only no longer blocks Finish.

A chain waits for the user: with the delivery depending on the order and the invoice on the delivery, a changed order
marks only the delivery. The invoice is marked when the delivery is sent with changes; a delivery confirmed as it was
leaves the invoice as it is.

In the demo the chapters depend on the pages of the book (menu Wizard, Steps that depend): after a change of the
pages on Details, Next marks Chapters to check.

.. literalinclude:: ../../demo/library/examples/wizard_depends.py
   :language: python
   :start-after: # [start-steps]
   :end-before: # [end-steps]

.. image:: /static/screens/wizard_to_check.png
   :alt: The step Chapters to check in the demo: Book and Details done, Chapters with an orange circle, the line The step Details changed under the bar

``on_dependency_changed(step_id, fields)`` of the dependent step is called with the id of the changed step and its
changed fields among the declared ones. By default it marks the step to check; a step that wants it only for some
values, or wants other work, overrides it and calls ``super()`` when the step is to check.

The steps to check live in the session, under the same key as the skips: the run saving at the end, the root saving at
every step.


Reference
---------

The step
~~~~~~~~

A step is a declarative class, like an inline. The wizard creates its steps at every request and passes itself to
them: a step reads the root from ``self.wizard.root`` and the records of the steps before it from
``self.wizard.objects``.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Attribute
     - Description
   * - ``id``
     - Required. ``[a-z0-9_]``, not starting with ``_``, unique in the wizard: it goes in the url and in the Webix ids.
       A wrong or repeated id raises ``ImproperlyConfigured``
   * - ``name``
     - Title of the step in the steps bar (default: the id)
   * - ``help``
     - Help line under the steps bar
   * - ``model``, ``form_class``, ``inlines``
     - Model, form and inlines of the step: the existing form and inlines can be used as they are. Nested inlines
       (``inlines`` of an inline) are kept, validated and written with the row they belong to, after it: see
       :ref:`nested-inlines`
   * - ``template_name``
     - Template of the page (default: ``django_webix/generic/create.js`` or ``update.js``). See
       `Step templates`_
   * - ``template_style``
     - ``standard``, ``tabs`` or ``monotabs``, as ``template_style`` of the generic views
   * - ``label_next``
     - Text of the Next button of the step (default "Next"); a long text widens the button to 300 pixels
   * - ``skippable``
     - The user can skip the step, with its Skip button or with ``<prefix>wizard_skip()`` of a page (default
       ``False``). See `Skipping a step`_
   * - ``skip_button``
     - With ``skippable``, the Skip button next to Next (default ``True``); ``False`` for a step skipped only by a
       page
   * - ``label_skip``
     - Text of the Skip button (default "Skip")
   * - ``depends_on``
     - Steps before this one whose changes ask to check it again: ``{"step_id": ["field", "inline_prefix"]}``, or
       ``["step_id"]`` for any change (default ``None``). See `Steps that depend on other steps`_

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Method
     - Description
   * - ``get_name()``, ``get_help()``, ``get_label_next()``, ``get_label_skip()``
     - The texts above, for a step whose texts depend on the request
   * - ``get_object()``
     - Record edited by the step, ``None`` to create it. By default the root on a step on the model of the wizard,
       ``None`` on the other steps. It must start from the root (`Security`_)
   * - ``is_root()``
     - The step works on the root. Before the root exists it is a step on the model of the wizard whose
       ``get_object()`` returns ``None``; on a saved root, a step whose record is the root (same pk). A step on the
       model of the root whose ``get_object()`` returns another record (the sequel of a book) is a step like the ones
       on other models: it follows the permissions of its model, it is written on its record after the root and it
       never changes the root
   * - ``is_reachable()``
     - The user can open the step. By default when no step before it is still to fill (``is_to_fill()``)
   * - ``is_to_fill()``
     - The step asks to be filled: a form not done that the user can fill. A read only step, a step the user cannot
       save (a missing permission) and a skipped step never block the steps after them nor Finish
   * - ``is_hidden()``
     - The step is not in the bar, is not counted in the numbers of the bar and cannot be opened
   * - ``is_skipped()``
     - The step is skipped: by default when the user skipped a ``skippable`` step (Skip, ``<prefix>wizard_skip()``).
       Override it to decide from the data. A skipped step stays in the bar and can be opened, unlike a hidden one
   * - ``is_done()``
     - By default its data is kept by the run, or its record exists with every required field of the form of the
       step filled. A required field is filled as Django validates it: a ``BooleanField`` only when it is true, a
       ``NullBooleanField`` always; the three state booleans of the django-webix forms are free answers and never
       count as missing. The record of a step on the root exists as soon as the root is saved: a step on the root
       with only optional fields counts as done from then on, so override ``is_done()`` when the step has other
       rules (an inline that needs rows, a value that must change)
   * - ``is_readonly()``
     - Fields disabled, inline rows read only without Add and delete, nothing saved: a POST receives
       ``PermissionDenied``. See `Read only steps and permissions`_
   * - ``get_depends_on()``
     - ``depends_on`` as a dictionary: by id of a step, its fields that count, ``None`` for any change
   * - ``on_dependency_changed(step_id, fields)``
     - A step this one depends on changed the fields listed, and this step is filled: by default it becomes to check
   * - ``get_changed_dependencies()``
     - Ids of the changed steps the user has not confirmed yet, empty on a step read only, skipped or that the user
       cannot save
   * - ``get_initial()``
     - Initial values when the step creates its record, never over a saved value
   * - ``get_form_kwargs()``
     - Kwargs added to the ones the view gives to the form
   * - ``prepare_instance(instance)``
     - Called on the record of the form before its validation, on the page, saving at every step and at Finish:
       set there what ``Model.clean()`` reads and the form does not have (``instance.order = self.wizard.root``)
   * - ``pre_forms_valid(view, form, inlines)``
     - Before the save of the step: link its record to the records of the steps before
       (``form.instance.order = self.wizard.root``). A ``ValidationError`` raised here shows on the step

``prepare_instance`` and ``pre_forms_valid`` differ in when they run. ``prepare_instance`` runs before the
validation, so a rule of the model sees what it sets; at Finish of a creation the steps on other models are validated
before the root is written, so ``self.wizard.root`` is ``None`` there and a ``clean()`` that needs the root reads its
``order_id``. ``pre_forms_valid`` runs once the step is valid, right before its write:

- saving at every step it runs after the ``django_webix_view_pre_save`` signal, as in the generic views;
- at Finish the hook of a step on the root runs during the validation, once every step on the root is valid, so
  before the write of the root and its signals. The hook of the other steps runs while writing, after the root is
  saved and after the signal of their own view: there ``self.wizard.root`` is the saved root.

Steps without a form
~~~~~~~~~~~~~~~~~~~~

``WebixWizardTemplateStep`` is a read only page drawn by ``content_template_name``, a ``.js`` template that adds its
views to the container (``$$("{{ webix_container_id }}").addView(...)``), with the context of
``get_context_data()``. It is never done, never blocks the steps after it and cannot be skipped. The page has the
title bar of the other steps with its reload, the content in the middle and Back and Next at the bottom right; a
content shorter than the page leaves the space above the buttons. On the last step Next becomes Finish.

``WebixWizardSummaryStep`` is a template step that shows the values of the done steps with a form, one section per
step with an Edit button, a row per field and a table per inline (under it, a table of nested rows per row that has
them), with the margins of a form. A skipped step has its
section with "Step skipped" and no values. It skips hidden and password fields and the steps whose record the user
cannot view. Values are readable: label of a choice, ``str`` of a record (found by the ``to_field_name`` of its
field), Yes or No, localized dates and numbers, the name of a file. Saving at the end it shows the kept values,
saving at every step the saved ones. A project changes it by overriding ``get_summary_value(form, name)``,
``get_summary_table(formset)`` or ``get_summary()``, or by another ``content_template_name``. HTML built in Python
for a content template goes through ``format_html``.

.. image:: /static/screens/wizard_summary.png
   :alt: The summary of a saved book in the demo: one section per step with its Edit button, the fields as text and the table of the chapters

The wizard
~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Attribute
     - Description
   * - ``model``
     - Model of the root, the record of the first step on it
   * - ``steps``
     - Classes of the steps, in order
   * - ``save_each_step``
     - ``False`` (default): the steps are kept until Finish, which writes all of them. ``True``: every Next saves its
       step. See `Save modes`_
   * - ``label_finish``
     - Text of Finish (default "Finish")
   * - ``label_save``
     - Text of Save, saving at every step (default "Save"): the label on desktop, the title of the icons on mobile
   * - ``step_label``
     - What the bar shows of each step: ``"number_name"`` (default), ``"number"`` or ``"name"``. See
       `The steps bar`_
   * - ``success_url``
     - Where Finish goes (default: the list)
   * - ``file_storage``
     - Storage of the files kept until Finish (default ``default_storage``)
   * - ``url_pattern_*``, ``check_permissions``, ``add_permission``, ...
     - The url patterns and the permissions of the generic views

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Method
     - Description
   * - ``get_queryset()``
     - Roots the user can open: filter it as the list does. The pk of the url is looked up here, a root outside it
       answers 404
   * - ``get_step_initial()``
     - Step opened without ``_step``: by default the first reachable step with a form that is not done, not read
       only and not skipped, else the summary, else the last step. Override it to reopen a record on another step
   * - ``post_finish_valid(forms)``
     - Work at Finish, once the steps are written. See `Work at Finish`_
   * - ``get_success_url()``
     - Where Finish goes: ``success_url``, or the list with ``full_state`` (the list keeps its filters), or the last
       step when the wizard has no list url
   * - ``get_step_label()``
     - What the bar shows: by default ``step_label``; another value raises ``ImproperlyConfigured``
   * - ``get_step_delete()``
     - The step with the Delete button: by default the first step with a form on the root
   * - ``get_kept_step(step_id)``
     - Saving at the end, the data kept by the run for a step (``None`` when it is not kept)
   * - ``get_notice()``
     - The text of the notice of the page (`Notices`_)
   * - ``get_step_view(step)``
     - The create or update view of a step with a form, built with ``type()`` from the generic views; for a step
       without a form, the page view that draws its template
   * - ``get_step_extra_context(view)``
     - Context added to the page of every step (the admin adds its extra context here)
   * - ``has_view_permission()``, ``has_add_permission()``, ``has_change_permission()``, ``has_delete_permission()``
     - Permissions on the root, as in the generic views
   * - ``has_post_permission()``
     - The user can send the run: add permission on a new root, change permission on a saved root
   * - ``has_save_permission(view)``
     - The user can send the step on screen: ``has_post_permission()`` and the add or change permission of the view
       of the step on its record
   * - ``discard_kept_steps()``
     - Finish saving at the end: the kept data of the steps it cannot write is discarded and the steps depending on
       their changes become to check; it returns the steps that had changes
   * - ``has_step_save_permission(step)``
     - ``has_save_permission(view)`` of a step on its record as it is in the database, false on a read only step. A
       kept step without it is shown from the database and is not written by Finish

Records of the steps
~~~~~~~~~~~~~~~~~~~~

``self.wizard.root`` is the root: the record of the url, or ``None`` before it exists. ``self.wizard.objects`` holds
the records of the steps by id, filled in the order of ``steps`` by ``get_object()``: a step reads the records of the
steps before it, never the ones after. Saving at the end, until Finish ``objects`` holds only the records already in
the database: a step that creates its record sees ``None`` there. A step that needs the pk of a record created by a
step before it (a queryset filtered on it, a many to many) needs ``save_each_step = True``. In ``post_finish_valid``
``objects`` holds the records written by Finish.

Records come only from the root, never from the request (`Security`_). A step is on the root by its record, not by
its model (``is_root()``): a step on another model, or on another record of the model of the root, is checked and
written on its own record.

A record with no field that points to the root is found from the root all the same, by a key the step gives it. The
billing data of an order on a model of its own, with the pk of the order:

.. code-block:: python

    class OrderBilling(models.Model):
        order = models.OneToOneField(Order, on_delete=models.CASCADE, primary_key=True)
        vat_number = models.CharField(max_length=20)


    class BillingStep(WebixWizardStep):
        id = "billing"
        model = OrderBilling
        form_class = OrderBillingForm

        def get_object(self):
            """The billing data of the root: the same pk, none before the order exists"""
            if self.wizard.root is None or self.wizard.root.pk is None:
                return None
            return OrderBilling.objects.filter(pk=self.wizard.root.pk).first()

        def pre_forms_valid(self, view, form, inlines):
            """The new billing data takes the pk of the order"""
            form.instance.pk = self.wizard.root.pk

``get_object()`` finds the record from the root and ``pre_forms_valid()`` gives the key to a new one, so the next
request finds it again. ``OneToOneField(primary_key=True)`` is the clean form: the database knows the link, deletes
the billing with the order and refuses a second record for the same order. A model that keeps its own
autoincrement pk works the same way, with ``form.instance.pk`` forced in ``pre_forms_valid()``, but the sequence of
the database does not move: the next record created without the wizard takes a pk already used and the insert
fails. Avoid it, or move the sequence by hand.


Save modes
----------

Save at the end
~~~~~~~~~~~~~~~

``save_each_step = False``, the default. Nothing is written until no step is still to fill (``is_to_fill()``) and
the user presses Finish. It is the mode to use when the required fields of a record are spread over several steps: the
root is written once with the fields of every step, so the add permission is enough and the fields need no empty
value. A creation needs its root: when every step on the root is skipped, Finish writes nothing and opens the first
step on the root with "This step is not available yet".

Every Next validates its step and keeps it in the session (``request.session["django_webix_wizard"]``), with the
warnings of ``warnings_clean`` shown as in the generic views. Every opening of the wizard is a run with its own id
(``_run`` in the url, a random ``uuid4``): two runs in the same session do not share data. A step opened again shows
its kept values.

Finish works in two phases:

- **validation**: every kept step that is not skipped builds again its form and inlines on its kept data (the view
  of the step only builds them, it is not dispatched). The steps on the root fill one copy of the record in the order
  of the bar, so a rule of a form or of an inline can read a field of a step on the root before it. Once they are
  valid their ``pre_forms_valid`` runs and the unique fields of the record are checked with the values of all of
  them. The warnings are not shown again: they were shown by Next. If anything is not valid nothing is written and
  the first step with errors opens on its kept data with all its errors; the other steps with errors are named on it
  and marked to check in the bar;
- **write**, inside one transaction on the database of the model: the record of the root is saved once with the
  fields of every step on the root, as the last of them. A new record is a creation (one pre save, pre inline save
  and post save sequence and one ``ADDITION`` log entry); a saved record gets one ``CHANGE`` entry with the changed
  fields of all the steps, and is not written when no step changed it. Then its many to many and inlines, then the
  other steps in order: their ``pre_forms_valid`` links them to the saved root, and a saved record they did not
  change is not written. A file field is written as its state says (`Files`_): a file removed is a change, on the
  record, on a saved inline row and on a saved nested row, here and when a step is saved at every step
  (``has_changed(form, inlines)`` of the view of the step). The add and change permissions of every step are checked
  on its record as it is in the database, never on the root already filled by the steps before it. Last,
  ``post_finish_valid`` runs in the same transaction.

An error found only while writing (an ``IntegrityError`` of the database, such as the same row on two steps on the
root, or a ``ValidationError`` of a check that needs the saved root) rolls everything back, removes the files
already saved in their ``upload_to`` and opens with the error the step that was being written. An error of
``post_finish_valid`` does the same, but it is not of a step: the page where Finish was pressed opens again with
the error as its notice. The run
and its kept files stay, so the user fixes the step and presses Finish again. Any other exception, a lost connection
or a deadlock of the database too, does the same cleanup and goes up. Once the transaction is committed the run
leaves the session with its skips and its kept files are removed: an error of the storage there is logged by Django
and does not undo Finish (the files left are removed by ``django_webix_wizard_clean_files``). Finish with a step not
done nor skipped opens that step with the notice "This step is not available yet".

Finish covers the page until the answer, so a second click does not send it again; two Finish sent together by other
means are not stopped by the server (`Known limits`_).

**Session backend.** A cookie session (``signed_cookies``) cannot keep the steps: a wizard that saves at the end
raises ``ImproperlyConfigured`` with it. Set ``save_each_step = True`` or use another backend. A run that leaves the
session (expired session, a new login, a backend that drops sessions) is lost: a later step or Finish sent from its
pages opens the initial step with "This step is not available yet".

**Two browser tabs on the same run** share its kept steps. The session counts the steps kept by the run and every
page sends back the count it was drawn with (``_version``): a step or a Finish sent by a page older than the last
kept step is neither kept nor written, and its step opens again with the values kept by the other tab and the notice
"This wizard was changed in another tab: the step shows the values kept there". A POST without ``_version`` (not
sent by a page of the wizard) is accepted. A run no longer in the session (Finish done in another tab, a new login)
is not an older page: nothing of it is kept, so its step or Finish opens the initial step with "This step is not
available yet".

Files
~~~~~

Saving at the end, uploaded files are kept in ``file_storage`` under ``django_webix_wizard/<run>/`` with a random
name until Finish validates them again with their field and saves them in their ``upload_to``; then the kept files
are removed. The original name stays only in the session.

Every file field, on the form, on an inline row and on a nested row, has one state (``FileState`` of
``django_webix.forms.files``, the same of the generic views, see the views reference): the file saved on its record,
the files kept for the step in this run, the files chosen with the request and its delete toggle. The file Finish
leaves is the one chosen, none when the toggle is on, the kept ones, or the saved one. The pages, the summary, the
steps to check and Finish read that state, never the POST:

- A step sent again without a file keeps the file kept before; a new upload replaces it, and the kept one is deleted.
- A kept file the user removes stays aside until Finish: the step opens with its name and the delete toggle on, the
  summary no longer shows it, Finish leaves the field empty; turning the toggle off gives the kept file back.
- A kept step opens with the names of its kept files, otherwise with the saved file; a saved file removed opens with
  its toggle on, so sending the step again keeps the removal. A step the server refused shows the same, with the
  toggle as sent; a file chosen on it does not come back and its field says to choose it again.
- Only the saved file has a download address, and an image a thumbnail when it is in its storage. A kept file shows
  its name only: its storage is not public, so no thumbnail is made of it.
- A name of a file sent with the data is never shown nor opened. A file or a toggle sent on a field the form shows
  disabled or read only is neither applied nor kept. A field disabled after a file was kept for it shows the kept
  file, but leaves the saved one: Finish does not write it and nothing changes for the steps that depend on it.
- A field changes, for the steps that depend on it, when the file Finish leaves differs from the one kept before, or
  from the saved one on a step not kept yet and saving at every step. A file chosen is always a change, the same file
  too. On an inline the files of its rows count the same way; the data of its rows is compared without the files,
  and a new row left empty is not a change.
- The toggle on a required field is refused with the error of the required field.
- A kept file deleted from the storage before Finish opens its step with "The file is no longer available, upload
  it again" on the field, unless its toggle is on; uploading it again fixes the step.
- On a storage that can be read publicly the random name is the only protection: give the wizard a private
  ``file_storage``.

Runs left without Finish leave their files in the storage. The command ``django_webix_wizard_clean_files`` deletes
the runs whose newest file is older than ``SESSION_COOKIE_AGE`` plus a tenth: once the session that names a run is
gone, nobody can finish it.

.. code-block:: bash

    python manage.py django_webix_wizard_clean_files [--older-than <seconds>] [--storage <alias>]

- ``--older-than`` changes the age limit;
- ``--storage`` names the alias in ``STORAGES`` of the ``file_storage`` of the wizards (default ``default``): run
  the command once per storage the wizards use;
- it prints the runs deleted and the runs kept.

Schedule it as the project schedules its other jobs (cron, Celery beat), for example once a day. A session that
slides with every request (``SESSION_SAVE_EVERY_REQUEST``) lives longer than the newest file of its run: every
request of a run with kept files writes again the file ``activity`` in the folder of the run when it is older than a
tenth of ``SESSION_COOKIE_AGE``, so a run still in use is never deleted and the storage is not written at every
request. The tenth added to the limit covers that delay. A storage that does not implement ``exists()`` or
``get_modified_time()`` (``NotImplementedError``) skips the ``activity`` file: the run is measured by its newest
kept file.

Save at every step
~~~~~~~~~~~~~~~~~~

``save_each_step = True``. Every Next saves its step as the save of the generic views does: signals, log entry,
inlines. A step whose form and inlines did not change writes nothing, but it is still validated. The root is born
with the first step on the root, so its fields on the later steps must accept an empty value or have a default, and
the later steps on the root need the change permission. Nothing of the steps is kept in the session, cookie
sessions work and there is no run. Finish saves the step on screen when it changed, runs ``post_finish_valid`` and
leaves the wizard (to ``get_success_url()``); with a step still to fill (``is_to_fill()``) it opens that step with "This step is not available yet" instead.

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - Case
     - At the end (default)
     - At every step
   * - Root written
     - once, at Finish, with the fields of every step
     - by the first step on the root, changed by the others
   * - Fields of the root on later steps
     - may be required
     - must accept an empty value or have a default
   * - Permission on the root
     - add (creation) or change (saved root)
     - add for the first step on the root, change for the others
   * - Records before Finish
     - only the ones already in the database
     - every step saved so far
   * - Uploaded files
     - kept in ``file_storage`` until Finish
     - saved by their step
   * - Session
     - keeps the run and its skips: no cookie sessions
     - keeps only the skips, by root
   * - Warnings (``warnings_clean``)
     - shown by Next, not again at Finish
     - shown by every save
   * - ``post_finish_valid``
     - in the transaction of Finish: an error undoes every step
     - in a transaction of its own: an error leaves the steps saved
   * - Save
     - absent: Finish is the only write
     - on every step with a form before the last one


Navigation
----------

Buttons
~~~~~~~

The buttons sit at the bottom right, in this order: Back, Skip, Next, then the save button. Delete is the only button
on the left.

- Saving at the end there is no Save: on a step with a form and no step after it Finish takes the place of Save, and
  on a last step without a form (the summary) Next becomes Finish.
- Saving at every step Save stops the wizard halfway: it saves the step and goes to the list, and ``label_save`` can
  say so (for example "Save and exit"). Next already saves and moves on, so there is no Save and continue. On the
  last step Next becomes Finish, which saves the step and leaves, so there is no Save either.
- Back and Next pass over the skipped steps, and Next leaves a skipped step opened from the bar without sending it.
  Skip is only on a step with ``skippable`` and ``skip_button``, for a user who can send the run; saving at every
  step it is not drawn before the root exists, where a skip would not last.

Save and add another is never shown. Delete is only on the step of ``get_step_delete()`` (the first step with a form
on the root), when the root is saved, and removes the root.

Next, Back and the steps bar
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Every step is a page: moving to another step loads it. The step on screen is sent to the server first when the user
changed it (a field, a combo, an inline row added or deleted, a skip asked by the page) or when it is not done and
the user moves forward; otherwise the next page is only loaded. Back and a click on the bar follow the same rule, so
leaving a step never loses its changes and going back from an empty step does not ask to fill it. A step that does
not validate stays on screen with its errors, and the values on screen count as changed: the next Back, Next or click
on the bar sends them again. A step sent to the server opens the step the user asked for (``_step_next``), only if it
is reachable; when Next asked for a step that the page has just skipped, the server opens the first step after it
that is not skipped. A click on the bar opens a skipped step, also when the warnings of the step on screen are
confirmed with "Continue anyway". A skipped step that the user fills is asked again once it is kept or saved: the
warnings of its save leave it skipped until the user confirms them.

Skip sends only the skip of the step on screen, never its values: what the user typed there is not kept nor saved.

A POST the server refuses with an error status (a permission removed after the page opened, a server error), from
any button of the wizard, frees the page and says why, as ``load_js`` does.

The url of a step
~~~~~~~~~~~~~~~~~

``?_step=<id>`` opens a step; a step that is hidden or not reachable opens the initial step
(``get_step_initial()``). A POST to a step that is not reachable (a run gone from the session, a page left open)
writes nothing and opens the initial step with the notice "This step is not available yet".

Notices
~~~~~~~

A notice is a text the page shows with ``webix.message`` when it opens:

- when the server opens a step other than the one asked, the url of the step carries ``_notice=<code>``. The codes
  are fixed by ``get_notice()``, so the url cannot put a text on the page: ``unavailable`` "This step is not
  available yet" (a step not reachable, Finish with a step not done, a run gone from the session), ``changed`` "This
  wizard was changed in another tab: the step shows the values kept there", ``discarded`` "These steps can no longer
  be saved and their kept values were discarded: <names>" (Finish with kept steps no longer saved, `Read only steps
  and permissions`_), whose names are the ones of the steps listed by id in ``_discarded``; without any of them the
  page shows no notice. The url the page then uses
  does not carry the code: a reload does not show the notice again;
- when ``post_finish_valid`` refuses Finish, the page where Finish was pressed opens again with the messages as its
  notice.

History
~~~~~~~

With ``WEBIX_HISTORY_ENABLE`` the state of the address bar is the page on screen: ``load_js`` records the steps it
opens, and after a step sent by Back, Next, Skip, the bar, Save or Finish the state becomes the url of the page that
came back. Saving at the end the url carries the ``_run``, so a reload (F5) reopens the step with the steps kept by
the run; saving at every step it reopens the saved root (Next on the first step too) instead of creating another
one. After a Finish that ends the wizard the state is ``get_success_url()``, after Save the list: a reload opens that
page, never an empty wizard. A refused Finish answers with the page of the step that stopped it, which becomes the
state.

The state is replaced, not added, also on a step opened with a notice: the back button of the browser goes to the
page before the steps sent, not to the step before. An answer that does not change the page leaves the state as it
is: the warnings of a step until the user answers them, a POST refused with an error status (403, 500).


Read only steps and permissions
-------------------------------

Outside the admin the wizard checks the permissions of the model of the root: view to open a page, add to send a
step of a new root, change to send a step of a saved root. The steps on other models (or on another record of the
model of the root) check the permissions of their own model on their record as well. A project with its own rules
overrides ``has_*_permission`` on the wizard, or sets ``check_permissions = False``; in the admin they come from the
admin.

A step is read only when ``is_readonly()`` says so, or when the user cannot save it (``has_save_permission(view)``
is false). The page shows it with:

- every field disabled (``Field.disabled``: Django keeps the saved value whatever the POST sends);
- the inlines drawn as inlines without permissions: rows read only, no Add, no delete icon, no empty rows;
- Save disabled, with the missing permission in the tooltip, or "This step is read only" for a step read only by its
  rule (hidden with ``remove_disabled_buttons``);
- Next, Back and the bar that load the next page without sending anything.

A POST to it receives ``PermissionDenied``. Saving at the end Finish writes the run, so without
``has_post_permission()`` it is disabled the same way on every page, the summary too; saving at every step Finish
stays active and, for a user who cannot send the run, only leaves the wizard without ``post_finish_valid``. A user
with the view permission only, or one who created the root with the add permission only while saving at every step,
moves among the steps without sending them, and has no Skip. A step the user cannot save does not block the steps
after it nor Finish.

Saving at the end a kept step that becomes read only (a run started meanwhile), or that the user can no longer save
(a permission lost after Next, on its record or on the root), opens from the database, the summary shows it from the
database, it is done only by its record and Finish does not write it. A step to check that the user can no longer
save is not to check anymore: its Next would be refused.

Its kept values are never lost in silence. Finish discards the kept data and files of such a step and compares them
with its record first (``get_kept_changed_fields(step)``: the fields as ``changed_data`` does, the saved files the
user removed, the kept files, every field of a step that creates its record, and an inline whenever the step is
kept). When something changed, Finish writes nothing this time: the steps that depend on
those fields become to check, as if the step had been changed back to its record, and the first step to check opens,
or the discarded step itself, with the notice that names the discarded steps. The next Finish writes the run without
them. A step kept with the values of its record is discarded without stopping Finish.

A step whose form is not drawn because objects block it (``get_failure_*_related_objects``,
``get_failure_*_blocking_objects``) shows them instead of the form and is only navigated.


The steps bar
-------------

Above the bar the title bar of every step shows the root, also on the steps on other models and on the steps without
a form: "order: 1234", or "Add order" before the root exists. Its reload button reopens the step on screen.

The bar is a tabbar with the graphics of the other django-webix tabs, one tab per visible step. Each tab starts with
the number of the step in a small circle: the position among the visible steps, so a hidden step leaves no gap. The
circle tells the state of the step:

- done: a check in a green circle instead of the number;
- to check: the number in a red circle on the steps that stopped Finish, on the step reopened with the errors and on
  the other steps it names, even when their data is kept;
- changed before: an exclamation mark in an orange circle on a step to check because a step before it changed, also
  when it is the step on screen; its tooltip ends with "(to check)" (`Steps that depend on other steps`_);
- skipped: a skip mark in a grey circle instead of the number; the tab opens the step as any other, and its tooltip
  ends with "(skipped)";
- the step on screen: the selected tab, its circle blue with a white ring (green when it is also done, grey when it
  is skipped);
- to do: the number in a white circle;
- not reachable: grey tab and grey circle, the click does nothing.

.. image:: /static/screens/wizard_to_check.png
   :alt: The bar of the steps in the demo: Book and Details done with a green check, Chapters to check with an orange circle, Summary to do


``step_label`` chooses what the tab shows: ``"number_name"`` (default) the circle and the name, ``"number"`` only the
circle, ``"name"`` only the name, with a check before the name of the done steps, a red mark before the steps that
stopped Finish, an orange mark before the steps changed before and a grey skip mark before the skipped steps. Do not put the number in ``name``: the bar numbers the steps. In
every case the tooltip of a tab reads "Step 2: Delivery". The help of the step is a line under the bar. The circle is
drawn by the classes ``dw_wizard_step_number``, ``dw_wizard_step_done``, ``dw_wizard_step_error``,
``dw_wizard_step_to_check`` and ``dw_wizard_step_skipped`` of ``django_webix/inlines.css`` (the line of a step to check
by ``dw_wizard_step_to_check_notice``), which ``static_meta.html`` loads: a project with its own
head loads that file too.

The tabs share the width of the bar, so a step keeps its place and its width on every page. In a 1280 pixels window
eight tabs leave about 120 pixels to the name: 13 or 14 narrow characters. A longer name ends with an ellipsis and the
tooltip gives it whole. With more steps the tabs get narrower down to 120 pixels (``tabMinWidth``); past ten steps
the ones that do not fit move to the menu at the end of the bar. Keep the steps few and the names short, or use
``step_label = "number"``.


Templates and JavaScript
------------------------

Step templates
~~~~~~~~~~~~~~

A step with a form draws the create or update template of django-webix, or its ``template_name``: a template that
extends ``django_webix/generic/create.js`` or ``update.js`` works as a step template. The wizard adds its parts when
the context has ``webix_wizard``, so a step template may override:

- ``form_standard``: the form of the step;
- ``failure_related_objects``: the list of the objects that block the step;
- ``toolbar_form``: the buttons at the bottom. The save of the step and the tracking of its changes are added after
  this block, so a template that replaces it loses only the buttons and the steps bar still saves the step. To keep
  the buttons and add others, include or extend ``django_webix/include/toolbar_form_wizard.js`` (it extends
  ``toolbar_form.js``): ``extra_buttons_left`` is free, ``extra_buttons_right`` only with ``{{ block.super }}``,
  which holds Back, Skip and Next. "Continue anyway" of the warnings sends the step again even without the buttons;
- ``extrajs_post``: code that runs after the page is drawn, such as the ``onChange`` that skips a step;
- ``toolbar_navigation``: the title bar and the steps bar, only with ``{{ block.super }}``.

``webix_content`` and ``context_cleaner`` are not overridden: the first holds the parts of the wizard.

A step without a form draws ``django_webix/generic/wizard_template.js``, with the blocks ``toolbar_navigation``
(only with ``{{ block.super }}``), ``content`` (the ``content_template_name``), ``toolbar_wizard`` (the buttons) and
``extrajs_post``. Its context has ``content_template_name``, ``model``, ``object`` (the root), ``url_list``,
``view_prefix`` and what ``get_context_data()`` of the step returns.

Context
~~~~~~~

Every page of a step has the context variable ``webix_wizard``. The name ``wizard`` is left to other apps
(formtools uses it), so a page with their ``wizard`` is not a step page. Keys a template may read:

- ``prefix``: the prefix of the ids and functions below;
- ``step``: the step on screen (``id``, ``help``, ``has_form``, ``done``, ``readonly``, ``is_delete``,
  ``label_next``, ``skip_button``, ``label_skip``, ``to_check``);
- ``steps``: the visible steps (``id``, ``number``, ``name``, ``tooltip``, ``done``, ``failed``, ``skipped``,
  ``to_check``, ``reachable``);
- ``to_check_notice``: the line of a step to check, ``None`` on the other steps;
- ``previous_step``, ``next_step``: ids of the steps that Back and Next open, past the skipped ones;
  ``previous_ids``: ids of every step before the step on screen;
- ``save_each_step``, ``step_label``, ``label_finish``, ``label_save``;
- ``has_post_permission``, ``has_finish_permission``, ``info_no_post_permission``, and on a step the user cannot
  save ``info_no_save_permission``;
- ``url_step`` (the url of the step on screen with its run), ``url_finish``, and on a step with a form
  ``url_gotolist``;
- ``model``, ``root``, ``layers``, ``pk_field_name``: what the title bar shows;
- ``refused``, ``version``, ``notice``, ``remove_disabled_buttons``: used by the templates of the wizard.

JavaScript
~~~~~~~~~~

The ids and functions of the wizard start with ``webix_wizard.prefix``: ``<app>_<model>_wizard_``, or in the admin the
prefix of the admin views, ``<app>_<model>_`` or ``<admin_prefix>_<app>_<model>_``. The prefix is the same on every
step.

- ``<prefix>wizard-steps-bar``: the row of the bar; ``addView`` adds a control next to the steps;
- ``<prefix>wizard-steps``: the tabbar of the steps;
- ``<prefix>wizard_back``, ``<prefix>wizard_skip``, ``<prefix>wizard_next``, ``<prefix>wizard_finish_button``: the
  buttons Back, Skip, Next (or Finish where Next becomes Finish) and Finish in the place of Save. The id of the Skip
  button and the function ``<prefix>wizard_skip()`` below share the name;
- ``<prefix>wizard_goto(step_id, forward)``: opens a step with the rules of Next and Back; ``'_finish'`` ends the
  wizard. ``forward`` (``true`` for Next) passes over a step that the page has just skipped;
- ``<prefix>wizard_skip(step_id, skip)``: skips a step (``true``) or asks it again (``false``); the change goes to
  the server with the next request of the page;
- ``<prefix>wizard_is_changed()``: the step on screen was changed by the user;
- ``<prefix>wizard_save()``: sends the step on screen. It is defined by ``django_webix/include/wizard_form.js``
  after the ``toolbar_form`` block, with the tracking of the changes. Saving at every step the same template defines
  ``<prefix>wizard_save_gotolist()``, which sends it and opens the list (Save).

A control added by a project that changes data the step sends sets ``<prefix>wizard_changed = true``, so that the
next Next sends the step; a field of the Webix form is tracked by itself.


Security
--------

- **Root**: only from ``get_queryset()`` of the wizard, with the view, add or change permission as in the generic
  views. Filter the queryset as the list does.
- **Records of the steps**: chosen by ``get_object()`` starting from the root. The url carries only the pk of the
  root: write ``get_object()`` from the root, never from a value of the request. ``pk_copy`` of the create view
  reads only roots: on a step of another model it answers 404.
- **Steps**: ``_step`` and ``_step_next`` open only a visible and reachable step, checked on the server at every
  request. The ids of the steps match ``[a-z0-9_]``, so no quote, ``&`` or ``<`` reaches the url or the Webix ids.
- **Skips**: ``_skip`` and ``_unskip`` take only the ids of the steps with ``skippable``, from a POST that the user
  can send (add or change permission on the root) and that is not an older page, and live in the session of the
  user. A skip never writes data: it only stops asking a step.
- **Kept data**: it stays in the session of the user, under a random run id. At Finish every kept step goes through
  its form again: nothing kept is written without being validated.
- **Kept files**: a random name without the original one; no url exposes them. Use a private ``file_storage`` on a
  storage that can be read publicly.
- **Notices**: the url chooses a code, never a text; the text of a refused Finish comes from the server.
- **Text in the pages**: names, helps, notices and values reach the JavaScript escaped for Webix and JavaScript. HTML
  that a project builds in Python for a content template goes through ``format_html``.
- **CSRF**: every POST goes through the save of django-webix or ``load_js`` with its token; moving to a step without
  changes is a GET.


Known limits
------------

- Two Finish sent together outside the page (the page itself blocks the second click) are not stopped by the server.
- The options of the admin forms (buttons, ``errors_on_popup``) do not reach the steps.
- The download button of a file kept until Finish does not reach the file.
- A kept step is shown by a POST copy of the request with the kept data: a form that reads ``request.method`` sees
  ``POST`` when such a step is only opened.
- The skips of the user and the steps to check live in the session: a new login forgets them. Saving at every step a skip asked from
  JavaScript before the root exists lasts only for its request, unless that request saves the root. A rule that must last goes in
  ``is_skipped()``. Saving at every step a step marked to check before the root exists stays marked only for its
  request, unless that request saves the root.
- A step that depends on a changed step is marked, not changed: saving at the end a step that becomes hidden after a
  change of the steps before it is not written by Finish, but saving at every step its record stays in the database.
  ``post_finish_valid`` decides what to do with it.
- Steps are fixed for a page: a step that appears or disappears in the browser without loading another page, nested
  or branched steps and a step that repeats its form for several records (use an inline) are not supported.
- Several wizards in the same page and the mobile layout are not tested.
