from functools import partial

from django.apps import AppConfig
from django.db import transaction
from django.db.models.signals import post_delete


def remove_run_checkpoint(sender, instance, using, **kwargs):
    from .checkpoints import clear_checkpoint

    transaction.on_commit(partial(clear_checkpoint, instance.pk, using), using=using)


class RequirementsConfig(AppConfig):
    name = "apps.requirements"

    def ready(self):
        from .models import WorkflowRun

        post_delete.connect(remove_run_checkpoint, sender=WorkflowRun)
