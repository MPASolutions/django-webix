Commands Manager
================

The ``django_webix.contrib.commands_manager`` module provides a web-based interface for
configuring and executing Django management commands via Celery. Users can define command
configurations in the database, set parameters, and trigger execution from the Webix UI.


Installation
------------

.. code-block:: bash

    $ pip install django-webix[commands_manager]


Configuration
-------------

Add to ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django_webix.contrib.commands_manager',
        # ...
    ]

Add URLs:

.. code-block:: python

    from django.urls import path, include

    urlpatterns = [
        # ...
        path('django-webix/', include('django_webix.contrib.commands_manager.urls')),
        # ...
    ]

Run migrations:

.. code-block:: bash

    $ python manage.py migrate


Settings
--------

.. code-block:: python

    # List of management commands available for execution
    COMMANDS_MANAGER_ENABLED = [
        'import_data',
        'send_reports',
        'cleanup_expired',
    ]

    # Dotted path to your Celery app module
    DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY = 'myproject.celery_init'

    # Alternative: the module is also checked under this key
    # CELERY_APP = 'myproject.celery_init'

.. warning::

    The Celery app module must define an ``app`` attribute at module level. The commands
    manager imports this to register the execution task.

.. code-block:: python

    # myproject/celery_init.py
    from celery import Celery

    app = Celery('myproject')
    app.config_from_object('django.conf:settings', namespace='CELERY')
    app.autodiscover_tasks()


Settings Reference
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Setting
     - Description
   * - ``COMMANDS_MANAGER_ENABLED``
     - List of management command names that can be configured and executed.
       These appear as choices in the ``command_name`` field.
   * - ``DJANGO_WEBIX_COMMANDS_MANAGER_APP_CELERY``
     - Dotted path to the module containing the Celery ``app`` instance.


CommandExecution Model
----------------------

Each configured command is stored as a ``CommandExecution`` instance:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Description
   * - ``description``
     - User-provided description for this command configuration.
   * - ``command_name``
     - The management command name (choices from ``COMMANDS_MANAGER_ENABLED``).
   * - ``parameters``
     - JSON field storing command parameters as a list of dicts.
   * - ``insert_date``
     - When this configuration was created (auto).
   * - ``last_execution_date``
     - Timestamp of the last execution.
   * - ``last_execution_state``
     - Execution state: ``started``, ``error``, ``finished``, or ``unknown``.
   * - ``output``
     - Captured stdout/stderr from the last execution.


Parameter Format
~~~~~~~~~~~~~~~~

The ``parameters`` JSON field stores a list of parameter definitions:

.. code-block:: json

    [
        {
            "field_name": "--start-date",
            "data_type": "date",
            "value": "2024-01-01"
        },
        {
            "field_name": "--verbose",
            "data_type": "bool",
            "value": 1
        },
        {
            "field_name": "input_file",
            "data_type": "str",
            "value": "/data/import.csv",
            "pos_id": 0
        }
    ]

Each parameter dict supports:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Key
     - Description
   * - ``field_name``
     - The argument name (e.g., ``--verbose``, ``input_file``).
   * - ``data_type``
     - Type: ``str``, ``bool``, ``date``.
   * - ``value``
     - The value to pass. For ``bool``, ``1`` means include the flag.
   * - ``pos_id``
     - If present, the parameter is treated as a positional argument,
       ordered by this value.


URL Patterns
------------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - URL Name
     - Description
   * - ``dwcommands_manager.commandexecution.list``
     - List all command configurations.
   * - ``dwcommands_manager.commandexecution.create``
     - Create a new command configuration.
   * - ``dwcommands_manager.commandexecution.update``
     - Edit a command configuration (includes output tab).
   * - ``dwcommands_manager.commandexecution.delete``
     - Delete a command configuration.
   * - ``dwcommands_manager.commandexecution.parameters``
     - Fetch parameter definitions for a command (AJAX).
   * - ``dwcommands_manager.commandexecution.execute``
     - Trigger command execution via Celery (AJAX).


Execution Flow
--------------

1. A user creates a ``CommandExecution`` record, selecting a command from
   ``COMMANDS_MANAGER_ENABLED`` and configuring parameters via the UI.

2. When the user clicks the execute button in the list view, the ``CommandExecute``
   view dispatches the ``execute_command_task`` Celery task. The view answers only to ``POST`` and
   only to a user with the ``change_commandexecution`` permission (403 otherwise).

3. The Celery task:

   - Loads the ``CommandExecution`` record
   - Refuses the command if it is no longer in ``COMMANDS_MANAGER_ENABLED`` (an execution saved before
     the command was removed from the setting does not run)
   - Builds positional and keyword arguments from the ``parameters`` JSON. Only the options declared
     by the parser of the command are passed; the options every Django command has (``--verbosity``,
     ``--skip-checks``, ``--traceback``, ...) are refused, as any option the command does not declare.
     The positional values are passed after ``--``, so a value starting with ``-`` stays a value.
   - Calls ``django.core.management.call_command()``
   - Captures stdout/stderr output
   - Updates ``last_execution_date``, ``last_execution_state``, and ``output``

4. The update view shows the execution result in a tabbed interface with
   a "Parameters" tab and an "Output" tab.


Views
-----

The module provides four standard CRUD views:

- ``CommandExecutionListView`` - Lists all command configurations with columns for command name,
  description, last execution date, state, and an execute button.
- ``CommandExecutionCreateView`` - Form for creating a new command configuration.
- ``CommandExecutionUpdateView`` - Tabbed form with parameters and output tabs.
  Read-only fields show last execution date, state, and captured output.
- ``CommandExecutionDeleteView`` - Deletes a command configuration.

All views require authentication via ``@login_required``. The parameters view describes only the
commands of ``COMMANDS_MANAGER_ENABLED`` (404 otherwise); the execute view requires ``POST`` and the
``change_commandexecution`` permission.
