"""Find the passages of ONE project that best match a question, with citations."""

from dataclasses import dataclass

from django.conf import settings
from pgvector.django import CosineDistance

from apps.projects.models import Project

from .embeddings import embed_query
from .models import DocumentChunk

EXCERPT_CHARS = 400


@dataclass(frozen=True)
class Hit:
    chunk: DocumentChunk
    score: float  # cosine similarity: 1.0 identical direction, about 0 unrelated

    def citation(self) -> dict:
        c = self.chunk
        return {
            "document_id": c.document_id,
            "document_name": c.document.original_filename,
            "chunk_id": c.pk,
            "chunk_index": c.index,
            "char_start": c.char_start,
            "char_end": c.char_end,
            "excerpt": c.content[:EXCERPT_CHARS],
            "score": round(self.score, 4),
        }


def search(
    project: Project, query: str, *, k: int | None = None, min_score: float | None = None, http_client=None
) -> list[Hit]:
    """Top-k chunks of `project` by similarity. May return fewer than k, or none.

    Returning nothing is a feature: a grounded answer must be able to say "the documents do not
    cover this" instead of being handed unrelated text.
    """
    k = min(k or settings.RETRIEVAL_DEFAULT_K, settings.RETRIEVAL_MAX_K)
    threshold = settings.RETRIEVAL_MIN_SCORE if min_score is None else min_score
    vector, model_name = embed_query(query, http_client=http_client)
    if not any(vector):
        return []  # the question has no usable words

    rows = (
        DocumentChunk.objects.filter(project=project, embedding_model=model_name)  # tenant + model filter
        .select_related("document")
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance", "id")[:k]
    )
    hits = [Hit(chunk=row, score=1.0 - float(row.distance)) for row in rows]
    return [hit for hit in hits if hit.score >= threshold]
