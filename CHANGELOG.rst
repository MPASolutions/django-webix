.. :changelog:

.. _KeepAChangelog: http://keepachangelog.com/
.. _SemanticVersioning: http://semver.org/

Change Log
----------

All notable changes to this project will be documented in this file.

The format is based on KeepAChangelog_ and this project adheres to SemanticVersioning_.

[Unreleased]
++++++++++++

Added
~~~~~
* Sender: ``WEBIX_SENDER["attachments_read_not_required"]``, dotted path of a function ``(message_sent)`` returning
  the attachments the user does not have to open before confirming a message that must be read (for example the
  files the user sent). They stay in the list of the popup.
* ``fitOptions`` on a ``richselect``, ``combo`` or ``select``: the field is as wide as its longest option or
  placeholder in the language of the page, within ``minWidth`` and ``maxWidth``. It gives that width to the layout
  as ``maxWidth``; a spacer with ``gravity: 0.001`` next to it leaves it all the room it needs. Narrower than its text
  it shows the chosen option whole in the tooltip. It does not resize while the user types in its row or a popup is
  open. A width given to the field, the rows of a tabular inline and the lists that search on the server keep their
  behaviour. Off by default.
* Wizard: steps of forms in sequence, one page per step, each step with its own form, model and inlines
  (``WebixWizardView``, ``WebixWizardStep``, ``WebixWizardTemplateStep``, ``WebixWizardSummaryStep``).
  By default the steps are kept in the session and Finish validates all of them, then writes them in one
  transaction, with uploaded files kept in the storage until Finish; ``save_each_step = True`` saves every step.
  ``post_finish_valid`` of the wizard runs at Finish with the forms and the records of every step. Back, Next and
  Save sit at the bottom right, with the texts of Finish and Save in ``label_finish`` and ``label_save``; Next, Back
  and the steps bar send the step only when the user changed it, or when it
  is not done and the user moves forward. A step can be skipped with its Skip button (``skippable``) or from the
  JavaScript of a page (``<prefix>wizard_skip()``): it no longer blocks the steps after it and Finish does not write
  it. The steps bar shows every step with its number in a circle, a check when it is done, the number in red on the
  steps that stopped Finish, a grey mark on the skipped ones (``step_label`` chooses number, name or both); the title
  bar of every step shows the root. A step the user cannot save is drawn read only, inlines included. A wizard in
  ``create_view`` or ``update_view`` of ``ModelWebixAdmin`` opens on the add page, the change page or both, with the
  urls and permissions of the admin. New command
  ``django_webix_wizard_clean_files`` for the files of runs left without Finish
* Wizard: steps that depend on the steps before them (``depends_on`` of ``WebixWizardStep``, with the fields and
  inline prefixes that count or any change). A step sent with those fields changed marks the dependent steps already
  filled as to check: an orange mark in the steps bar, a line that names the changed step, Next that sends the page
  even without changes. Only Next or Finish, valid, confirm it; Finish opens a step still to check instead of writing.
  ``on_dependency_changed(step_id, fields)`` of the step changes what happens; the state lives in the session with the
  skips
* Nested inlines: an inline can declare ``inlines`` of its own, a formset per row bound to the row, with the prefix
  ``<row prefix>-<nested prefix>`` and ``__nested_prefix__`` in its empty row. Two levels at most.
  ``nested_position`` draws the nested rows inside the panel of a stacked row (``"inline"``) or in a window opened by
  a button of the row (``"window"``); by default (``None``) a tabular inline uses the window, a stacked one the
  panel. ``accordion_multi`` of a stacked inline keeps one panel open per level when there are two. Invalid nested rows make the formset invalid; a row counts as changed
  when only its nested rows are filled (a new nested row trashed before saving does not count) and saves them after
  itself; a row that cannot be written makes them read
  only. Works in the
  generic views, in ``ModelWebixAdmin`` and in the wizard, whose summary shows the nested rows under their row.
  A wrong configuration raises ``ImproperlyConfigured``
* Wizard documentation: a step on a record with no field toward the root, found by the pk of the root
  (``OneToOneField(primary_key=True)``), and why a forced autoincrement pk breaks the sequence
* pdf.js 4.7.76 (Apache 2.0) in the static files, ``django_webix/pdfjs-4.7.76/``: the PDF viewer of the tutorials
  opens its documents without reaching ``cdn.webix.com``. ``load_pdfjs(callback)`` of ``static_meta.html`` loads it
  for any ``pdfviewer``. The ``.mjs`` files need a JavaScript content type from the web server
* ``WEBIX_CDN``: where Webix loads its extras (``webix.env.cdn``), pdf.js of the PDF viewer included

Changed
~~~~~~~
* Wizard, incompatible: ``keep_step(step, request, form, inlines)`` takes the validated form and inlines of the step,
  whose file fields it keeps as their state says; a project that called ``keep_step(step, request)`` passes them.
* The actions of the lists write one log entry per record, in the history of each record, instead of one entry for
  the whole action. The records are read again for the log without the annotations and the ordering of the list, in
  chunks; ``str()`` of each record is the cost left: a ``__str__`` that reads a relation costs one query per record.
* Dependencies: ``pip install django-webix`` installs only what the core needs (``django``, ``django-extra-views``,
  ``ua-parser``, ``python-dateutil``, ``python-magic``, ``six`` and ``django-filtersmerger``, whose tag
  library the core templates load: add ``django_filtersmerger`` to ``INSTALLED_APPS``). The rest moved to extras:
  ``admin`` (``django-mptt``, ``django-dal``), ``filter`` (``django-dal``, ``psycopg[binary]``: the filters need PostgreSQL), ``sender`` (``celery``, ``requests``,
  ``phonenumbers``), ``commands_manager`` (``celery``), ``validator`` (``numpy``, ``pandas``, ``geopandas``,
  ``xlrd``, ``openpyxl``), ``images`` (``sorl-thumbnail``, ``pillow``), ``twofactor``, ``hijack``,
  ``modeltranslation``. For the behaviour of the previous releases: ``pip install django-webix[all]``;
  ``django-webix[kora]`` is the same as ``all``
* Dependencies: ``django-filtersmerger>=26.8.0`` and ``django-dal>=26.10.0`` are required by name and version, no
  longer by repository URL, so the package metadata carries no direct URL and the package can be published on PyPI.
  Install both from the MPA Solutions repositories before the package (the packages with the same names on PyPI stop
  at 1.0.0); uv takes them from git for the ``dev`` extra only (``[tool.uv.sources]``), so a project that pins those
  repositories at a commit gets no conflicting URLs
* Dependencies: ``django-extra-views`` stays at 0.16.0: its support for Django 6.1 exists only on its unreleased
  main branch, to check again when moving to 6.1
* Admin: the templates no longer load the unused ``thumbnail`` tag library, so ``sorl.thumbnail`` is no longer
  needed in ``INSTALLED_APPS``
* Sender: without the ``sender`` extra the Skebby send method and its tasks raise an ``ImportError`` that names the
  extra
* Dependencies: ``django-user-agents`` and ``user-agents``, without releases since 2019 and 2020 and not aligned
  with Django 6, are replaced by the ``django_user_agents`` module shipped with the package. Same app, middleware,
  ``get_user_agent``, ``get_and_set_user_agent``, ``USER_AGENTS_CACHE`` and ``{% load user_agents %}`` filters, so
  the settings and the code of the projects do not change; ``is_mobile`` and the other values come from ua-parser
  (``ua-parser`` 1.0.2, ``ua-parser-builtins`` 202610, now dependencies of the package) as in the original, and the
  tests compare them with the original on real user agents. Its cache keys start with ``django_user_agents.webix.``.
  The original must not be installed together with django-webix: the system check ``django_user_agents.W001``
  reports it
* ``UserAgentLimitMiddleware``: same class and ``WEBIX_USER_AGENT_LIMIT_REDIRECT``. The lowest versions come from
  what ``webix.min.js`` 11.4.1 and the JavaScript of the package use: Chrome 54, Edge 79, Opera 41, Samsung
  Internet 6, Firefox 47, Safari 11, no Internet Explorer. On iOS Chrome, Firefox and Edge are judged by the iOS
  version, bots are let through. The new ``WEBIX_USER_AGENT_LIMIT_VERSIONS`` changes the limits. The "browser not
  supported" page opens without errors for a browser it does not recognize

Removed
~~~~~~~
* Sender: removed the ``telegram`` send method, the webhook view and its URL, the ``telegram_manage`` command
  and the ``python-telegram-bot`` dependency. The ``get_telegram``, ``get_telegram_related`` and
  ``get_telegram_fieldpath`` hooks of ``DjangoWebixSender`` are gone. Migration ``0009_remove_telegram`` drops
  the ``TelegramPersistence`` table and the ``telegram`` column of ``Customer`` and ``ExternalSubject``

Fixed
~~~~~
* Create and update views and wizard: a file or image field has one state (``FileState`` and ``get_file_states(form)``
  in ``django_webix.forms.files``) that the page, the save, the summary and the steps to check read. Its delete toggle
  (``<prefix>-<field>_clean``) follows the last gesture of the user: a file chosen after it turns it off and is saved,
  the toggle pressed after a file sets the file aside, the toggle released gives it back; a forged request with both
  saves the file. The toggle no longer empties a disabled or read only field (a forged one raised ``ValueError``), a
  required field (refused with its error) nor creates an empty new inline row from its default file. A name sent with
  the data is never shown: the page draws the saved file, with its address and thumbnail only when it is in its
  storage, or the files a wizard keeps, without address nor thumbnail; before, a forged name of another record showed
  its image. A form drawn again after an error keeps the toggle as the user left it and says to choose again a file
  it could not keep. Saving at the end, a kept file removed stays aside until Finish and comes back with the toggle
  off; a removal sent again, a row file kept and a new row left empty no longer mark the steps that depend on them,
  while a removal on a step not kept yet or saving at every step does; the summary no longer names a removed file.
* Sender: the email notes saved on each recipient (sent, address missing, duplicate) are in English and translated
  into the language of who sends, as they are shown as saved.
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
* The messages of the pages (errors of a form, notices) open at the bottom right, above the toolbar with the save
  buttons: at the top right they covered the reload button of the title bar and the tabs under it
* The badge of an inline tab counts the rows with data: a form sent back with its errors showed 0 on a creation with
  rows filled. New method ``get_rows_count()`` of the inline formsets
* The label of a file or image field starts where the labels of the other fields start, not 3px to the right
* A management form missing or tampered with in a POST is an error of its inline (``non_form_errors()``), as in
  Django, and the page comes back with it: ``management_form`` of the Webix formsets raised ``ValidationError``,
  so the request failed with a 500
* ``WebixGenericStackedInlineFormSet`` and ``WebixGenericTabularInlineFormSet`` without ``form_class`` build their
  rows on ``WebixModelForm``: they failed with "metaclass conflict"

Security
~~~~~~~~
* The permissions of the inlines are applied on the server, not only in the page: a POST built by hand could delete
  a row without ``has_delete_permission()``, create rows without ``has_add_permission()`` (or fail with a 500 on
  read only rows) and save rows without ``has_change_permission()`` again or clear their files. Now, on the rows
  and on the nested rows, without add only the saved rows are built, without change the saved rows are not written,
  without delete a saved row is not deleted (a new row marked for deletion is still dropped). New
  ``InlinePermissionsFormSetMixin`` of the Webix formsets, generic ones included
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
