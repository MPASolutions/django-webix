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
        telegram = models.CharField(max_length=32, blank=True, null=True, verbose_name=_('Telegram'))
        parent = models.ForeignKey('self', blank=True, null=True, on_delete=models.CASCADE)

        # --- Required properties (one per send method) ---

        @property
        def get_sms(self):
            return self.sms

        @property
        def get_email(self):
            return self.email

        @property
        def get_telegram(self):
            return self.telegram

        # --- Related recipients (optional, for cascade sending) ---

        @property
        def get_sms_related(self):
            return self.parent_set.all()

        @property
        def get_email_related(self):
            return self.parent_set.all()

        @property
        def get_telegram_related(self):
            return self.parent_set.all()

        # --- Field path methods (for query building) ---

        @staticmethod
        def get_sms_fieldpath() -> str:
            return 'sms'

        @staticmethod
        def get_email_fieldpath() -> str:
            return 'email'

        @staticmethod
        def get_telegram_fieldpath() -> str:
            return 'telegram'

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
   * - ``get_telegram``
     - property
     - Returns the Telegram ID for this recipient.
   * - ``get_sms_fieldpath()``
     - staticmethod
     - Returns the field name (or path) for SMS.
   * - ``get_email_fieldpath()``
     - staticmethod
     - Returns the field name (or path) for email.
   * - ``get_telegram_fieldpath()``
     - staticmethod
     - Returns the field name (or path) for Telegram.
   * - ``get_filters_viewers(user)``
     - classmethod
     - Returns a ``Q`` object to filter visible recipients.
   * - ``get_representation()``
     - classmethod
     - Returns an ``F`` expression for display representation.


Custom Send Method
------------------

Create a custom send method function:

.. code-block:: python

    from django_webix.contrib.sender.models import MessageRecipient

    def send_custom(recipients, body, message_sent, **kwargs):
        """
        Custom send method.

        :param recipients: dict with 'valids', 'invalids', 'duplicates' keys.
            Each value is a list of (recipient_instance, recipient_address) tuples.
        :param body: Message body text.
        :param message_sent: MessageSent instance.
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
                sent_number=1,
                status='invalid',
                recipient_address=recipient_address,
            )

        # Handle duplicates
        for recipient, recipient_address in recipients['duplicates']:
            MessageRecipient.objects.create(
                message_sent=message_sent,
                recipient=recipient,
                sent_number=1,
                status='duplicate',
                recipient_address=recipient_address,
            )

        return message_sent

Register it in settings:

.. code-block:: python

    WEBIX_SENDER = {
        'send_methods': [
            {
                'method': 'custom',
                'verbose_name': _('My Custom Method'),
                'function': 'myapp.sender.send_custom',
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
