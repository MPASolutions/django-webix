Customization
=============


Recipient Model
---------------

Create a custom recipient model by subclassing ``DjangoWebixSender``. You must implement the
properties and classmethods for each send method you use:

.. code-block:: python

    from django.db import models
    from django.db.models import F, Q
    from django.utils.translation import gettext_lazy as _
    from django_webix.contrib.sender.models import DjangoWebixSender

    class MyRecipient(DjangoWebixSender):
        name = models.CharField(max_length=255, verbose_name=_('Name'))
        sms = models.CharField(max_length=32, blank=True, null=True, verbose_name=_('SMS'))
        email = models.EmailField(max_length=255, blank=True, null=True, verbose_name=_('Email'))
        parent = models.ForeignKey(
            'self', blank=True, null=True, on_delete=models.CASCADE, related_name='children'
        )

        # --- Required properties (one per send method) ---

        @property
        def get_sms(self):
            return self.sms

        @property
        def get_email(self):
            return self.email

        # --- Related recipients (optional, for cascade sending) ---

        @property
        def get_sms_related(self):
            return self.children.all()

        @property
        def get_email_related(self):
            return self.children.all()

        # --- Field path methods (for query building) ---

        @staticmethod
        def get_sms_fieldpath() -> str:
            return 'sms'

        @staticmethod
        def get_email_fieldpath() -> str:
            return 'email'

        # --- Visibility filter (required) ---

        @classmethod
        def get_filters_viewers(cls, user, *args, **kwargs) -> Q:
            if user is None or user.is_anonymous:
                return Q(pk__isnull=True)  # Empty queryset
            if not user.is_superuser:
                return Q(user=user)
            return Q()  # No filter (all visible)

        # --- Representation (required) ---

        @classmethod
        def get_representation(cls) -> F:
            return F('name')

        # --- Optional: optimize queries ---

        @classmethod
        def get_select_related(cls):
            return ['parent']

        @classmethod
        def get_prefetch_related(cls):
            return []

.. warning::

    You **must** implement ``get_filters_viewers`` on every recipient model. This classmethod
    controls which recipients are visible to which users.


Required Interface
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 35 15 50

   * - Method/Property
     - Type
     - Description
   * - ``get_sms``
     - property
     - Returns the SMS number for this recipient.
   * - ``get_email``
     - property
     - Returns the email address for this recipient.
   * - ``get_sms_fieldpath()``
     - staticmethod
     - Returns the field name (or path) for SMS.
   * - ``get_email_fieldpath()``
     - staticmethod
     - Returns the field name (or path) for email.
   * - ``get_filters_viewers(user)``
     - classmethod
     - Returns a ``Q`` object to filter visible recipients.
   * - ``get_representation()``
     - classmethod
     - Returns an ``F`` expression for display representation.


Custom Send Method
------------------

A custom send method is a module with four functions. The sender calls them in this order:

1. ``recipients_clean(recipients_instance, recipients, request=None)`` sorts the recipient
   instances into ``recipients['valids']``, ``recipients['duplicates']`` and
   ``recipients['invalids']``. Each key holds two parallel lists, ``'recipients'`` and
   ``'address'``: append the instance to one and its address to the other.
2. ``presend_check(subject, body)`` runs before the user confirms the send. Return ``None``
   to go on, or a ``(dict, status_code)`` tuple to stop with that response.
3. ``attachments_format(attachments, body)`` runs when the message has attachments. Return
   the new body (for example with links to the files), or ``None`` to keep it unchanged.
4. ``send(recipients, subject, body, message_sent, request=None)`` delivers the message and
   returns the ``MessageSent`` instance.

``myapp/sender.py``:

.. code-block:: python

    from django_webix.contrib.sender.models import MessageRecipient

    def recipients_clean(recipients_instance, recipients, request=None):
        for recipient in recipients_instance:
            address = recipient.get_email
            if not address:
                key = 'invalids'
            elif address in recipients['valids']['address']:
                key = 'duplicates'
            else:
                key = 'valids'
            recipients[key]['recipients'].append(recipient)
            recipients[key]['address'].append(address)

    def presend_check(subject, body):
        return None

    def attachments_format(attachments, body):
        return None

    def send_custom(recipients, subject, body, message_sent, request=None):
        """
        Custom send method.

        :param recipients: dict with 'valids', 'invalids', 'duplicates' keys.
            Each value is a list of (recipient_instance, recipient_address) tuples.
        :param subject: Message subject.
        :param body: Message body text.
        :param message_sent: MessageSent instance.
        :param request: The request, or None when the send runs in a celery task.
        :return: The MessageSent instance.
        """

        # Send to valid recipients
        for recipient, recipient_address in recipients['valids']:
            # ... your sending logic here ...

            MessageRecipient.objects.create(
                message_sent=message_sent,
                recipient=recipient,
                sent_number=1,
                status='success',
                recipient_address=recipient_address,
            )

        # Handle invalid recipients
        for recipient, recipient_address in recipients['invalids']:
            MessageRecipient.objects.create(
                message_sent=message_sent,
                recipient=recipient,
                sent_number=0,
                status='invalid',
                recipient_address=recipient_address,
            )

        # Handle duplicates
        for recipient, recipient_address in recipients['duplicates']:
            MessageRecipient.objects.create(
                message_sent=message_sent,
                recipient=recipient,
                sent_number=0,
                status='duplicate',
                recipient_address=recipient_address,
            )

        return message_sent

Register it in settings. Only ``email``, ``skebby`` and ``storage`` have default functions:
a custom method must give all four dotted paths, or the app raises ``ImproperlyConfigured``
at startup.

.. code-block:: python

    WEBIX_SENDER = {
        'send_methods': [
            {
                'method': 'custom',
                'verbose_name': _('My Custom Method'),
                'function': 'myapp.sender.send_custom',
                'recipients_clean': 'myapp.sender.recipients_clean',
                'presend_check': 'myapp.sender.presend_check',
                'attachments_format': 'myapp.sender.attachments_format',
                'show_in_list': True,
                'show_in_chat': False,
                'config': {
                    # Your custom config...
                },
            },
        ],
        # ...
    }


Custom Attachment Model
-----------------------

To use a custom attachment model:

.. code-block:: python

    class MyAttachment(models.Model):
        file = models.FileField(upload_to='my_attachments/')
        insert_date = models.DateTimeField(auto_now_add=True)

        @staticmethod
        def get_file_fieldpath() -> str:
            return 'file'

    def my_save_attachments(files, *args, **kwargs):
        attachments = []
        for filename, file in files.items():
            attachment = MyAttachment.objects.create(file=file)
            attachments.append(attachment)
        return attachments

Then configure in settings:

.. code-block:: python

    WEBIX_SENDER = {
        'attachments': {
            'model': 'myapp.MyAttachment',
            'upload_folder': 'my_attachments/',
            'save_function': 'myapp.models.my_save_attachments',
        },
        # ...
    }
