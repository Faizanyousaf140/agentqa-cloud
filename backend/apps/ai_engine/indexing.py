"""Turn a processed document into searchable chunks."""

import logging

from django.db import transaction
from django.utils import timezone

from apps.documents.models import Document

from .chunking import split_document
from .embeddings import embed_documents
from .models import DocumentChunk

logger = logging.getLogger(__name__)


def index_document(document: Document, *, http_client=None) -> int:
    """Split, embed and store the chunks of a document. Returns the number of chunks.

    Old chunks are replaced in one transaction, so a failure never leaves a half-indexed document.
    Raises EmbeddingError (transient or permanent) if the provider fails; the caller decides
    whether to retry.
    """
    document.index_status = Document.IndexStatus.INDEXING
    document.index_error = ""
    document.save(update_fields=["index_status", "index_error"])

    chunks = split_document(document.extracted_text, document.file_type)
    vectors, model_name = embed_documents([c.content for c in chunks], http_client=http_client)

    rows = [
        DocumentChunk(
            project_id=document.project_id,
            document=document,
            index=c.index,
            content=c.content,
            char_start=c.start,
            char_end=c.end,
            embedding=vector,
            embedding_model=model_name,
        )
        for c, vector in zip(chunks, vectors, strict=True)
        if any(vector)  # a zero vector (no usable words) cannot be compared, so it is not stored
    ]
    with transaction.atomic():
        DocumentChunk.objects.filter(document=document).delete()
        DocumentChunk.objects.bulk_create(rows)
        document.index_status = Document.IndexStatus.INDEXED
        document.chunk_count = len(rows)
        document.indexed_at = timezone.now()
        document.save(update_fields=["index_status", "chunk_count", "indexed_at"])
    logger.info("Indexed document %s into %d chunks", document.pk, len(rows))
    return len(rows)


def mark_index_failed(document: Document, message: str) -> None:
    document.index_status = Document.IndexStatus.FAILED
    document.index_error = message
    document.save(update_fields=["index_status", "index_error"])
