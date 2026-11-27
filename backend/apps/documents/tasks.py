"""Background jobs for documents. Statuses live on the Document row, never in the task result."""

import logging

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.utils import timezone

from apps.ai_engine.embeddings import EmbeddingError
from apps.ai_engine.indexing import mark_index_failed

from .models import Document
from .pipeline import run_pipeline

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_document_task(self, document_id: int) -> None:
    """Extract and index one document. Safe to run more than once for the same document.

    Re-runs happen on purpose: a retry after a provider error, or a redelivery after a worker
    crash (acks_late). A document whose text is already extracted skips straight to indexing.
    """
    document = Document.objects.filter(pk=document_id).first()
    if document is None:
        logger.info("Document %s no longer exists; nothing to do", document_id)
        return  # deleted while the job was waiting in the queue

    try:
        run_pipeline(document, raise_transient=True)
    except EmbeddingError as exc:  # only transient errors reach here; permanent ones are recorded
        attempt = self.request.retries + 1
        if self.request.retries >= self.max_retries:
            logger.error("Document %s: giving up after %d attempts", document_id, attempt)
            mark_index_failed(document, f"{exc} Gave up after {attempt} attempts. You can retry indexing.")
            return
        delay = min(60, 5 * 2**self.request.retries)  # 5s, 10s, 20s ... capped at 60s
        logger.warning("Document %s: transient embedding error, retry %d in %ds", document_id, attempt, delay)
        raise self.retry(exc=exc, countdown=delay) from exc
    except SoftTimeLimitExceeded:
        logger.error("Document %s: processing exceeded the time limit", document_id)
        _mark_failed(document, "Processing took too long and was stopped.")
    except Exception:
        # Anything unforeseen. Never leave the user looking at a document stuck in "processing".
        logger.exception("Document %s: processing failed unexpectedly", document_id)
        _mark_failed(document, "Processing failed unexpectedly. Please upload the file again.")
        if self.request.is_eager:
            raise  # inline mode (tests, development): let the bug be seen instead of hiding it


def _mark_failed(document: Document, message: str) -> None:
    document.status = Document.Status.FAILED
    document.error_message = message
    document.index_status = Document.IndexStatus.SKIPPED
    document.processed_at = timezone.now()
    document.save(update_fields=["status", "error_message", "index_status", "processed_at"])
