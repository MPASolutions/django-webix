"""Signal handlers of the test app.

Auto-populate Book.slug from the title when the slug is empty, as some tests expect.
"""

from django.db.models.signals import pre_save
from django.dispatch import receiver
from django.utils.text import slugify

from .models import Book


@receiver(pre_save, sender=Book)
def autopopulate_slug(sender, instance, **kwargs):
    if not instance.slug and instance.title:
        instance.slug = slugify(instance.title)[:320]
