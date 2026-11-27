from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Document


@receiver(post_delete, sender=Document)
def delete_file_with_document(sender, instance: Document, **kwargs):
    """Remove the stored file whenever a row goes away, including project cascades."""
    if instance.file:
        instance.file.delete(save=False)
