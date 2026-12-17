.. :changelog:

.. _KeepAChangelog: http://keepachangelog.com/

Change Log
----------

All notable changes to this project will be documented in this file.

The format is based on KeepAChangelog_. This project uses calendar versioning (YY.M.PATCH).

[Unreleased]
++++++++++++

Changed
~~~~~~~
* The documentation is published on Read the Docs at https://django-webix.readthedocs.io,
  built from ``.readthedocs.yml`` and ``docs/requirements.txt``. The project URLs and the README link to it.
  Only the HTML edition is built: the PDF stopped on the SVG badges of the README, which LaTeX cannot include.
* Read the Docs installs django-dal and django-filtersmerger from PyPI, so the reference of ``contrib.filter`` and
  ``contrib.admin`` documents the classes built on them instead of mocks, and installs GDAL and libmagic, which
  ``docs/conf.py`` needs to start Django.

[26.12.1] 2026-12-17
++++++++++++++++++++

Changed
~~~~~~~
* Packaging metadata for PyPI: a summary (``description``), Arwa added to the authors,
  Alessio Bazzanella and Alessandro Regolini as maintainers, ``license = "GPL-3.0-only"`` (SPDX expression) with
  ``license-files = ["LICENSE"]`` in place of the free-text licence and of the licence classifier, the long
  description read from ``README.rst`` as ``text/x-rst`` (it was declared Markdown and showed as raw text) and a
  ``Changelog`` project URL. Building the package requires ``setuptools>=77``. The dependencies are unchanged.
* README and installation page: ``django-filtersmerger`` and, with the ``admin`` and ``filter`` extras,
  ``django-dal`` are installed from PyPI with the package; the instructions to install them from git are gone.
* README: new "Webix edition" section (Webix PRO 11.4.1 is required, Webix Standard is not supported); the Travis,
  Codecov and Read the Docs badges and the broken MPA Solutions logo are removed; the documentation link points to
  the ``docs`` folder of the repository.
* ``docs/demo_and_tests.rst``: the trial with Webix Standard 11.4.0 is described again. The login works, the page
  after it stops on the missing ``dateRangeFilter`` and ``CustomScroll``, the lists draw no rows and
  ``multicombo``, ``checksuggest``, ``daterangepicker`` and the PDF viewer are placeholders.
* Authors and copyright of the documentation (``AUTHORS.rst``, ``docs/conf.py``) include Arwa and the contributors
  found in the history.

Removed
~~~~~~~
* ``README.md``, a symlink to ``README.rst``.
* ``default_app_config`` in ``django_webix.contrib.validator`` and ``django_webix.contrib.sender``: Django ignores it
  since 4.1 and finds the only ``AppConfig`` of each app by itself.

[26.12.0] 2026-12-17
++++++++++++++++++++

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
  and the steps bar send the step only when the user changed it, or when it is not done and the user moves forward.
  A step can be skipped with its Skip button (``skippable``) or from the JavaScript of a page
  (``<prefix>wizard_skip()``): it no longer blocks the steps after it and Finish does not write it. The steps bar
  shows every step with its number in a circle, a check when it is done, the number in red on the steps that stopped
  Finish, a grey mark on the skipped ones (``step_label`` chooses number, name or both); the title bar of every step
  shows the root. A step the user cannot save is drawn read only, inlines included. A wizard in ``create_view`` or
  ``update_view`` of ``ModelWebixAdmin`` opens on the add page, the change page or both, with the urls and
  permissions of the admin. New command ``django_webix_wizard_clean_files`` for the files of runs left without
  Finish.
* Wizard: steps that depend on the steps before them (``depends_on`` of ``WebixWizardStep``, with the fields and
  inline prefixes that count or any change). A step sent with those fields changed marks the dependent steps already
  filled as to check: an orange mark in the steps bar, a line that names the changed step, Next that sends the page
  even without changes. Only Next or Finish, valid, confirm it; Finish opens a step still to check instead of
  writing. ``on_dependency_changed(step_id, fields)`` of the step changes what happens; the state lives in the
  session with the skips.
* Nested inlines: an inline can declare ``inlines`` of its own, a formset per row bound to the row, with the prefix
  ``<row prefix>-<nested prefix>`` and ``__nested_prefix__`` in its empty row. Two levels at most.
  ``nested_position`` draws the nested rows inside the panel of a stacked row (``"inline"``) or in a window opened by
  a button of the row (``"window"``); by default (``None``) a tabular inline uses the window, a stacked one the
  panel. ``accordion_multi`` of a stacked inline keeps one panel open per level when there are two. Invalid nested
  rows make the formset invalid; a row counts as changed when only its nested rows are filled (a new nested row
  trashed before saving does not count) and saves them after itself; a row that cannot be written makes them read
  only. Works in the generic views, in ``ModelWebixAdmin`` and in the wizard, whose summary shows the nested rows
  under their row. A wrong configuration raises ``ImproperlyConfigured``.
* Wizard documentation: a step on a record with no field toward the root, found by the pk of the root
  (``OneToOneField(primary_key=True)``), and why a forced autoincrement pk breaks the sequence.
* pdf.js 4.7.76 (Apache 2.0) in the static files, ``django_webix/pdfjs-4.7.76/``: the PDF viewer of the tutorials
  opens its documents without reaching ``cdn.webix.com``. ``load_pdfjs(callback)`` of ``static_meta.html`` loads it
  for any ``pdfviewer``. The ``.mjs`` files need a JavaScript content type from the web server.
* ``WEBIX_CDN``: where Webix loads its extras (``webix.env.cdn``), pdf.js of the PDF viewer included.
* Admin: ``only_superuser_views`` on ``ModelWebixAdmin`` restricts every view of the admin, custom views and extra
  urls of ``get_urls`` included, to superusers (``only_superuser`` only hides the menu entry). The admin of the extra
  fields uses it. It does not support ``include()`` in ``get_urls`` (``ImproperlyConfigured``).
* ``django_webix.utils.validators.FileContentValidator``: refuses a new file whose content, read with libmagic, is
  HTML, XHTML, SVG or JavaScript, whatever its extension. Add it to the ``validators`` of a file field.
* Settings: ``WEBIX_PROTECTED_LOOKUPS`` (models and fields that no client lookup reaches, with ``models``, ``fields``
  and ``allowed``; by default the OAuth2 tokens, sessions, auth tokens and the email, ``last_login``, ``is_superuser``
  and ``is_staff`` of the user), ``WEBIX_ESCAPE_DATATABLES`` (``True`` by default, see Security) and
  ``WEBIX_VALIDATOR_ZIP_MAX_SIZE`` (bytes allowed for the shapefile in a zip, 500 MB by default).

Changed
~~~~~~~
* Compatibility, incompatible: Django 6.0 is required (``django>=6.0,<6.1``); Django 5.2 is no longer supported. The
  admin history written by the lists uses ``LogEntry.objects.create()``, ``log_actions()`` and the other APIs of
  Django 6, and the admin views that must be reachable without a login carry ``login_not_required``.
* JavaScript libraries, incompatible for a project that includes them by path: jQuery 4.0.0
  (``jquery-4.0.0.min.js``; ``jquery-3.7.1.min.js`` stays in the package), jQuery QueryBuilder 2.6.0
  (``jquery-querybuilder-2.6.0``), interact.js 1.10.28 (``interactjs-1.10.28``) and FullCalendar 6.1.22
  (``fullcalendar-6.1.22``, without moment). The folders ``jquery-querybuilder-2.5.2``, ``interactjs-1.7.3`` and
  ``fullcalendar-5.11.0`` are removed.
* Wizard, incompatible: ``keep_step(step, request, form, inlines)`` takes the validated form and inlines of the step,
  whose file fields it keeps as their state says; a project that called ``keep_step(step, request)`` passes them.
* The actions of the lists write one log entry per record, in the history of each record, instead of one entry for
  the whole action. The records are read again for the log without the annotations and the ordering of the list, in
  chunks; ``str()`` of each record is the cost left: a ``__str__`` that reads a relation costs one query per record.
* Dependencies: ``pip install django-webix`` installs only what the core needs (``django``, ``django-extra-views``,
  ``ua-parser``, ``python-dateutil``, ``python-magic``, ``six`` and ``django-filtersmerger``, whose tag
  library the core templates load: add ``django_filtersmerger`` to ``INSTALLED_APPS``). The rest moved to extras:
  ``admin`` (``django-mptt``, ``django-dal``), ``filter`` (``django-dal``, ``psycopg[binary]``: the filters need
  PostgreSQL), ``sender`` (``celery``, ``requests``, ``phonenumbers``), ``commands_manager`` (``celery``),
  ``validator`` (``numpy``, ``pandas``, ``geopandas``, ``xlrd``, ``openpyxl``), ``images`` (``sorl-thumbnail``,
  ``pillow``), ``twofactor``, ``hijack``, ``modeltranslation``. For the behaviour of the previous releases:
  ``pip install django-webix[all]``; ``django-webix[kora]`` is the same as ``all``. The pins of the extras move to
  celery 5.7.0, pandas 3.1.1, numpy 2.5.4, geopandas 1.2.0, pillow 13.0.0, sorl-thumbnail 13.4.0, django-mptt 0.21.1,
  django-hijack 3.7.9, django-modeltranslation 0.20.6 and phonenumbers 9.0.43; ``amqp``, ``billiard``, ``kombu`` and
  ``vine`` are no longer pinned by the package.
* Dependencies: ``django-filtersmerger>=26.8.0`` and ``django-dal>=26.10.0`` are required by name and version, no
  longer by repository URL, so the package metadata carries no direct URL and the package can be published on PyPI.
  Install both from the MPA Solutions repositories before the package (the packages with the same names on PyPI stop
  at 1.0.0); uv takes them from git for the ``dev`` extra only (``[tool.uv.sources]``), so a project that pins those
  repositories at a commit gets no conflicting URLs.
* Dependencies: ``django-extra-views`` stays at 0.16.0: its support for Django 6.1 exists only on its unreleased
  main branch, to check again when moving to 6.1.
* Admin: the templates no longer load the unused ``thumbnail`` tag library, so ``sorl.thumbnail`` is no longer
  needed in ``INSTALLED_APPS``.
* Sender: without the ``sender`` extra the Skebby send method and its tasks raise an ``ImportError`` that names the
  extra.
* Dependencies: ``django-user-agents`` and ``user-agents``, without releases since 2019 and 2020 and not aligned
  with Django 6, are replaced by the ``django_user_agents`` module shipped with the package. Same app, middleware,
  ``get_user_agent``, ``get_and_set_user_agent``, ``USER_AGENTS_CACHE`` and ``{% load user_agents %}`` filters, so
  the settings and the code of the projects do not change; ``is_mobile`` and the other values come from ua-parser
  (``ua-parser`` 1.0.2, ``ua-parser-builtins`` 202610, now dependencies of the package) as in the original, and the
  tests compare them with the original on real user agents. Its cache keys start with ``django_user_agents.webix.``.
  The original must not be installed together with django-webix: the system check ``django_user_agents.W001``
  reports it.
* ``UserAgentLimitMiddleware``: same class and ``WEBIX_USER_AGENT_LIMIT_REDIRECT``. The lowest versions come from
  what ``webix.min.js`` 11.4.1 and the JavaScript of the package use: Chrome 54, Edge 79, Opera 41, Samsung
  Internet 6, Firefox 47, Safari 11, no Internet Explorer. On iOS Chrome, Firefox and Edge are judged by the iOS
  version, bots are let through. The new ``WEBIX_USER_AGENT_LIMIT_VERSIONS`` changes the limits. The "browser not
  supported" page opens without errors for a browser it does not recognize.
* Commands manager, incompatible: the list of commands and the request that loads the options of a command accept
  only the commands of ``COMMANDS_MANAGER_ENABLED``, the view that loads them answers to POST only and needs the
  change permission of ``CommandExecution``. The parameters saved with an execution must be options declared by the
  command, and the positional values go after ``--``. Migration ``0003`` of ``dwcommands_manager`` only moves the
  choices of ``command_name`` to a function of the package; it changes no table.
* Extra fields: the fields defined in the database are added to their models when the first database connection of
  the process is created, no longer while the applications load, so the registry does not query the database at
  import time.
* Sender: the recipient column of the list of messages is searchable and sortable on the server, and its
  representation is computed in SQL from ``get_representation`` of each recipient model instead of loading the
  recipients page by page. The attachments of the lists are read with a subquery, and the senders list no longer
  uses ``DISTINCT ON``, so they work on every database.
* Sender: without the ``urls_shorts`` of the sender mounted, an attachment link is the address of its file; the
  size of an SMS counts no link then. The characters counter of the form follows every change of the text (typing,
  paste, cut).
* Lists: ``get_total_count`` counts only the primary keys, leaving out annotations that no filter uses, and a
  distinct queryset counts each object once, as the datatable shows it.
* Validator: ``geopandas`` and ``xlrd`` are loaded only when an import needs them; ``xlrd.colname`` is replaced by
  ``django_webix.utils.excel.column_letter``, which also works past two letters.
* Admin: the history list shows the change message of each entry, translated as in the Django admin.

Removed
~~~~~~~
* Sender: removed the ``telegram`` send method, the webhook view and its URL, the ``telegram_manage`` command
  and the ``python-telegram-bot`` dependency. The ``get_telegram``, ``get_telegram_related`` and
  ``get_telegram_fieldpath`` hooks of ``DjangoWebixSender`` are gone. Migration ``0009_remove_telegram`` drops
  the ``TelegramPersistence`` table and the ``telegram`` column of ``Customer`` and ``ExternalSubject``.
* Filters: ``DjangoBaseSqlFilter`` and its ``sql`` request parameter are removed. It put a SQL fragment sent by the
  client into the query; use the filters of the list or of ``contrib.filter``.
* Filters: the ``NullBooleanField`` operators, as the field no longer exists in Django 6.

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
  jQuery 4 sent them through a ``<script>`` tag, so the POST of forms, actions and ``load_js`` became a GET.
* Date range filters no longer include the day after the end: when the end is moved to the next midnight the
  lookup is ``__lt``, not ``__lte``.
* The state of a list is saved once per scroll, sort or resize: every page of data attached its handlers again,
  so after N pages each scroll saved the state N times.
* The filter of the objects that block an operation finds ``#`` and ``{`` again: the description is the real
  text and the column escapes it.
* ``load_js`` and the cell edit of the lists tell what went wrong instead of "Server error" for every failure:
  page or object not found (404), invalid request (400, with the ``message`` of a JSON answer or a plain text
  answer, escaped), permission denied (403, now also on json requests), server error (500) and server not
  reachable (no connection, shown after a moment and never on a page that is leaving: Firefox cuts the requests in
  progress as soon as the navigation starts, while the old page is still shown). New functions
  ``webix_ajax_error_message`` and ``webix_ajax_error_alert`` in ``ajax.js``.
* A cell edit (``?update``) without a pk, or with one that is not valid for the model, answers 400 with
  ``{"status": false, "message": ...}`` instead of failing with a 500.
* jQuery 4: ``query-builder.standalone.min.js`` and ``jquery.qtip.min.js`` no longer call ``$.isArray``,
  ``$.isFunction``, ``$.parseJSON``, ``$.trim`` and ``$.type``, removed from jQuery 4. The ``.min`` of QueryBuilder
  gets the same changes as its ``.js``; qTip gets local helpers and keeps working with jQuery 3.
* The messages of the pages (errors of a form, notices) open at the bottom right, above the toolbar with the save
  buttons: at the top right they covered the reload button of the title bar and the tabs under it.
* The badge of an inline tab counts the rows with data: a form sent back with its errors showed 0 on a creation with
  rows filled. New method ``get_rows_count()`` of the inline formsets.
* The label of a file or image field starts where the labels of the other fields start, not 3px to the right.
* A management form missing or tampered with in a POST is an error of its inline (``non_form_errors()``), as in
  Django, and the page comes back with it: ``management_form`` of the Webix formsets raised ``ValidationError``,
  so the request failed with a 500.
* ``WebixGenericStackedInlineFormSet`` and ``WebixGenericTabularInlineFormSet`` without ``form_class`` build their
  rows on ``WebixModelForm``: they failed with "metaclass conflict".
* An expired session on a ``webix.ajax`` or jQuery call (not asking for a script) answers 401 with the login url, and
  also 403 and 404 when the session cookie is still sent; the page shows the login notice once instead of an error.
* Inlines: the rows marked for deletion stay marked when the page is drawn again after a server error.
* Lists: the refresh of the footer columns waits until a hidden datatable is shown, so the list no longer scrolls
  before its column nodes exist.
* Forms: a callable initial value (for example a model field default) is resolved before it is drawn; the values of
  a form sent back with errors are shown as sent for dates, numbers and invalid JSON; a plain dict as form data keeps
  the list values of a multiple field.
* Forms: a field with three states keeps its configuration when the form is built again; the ``multiple`` attribute
  of its widget is read as a boolean.
* Delete view: the deletion goes through ``form_valid`` as in Django 4 and later, refused when related records stop
  it; a view that redefines ``delete()`` keeps working.
* Admin: ``get_choices_filters`` honours ``empty``; a delete or update of an object outside the queryset keeps its
  404 when the admin has no list to go back to; the password change done page uses ``password_change_done_template``.
* Filter: the visibility of a saved filter is read from the group of the user, not always from ``Admin``.
* Sender: a scheduled message that cannot be delivered stays scheduled and the task reports why; the read required
  check compares ``<method>.<function>`` as stored in ``MessageSent.send_method``; the admin of ``Customer`` and
  ``ExternalSubject`` registers when they are in ``recipients``; a send method without configuration (``storage``)
  has no cost instead of failing; the related contacts of the recipients are not visited again in a cycle.
* Commands manager: the options of a command are not appended with a blank at every request; the options every
  Django command has are never shown; a ``CommandError`` is shown in the output of the execution instead of failing
  the task.
* Delete: ``NestedObjectsWithLimit`` applies ``only_models`` and ``exclude_models`` correctly.

Security
~~~~~~~~
* The permissions of the inlines are applied on the server, not only in the page: a POST built by hand could delete
  a row without ``has_delete_permission()``, create rows without ``has_add_permission()`` (or fail with a 500 on
  read only rows) and save rows without ``has_change_permission()`` again or clear their files. Now, on the rows
  and on the nested rows, without add only the saved rows are built, without change the saved rows are not written,
  without delete a saved row is not deleted (a new row marked for deletion is still dropped). New
  ``InlinePermissionsFormSetMixin`` of the Webix formsets, generic ones included.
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
  warnings, menu labels, ``help_text``, column templates) is unchanged.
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
  ``floateditor`` escape the value. The columns of datatables and treetables are escaped also with Webix 10. A
  project whose columns return HTML without declaring it can set ``WEBIX_ESCAPE_DATATABLES = False``.
* Lookups: the filters, sorts, autocomplete and the values of the filter builder only reach the fields and
  relations the list declares or the filter builder offers; the password, the models and fields of
  ``WEBIX_PROTECTED_LOOKUPS`` and the generic foreign keys are refused with a 400. Before, a user of a list could
  rebuild a related field it never saw, such as ``user__password__startswith``. Autocomplete never lists tokens
  and sessions, and ``to_field`` returns only concrete fields. The filter builder views need an active, logged in
  user and answer 404 for a model that does not exist. A list that must let more paths through declares
  ``lookup_paths`` (``list_lookup_paths`` in ``ModelWebixAdmin``) or overrides ``lookup_allowed``.
* Commands manager: a command is executed only if it is in ``COMMANDS_MANAGER_ENABLED``, with the options it
  declares, and its options are read only by who can change executions.
* Sender: the recipients sent by the client are limited to the ones the user finds in the recipient list
  (``get_filters_viewers``); the ids of a recipient are required to be a list. Other payloads answer 400.
* Validator: a zipped shapefile extracts only its own files (``shp``, ``dbf``, ``prj``, ``shx``, ``cpg``), under the
  size limit of ``WEBIX_VALIDATOR_ZIP_MAX_SIZE``, and a damaged zip is a validation error. Names inside the zip can
  no longer write outside the temporary folder.
* Admin: the password change view of ``contrib.admin`` follows ``has_view_permission`` and ``has_change_permission``
  of the admin.

[26.10.2] 2026-10-28
++++++++++++++++++++

Fixed
~~~~~
* Lists: the saved state of a list is rebuilt on the current columns and their order: only the hidden columns and
  the widths come from the saved state, by column id, so a state saved with other columns no longer breaks spans or
  the header menu.
* Filters: restoring the selection no longer fails on an applied filter that is not in the list (other model, or no
  longer visible).
* Middleware: an expired session on a ``webix.ajax`` call answers 401 with the login url, so the page shows the
  login notice instead of an error.
* Pages: when Webix or jQuery fail to load (unstable connection, proxy page) the page stops and offers a reload
  button instead of breaking on every script after it.

[26.10.1] 2026-10-22
++++++++++++++++++++

Fixed
~~~~~
* Actions: the callbacks of an action no longer fail when the user closed its window while it was running.
* Lists: a saved state with columns that no longer exist, or with new ones, is aligned to the datatable before
  ``setState``; the row hover is skipped when the list was destroyed before the frame; "select all" of a checksuggest
  with an empty list no longer throws (Webix 11.4.1 bug).
* Forms: a list stored as one value of a multiple field is unpacked into its values; ``get_fieldsets()`` redefined
  without arguments by a project keeps working; the validation rules of a form that is already gone are skipped.
* ``$.xhrPoolAbortAll`` aborts every pending request, not every other one.
* Commands manager: an execution with an empty required parameter is refused at save, with the names of the missing
  parameters, instead of failing in the worker; the fields of required parameters are marked as required.
* Validator: falsy values returned by the save of a form are kept in the output buffer of the import.

[26.10.0] 2026-10-15
++++++++++++++++++++

Added
~~~~~
* Lists: ``column_delete_hidden_field`` (view and ``ModelWebixAdmin``) names a row field that hides the delete
  command of the rows where it is true; the field must be among the columns of the list.
* Lists: ``update_row_after_edit = True`` makes the server return the whole row after an inline edit, so computed
  columns follow the change (``get_row_datatable()``). ``get_update_model()`` and ``get_update_queryset()`` let a
  list declare the model and the rows that a cell edit writes on.
* Lists: the actions of the toolbar that do not fit on one line go on two balanced lines.
* Forms: ``label_button_save_continue`` (``label_button_save_continue_create`` and ``..._update`` in
  ``ModelWebixAdmin``, ``get_label_button_save_continue()`` in the views) sets the text of the "Save and continue"
  button.
* Inlines: tabular rows can be reordered by dragging (``sortable_field``, the field that keeps the position), move
  fields into a panel that opens under the row (``panel_fields``) and show a page of rows at a time
  (``rows_per_page``); the page scrolls to the first invalid row when a save is refused.
* Forms: ``WebixColorInput`` widget (Webix colour picker), the ``webix_element`` attribute of any widget to choose its
  Webix view, and ``collapsible_group()`` (``django_webix.forms.layout``) for a titled group of fields that opens and
  closes.
* Admin: the ``set_admin_menu`` command reads the function that customizes the menu from
  ``DJANGO_WEBIX_ADMIN_MENU_FUNCTION`` (dotted path), falling back to ``prjcore.settings.custom_dwadmin_menu``; a
  wrong path is an error and leaves the menu untouched.
* Sender: the Skebby tasks are registered in the celery worker together with the tasks of the sender.

Changed
~~~~~~~
* Lists, incompatible: a column filter, a locked filter or a sort sent by the client is refused with a 400 when it
  walks a path the list does not declare. The paths are the primary key, the columns of the list and
  ``lookup_paths`` (``list_lookup_paths`` in ``ModelWebixAdmin``); ``lookup_allowed()`` can widen or narrow a single
  list. The advanced filters of ``contrib.filter`` are limited to the fields the filter builder offers, and a saved
  filter is checked as well. A list that filters or sorts on a path that is not among its columns must declare it.
* Extra fields: the values of the extra fields appear in a form only where an extra field is defined for the model.
* Forms: the value already saved on a relation stays valid, and is shown, even when it falls outside the queryset of
  its field (``limit_choices_to``, tenant or group filters). The saved values are checked with one query per field
  for the rows of a formset.
* Forms: a read only field with choices shows the label of the value, not the stored code.

Fixed
~~~~~
* Forms: the errors sent by the server also highlight the fields of the form tabs; the validation moves to the tab of
  the first invalid field and opens the collapsed inline item; a disabled field of the form also disables its Webix
  element; the trash of a new inline row no longer turns on its validation rules; validation messages name the field
  also for tabular inlines.
* Filters: the date range filter keeps a lone end date as "until" that date, no longer recurses when the header is
  drawn again and shows a half range with the inclusive operators.
* Lists: the row checkbox stays checked when the click lands on the input; the row hover compares row ids, so held
  clicks are not lost; the delete icon of the lists picks the separator from the delete address.
* Delete: the return after a delete keeps ``full_state``, so reloading the page no longer reopens the confirmation.
* Autocomplete: ``to_field`` and the query string no longer read the password field.

[26.9.0] 2026-09-02
+++++++++++++++++++

Changed
~~~~~~~
* Sender: the Skebby status check (``check_state_history``) reads the pending recipients once per credentials group
  and no longer runs an ``UPDATE`` for every SMS of the history, so it is much faster on large histories.

Fixed
~~~~~
* Forms: a multiple field (``ModelMultipleChoiceField``, ``MultipleChoiceField``) keeps every value when the key is
  repeated in the request (plain multiple selects, API and mobile clients); before, only the last one was kept.
  The comma separated value sent by Webix is read as before.
* Forms: a combo whose value is outside the queryset of its field is reported as an error of the field on a bound
  form, instead of breaking the render.
* Forms: a read only ``ManyToManyField`` shows the related records, not ``app.Model.field_name``.

[26.8.1] 2026-08-19
+++++++++++++++++++

Changed
~~~~~~~
* Admin: the menu of ``AdminWebixSite`` is built with a fixed number of queries instead of several per entry (about
  170 on a menu of 60 entries). ``get_tree()`` now takes ``nodes``, ``available_ids``, ``language`` and an optional
  ``children_map`` (new ``menu_children_map()``); ``get_label()`` of a menu entry reads the translations from the
  prefetched relation. A project that overrides ``get_tree()`` or calls it with the old argument names must follow
  the new signature.

Fixed
~~~~~
* Forms: a combo whose initial value is outside the queryset of its field raises a ``ValueError`` that names field,
  value and model; before, Django silenced the ``DoesNotExist`` and the field disappeared from the page.
* Forms: errors raised by the ``clean()`` of an inline formset (``non_form_errors()``) are shown in the page.
* Ajax: no error alert when a request is cancelled by the browser (status 0).
* Webix: ``webix.storage.local.clear()`` no longer throws when the browser blocks the local storage, which left the
  login page blank.
* Commands manager and templates: ``replaceAll`` is replaced by ``split``/``join`` for older browsers.

[26.8.0] 2026-08-06
+++++++++++++++++++

Fixed
~~~~~
* Lists: ``get_choices_filters`` no longer queries the database for fields flagged ``queryset_exclude``.
* Sender: the attachments of the message to read and of the list of messages open at the address given by the storage
  of the file (``get_short_url`` or ``file.url``) instead of a path composed with ``MEDIA_URL``, so they work with
  remote storages.
* Inlines: the parent foreign key appended by Django to ``Meta.fields`` no longer leaks into the form class that
  declares it, which raised ``Unknown field(s) ... specified`` on concurrent requests.

[26.7.1] 2026-07-29
+++++++++++++++++++

Added
~~~~~
* Lists: ``get_column_filter_types()`` of ``WebixListView`` and the ``webixQsetsFromColumns(columns, values)``
  function (``include/utils/filters.js``) build the filter payload from the column definitions and the stored
  values, for a page that needs filtered data before the list is drawn (for example a chart).

Fixed
~~~~~
* Lists: an action that does not exist or is not available to the user answers 403 (``PermissionDenied``), as does a
  missing ``allowed_permissions``; before, the first one failed with a 500 and the second answered 404.
* Lists: the advanced filter popup is no longer stored as the state of the page, so a reload shows the list again.

[26.7.0] 2026-07-23
+++++++++++++++++++

Added
~~~~~
* Sender: scheduled send. With ``django_celery_beat`` installed, the send form has a "Schedule send" date and time;
  the message is stored with the new status ``scheduled`` (fields ``scheduled_at`` and ``scheduled_data``, migration
  ``0008``) and sent at that time by a one-off periodic task (``django_webix.contrib.sender.tasks``). Recipients are
  resolved when the message is delivered. Without ``django_celery_beat`` the field is not shown and a scheduled
  request answers 501.
* Sender: ``WEBIX_SENDER["extra"]`` accepts ``"function"``, dotted path of a function ``(request)`` returning a dict
  that is merged over the ``"session"`` keys. The context is stored in ``MessageSent.extra`` when the message is
  created.
* Sender: the Skebby command ``skebby_manage check-state`` accepts ``--days N`` to check only the messages of the last
  N days.

Changed
~~~~~~~
* Sender, incompatible: a callable configuration of a send method (dotted path in ``WEBIX_SENDER``) is called as
  ``function(user=..., context=...)``, no longer ``function(request)``, so it works in celery tasks and commands.
  ``get_config_from_settings(method, user=None, context=None)`` and ``user.get_cost(send_method, context=None)``
  change in the same way: a project with a callable configuration or its own ``get_cost`` must adapt them.
* Sender: the Skebby status check groups the messages by the credentials resolved for their user and context, so each
  subaccount is queried with its own credentials, and an error of one account no longer blocks the others (the
  result lists them in ``errors``).

[26.6.4] 2026-06-30
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[26.6.3] 2026-06-30
+++++++++++++++++++

Added
~~~~~
* Test suite of the package in pytest (about 1,200 tests, with coverage and Sonar configuration); ``pip install
  django-webix[dev]`` installs what it needs.

Changed
~~~~~~~
* Internal changes to tests, CI and the ``dev`` extra (``psycopg[binary]`` replaces ``psycopg2``).

Fixed
~~~~~
* Forms: the id of the image modal is a ``uuid4`` instead of a random integer, which could collide.
* Forms: a datetime or file field whose model default is a string no longer raises ``AttributeError``.
* Lists: the page master checkbox and the page of the list no longer fail on a datatable without a pager.

[26.6.2] 2026-06-15
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[26.6.1] 2026-06-10
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[26.6.0] 2026-06-10
+++++++++++++++++++

Changed
~~~~~~~
* Dependencies: ``requests`` is pinned at 2.34.2.
* Lists: the checkbox of the header selects only the rows of the current page. Webix's own one also ticked the rows of
  the pages already visited that are no longer on screen.

Fixed
~~~~~
* Sender: an email with an HTML body is sent as a ``text/plain`` message with the HTML as alternative, instead of
  HTML only; a plain text body is sent as plain text.
* Sender: attachments without a file no longer call the storage ``exists()``; a Skebby history entry without
  ``order_id`` is skipped.
* Forms: on create, ``ManyToManyField`` fields are preselected from ``SEND_INITIAL_DATA`` (a JSON list or a comma
  separated string).
* Inlines: rows marked for deletion or invalid no longer raise ``ValueError`` while the files of the inlines are
  cleared, which failed the whole request.
* Lists and pages: ``goToWebgisPk`` waits (up to 5 s) for the map to be ready; ``apply_filters``,
  ``get_filters_qsets`` and the closing of windows no longer throw when a view is already destroyed.
* Navigation: the pending requests are aborted on back and forward, so their callbacks do not run on replaced
  widgets.

[26.5.0] 2026-05-06
+++++++++++++++++++

Added
~~~~~
* Middleware ``django_webix.middleware.WebixAjaxLoginRedirectMiddleware``: an XHR request redirected to
  ``LOGIN_URL`` (session expired, any authentication backend) now gets a JavaScript response that shows a modal and
  redirects the browser, instead of a script error. Add it to ``MIDDLEWARE`` to enable it.

Fixed
~~~~~
* Browser history: ``popstate`` ignores entries without a state, and each ``load_js`` call stores its URL and tab in
  the history entry without duplicating it; ``load_js`` ignores empty links.
* List and autocomplete: no JavaScript error when the datatable, the pager or the field is gone before an asynchronous
  callback runs.
* Sender: carriage returns are removed from SMS bodies sent through Skebby.

[26.4.0] 2026-04-15
+++++++++++++++++++

Fixed
~~~~~
* Sender: ``dwsender.0007_messageattachment_uuid`` also assigns a distinct ``uuid`` to the attachments that already
  exist; without it all of them would share one value. Anyone who applied the earlier version of the migration
  must set unique values by hand.
* Sender: the SMS counter uses 153 characters per part for messages longer than 160 characters.
* Forms: ``PasswordFieldsMixin`` creates ``password1`` and ``password2`` in ``__init__``, so they are no longer
  class-level fields shared between forms.
* Forms: the suggest popup of select, multicombo and combo fields has a unique id, so cloned inline rows no longer
  share it.

[26.3.2] 2026-03-31
+++++++++++++++++++

Added
~~~~~
* Sender: attachments have a ``uuid`` (migration ``dwsender.0007_messageattachment_uuid``; existing attachments get
  one). Email and SMS messages now link to ``MessageAttachment.get_short_url()``, served by the new
  ``DownloadAttachment`` view at ``dl/<uuid>``, which redirects to the file in its storage. To enable it, add
  ``path("s/", include("django_webix.contrib.sender.urls_shorts"))`` to the project URLs, and run ``migrate``.
  A custom attachment model must provide ``uuid``, ``get_short_url()`` and ``get_lenght_short_url()``.
* Sender window: the character counter includes the length of the attachment links and, for SMS, shows the number of
  messages.

[26.3.1] 2026-03-18
+++++++++++++++++++

Added
~~~~~
* Forms: ``three_state_booleans`` option (``True`` or a list of field names) renders boolean model fields as a radio
  group with Yes, No and, for nullable fields, Unknown, instead of a checkbox. Required fields must be answered, the
  labels of the model ``choices`` are used when present, and the values are converted back to ``True``, ``False`` or
  ``None`` before model validation. Off by default.
* Admin: ``list_select_related`` and ``list_prefetch_related`` on ``ModelWebixAdmin`` are applied to the list
  queryset.
* Type hints on the public API of views, forms, admin, filters, sender and template tags.

Changed
~~~~~~~
* JavaScript: ``django_webix/include/utils.js`` is split into modular includes under
  ``django_webix/include/utils/`` (``ajax.js``, ``autocomplete.js``, ``csrf.js``, ``filters.js``, ``html.js``,
  ``locale.js``, ``modal.js``, ``templates.js``, ``webix_extensions.js``). Projects that override ``utils.js`` or
  include its parts must be checked.
* Performance: the form validation script is cached for 24 hours per language and Webix version with the template
  ``cache`` tag, so the configured Django cache is used. Queries of the admin lists, extra fields, filters and
  sender lists were reduced.

Fixed
~~~~~
* No more ``NameError`` at runtime for names imported only under ``TYPE_CHECKING``.
* The "unsupported browser" page escapes the browser family name.
* Forms: the delete checkbox of inline rows is recognised when its value is ``true``.
* Translations completed for all languages.

[26.3.0] 2026-03-02
+++++++++++++++++++

Added
~~~~~
* Documentation: rewritten and extended reference and usage pages for the admin, auth, commands manager, filter,
  sender and validator apps, and for views, forms, actions, URLs and configuration.

Fixed
~~~~~
* Advanced filters: the model of the list is taken from the app label and model name of the request, so models whose
  name contains an underscore work.
* Create and update views pass ``has_add_permission``, ``has_change_permission`` and ``has_delete_permission`` to the
  forms, so the forms see the permissions of the view.
* Sender: attachments of the messages list are downloaded from their storage URL, so files kept on remote storages
  (for example S3) can be opened, and the downloaded file keeps its extension.

[26.1.0] 2026-02-02
+++++++++++++++++++

Fixed
~~~~~
* List: ``select_related`` optimisation uses the real field name when the list shows the ``<fk>_id`` column.
* Forms: after choosing a file in a ``FileField`` the download and delete buttons show the new file name and
  the download of the previous file is blocked.
* Forms: ``FileField`` inside a tabular inline keeps its layout.

[25.12.0] 2025-12-17
++++++++++++++++++++

Added
~~~~~
* Admin: ``ModelWebixAdmin.get_list_display_extra_fields()`` returns the extra fields columns, so they can be
  overridden or reused apart from ``get_list_display()``.
* Admin: when ``WEBIX_HISTORY_ENABLE`` is set, create, update, delete and list views that raise ``Http404`` (for
  example an object deleted in the meantime and opened from the browser history) redirect to the list instead.
* Validator: a filter value of the importer can be a dict with ``regex`` (rows whose column matches the regular
  expression are kept) or ``plain`` (literal value), and the file check is available as
  ``check_mime_ext(check_mimetype=True)``.

Changed
~~~~~~~
* Packaging: the project is built from ``pyproject.toml``; ``setup.py``, ``setup.cfg`` and ``requirements_dev.txt``
  are removed, and the extras ``kora``, ``addones``, ``admin``, ``auth``, ``commands_manager``, ``filter``, ``sender``
  and ``validator`` are no longer defined. Install the dependencies you need explicitly.
* Compatibility: Python 3.12 or later and Django 5.2 (``>=5.2,<6.0``) are required. Runtime dependencies are pinned
  to exact versions (for example ``django-extra-views==0.16.0``, ``pandas==2.3.3``, ``numpy==2.2.6``), which can
  conflict with other packages in the same environment.
* Telegram: the dependency is now ``python-telegram-bot==22.5``. The Telegram send method of the sender still uses
  the 13.x API and is marked deprecated and not working; the Telegram libraries are imported only when the webhook
  is used.
* Browser history: opening a page with ``load_js`` now adds a history entry (``pushState``) and the back button
  loads the page stored in the ``state`` parameter. The main page receives the ``state`` context variable in place of
  ``history_url``, and ``?`` parameters of the stored URL are handled. The ``set_history_url`` list hook is disabled.
* Admin base template no longer defines the ``ForceScriptNameUrl`` JavaScript variable: define it in your own
  ``base_site.html`` if you use it.
* Sender: user-visible status messages are translatable and in English.

[25.10.0] 2025-10-07
++++++++++++++++++++

Added
~~~~~
* Sender: ``django_webix.contrib.sender.utils.get_messages_limit_user(queryset, request, only_list_enable=False)``
  restricts a message queryset to the messages whose recipients the user can see; the messages list and the
  "read required" check now share it.

Fixed
~~~~~
* Extra fields: ``Model.full_clean()`` no longer fails on models with extra fields, whose virtual columns are skipped
  in validation.

[25.9.2] 2025-09-29
+++++++++++++++++++

Fixed
~~~~~
* Admin: a ``get_choices_filters`` defined on the ``ModelWebixAdmin`` is called with the ``empty`` argument that the
  list view now passes.

[25.9.1] 2025-09-19
+++++++++++++++++++

Fixed
~~~~~
* Inline formsets: the ``style`` of stacked and tabular inline forms is applied to the form class when it is built by
  ``get_form_class()``; subclasses can set ``form_class_name`` and ``style``.

[25.9.0] 2025-09-18
+++++++++++++++++++

Added
~~~~~
* Extra fields: ``WEBIX_EXTRA_FIELDS_ENABLE_CACHE`` setting. When true, the definition of the extra fields and of
  their choices is kept in the Django cache (``django_webix_extra_fields``) and refreshed when a ``ModelField`` or
  ``ModelFieldChoice`` is saved or deleted, so lists and forms no longer query it on every request. Off by default.
* List: the footer is loaded with a separate request (``only_footer``) after the first page, so the first page is
  shown faster. ``WebixListView.get_queryset()`` accepts ``apply_translations`` and ``**kwargs``.
* List: the choices of the column filters are computed only for the fields that need them, and
  ``WebixListView.get_method_choices_filters(field_name)`` allows returning ``"set"`` to build them in Python.
  ``enable_json_choices_loading`` (default ``False``) is a hook for clients that load them separately.
* Admin: ``get_footer`` defined on the ``ModelWebixAdmin`` is used by the list view, and ``AdminWebixSite`` has
  ``get_site_title()``, ``get_site_header()`` and ``get_index_title()`` taking the request, so titles can depend on the
  user.
* Inlines: ``get_form_class()`` and ``get_formset_class()`` hooks, and the queryset of the formset can be overridden
  with the view ``get_queryset()``.
* Sender: the messages list shows the status of each message and also lists messages that were not sent.
* Docstrings and documentation of the admin, views, actions and mixins.

Changed
~~~~~~~
* ``sorl-thumbnail`` is now optional: without it image fields show the file URL instead of a thumbnail.
* Inline formsets: ``formset_kwargs``, ``factory_kwargs``, ``form_kwargs`` and ``initial`` default to ``None`` and are
  created per instance instead of being shared class attributes.

Fixed
~~~~~
* Sender: the email send method reads the ``backend_arguments`` key of the configuration; the previous release
  read the misspelled ``backend_argumens``, which must be renamed by anyone who used it.
* Sender: recipients without an address no longer fail when saved.
* Forms: the primary key shown in an inline form is a read-only text field.
* Forms: choices of model fields with ``choices`` are used directly in select widgets.

[25.8.0] 2025-08-18
+++++++++++++++++++

Fixed
~~~~~
* Form and list toolbars: the tooltip of disabled buttons shows the reason without breaking the JavaScript when the
  text contains quotes.

[25.7.3] 2025-07-29
+++++++++++++++++++

Fixed
~~~~~
* ``WebixTemplateView`` responds with ``text/html`` again instead of ``application/javascript``.

[25.7.2] 2025-07-16
+++++++++++++++++++

Fixed
~~~~~
* Views that render JavaScript templates respond with the ``application/javascript`` content type.

[25.7.1] 2025-07-14
+++++++++++++++++++

Fixed
~~~~~
* Filters: boolean values of advanced filters are converted correctly.

[25.7.0] 2025-07-11
+++++++++++++++++++

Changed
~~~~~~~
* The logged-out page no longer loads the cookie banner, fonts and jQuery plugin from third-party hosts.

Fixed
~~~~~
* ``set_autocomplete()`` accepts a ``no_reload`` argument to set the options without reloading the list.
* List: no JavaScript error when the datatable custom UI function is not defined.
* Filters: boolean values coming as booleans (not strings) are handled.

[25.6.1] 2025-06-20
+++++++++++++++++++

Added
~~~~~
* Sender: list of grouped messages (``dwsender.groupedmessages_list``), one row per message with the number of
  recipients and the attachments, and a bulk delete action for sent messages. Messages sent with an external send
  method (email, Skebby, Telegram) cannot be deleted.
* Admin: ``ModelWebixAdmin.enable_column_webgis`` (default ``True``) is passed to the list view, and an
  ``inlines_save(view, inlines)`` method defined on the admin is used by the create and update views.
* Filter: advanced filters can be copied from the filters list, and the ``overlap`` lookup is available for array
  fields.

Changed
~~~~~~~
* Create view: with ``pk_copy`` in the request, the initial values come from the copied instance and take precedence
  over ``send_initial_data``.

Fixed
~~~~~
* Filters: boolean, ``isnull``, ``exact_in`` and ``overlap`` values sent as strings are converted to the right type
  before building the query; ``ArrayField`` is detected from ``django.contrib.postgres`` without importing
  ``psycopg2``.
* Advanced filter: fields with choices show the label of each choice.
* ``WebixFilter``: the ``(model, title)`` unique constraint is not enforced.

[25.6.0] 2025-06-17
+++++++++++++++++++

Fixed
~~~~~
* Forms: an invalid JSON initial value no longer raises an error.

[25.5.0] 2025-05-28
+++++++++++++++++++

Changed
~~~~~~~
* Filter: ``WebixFilterManager.get_filter()`` accepts ``relations_limit``.

Fixed
~~~~~
* Sender: messages that must be read do not ask to open attachments that have no file, and hide the attachments list
  when there are none.
* List: the optimized count is not used when the primary key field is not a model field (for example annotated).

[25.4.1] 2025-04-28
+++++++++++++++++++

Added
~~~~~
* Admin and forms: ``qxs_layers`` defined on a ``ModelWebixAdmin`` is passed to the create and update views and to
  the forms.
* Sender: the columns of the recipients list are sortable and sized on content.

Changed
~~~~~~~
* Form error popup stays on screen for 10 seconds.

Fixed
~~~~~
* Extra fields: no database access in ``ready()`` and no extra annotations while running ``makemigrations`` or
  ``migrate``. Migration ``dwextra_fields`` now adds the two indexes instead of renaming them, so it applies on
  databases created without them.
* Forms: the multiselect date picker no longer forces the ``%d/%m/%Y`` format.
* Forms: the initial value of an array date field.

[25.4.0] 2025-04-14
+++++++++++++++++++

Added
~~~~~
* Sender: ``django_webix.contrib.sender.utils.user_can_send(user)`` centralises the check of who can send. A user can
  define ``webix_sender_can_send`` (attribute or method) to decide on its own; otherwise ``groups_can_send`` applies.

Changed
~~~~~~~
* Sender: the access check of the sender views and of the ``user_can_send`` template tag now goes through
  ``user_can_send``.

Fixed
~~~~~
* List: delete check loads correctly when GET parameters are inserted before the delete URL.

[25.3.1] 2025-03-21
+++++++++++++++++++

Added
~~~~~
* Validator: ``MultipleChoiceSplitField`` and ``ModelMultipleChoiceSplitField``, multiple choice fields that accept a
  string of values joined by a separator (default ``,``).
* Delete: a user without delete permission is told why when clicking the delete column of a list and can choose to
  continue; ``?json=true`` on the delete view returns ``has_delete_permission`` and ``info_no_delete_permission``.
  The delete page itself also shows the reason.

Fixed
~~~~~
* Admin and list: extra fields with choices are shown with their label (not the stored key) and are editable with a
  select in the list.
* List: returns an empty page instead of an error when the queryset raises ``EmptyResultSet``.
* List: delete loads correctly when the list URL already has GET parameters.

[25.3.0] 2025-03-05
+++++++++++++++++++

Added
~~~~~
* Sender: the list of sent messages shows the recipient and can be filtered by several send methods at once.
* Sender: new-line characters of the message text are shown as line breaks in the list.
* List: ``template_replace_newline`` and ``template_carriagereturn`` JavaScript column templates.

Fixed
~~~~~
* List: the total count no longer fails for querysets built with ``UNION`` and skips empty ``select_related`` and
  ``annotate`` calls.
* Forms: the template of an uploaded file is rendered as a ``template`` view.

[25.2.1] 2025-02-21
+++++++++++++++++++

Changed
~~~~~~~
* Sender: send functions and ``recipients_clean`` functions of every send method now receive the current ``request``
  as an extra last argument: ``send(recipients, subject, body, message_sent, request=None)`` and
  ``recipients_clean(recipients_instance, recipients, request=None)``. Custom send methods must accept it.
* Sender: the ``config`` of a send method in ``WEBIX_SENDER["send_methods"]`` can now also be a dotted path to a
  function ``(request)`` returning the configuration, so it can depend on the user. The email method uses the
  configured ``backend``, ``fail_silently`` and ``backend_argumens`` to open the connection. The Skebby configuration
  must now contain ``cost`` as well.
* ``get_fieldsets()`` of the forms shipped by the contrib apps (admin, commands manager, extra fields, filter) now
  takes ``**kwargs`` instead of ``fs=None``. Overrides that call it with ``fs`` must be adapted.

Removed
~~~~~~~
* ``django_webix.contrib.sender.utils.my_import``: use ``django.utils.module_loading.import_string``.

Fixed
~~~~~
* Advanced filter query builder: date and time pickers work with string values.
* Forms: initial value of ``ArrayField`` and of datetime fields that are already strings.
* Forms: "select all" is now offered only in the suggest list of a ``multicombo``, not in ``richselect`` fields.
* List: the grid state is restored after the first load flag is set, so lists no longer load in the wrong order.
* Delete view: no error when ``request.user.is_anonymous`` is a method.

[25.2.0] 2025-02-05
+++++++++++++++++++

Added
~~~~~
* Filter: ``WebixFilter`` has a new ``temporary`` boolean field (migration ``dwfilter.0003_webixfilter_temporary``).
  Run ``migrate`` after upgrading.
* Sender: the list page accepts one or more ``active_filter_id`` GET parameters and preselects those saved filters in
  the recipients datatable.
* Inline formsets: ``accordion_collapsed`` option (``WebixInlineFormSet`` and ``WebixGenericInlineFormSet``) to render
  stacked inlines collapsed by default.

Fixed
~~~~~
* Forms: the initial value of ``DateField`` and ``DateTimeField`` is now parsed with ``DATE_INPUT_FORMATS`` and
  ``DATETIME_INPUT_FORMATS``, and an empty string is no longer treated as a value.
* Forms: a ``FileField`` with a file already uploaded keeps its download and delete buttons and shows the file name
  as tooltip.
* Forms: a required ``RadioSelect`` with a single option preselects it also when the choices are a generator.
* Inlines: the count badge on the inline tabs is aligned correctly.

[25.1.0] 2025-01-13
+++++++++++++++++++

Added
~~~~~
* Lists: "go to page" field and button next to the pager (JSON loading lists), hover and selected row styles.
* Image fields show the name of the chosen file right after it is added.

Changed
~~~~~~~
* Breaking: ``WEBIX_FONTAWESOME_CSS_URL`` and ``WEBIX_FONTAWESOME_VERSION`` are required in the settings (the
  ``webix_fontawesome_css_url`` and ``webix_fontawesome_version`` tags no longer have a default and raise
  ``AttributeError`` when they are missing).
* Breaking: the bundled Font Awesome Free 5.15.4 (``static/django_webix/fontawesome-free-5.15.4-web``) is no longer
  shipped. Point ``WEBIX_FONTAWESOME_CSS_URL`` to your own copy of Font Awesome.
* jQuery updated from 3.6.0 to 3.7.1. The file ``webix_jquery_querybuilder.js`` is renamed
  ``webix-jquery-querybuilder.js``; projects that reference it directly must use the new name.
* Sender: the popup of messages that must be read scrolls and sizes itself on the text.

Fixed
~~~~~
* Autocomplete: the filters of ``limit_choices_to`` with more than one value are sent correctly.
* The form error popup of list actions no longer fails when the server returns a list of plain strings.

[24.12.0] 2024-12-17
++++++++++++++++++++

Changed
~~~~~~~
* The whole code base is reformatted (Black); no change of behaviour.
* The URL check of ``WebixUrlUtilsMixin`` returns the URL pattern name instead of the reversed URL.

Fixed
~~~~~
* Badge of the inline tabs with Webix 11.

[24.11.0] 2024-11-27
++++++++++++++++++++

Added
~~~~~
* Admin: ``LogEntryAdmin`` registered by ``django_webix.contrib.admin``: read-only list of the Django ``LogEntry``
  (superusers only) with filters and a link to the logged object. ``AdminWebixSite.get_object_url`` returns the list
  or update URL of a content type.
* Forms: ``label_align`` and ``suggest_width`` can be set on the admin class and read through ``get_label_align()``
  and ``get_suggest_width()``.
* Update and create views: reload button in the toolbar (``enable_button_reload``, default ``True``;
  ``is_enable_button_reload(request)``).
* Lists: ``set_history_url()`` updates the browser address when ``WEBIX_HISTORY_ENABLE`` is on; new blocks
  ``history_url`` and ``toolbar_footer`` for templates, and ``type_actions`` replaces the block ``type`` of
  ``toolbar_list_actions.js``.
* ``extra_fields``: ``no_extra_fields()`` on the manager returns the queryset without the extra values.
* Packaging: ``kora`` extra with the pinned set of dependencies of the Kora platform.

Changed
~~~~~~~
* Filters: combo filters built from a ``suggest`` configuration get the ``filter_icontains`` filter.

Fixed
~~~~~
* Preview of images with multiple files opened more than once.
* Forms rendered without the user agent middleware no longer fail.
* Validator: date columns read as ``datetime64`` are converted to ``%Y-%m-%d`` correctly.

[24.10.0] 2024-10-03
++++++++++++++++++++

Added
~~~~~
* ``suggest_width`` on forms and on the admin (``int`` or ``None``): width of the popup of select and combo fields,
  independent from the width of the field.

Changed
~~~~~~~
* Select, combo and multiselect fields are built with a ``suggest`` configuration (``suggest`` and ``checksuggest``
  views with ``keyPressTimeout``) instead of ``options``. Code that reads or changes ``el["options"]`` of these
  fields must use ``el["suggest"]`` (the data is in ``el["suggest"]["body"]["data"]``).
* Admin: the URLs of the update and delete views take a string primary key (``<str:pk>``), so models with a
  non-integer primary key work.
* A checkbox with initial value ``"2"`` is checked.

Fixed
~~~~~
* Tabular inlines without a header no longer render an empty header.
* Django 4 compatibility of the admin forms.

[24.9.0] 2024-09-02
+++++++++++++++++++

Changed
~~~~~~~
* Admin: the third-party forms (login, two factor, password reset and the like) are turned into ``WebixForm`` or
  ``WebixModelForm`` by replacing only ``forms.Form`` or ``forms.ModelForm`` in their bases, so their mixins and the
  other base classes are kept.

Fixed
~~~~~
* Numbers with a minus sign are formatted with the ``minusPosition`` and ``minusSign`` of the Webix locale.

[24.8.1] 2024-08-26
+++++++++++++++++++

Changed
~~~~~~~
* Django 5.1 compatibility: ``localized_fields`` is the string ``"__all__"`` and the ``extra_fields`` indexes use
  ``Meta.indexes`` instead of the removed ``index_together``. Run ``migrate`` for ``dwextra_fields`` (migration
  ``0003`` only renames the two indexes).
* Lists: a 403 answer to a data request shows a "Permission denied" alert instead of an empty list.
* Sender: line breaks in e-mails and in the message popup are written as ``<br/>``.

Fixed
~~~~~
* Filters on hidden columns of a list are read from all the columns, hidden ones included.
* Filters on JSON fields of a model with a path through the JSON key.
* Error and warning popups of forms keep the paragraph spacing.

[24.8.0] 2024-08-12
+++++++++++++++++++

Fixed
~~~~~
* Admin: an empty ``list_display`` no longer raises an error.

[24.6.1] 2024-06-27
+++++++++++++++++++

Fixed
~~~~~
* Filters: the end of a date range on an annotated field (a date, not a datetime) is no longer shifted.
* Sender: a message with an empty Skebby recipient address no longer fails.

[24.6.0] 2024-06-12
+++++++++++++++++++

Added
~~~~~
* ``escapeHTML()`` and ``unescapeHTML()`` JavaScript helpers in ``django_webix/include/utils.js``.
* ``extra_fields``: validation of ``ModelField.field_name`` (it must begin with a letter and contain no spaces or
  special characters). Run ``migrate`` for ``dwextra_fields``.

Fixed
~~~~~
* Admin lists of models that are not ``ExtraFieldsModel`` no longer look for extra fields columns.
* ``extra_fields``: the values of a queryset only load the fields defined for its own model.

[24.5.1] 2024-05-23
+++++++++++++++++++

Changed
~~~~~~~
* List actions: the JSON response of the action is passed to ``<action>_callback_success(data)``.

[24.5.0] 2024-05-08
+++++++++++++++++++

Changed
~~~~~~~
* Packaging: the optional dependency ``numpy`` is pinned to ``==1.21.5``.

Fixed
~~~~~
* Admin lists that do not load data as JSON no longer add the choices ``options`` to the filter of a field.
* Copying an object with inlines skips inlines without a real foreign key (for example the extra fields values).

[24.4.4] 2024-04-30
+++++++++++++++++++

Changed
~~~~~~~
* Packaging: the optional dependency ``geopandas`` is limited to ``<=0.14.3`` (0.14.4 is broken).

[24.4.3] 2024-04-30
+++++++++++++++++++

Added
~~~~~
* Validator: ``AutoMultiGeometryField`` and the fields ``AutoPointField``, ``AutoMultiPointField``,
  ``AutoLineStringField``, ``AutoMultiLineStringField``, ``AutoPolygonField`` and ``AutoMultiPolygonField``.
  ``source_srid`` sets the SRID of the imported geometries and single geometries are promoted to the multi type of
  the field.

Changed
~~~~~~~
* Validator: ``AutoMultiPolygonField`` is now a subclass of ``AutoMultiGeometryField``. It no longer raises when the
  geometry has no SRID and ``source_srid`` is not given.

[24.4.2] 2024-04-17
+++++++++++++++++++

Changed
~~~~~~~
* The locked filter used by the map actions ("go to map" and "filter in map") is now sent as the uppercase parameter
  ``LOCKEDFILTER`` (WMS parameters must be uppercase). Clients that send ``locked`` must be updated.

Fixed
~~~~~
* Validator: the geometry column may be missing or empty in the imported file; an empty geometry is read as
  ``None`` instead of ``POLYGON EMPTY``.
* Validator: message of the column position error.

[24.4.1] 2024-04-08
+++++++++++++++++++

Changed
~~~~~~~
* Admin: logout is sent with POST (``webix_post``) instead of a GET redirect, as required by Django 5.

Fixed
~~~~~
* Timezone handling of the date filters on Python versions without ``zoneinfo`` (uses ``backports.zoneinfo``).

[24.3.3] 2024-03-21
+++++++++++++++++++

Fixed
~~~~~
* Filters: missing ``settings`` import in ``django_webix.utils.filters``.

[24.3.2] 2024-03-20
+++++++++++++++++++

Changed
~~~~~~~
* The list toolbar with the select-all buttons, the counter and the pager moved to the template
  ``django_webix/include/list_pager.js``, so a project can override it without copying ``list.js``.
* Commands manager: the last execution date is stored as a timezone aware value.

Fixed
~~~~~
* Lists that do not load their data as JSON no longer fail when the select-all buttons, the checkbox or the
  counter are not present.
* Date range filters on a datetime field compare the end date in the timezone of ``settings.TIME_ZONE``.
* ``load_js`` documentation improved.

[24.3.1] 2024-03-11
+++++++++++++++++++

Changed
~~~~~~~
* Translations updated.

[24.3.0] 2024-03-08
+++++++++++++++++++

Changed
~~~~~~~
* Labels (form fields, admin menu, sender status) are capitalized with ``capfirst`` on the stripped text instead of
  ``str.capitalize()``, so labels that already contain capital letters keep them.
* ``extra_fields``: the check of the table at start-up uses the connection introspection instead of a raw query on
  ``information_schema`` (it also works outside the ``public`` schema).

[24.2.3] 2024-02-27
+++++++++++++++++++

Added
~~~~~
* Extra fields values entered in the form are sent along with the save request (kept in the browser local storage
  until the form is saved).

Fixed
~~~~~
* List actions: a failed action with a form validation error (HTTP 400) shows the form errors; other errors are shown
  in a popup when ``is_errors_on_popup`` is on.
* List actions list is extended instead of replaced when the template is included more than once.
* Lists: the row height is adjusted after a column is resized when ``adjust_row_height`` is on.
* The pager no longer fails when the master checkbox of the header is missing.
* Editor definitions of the admin list columns no longer leave a stray comma.

[24.2.2] 2024-02-15
+++++++++++++++++++

Added
~~~~~
* Management command ``set_admin_menu`` to build the admin menu from ``custom_dwadmin_menu`` defined in
  ``prjcore.settings``, with the options ``--debug`` (print only) and ``--no_clean`` (keep the existing menus). It
  also creates the per-language labels.
* Create and update views: the response type of the save request is configurable with ``response_datatype``
  (default ``script``); with a non-script type the JSON response is passed to the success callback.

[24.2.1] 2024-02-07
+++++++++++++++++++

Added
~~~~~
* Admin menu: labels per language through the new model ``WebixAdminMenuLanguage`` (inline in the Django admin of the
  menu); the menu is rendered in the active language and falls back to ``label``. Run ``migrate`` for ``dwadmin``.

[24.1.1] 2024-01-23
+++++++++++++++++++

Changed
~~~~~~~
* File and image fields show "Change image", "Change file", "Change files" or "Change folder" instead of the upload
  label when a value is already present, and a tooltip with the file name.

Fixed
~~~~~
* ``labelVisibility`` now also hides the label of blocks made of ``cols`` and ``rows``, and of file and image fields
  inside tabular inlines.

[24.1.0] 2024-01-17
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[24.0.1] 2024-01-10
+++++++++++++++++++

Fixed
~~~~~
* Admin base template: the blocks ``dashborad_left`` and ``dashborad_menu`` are renamed ``dashboard_left`` and
  ``dashboard_menu`` (typo). Templates that override the old names must be renamed.

[24.0.0] 2024-01-03
+++++++++++++++++++

Added
~~~~~
* New contrib app ``django_webix.contrib.extra_fields`` (label ``dwextra_fields``): custom fields defined at run time
  (``ModelField``, ``ModelFieldChoice``, ``ModelFieldValue``) for models that inherit ``ExtraFieldsModel``. The values
  are edited in an inline of the admin form and the fields appear as extra (initially hidden) columns of the admin
  list. Add the app to ``INSTALLED_APPS`` and run ``migrate``.
* Generic inline formsets: ``django_webix.forms.formsets_generic`` with formsets for ``GenericForeignKey`` relations.
* List actions can be grouped in submenus: ``@action_config`` accepts ``group`` (an ``ActionsGroup`` from
  ``django_webix.views.generic.actions_groups``) and ``icon``. Export actions of ``flexport`` and the map actions of
  the layers are collected in their own groups.
* Layers can be restricted to an area: ``get_layers(area=...)`` accepts ``columns_list`` or ``actions_list``, and the
  list template receives ``layers_columns`` and ``layers_actions``.
* Admin login: button to show the password in clear text (``enable_eye_show_pass_login_admin``).
* Sender: Skebby messages are checked against the GSM 7-bit alphabet (with its extension table) instead of the
  previous limited ISO 8859-1 set.
* ``create_list_display`` of the admin accepts ``defaults`` to override the column width and the extra header.
* Inlines of a form receive ``parent_model``.

Changed
~~~~~~~
* List: multiple column sort is enabled and sent to the server as a list of ordering fields.
* List: the toolbar and the pager are redone. The select-all counter and buttons sit next to the pager, the pager is
  shown only when the rows exceed one page, and the master checkbox of the header is a Webix header content.
* List: ``actions_style`` ("buttons" or "select") and ``get_actions_style`` are removed. Actions are always a menu,
  grouped by ``group``, and ``actions_style = ...`` in your admin classes or views is now ignored.
* Placeholders of autocomplete fields read "Write and select" (or "Click and select") instead of "Click to select".
* Sender: messages are listed most recent first and the popup shows the errors returned by the provider.
* Admin: the user update and password views use the URL names of ``settings.AUTH_USER_MODEL`` instead of
  ``users.user``; a project with a custom user model no longer needs to define ``users.user`` routes.
* Admin: the last-active field is removed from the user form.

Fixed
~~~~~
* Lists of models without a model, mobile layouts, select and pager widths and ``select_related`` on lists.
* Field of type ``ForeignKey`` check when reading related models in the admin list.
* Boolean, date and datetime columns of the admin list also match subclasses of the Django field classes.

[23.10.1] 2023-10-31
++++++++++++++++++++

Added
~~~~~
* ``ModelWebixAdmin.get_adjust_row_height(view, request)`` is now forwarded to the list view of the admin, so it can be
  overridden on the admin class.

Changed
~~~~~~~
* Form warnings (``warnings_clean``): the popup shows the field label instead of the field name, and warnings with no
  field are shown as a plain bold message. ``WebixCreateUpdateMixin.prepare_warnings()`` builds the template data.
* The list of the saved advanced filters and the sender messages list use a richselect header filter and a minimum
  width on some columns instead of ``fillspace``.

Fixed
~~~~~
* The header filters of the advanced filters list no longer lose the focus.

[23.10.0] 2023-10-18
++++++++++++++++++++

Added
~~~~~
* Forms: support for ``phonenumber_field.formfields.PhoneNumberField`` (the value is written in E.164 format). The
  package is optional.
* Mobile: ``ModelWebixAdmin.is_actions_flexport_enable()`` returns no export actions on mobile browsers; lists and
  toolbars use a cleaner layout and the pager is moved to the middle toolbar on mobile.
* Admin: the password change of a user (admin side) has its own template with show/hide buttons on both password
  fields; the user password change form no longer renders the inlines of the admin.
* Templates: blocks ``init_custom_scroll`` in the base site template and ``trigger`` and ``rules`` in the stacked and
  tabular inline templates, to customize them without copying the whole file.

Changed
~~~~~~~
* Validator: the error messages of ``django_webix.contrib.validator`` are lazily translated (``gettext_lazy``).
* Translations updated.

[23.9.3] 2023-09-26
+++++++++++++++++++

Added
~~~~~
* Editable lists: a ``403`` answer on the inline edit shows a "You do not have permission to edit this item" alert and
  any other error shows "Server error".
* Editable lists: fields with model ``choices`` are edited and filtered with the choices of the model.

Changed
~~~~~~~
* ``dwfilter``: the field ``WebixFilter.visibility`` has a corrected verbose name. It adds the migration
  ``0002_alter_webixfilter_visibility``; run ``migrate``.
* Translations updated, with a clearer message when a saved advanced filter points to a missing field or model.

Fixed
~~~~~
* ``MultipleChoiceField`` (not only ``ModelMultipleChoiceField``) is read correctly from the data of the form.
* Admin list columns: the options of boolean, choices and numeric columns no longer produce a broken column
  definition (stray commas in the generated Webix configuration).

[23.9.2] 2023-09-21
+++++++++++++++++++

Changed
~~~~~~~
* ``ModelWebixAdmin.get_list_display()``, ``create_list_display()`` and ``get_list_editable()`` receive the ``view``
  as an extra keyword argument (``view=None, request=None``). Admin classes that override them must accept ``view``.
* Password inputs are drawn as a ``search`` field with an eye icon.

[23.9.1] 2023-09-07
+++++++++++++++++++

Added
~~~~~
* ``ModelWebixAdmin.get_list_editable(request)``: the editable fields of a list can depend on the request. Without
  change permission the list has no editable field.
* Forms: ``labelVisibility`` on a block element hides its label for a given form style (for example in tabular
  inlines), for file and photo blocks too.

Changed
~~~~~~~
* The user admin label "Private informations" is now "Personal informations".
* Tabular inlines: the label alignment is applied only to the header of the column.
* Documentation examples use ``django.urls.path`` instead of ``django.conf.urls.url``.

[23.9.0] 2023-09-01
+++++++++++++++++++

Changed
~~~~~~~
* The user admin uses ``form_create`` and ``form_update`` of ``UserAdmin``; the classes ``UserAdminCreate`` and
  ``UserAdminUpdate`` of ``django_webix.contrib.admin.views`` are removed. Code that imports them must use the admin
  forms ``UserAdminCreateForm`` and ``UserAdminUpdateForm`` instead.

Fixed
~~~~~
* The email of the password reset of the admin site receives the context of the site, so ``urls_namespace`` and site
  title are available in its template.
* The admin menu no longer fails when the toggle menu button is missing.

[23.8.2] 2023-08-29
+++++++++++++++++++

Added
~~~~~
* Mobile: the list of actions is drawn as buttons on mobile browsers; the extra filters removal is a compact icon
  button; the admin menu toggle works on mobile.
* ``ModelWebixAdmin.list_display_header`` for the user admin; the user admin list uses ``list_display_mobile``.

Changed
~~~~~~~
* Admin list: the first column has a minimum width of 300 pixels (it was 500) and the login and password reset forms
  have a narrower label width.

Fixed
~~~~~
* ``list_display`` given as a list of field names on a custom admin is read through ``get_list_display()``.

[23.8.1] 2023-08-25
+++++++++++++++++++

Added
~~~~~
* First mobile support in the admin. ``ModelWebixAdmin`` has ``form_mobile``, ``form_create_mobile``,
  ``form_update_mobile`` and ``list_display_mobile``, used when the user agent is a mobile browser; the site draws a
  collapsed menu and a slim scrollbar.
* ``ModelWebixAdmin.is_enable_button_save_continue()``, ``is_enable_button_save_addanother()`` and
  ``is_enable_button_save_gotolist()`` decide which save buttons the forms show, per view and request.

Fixed
~~~~~
* The admin base site no longer breaks when the webgis components are not installed, and the list toolbar keeps its
  height when it has no buttons.
* Admin of the sent messages (contrib sender): fields of ``MessageSent``.
* Undefined form elements no longer raise an error.
* Translations updated.

[23.8.0] 2023-08-14
+++++++++++++++++++

Fixed
~~~~~
* Form headers that are not strings no longer break the removal of the help text icon.

[23.7.3] 2023-07-31
+++++++++++++++++++

Added
~~~~~
* Forms: the help text icon of a field can be customized with ``help_text_template`` and is removed from the header of
  tabular inlines.
* The "select all" and "unselect all" buttons of the list toolbar are real Webix buttons, shown only when needed.

Changed
~~~~~~~
* ``dwadmin``: the menu model is split into the abstract ``WebixAdminMenuAbstract`` and the concrete
  ``WebixAdminMenu``. A project can supply its own menu model by overriding ``model_admin_menu()`` of the site. It adds
  the migration ``0002_alter_webixadminmenu_managers``; run ``migrate``.

Fixed
~~~~~
* Admin site with a multi-site or custom menu configuration.
* The ``MPTT`` tree manager of the admin of the menu.

[23.7.2] 2023-07-27
+++++++++++++++++++

Changed
~~~~~~~
* Admin templates (header, menu, login, index, password change and reset, user update) take the url namespace from
  ``urls_namespace`` of the site instead of the fixed ``dwadmin``, so a site registered with another namespace works.

Fixed
~~~~~
* Lists loaded without JSON (``enable_json_loading = False``).
* Multiple admin sites.

[23.7.1] 2023-07-26
+++++++++++++++++++

Added
~~~~~
* Editable lists: ``list_editable_mode`` (``"field"`` or ``"row"``) chooses between editing a cell and editing a row;
  the editable columns show an icon in the header.
* Editable lists on a foreign key or a choices field: a ``list_display`` entry can be a pair
  ``("utilizzo__id", "utilizzo__denominazione")`` and the editor offers the values of the related field.
* The state of the list is saved with the page and the scroll position, and restored when the user comes back to the
  list.
* ``load_js()`` accepts an ``overlay`` argument to avoid the loading overlay.
* Numeric columns of the admin list are right aligned and use the number compare filter; boolean columns offer a
  yes/no/none filter.

Changed
~~~~~~~
* The pager of a list has the id ``<view_prefix>datatable_pager``. It was ``datatable_paging_<model_name>``: custom
  code that refers to the old id must be updated.

Fixed
~~~~~
* The inline edit of a list uses the primary key of the row and the list queryset and permissions of the list.

[23.7.0] 2023-07-03
+++++++++++++++++++

Added
~~~~~
* Validator: an Excel file whose content cannot be read gives the error "Internal file format content was not
  recognized" instead of an exception.

Changed
~~~~~~~
* Translations updated.

[23.6.1] 2023-06-22
+++++++++++++++++++

Added
~~~~~
* Form warnings: a form (or an inline form) with a ``warnings_clean()`` method returns a list of warnings. On save the
  user sees them in a popup and chooses "Continue anyway" or "Undo". The mixin has ``template_warnings_name``,
  ``has_warning_clean()`` and ``get_warnings()``.

[23.6.0] 2023-06-14
+++++++++++++++++++

Changed
~~~~~~~
* Advanced filters, geometry fields: the operator ``contained`` is renamed ``within`` ("Contained by"). Saved filters
  that use the old operator must be saved again.
* Translations updated.

[23.5.4] 2023-05-25
+++++++++++++++++++

Fixed
~~~~~
* ``validate_unique_together()`` does not fail for objects without ``validate_unique()``.
* Numeric filters accept the comma as decimal separator.

[23.5.3] 2023-05-17
+++++++++++++++++++

Added
~~~~~
* Advanced filters are shown in a list only if the model is enabled in the filter configuration (a new
  ``is_enabled_django_webix_filter`` in the list context).

Changed
~~~~~~~
* ``get_messages_read_required()`` (contrib sender) also returns the messages of a superuser; before, a superuser had
  an empty list.

Fixed
~~~~~
* The delete view of the forms calls ``form_valid`` and the confirmation of an action shows its error as an alert when
  the status is false.
* The id of the save button of an action form.

[23.5.2] 2023-05-12
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[23.5.1] 2023-05-11
+++++++++++++++++++

Fixed
~~~~~
* A form with a related value that does not exist no longer raises ``DoesNotExist`` while building the elements; it
  raises a clear error.

[23.5.0] 2023-05-09
+++++++++++++++++++

Added
~~~~~
* Sender: ``MessageSent.read_required`` marks a single message that the user must read. It adds the migration
  ``0006_messagesent_read_required``; run ``migrate``.

Changed
~~~~~~~
* Validator: the SRID of a shape file is read with ``crs.to_epsg()``, which needs ``geopandas`` 0.7 or later.
* The dynamic action form (``dynamic=True``) calls the execution of the action with the selection of the list.

[23.4.3] 2023-04-28
+++++++++++++++++++

Added
~~~~~
* ``django_webix.utils.annotations.annotate_contenttype_verbose(model, field_name)`` annotates a queryset with the
  verbose name of a content type.

[23.4.2] 2023-04-20
+++++++++++++++++++

Added
~~~~~
* Sender: the list of messages has the columns sent date and typology and a server side sort on attachments; subject
  and body use the server filter.

Changed
~~~~~~~
* Translations updated.

[23.4.1] 2023-04-17
+++++++++++++++++++

Changed
~~~~~~~
* ``validate_unique_together()`` passes ``include_meta_constraints`` to ``validate_unique()`` when the Django version
  supports it (Django 4.1 and later).
* Translations updated.

Fixed
~~~~~
* Advanced filters: array fields with ``choices``, the ``range`` operator when the value is a list, and fields with a
  list of values use the right input.
* Saving actions and admin sites use the primary key (``pk``) instead of ``id`` when they list the objects.

[23.4.0] 2023-04-04
+++++++++++++++++++

Added
~~~~~
* Dynamic actions: ``action_config(dynamic=True)`` opens a form window built by the server before the action is
  executed. ``form_view`` and ``form_view_template`` choose the ``WebixFormView`` and its template. The action form
  receives the ``queryset`` of the selection.
* Translations updated.

Fixed
~~~~~
* Forms accept extra keyword arguments in their constructor.
* Actions of ``flexport``.

[23.3.2] 2023-03-24
+++++++++++++++++++

Added
~~~~~
* Advanced filters on geometry fields (``within`` operator): the user can pick the geometry of a filtered layer of the
  webgis. The operators module now imports ``django.contrib.gis.db``, so the GIS libraries of Django must be installed
  wherever ``django_webix.contrib.filter`` is used.
* Actions: ``action_config(template_view=...)`` shows a ``WebixTemplateView`` before the action runs. The delete action
  uses it to show the related objects that will be deleted, with a summary count by model.
* List view: ``column_id`` (field used as row id when a row is opened) and ``header_rows`` (more than two header rows).
* Autocomplete: the search on several words and several fields builds a single ``Q`` filter on the queryset.

Changed
~~~~~~~
* Translations updated.

Fixed
~~~~~
* Form validation error labels.

[23.3.1] 2023-03-16
+++++++++++++++++++

Changed
~~~~~~~
* Translations updated.

[23.3.0] 2023-03-15
+++++++++++++++++++

Added
~~~~~
* Sender: messages that must be read. ``MessageTypology.read_required`` marks a typology; the user sees a popup with
  the first unread message and its attachments and must confirm it. The function that finds the messages is set with
  ``WEBIX_SENDER["read_required"]`` (dotted path). New view and url ``dwsender.message_unread``.
* Sender: ``MessageTypologiesGroup`` groups typologies with an icon, and the list of messages can be opened for a
  typology or a group (``dwsender.messages_list.typology`` and ``dwsender.messages_list.typologiesgroup`` with
  ``typology_pk`` and ``typologiesgroup_pk``). It adds the migrations ``0002`` to ``0005`` of ``dwsender``; run
  ``migrate``.
* Advanced filters: ``overlap`` operator on array fields, suggestions of the values of an array field, and a switch
  "Show active only" in the list of the saved filters.

Changed
~~~~~~~
* Sender: the typology is always available; ``WEBIX_SENDER["typology_model"]["enabled"]`` is no longer checked. The
  old url ``messages_list/typology/<title>/<pk>`` is replaced by the two urls above. Deleting a typology no longer
  deletes its messages: ``MessageSent.typology`` is set to null.
* The admin views build their urls with ``urls_namespace`` of the site (``dwadmin`` by default).

Fixed
~~~~~
* Skebby: ``send_parametric_sms`` sends the ``recipients`` parameter (the argument is renamed from ``recipient``).
* A superuser got an empty list of the messages to read; the title of the messages list; the admin urls with a custom
  namespace; a type mismatch in a condition of the generic list.

[23.2.14] 2023-02-27
++++++++++++++++++++

Added
~~~~~
* Blocks ``left_split`` and ``right_split`` in the list template to change the frozen columns.

Fixed
~~~~~
* Global variables leaked by the autocomplete helpers of ``utils.js``.

[23.2.13] 2023-02-24
++++++++++++++++++++

Added
~~~~~
* ``AdminWebixSite.urls_namespace`` (default ``dwadmin``) sets the namespace of the urls of an admin site.

Changed
~~~~~~~
* ``WebixAdminMenu.get_url`` is a method that takes ``urls_namespace`` (it was a property). The ``account_update`` url
  of the admin no longer has a ``pk``.
* Translations updated.

Fixed
~~~~~
* ``UserForm`` of the admin excludes the same fields on every user model (``attname`` is compared exactly).
* Registering the same model more than once in the admin.

[23.2.12] 2023-02-24
++++++++++++++++++++

Changed
~~~~~~~
* Translations updated.

[23.2.11] 2023-02-17
++++++++++++++++++++

Changed
~~~~~~~
* Internal changes only (migration of ``commands_manager``).

[23.2.10] 2023-02-17
++++++++++++++++++++

Changed
~~~~~~~
* Internal changes only (migration of ``commands_manager``).

[23.2.9] 2023-02-17
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[23.2.8] 2023-02-17
+++++++++++++++++++

Changed
~~~~~~~
* ``commands_manager``: the migrations take the choices of ``command_name`` from ``COMMANDS_MANAGER_ENABLED``, so
  they no longer change when a command is added or removed.

[23.2.7] 2023-02-17
+++++++++++++++++++

Changed
~~~~~~~
* The container page of the password reset (``dwauth.password_reset.base``) loads the form view
  (``dwauth.password_reset.form``).
* Sender: ``get_default_user_cost`` finds the send method by ``method.function`` and returns ``0.0`` when no cost is
  configured.
* The auth base template is ``django_webix/auth/base_no_auth.html``.

Fixed
~~~~~
* The messages typology autocomplete uses the ``dwsender`` app label.

[23.2.6] 2023-02-13
+++++++++++++++++++

Changed
~~~~~~~
* ``dwauth`` url names: ``dwauth:password_reset.*`` becomes ``dwauth.password_reset.*`` (``base``, ``form``, ``done``,
  ``confirm``, ``complete``). Custom templates and code that use the old names must be updated.
* Skebby: the send method stored in the messages is ``skebby.django_webix.contrib.sender.send_methods.skebby.send``
  (it was ``skebby.django_webix_sender.send_methods.skebby.send``). Messages saved with the old value are no longer
  matched by the status check.

Fixed
~~~~~
* Sending messages and password reset.

[23.2.5] 2023-02-13
+++++++++++++++++++

Fixed
~~~~~
* "Save and add another" is enabled correctly for users without change permission on an existing object.

[23.2.4] 2023-02-09
+++++++++++++++++++

Added
~~~~~
* ``get_choices_filters`` defined on the admin class is used by the list view.

[23.2.3] 2023-02-08
+++++++++++++++++++

Changed
~~~~~~~
* Counting queries (forms with autocomplete selection, actions, admin) load only the primary key.
* The admin password reset pages show the site title.

[23.2.2] 2023-02-03
+++++++++++++++++++

Changed
~~~~~~~
* Django 4 or later is required (``Django>=4``); the previous ``<4`` limit is dropped. Django 3 is no longer
  supported.

[23.2.1] 2023-02-03
+++++++++++++++++++

Fixed
~~~~~
* The sender messages list no longer fails when the view has no ``kwargs``.

[23.2.0] 2023-02-02
+++++++++++++++++++

Fixed
~~~~~
* Urls rendered in the Javascript templates are marked safe (``|safe``), so ``&`` is no longer escaped.
* The message of the unsupported browser page is translatable.

[23.1.3] 2023-01-27
+++++++++++++++++++

Added
~~~~~
* List actions: "Filter in map" next to "Go to map" for every webgis layer of the model.
* Translations updated.

Changed
~~~~~~~
* The label "Applica filtro temporaneo" of the advanced filter is "Apply temporary filter".

[23.1.2] 2023-01-26
+++++++++++++++++++

Changed
~~~~~~~
* Internal changes only.

[23.1.1] 2023-01-24
+++++++++++++++++++

Added
~~~~~
* Actions: ``action_config`` keeps the form data in a ``QueryDict`` and returns the form errors as a list of label and
  error; the result of an action can be shown in a popup (``message_on_popup``, ``message_type`` in the JSON answer).
  The list view has ``errors_on_popup`` to show the errors of an action in a popup.

Changed
~~~~~~~
* ``numpy>=1.21.5`` (was ``>=1.21.6``) in the ``validator`` extra.

Fixed
~~~~~
* The change permission of the admin views was read from the delete permission.
* The form errors of the server show the label of the field and not its HTML tag.

[23.1.0] 2023-01-16
+++++++++++++++++++

Added
~~~~~
* ``forms_valid`` of the admin class is called by the create and update views.
* The admin views have ``add_permission``, ``change_permission``, ``delete_permission``, ``view_permission``,
  ``view_or_change_permission`` and ``module_permission``; the user admin is only for superusers.
* The webgis header is added to the site with ``{% header_webgis %}``.
* Admin lists: ``adjustBatch`` is set to the page size for a faster column adjust when the list has less than 100
  thousand rows.
* Django 4 support.

Changed
~~~~~~~
* The admin urls namespace is ``dwadmin`` (it was ``django_webix.admin``) and the admin modules are discovered with the
  name ``dwadmin.py`` (it was ``admin_webix.py``). Rename the module and the references to the namespace, for example
  ``django_webix.admin:users.user.list`` becomes ``dwadmin:users.user.list``.
* The admin templates move from ``admin_webix/`` to ``django_webix/admin/`` and the password change url name is
  ``users.user.update_password`` (it was ``password_change``).
* Url names of the contrib packages change: ``django_webix.filter.*`` becomes ``dwfilter.*``,
  ``django_webix.sender.*`` becomes ``dwsender.*``, ``django_webix.commands_manager.*`` becomes
  ``dwcommands_manager.*``, ``django_webix.auth:*`` becomes ``dwauth:*``. Update ``{% url %}`` and ``reverse()`` calls
  that use the old names.
* ``Django`` is not limited to ``<4`` anymore; ``python-magic`` and ``geopandas`` of the ``validator`` extra are not
  pinned anymore (``geopandas`` was ``==0.6.3``).
* The password change page of the admin and the logout page render without the permission check of the menu.

Deprecated
~~~~~~~~~~
* ``django.utils.encoding.force_text`` is replaced with ``force_str``; the signals no longer pass
  ``providing_args``.

Fixed
~~~~~
* Saving a form with an error of ``unique_together``.
* ``MultiValueDict`` data read as a multiple choice field.
* ``JSONField`` with a callable initial value.
* Inlines: delete of an inline row and elements that are missing from the page.
* Create view with a ``?`` in the url, the copy of a record (``pk_copy``) when the url has a query string.
* Admin: ``unregister`` of a model, the tutorial click, permissions of the user admin.
* Advanced filters: ``dwfilter`` urls and the number of active filters when a model has no filter.
* Ubuntu 22 and package upgrade issues of the dependencies.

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
* `get_model_name`, `get_url_list`, `get_url_create`, `get_url_update`, `get_url_delete` moved to `WebixUrlMixin` as
  methods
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
