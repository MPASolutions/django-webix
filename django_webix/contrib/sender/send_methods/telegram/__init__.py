from django_webix.contrib.sender.send_methods.telegram.send_utils import (
    attachments_format,
    presend_check,
    recipients_clean,
    send,
)

#
# NON VA!!!
# 2/10/2025 - DEPRECATO: va aggiornato tutto il SW di telegram a causa della nuova versione della libreria
#


__all__ = ("send", "recipients_clean", "presend_check", "attachments_format")
