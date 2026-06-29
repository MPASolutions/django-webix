"""Signal handlers mirror minimal di dj/testapp/signals.py.

Auto-populate Book.slug da title quando lo slug e' vuoto. Necessario per
i test portati che si aspettano il comportamento del POC testapp.
"""
from django.db.models.signals import pre_save
from django.dispatch import receiver
from django.utils.text import slugify

from .models import Book


@receiver(pre_save, sender=Book)
def autopopulate_slug(sender, instance, **kwargs):
    if not instance.slug and instance.title:
        instance.slug = slugify(instance.title)[:320]
