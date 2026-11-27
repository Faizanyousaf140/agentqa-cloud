from django.db import models
from pgvector.django import VectorField


class DocumentChunk(models.Model):
    """A passage of a document plus its embedding. The unit of retrieval and of citation."""

    # Denormalised from document.project on purpose: every retrieval query filters on it,
    # which keeps tenant isolation a single indexed condition.
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="chunks")
    document = models.ForeignKey("documents.Document", on_delete=models.CASCADE, related_name="chunks")
    index = models.PositiveIntegerField()  # position inside the document, starting at 0
    content = models.TextField()
    char_start = models.PositiveIntegerField()  # offsets into Document.extracted_text
    char_end = models.PositiveIntegerField()
    embedding = VectorField(dimensions=1536)
    # Vectors from different models are NOT comparable, so retrieval only uses one model at a time.
    embedding_model = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document_id", "index"]
        constraints = [
            models.UniqueConstraint(fields=["document", "index"], name="unique_chunk_index_per_document"),
        ]
        indexes = [
            # Searches are exact scans of ONE project's chunks, so a plain index on the filter is enough.
            # (An approximate HNSW index plus a tenant filter can silently return too few results.)
            models.Index(fields=["project", "embedding_model"], name="chunk_project_model_idx"),
        ]

    def __str__(self):
        return f"{self.document_id}#{self.index}"
