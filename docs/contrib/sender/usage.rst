Sender
======

The ``django_webix.contrib.sender`` module provides a multi-channel messaging system supporting
email, SMS (via Skebby), Telegram, and in-app storage. It includes a Webix-based UI for
composing and sending messages, viewing sent message history, and managing recipients.


Installation
------------

.. code-block:: bash

    $ pip install django-webix[sender]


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
        # ...
    ]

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
        'attachments': {
            'model': 'django_webix.contrib.sender.MessageAttachment',
            'upload_folder': 'sender/',
            'save_function': 'django_webix.contrib.sender.models.save_attachments',
        },
        'typology_model': {
            'required': False,
        },
        'recipients': [
            {
                'model': 'django_webix.contrib.sender.Customer',
                'datatable_fields': ['user', 'name', 'sms', 'email', 'telegram'],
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

    - ``method``: Method type (``'email'``, ``'skebby'``, ``'telegram'``, ``'storage'``)
    - ``verbose_name``: Display name in the UI
    - ``function``: Dotted path to the send function
    - ``show_in_list``: Show in the main send interface
    - ``show_in_chat``: Show in the chat interface
    - ``config``: Method-specific configuration dict

``initial_send_methods``
    Optional. Default send methods pre-selected in the compose form.

``attachments``
    Attachment configuration:

    - ``model``: The model used to store attachments
    - ``upload_folder``: Upload directory for files
    - ``save_function``: Dotted path to the function that saves attachments

``typology_model``
    Message typology configuration:

    - ``required``: Whether typology selection is required when sending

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

Telegram
~~~~~~~~

Uses the Telegram Bot API with webhooks:

.. code-block:: python

    {
        'method': 'telegram',
        'verbose_name': _('Send Telegram'),
        'function': 'django_webix.contrib.sender.send_methods.telegram.send',
        'show_in_list': False,
        'show_in_chat': True,
        'config': {
            'bot_token': 'YOUR_BOT_TOKEN',
            'webhooks': [
                'https://mysite.com/django-webix-sender/telegram/webhook/',
            ],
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
            webix.ui({
                id: 'content_right',
                rows: []
            });
            webix.extend($$('content_right'), webix.OverlayBox);
            load_js('{% url 'django_webix_sender.list' %}');
        });
    </script>
    </html>
