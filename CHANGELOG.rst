.. :changelog:

.. _KeepAChangelog: http://keepachangelog.com/
.. _SemanticVersioning: http://semver.org/

Change Log
----------

All notable changes to this project will be documented in this file.

The format is based on KeepAChangelog_ and this project adheres to SemanticVersioning_.

[Unreleased]
++++++++++++

Removed
~~~~~~~
* Sender: removed the ``telegram`` send method, the webhook view and its URL, the ``telegram_manage`` command
  and the ``python-telegram-bot`` dependency. The ``get_telegram``, ``get_telegram_related`` and
  ``get_telegram_fieldpath`` hooks of ``DjangoWebixSender`` are gone. Migration ``0009_remove_telegram`` drops
  the ``TelegramPersistence`` table and the ``telegram`` column of ``Customer`` and ``ExternalSubject``

Fixed
~~~~~
* jQuery 4: same origin ``$.ajax`` requests with ``dataType: "script"`` go through XHR again, as in jQuery 3.
  jQuery 4 sent them through a ``<script>`` tag, so the POST of forms, actions and ``load_js`` became a GET
* Date range filters no longer include the day after the end: when the end is moved to the next midnight the
  lookup is ``__lt``, not ``__lte``
* The state of a list is saved once per scroll, sort or resize: every page of data attached its handlers again,
  so after N pages each scroll saved the state N times
* The filter of the objects that block an operation finds ``#`` and ``{`` again: the description is the real
  text and the column escapes it
* ``load_js`` and the cell edit of the lists tell what went wrong instead of "Server error" for every failure:
  page or object not found (404), invalid request (400, with the ``message`` of a JSON answer or a plain text
  answer, escaped), permission denied (403, now also on json requests), server error (500) and server not
  reachable (no connection, shown after a moment and never on a page that is leaving: Firefox cuts the requests in
  progress as soon as the navigation starts, while the old page is still shown). New
  functions ``webix_ajax_error_message`` and ``webix_ajax_error_alert`` in ``ajax.js``
* A cell edit (``?update``) without a pk, or with one that is not valid for the model, answers 400 with
  ``{"status": false, "message": ...}`` instead of failing with a 500
* jQuery 4: ``query-builder.standalone.min.js`` and ``jquery.qtip.min.js`` no longer call ``$.isArray``,
  ``$.isFunction``, ``$.parseJSON``, ``$.trim`` and ``$.type``, removed from jQuery 4. The ``.min`` of QueryBuilder
  gets the same changes as its ``.js``; qTip gets local helpers and keeps working with jQuery 3

Security
~~~~~~~~
* Text written by users no longer runs as code or HTML in the browser. Webix compiles string ``template``,
  ``tooltip`` and accordion ``header`` with ``Function()``, so a name like ``#constructor.constructor(...)()#``
  ran in the session of whoever opened the page. New filter ``escape_webix`` (``django_webix_utils``, function
  ``django_webix.utils.escape.escape_webix``): HTML escape (safe strings kept) plus ``#`` and ``{`` as entities.
  Used for: the title of every form and delete confirmation (``object_name`` or ``str(object)``), the reason of a
  refused delete and the tooltips of the disabled buttons (``info_no_*_permission``), the tree of the objects that
  a delete removes (``tree_formatter``), the header of stacked inlines, the objects that block an operation, the
  list title, the name of an uploaded file in forms, the user name in ``contrib.admin``, the message to read and
  the sender name in ``contrib.sender``, the cells of an import in ``contrib.validator``.
  ``tootipButton`` shows its title decoded. Text that a project passes as HTML on purpose (form errors and
  warnings, menu labels, ``help_text``, column templates) is unchanged
* Values of the database no longer run as HTML in the cells of the lists and in the options of the dropdowns.
  Webix writes them with ``innerHTML``, so a value like ``<img src=x onerror=...>`` ran in the session of whoever
  opened the list, a filter or a dropdown. The columns without ``template`` of the package lists (``generic/list.js``,
  ``contrib.sender``, objects that block an operation) escape the value or the text of its option
  (``escape_datatable_columns``); the data stay the real values for filters, sort, list editing and export. A column
  with its own ``template`` or with ``html: true`` keeps its HTML. A suggest with a list body shows its options as
  text, so richselect, combo, multicombo, multiselect, list filters with options and autocomplete show text;
  ``select`` and the ``select`` list editor build escaped options. A suggest with its own body template, or with
  another body (tree, colorboard, dataview, datatable), keeps the template of that view. Texts already escaped by a
  Django template (``{{ x }}``) have their entities decoded before the escape (``webix_escape_text``), so they read
  as before. The templates ``template_replace_newline``, ``template_carriagereturn``, ``template_colour_rgb`` and
  ``floateditor`` escape the value

[2.0.0] 2022-11-11
++++++++++++++++++

Added
~~~~~
* Fully integration into contrib of many extra django-webix packages
* Password reset support
* Better action customization: minimum rows, callback, template, intermediate form etc.
* Better django-webix-admin list
* Support for FK and M2M limit_choices_to on autocomplete client js side
* Translations
* Implemented help_text by icon into label for each field
* Support for save list state
* Geo base-widget
* Admin: support multiple model registration
* Admin: hijack support

Changed
~~~~~~~
* many style changes
* better file and image widget
* Admin: many extra view functions directly on AdminClass

Fixed
~~~~~
* Fixed annotate on list for filtering
* Fixed counter for action execution
* Fixed dynamic pointer for autocomplete fars into form class
* Fixed for django-webix-filter support
* Fixed montabs inline + forms

[1.5.0] 2021-07-05
++++++++++++++++++

Added
~~~~~
* Support for Flexport package
* Support for django-webix-leaflet package
* Support for hijack package
* Callback for action execution
* User support for profile etc.
* Added custom menu for django-admin-webix
* Multiple translations
* Monotabs forms
* help_text support for forms
* save state for ListView
* widget and support for GeoFields
* Multiple registration model

Changed
~~~~~~~
* better colour for form buttons
* better widget for FileField and ImageField

Fixed
~~~~~
* Fixed TemplateListView without advancedlistfilter
* Fixed ListView with json load mode with custom annotate on queryset
* Fixed filter on ListView
* Fixed Header on ListView
* Fixed counter for action execution


[1.4.0] 2021-03-02
++++++++++++++++++

Added
~~~~~
* Added exact_in serverFilterType to use serverMultiComboFilter into datatables
* Added OTF filters
* Added `django-filtersmerger` integration
* Added `django-dal` integration
* Added `datarange` filter on datatables
* Added `FormView`
* Allow create/update views witout form_class

Changed
~~~~~~~
* Changed `from_dict_to_qset` params to check fields type

Removed
~~~~~~~
* Removed deprecated `WebixCreateWithInlinesView` class
* Removed deprecated `WebixCreateWithInlinesUnmergedView` class
* Removed deprecated `WebixUpdateWithInlinesView` class
* Removed deprecated `WebixUpdateWithInlinesUnmergedView` class

Fixed
~~~~~
* Fixed webgis templatetag loads
* Fixed geo column without webgis
* Fixed lists without form
* Fixed admin_webix logout template
* Fixed readonly fields
* Fixed `get_initial_queryset` method
* Fixed list actions with _blank response


[1.3.0] 2020-09-17
++++++++++++++++++

Added
~~~~~
* Stable admin subpackage with multiple functionalities
* `Select all` button in multicombo widget
* Multicombo in PostgreSQL ArrayField with options
* Added middleware to limit browser version
* Added possibility to remove uploaded images and files
* Added browser history urls with ajax requests
* Added PasswordInput widget support
* Added get_queryset_initial on list for initial queryset

Changed
~~~~~~~
* Add optional argumenent input_params to action_execute function (used to send input paremetr in POST request)
* Admin subpackage improvements
* jQuery version update
* login and logout pages improvements

Fixed
~~~~~
* Object title in create and update forms
* Fix ModelMultipleChoiceField and ModelChoiceField autocomplete with `to_field_name` different from pk
* Fixed duplicate set middleware on static
* Fixed buttons permissions in form view
* Fixed checkbox dimension
* Fixed readonly DateTime format
* Fixed DateTime with timezone in forms


[1.2.1] 2020-01-08
++++++++++++++++++

Changed
~~~~~~~
* Documentation


[1.2.0] 2020-05-28
++++++++++++++++++

Added
~~~~~
* Added `admin` subpackage
* Added auto localizated fields
* Added new translations
* Added `delete` confirmation message
* Added extra title for `WebixUpdateView`
* Added overlay container in settings with default `webix_container_id`
* Added signal in each view when some instance change
* Added name for toolbar
* Added `delete` action on list
* Added paging on list
* Added settings to set url of `fontawesome`
* Added param to allows different `dataType` with `load_js`
* Added option to specify which nested models will be show on delete page
* Added string fields config on `WebixListView` by default
* Added default `abort` for all base ajax requests
* Added `decorator` for identify user not authenticated and popup to login
* Added pk field option if `pk_field` different from 'id'
* Added `ordering` into `get_queryset` for standard generic views

Changed
~~~~~~~
* `InlineForeignKey` separated from control
* Split utils into multiple file
* Changed prefix in `WebixListView` templates
* Add extra ajax params to `load_js` function
* Header borderless

Removed
~~~~~~~
* remove empy choices

Fixed
~~~~~
* Fixed `SimpleArrayField` initial
* Fixed `DateField` initial
* Fixed `delete` and `copy` functions
* Fixed translations and adjust indentations
* Fixed inline stacked js
* Fixed list queryset
* Fixed post delete valid
* Fixed list without actions and list ordering
* Fixed upload label background
* Fixed delete action
* Fixed list without fields
* Fixed `get_url_create` with kwargs
* Fixed tag trans with escapejs
* Fixed choice for action style type
* Fixed autocomplete fix IE11
* Fixed `WebixListView` with paging and without
* Fixed url on is_popup
* Fixed `WebixListView` and `WebixTemplateView` without model
* Fixed `delete` and `copy` columns
* Fixed function before send expecially for csrf
* Fixed form send custom widget


[1.1.0] 2020-01-08
++++++++++++++++++

Added
~~~~~
* Added kwargs params on create for reverse url
* Added header inlines option
* Added post with parameters for redirect
* Added create and delete permission on formsets
* Added `ArrayField` of date on forms
* Added multiple file support
* Added option to put inline not in standard place
* Added webix `overlay` container id
* Added `geometry field` hidden
* Added initial by post on add

Changed
~~~~~~~
* Better button for add row on inlines

Removed
~~~~~~~
* Removed console.log

Fixed
~~~~~
* Fixed toolbar extra params
* Fixed template toolbar nav
* Fixed create/update template style
* Fixed stacked inline without rows
* Fixed delete button
* Fixed inline id
* Fixed readonly and autocomplete for inlines
* Fixed autocomplete fields
* Fixed default function post save form before inlines
* Fixed post form save before save inlines on update
* Fixed overlay only if exists
* Fixed `BaseWebixModelForm` with Django <= 2.0
* Fixed `FileField`
* Fixed import geos
* Fixed `InlineForeignKeyField`
* Fixed file input
* Fixed toolbar navigation escapejs


[1.0.0] 2019-10-07
++++++++++++++++++

Added
~~~~~
* Added translations
* `WebixUrlMixin` parent class of all django-webix views
* Set `permissions` into django-webix views to use django permissions (default True: use django permissions)
* Set `logs` into django-webix views to use django log entries
* `style` variable in `WebixCreateView` `WebixUpdateView` with possible values: `merged` and `unmerged`
* Added all permission types in context of all django-webix views
* Added urls in context of all django-webix views
* Added `model` and `model_name` in context of all django-webix views
* Added `CreateUpdateMixin`
* Added hedermenu, generic title, excel datatable webix export
* Added `TemplateListView` class view
* Added inline_id into inline forms and hook for custom js function for each inline
* Added true to checkbox boolean field
* Added disabled list actions
* Added `django_type_field` to identify original formfield
* Added model unique together validation into generic views

Changed
~~~~~~~
* `get_model_name`, `get_url_list`, `get_url_create`, `get_url_update`, `get_url_delete` moved to `WebixUrlMixin` as methods
* Changed permissions check in templates
* Separated generic views
* Improve copy list function

Removed
~~~~~~~
* Removed `get_model_name` from `GenericModelWebix`
* Removed `get_url_list` from `GenericModelWebix`
* Removed `get_url_create` from `GenericModelWebix`
* Removed `get_url_update` from `GenericModelWebix`
* Removed `get_url_delete` from `GenericModelWebix`

Fixed
~~~~~
* Check if `django.contrib.admin` is installed before add log entry
* Tests postgres database name
* Init `WebixModelForm` and `BaseWebixMixin` fix
* Forms `clean` method fix
* Fixed delete get_failure_delete_related_objects method
* Fixed initial values for inlines
* Fixed `JSONField`

Deprecated
~~~~~~~~~~
* `GenericModelWebix` will be removed in a future release
* `WebixCreateWithInlinesView` has been renamed to `WebixCreateView`
* `WebixCreateWithInlinesUnmergedView` has been renamed to `WebixCreateView`
* `WebixUpdateWithInlinesView` has been renamed to `WebixUpdateView`
* `WebixUpdateWithInlinesUnmergedView` has been renamed to `WebixUpdateView`


[0.2.2] - 2019-08-06
++++++++++++++++++++

Added
~~~~~
* Tree of nested object before delete an instance
* Prevent to delete an instance if has at least one nested object

Changed
~~~~~~~
* Django-extra-view updates
* `get_model_name` change separator between app_label and model_name from `_` to `.`

Fixed
~~~~~
* Add new line in inline forms with filefield


[0.2.1] - 2019-08-05
++++++++++++++++++++

Added
~~~~~
* Compatibility with Django 2.2

Changed
~~~~~~~
* Renamed templatetag `utils_getattr` to `django_webix_utils`

Fixed
~~~~~
* FileField download button
* FileField autoWidth
* Create new inline from empty form


[0.2.0] - 2019-02-26
++++++++++++++++++++

Added
~~~~~
* Compatibility with Webix 6
* Added RadioSelect widget
* Added empty choice in select widget
* Form fields type checked with isinstance method

Changed
~~~~~~~
* Changed static path


[0.1.5] - 2018-10-11
++++++++++++++++++++

Added
~~~~~
* JSONField postgresql support

Fixed
~~~~~
* Fix empty form fields initial values on clean validation error


[0.1.4] - 2018-10-02
++++++++++++++++++++

Fixed
~~~~~
* Fix delete button click ajax data


[0.1.3] - 2018-10-01
++++++++++++++++++++

Changed
~~~~~~~
* Hide tabbar without inlines

Fixed
~~~~~
* Fix readonly dates


[0.1.2] - 2018-10-01
++++++++++++++++++++

Changed
~~~~~~~
* Static files updates and include fixes


[0.1.1] - 2018-09-26
++++++++++++++++++++

Fixed
~~~~~
* Serializer encoder fix


[0.1] - 2018-09-26
++++++++++++++++++

Added
~~~~~
* First release on PyPI.
