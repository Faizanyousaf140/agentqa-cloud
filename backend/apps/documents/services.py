import hashlib
import logging

from celery.result import EagerResult
from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError as BrokerUnavailable
from rest_framework import serializers

from .exceptions import ProcessingUnavailable
from .extraction import ExtractionError, extract_text
from .models import Document
from .validators import safe_filename, validate_upload

logger = logging.getLogger(__name__)


def _sha256(uploaded) -> str:
    digest = hashlib.sha256()
    for chunk in uploaded.chunks():
        digest.update(chunk)
    uploaded.seek(0)
    return digest.hexdigest()


def create_document(*, project, user, uploaded_file) -> Document:
    """Validate, store and process an upload.

    Invalid files raise a validation error (HTTP 400) and are never stored.
    Valid files whose text cannot be extracted are stored with status="failed" and a reason.
    """
    file_type = validate_upload(uploaded_file)
    digest = _sha256(uploaded_file)
    if Document.objects.filter(project=project, sha256=digest).exists():
        raise serializers.ValidationError("This file was already uploaded to this project.")

    document = Document.objects.create(
        project=project,
        uploaded_by=user,
        file=uploaded_file,
        original_filename=safe_filename(uploaded_file.name),
        file_type=file_type,
        size_bytes=uploaded_file.size,
        sha256=digest,
    )
    try:
        enqueue_processing(document)
    except BrokerUnavailable:
        # The broker is unreachable. Do not leave a document that will never be processed:
        # remove it (the signal deletes the file too) and tell the client to try again.
        logger.exception("Could not queue document %s for processing", document.pk)
        document.delete()
        raise ProcessingUnavailable() from None
    document.refresh_from_db()  # already finished if tasks run inline (tests, development without Redis)
    return document


def enqueue_processing(document: Document) -> None:
    """Hand the document to the worker. Only call this when the row is already committed."""
    from .tasks import process_document_task

    result = process_document_task.delay(document.pk)
    # Inline mode only (tests, development without Redis): do not let a bug inside the task pass silently.
    if isinstance(result, EagerResult) and result.failed():
        raise result.result


def process_document(document: Document) -> Document:
    """pending -> processing -> processed | failed"""
    document.status = Document.Status.PROCESSING
    document.error_message = ""
    document.save(update_fields=["status", "error_message"])
    try:
        with document.file.open("rb") as handle:
            text = extract_text(document.file_type, handle)
    except FileNotFoundError:
        # Usually a deployment problem: the worker and the API must see the same upload storage.
        logger.error("Stored file for document %s is missing from storage", document.pk)
        document.status = Document.Status.FAILED
        document.error_message = "The stored file could not be found. Please upload it again."
        document.extracted_text = ""
    except ExtractionError as exc:
        document.status = Document.Status.FAILED
        document.error_message = str(exc)
        document.extracted_text = ""
    else:
        document.status = Document.Status.PROCESSED
        document.extracted_text = text
    document.processed_at = timezone.now()
    with transaction.atomic():
        document.save(update_fields=["status", "error_message", "extracted_text", "processed_at"])
    return document
