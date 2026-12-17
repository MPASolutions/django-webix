Sender
======

The ``django_webix.contrib.sender`` module provides a multi-channel messaging system supporting
email, SMS (via Skebby) and in-app storage. It includes a Webix-based UI for
composing and sending messages, viewing sent message history, and managing recipients.


Installation
------------

.. image:: /static/screens/contrib_sender.png
   :alt: The recipients of the sender in the demo: the members with their checkboxes, the Action menu and Go at the bottom


.. code-block:: bash

    $ pip install "django-webix[sender]"

The ``sender`` extra installs Celery, needed by the scheduled sends (with ``django-celery-beat``, which the project
installs) and by the Skebby state tasks, plus ``requests`` and ``phonenumbers`` for the Skebby SMS method. The email
and storage methods work without it; the Skebby method without it raises an ``ImportError`` that names the extra.


Configuration
-------------

Add to ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'django.contrib.humanize',
        'django_webix',
        'django_webix.contrib.sender',
        # ...
    ]

.. warning::

    This package requires ``django.contrib.humanize`` in ``INSTALLED_APPS``.

Add URLs:

.. code-block:: python

    from django.urls import path, include

    urlpatterns = [
        # ...
        path('django-webix-sender/', include('django_webix.contrib.sender.urls')),
        # optional: short links to the attachments, written in the messages
        path('s/', include('django_webix.contrib.sender.urls_shorts')),
        # ...
    ]

``urls_shorts`` is optional. With it the messages carry a short link to each attachment (``<prefix>dl/<uuid>``),
which keeps an SMS short, and the character counter of the sender window adds the length of the links. Without it
the messages carry the url of the attachment file and the counter does not count the links.

Run migrations:

.. code-block:: bash

    $ python manage.py migrate


Settings
--------

Configure the sender in your ``settings.py`` via the ``WEBIX_SENDER`` dict:

.. code-block:: python

    from django.utils.translation import gettext_lazy as _

    WEBIX_SENDER = {
        'send_methods': [
            {
                'method': 'email',
                'verbose_name': _('Send email'),
                'function': 'django_webix.contrib.sender.send_methods.email.send',
                'show_in_list': True,
                'show_in_chat': False,
                'config': {
                    'from_email': 'noreply@example.com',
                },
            },
            {
                'method': 'storage',
                'verbose_name': _('Store online'),
                'function': 'django_webix.contrib.sender.send_methods.storage.send',
                'show_in_list': True,
                'show_in_chat': False,
            },
        ],
        'initial_send_methods': [],
        'attachments': {
            'model': 'django_webix.contrib.sender.MessageAttachment',
            'upload_folder': 'sender/',
            'save_function': 'django_webix.contrib.sender.models.save_attachments',
        },
        'typology_model': {
            'enabled': True,
            'required': False,
        },
        'recipients': [
            {
                'model': 'dwsender.Customer',
                'datatable_fields': ['user', 'name', 'sms', 'email'],
                'collapsed': False,
            },
        ],
        'groups_can_send': ['Admin'],
        'extra': {
            'session': ['year'],
        },
        'invoices_period': 'bimestrial',
    }


Settings Reference
~~~~~~~~~~~~~~~~~~

``send_methods``
    List of available send methods. Each entry defines:

    - ``method``: Method type (``'email'``, ``'skebby'``, ``'storage'``)
    - ``verbose_name``: Display name in the UI
    - ``function``: Dotted path to the send function
    - ``show_in_list``: Show in the main send interface
    - ``show_in_chat``: Show in the chat interface
    - ``config``: Method-specific configuration. Either a dict or the dotted path of a callable
      that returns the dict. The callable receives ``user`` and ``context`` (the extra context
      stored on the message) as keyword arguments, so the config can change per user. Give
      ``context`` a default: for ``email`` and ``skebby`` the app checks the config at startup by
      calling it as ``config(None)``.
    - ``config['cost']``: Optional. Cost of one message, stored on each sent message and used by
      the invoices view. Default ``0.0``.
    - ``read_required``: Optional. When ``True``, messages sent with this method must be
      confirmed as read by the recipient (see ``read_required`` below).

``initial_send_methods``
    Required. Send methods pre-selected in the compose form, as a list of dicts with a
    ``method`` key. Use ``[]`` for none: a missing key raises ``KeyError`` at startup.

``attachments``
    Attachment configuration:

    - ``model``: The model used to store attachments
    - ``upload_folder``: Upload directory for files
    - ``save_function``: Dotted path to the function that saves attachments
    - ``pdf_preview``: Optional. Show a preview for PDF attachments. Default ``True``; the
      preview needs ``WEBIX_LICENSE = 'PRO'``.

``typology_model``
    Required. Message typology configuration:

    - ``enabled``: Show the typology field in the compose form and in the chat
    - ``required``: Whether typology selection is required when sending. It applies only
      when ``enabled`` is ``True``.

``read_required``
    Required only if you use the ``dwsender.message_unread`` view. Dotted path of a function
    ``(request)`` that returns the unread messages the user must confirm. The built-in one is
    ``django_webix.contrib.sender.utils.get_messages_read_required``.

``attachments_read_not_required``
    Optional. Dotted path of a function ``(message_sent)`` that returns the attachments of
    the message the user does not have to open before confirming the reading, for example
    the files the user sent. They stay in the list of the popup. Without this key every
    attachment must be opened.

``USER_COST``
    Optional. Dotted path of a function attached to the user model as ``get_cost(self,
    send_method, context=None, *args, **kwargs)``. It returns the cost of one message. The
    default ``django_webix.contrib.sender.send_methods.get_default_user_cost`` reads
    ``cost`` from the method ``config``.

``recipients``
    List of recipient model configurations:

    - ``model``: Dotted path to the recipient model (must extend ``DjangoWebixSender``)
    - ``datatable_fields``: Fields shown in the recipient selection datatable
    - ``collapsed``: Whether the recipient group is collapsed by default

``groups_can_send``
    Optional. List of group names allowed to send messages.

``extra``
    Optional. Extra data to include in message metadata:

    - ``session``: List of session keys to store

``invoices_period``
    Optional. Invoice aggregation period: ``'monthly'``, ``'bimestrial'``, ``'quarter'``,
    ``'half-yearly'``, or ``'yearly'``.


Send Methods
------------

Email
~~~~~

Uses Django's built-in email backend:

.. code-block:: python

    {
        'method': 'email',
        'verbose_name': _('Send email'),
        'function': 'django_webix.contrib.sender.send_methods.email.send',
        'show_in_list': True,
        'show_in_chat': False,
        'config': {
            'from_email': 'noreply@example.com',
        },
    }

Skebby (SMS)
~~~~~~~~~~~~~

Uses the Skebby SMS gateway API:

.. code-block:: python

    from django_webix.contrib.sender.send_methods.skebby.enums import SkebbyMessageType

    {
        'method': 'skebby',
        'verbose_name': _('Send SMS'),
        'function': 'django_webix.contrib.sender.send_methods.skebby.send',
        'show_in_list': True,
        'show_in_chat': False,
        'config': {
            'region': 'IT',
            'method': SkebbyMessageType.GP,
            'username': 'your_username',
            'password': 'your_password',
            'sender_string': 'MySender',
        },
    }

Storage (In-App)
~~~~~~~~~~~~~~~~~

Stores messages in the database for in-app reading:

.. code-block:: python

    {
        'method': 'storage',
        'verbose_name': _('Store online'),
        'function': 'django_webix.contrib.sender.send_methods.storage.send',
        'show_in_list': True,
        'show_in_chat': False,
    }


User Sender Info
~~~~~~~~~~~~~~~~

Add a ``get_sender`` method to your User model to customize the sender string stored in
message records:

.. code-block:: python

    def _get_sender(self):
        return self.get_full_name()

    User.get_sender = _get_sender


Base Template
~~~~~~~~~~~~~

Create a base HTML template to load the sender UI:

.. code-block:: html

    {% load i18n %}
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Messages</title>
        {% include "django_webix/static_meta.html" %}
    </head>
    <body></body>
    <script type="text/javascript" charset="utf-8">
        webix.ready(function () {
            {% include "django_webix/include/locale.js" %}
            webix.ui({
                id: 'content_right',
                rows: []
            });
            webix.extend($$('content_right'), webix.OverlayBox);
            load_js('{% url 'dwsender.list' %}');
        });
    </script>
    </html>
