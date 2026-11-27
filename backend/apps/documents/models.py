import os
import uuid

from django.conf import settings
from django.db import models


def document_upload_path(instance, filename: str) -> str:
    """Stored name is random: the user-supplied filename never touches the filesystem."""
    ext = os.path.splitext(filename)[1].lower()
    return f"documents/{instance.project_id}/{uuid.uuid4().hex}{ext}"


class Document(models.Model):
    class FileType(models.TextChoices):
        PDF = "pdf", "PDF"
        TXT = "txt", "Plain text"
        MD = "md", "Markdown"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    class IndexStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        INDEXING = "indexing", "Indexing"
        INDEXED = "indexed", "Indexed"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"  # nothing to index, e.g. the text could not be extracted

    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="documents")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    file = models.FileField(upload_to=document_upload_path)
    original_filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=8, choices=FileType.choices)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(blank=True)
    extracted_text = models.TextField(blank=True)
    # Second stage: splitting into chunks and embedding them for retrieval (see apps.ai_engine).
    index_status = models.CharField(max_length=16, choices=IndexStatus.choices, default=IndexStatus.PENDING)
    index_error = models.TextField(blank=True)
    chunk_count = models.PositiveIntegerField(default=0)
    indexed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["project", "sha256"], name="unique_document_content_per_project"),
        ]

    def __str__(self):
        return self.original_filename
