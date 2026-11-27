"""The full processing pipeline for an uploaded document.

   extract text  ->  split into chunks  ->  embed  ->  store

Stage 1 (extraction) lives in services.process_document. Stage 2 (indexing) lives in ai_engine.
This module only connects them and decides what to do when stage 2 fails.
"""

import logging

from apps.ai_engine.embeddings import EmbeddingError
from apps.ai_engine.indexing import index_document, mark_index_failed

from .models import Document
from .services import process_document

logger = logging.getLogger(__name__)


def run_pipeline(document: Document, *, raise_transient: bool = False) -> Document:
    """Process then index a document.

    A text-extraction failure ends the pipeline: the document is "failed" and not indexed.
    An embedding failure leaves the extracted text in place and marks only the index as failed.
    With raise_transient=True, temporary provider errors are re-raised so a task queue can retry;
    otherwise they are recorded as a failure.
    """
    if document.status != Document.Status.PROCESSED:  # a retry or a reindex must not extract twice
        process_document(document)
    if document.status != Document.Status.PROCESSED:
        document.index_status = Document.IndexStatus.SKIPPED
        document.save(update_fields=["index_status"])
        return document

    try:
        index_document(document)
    except EmbeddingError as exc:
        if exc.transient and raise_transient:
            raise
        logger.warning("Indexing failed for document %s: %s", document.pk, exc)
        mark_index_failed(document, str(exc))
    return document
