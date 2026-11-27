import logging

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.db import OperationalError as DatabaseUnavailable
from psycopg import OperationalError as CheckpointUnavailable

from apps.ai_engine.embeddings import EmbeddingError
from apps.ai_engine.generation_provider import ProviderError
from apps.ai_engine.workflows import analysis_graph, generation_graph

from .checkpoints import open_checkpoints
from .models import WorkflowRun
from .services import ACTIVE_STATUSES, mark_failed, publish_output

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2)
def process_workflow_task(self, run_id: str) -> None:
    try:
        _run_workflow(self, run_id)
    except (CheckpointUnavailable, DatabaseUnavailable) as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=5 * 2**self.request.retries) from exc
        mark_failed(run_id, "The workflow database was temporarily unavailable. Try again.")


def _run_workflow(task, run_id: str) -> None:
    with open_checkpoints() as (connection, saver):
        # The lock lives on the checkpoint connection. A killed worker releases it automatically.
        locked = connection.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s, 0)) AS locked", (f"agentqa-workflow:{run_id}",)
        ).fetchone()["locked"]
        if not locked:
            return

        run = (
            WorkflowRun.objects.select_related("document__project", "requirement")
            .filter(pk=run_id, status__in=ACTIVE_STATUSES)
            .first()
        )
        try:
            if run is None:
                return
            WorkflowRun.objects.filter(pk=run.pk, status=WorkflowRun.Status.QUEUED).update(
                status=WorkflowRun.Status.RUNNING
            )
            builder = analysis_graph(run) if run.kind == WorkflowRun.Kind.ANALYSIS else generation_graph(run)
            graph = builder.compile(checkpointer=saver)
            config = {"configurable": {"thread_id": run_id}}
            checkpoint = graph.get_state(config)
            if checkpoint.next or not checkpoint.values:
                initial = None if checkpoint.next else {"passage_ids": []}
                result = graph.invoke(initial, config, durability="sync")
            else:
                result = checkpoint.values
            publish_output(run_id, result)
        except (EmbeddingError, ProviderError) as exc:
            if exc.transient and task.request.retries < task.max_retries:
                raise task.retry(exc=exc, countdown=5 * 2**task.request.retries) from exc
            message = str(exc) if isinstance(exc, ProviderError) else "Document search is unavailable. Try again."
            mark_failed(run_id, message)
        except SoftTimeLimitExceeded:
            mark_failed(run_id, "The workflow exceeded its time limit. Try again.")
        except (CheckpointUnavailable, DatabaseUnavailable):
            raise
        except Exception:
            logger.exception("Workflow %s failed", run_id)
            mark_failed(run_id, "The workflow failed unexpectedly. Try again.")
            if task.request.is_eager:
                raise
        finally:
            if not WorkflowRun.objects.filter(pk=run_id, status__in=ACTIVE_STATUSES).exists():
                try:
                    saver.delete_thread(run_id)
                except Exception:
                    logger.exception("Could not remove workflow checkpoint for run %s", run_id)
