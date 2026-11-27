from unittest import mock

import pytest
from django.urls import reverse
from rest_framework.throttling import SimpleRateThrottle

from apps.ai_engine import indexing
from apps.ai_engine.embeddings import EmbeddingError
from apps.ai_engine.models import DocumentChunk
from apps.documents.models import Document
from apps.documents.pipeline import run_pipeline
from apps.documents.tests.helpers import make_blank_pdf, upload_file

pytestmark = pytest.mark.django_db

AUTH_TEXT = (
    b"REQ-AUTH-2: After 5 consecutive failed login attempts the account is locked for 15 minutes.\n\n"
    b"REQ-AUTH-3: A password reset link is emailed to the user and expires after 24 hours.\n"
)
SHOP_TEXT = b"REQ-PAY-2: A card is charged exactly once per order, even if the customer double-clicks the pay button.\n"


def upload(client, project, name, content):
    r = client.post(
        reverse("document-list", args=[project.id]), {"file": upload_file(name, content)}, format="multipart"
    )
    assert r.status_code == 201, r.data
    return r.data


def search(client, project, query, **extra):
    return client.post(reverse("project-search", args=[project.id]), {"query": query, **extra}, format="json")


# --- indexing ------------------------------------------------------------------------


def test_upload_creates_chunks_and_marks_the_document_indexed(auth_client, project):
    data = upload(auth_client, project, "auth.md", AUTH_TEXT)
    assert (data["status"], data["index_status"]) == ("processed", "indexed")
    assert data["chunk_count"] >= 1
    chunks = DocumentChunk.objects.filter(document_id=data["id"])
    assert chunks.count() == data["chunk_count"]
    assert all(c.project_id == project.id and c.embedding_model == "hashing-v1" for c in chunks)


def test_chunk_offsets_point_into_the_stored_text(auth_client, project, settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 120, 20
    data = upload(auth_client, project, "auth.md", AUTH_TEXT)
    doc = Document.objects.get(pk=data["id"])
    assert data["chunk_count"] > 1
    for chunk in doc.chunks.all():
        assert doc.extracted_text[chunk.char_start : chunk.char_end] == chunk.content


def test_documents_that_failed_extraction_are_not_indexed(auth_client, project):
    data = upload(auth_client, project, "scan.pdf", make_blank_pdf())
    assert (data["status"], data["index_status"], data["chunk_count"]) == ("failed", "skipped", 0)
    assert DocumentChunk.objects.count() == 0


def test_reindexing_replaces_chunks_instead_of_duplicating_them(auth_client, project):
    doc = Document.objects.get(pk=upload(auth_client, project, "auth.md", AUTH_TEXT)["id"])
    first_ids = set(doc.chunks.values_list("id", flat=True))
    indexing.index_document(doc)
    second_ids = set(doc.chunks.values_list("id", flat=True))
    assert len(second_ids) == len(first_ids) and first_ids.isdisjoint(second_ids)


def test_deleting_a_document_deletes_its_chunks(auth_client, project):
    data = upload(auth_client, project, "auth.md", AUTH_TEXT)
    assert auth_client.delete(reverse("document-detail", args=[project.id, data["id"]])).status_code == 204
    assert DocumentChunk.objects.count() == 0


def test_deleting_a_project_deletes_its_chunks(auth_client, project):
    upload(auth_client, project, "auth.md", AUTH_TEXT)
    auth_client.delete(reverse("project-detail", args=[project.id]))
    assert DocumentChunk.objects.count() == 0


# --- provider failures ---------------------------------------------------------------


def failing(transient):
    def boom(*args, **kwargs):
        raise EmbeddingError("The embedding provider is temporarily unavailable.", transient=transient)

    return boom


@pytest.mark.parametrize("transient", [True, False])
def test_provider_failure_keeps_the_text_and_marks_only_the_index_failed(auth_client, project, transient):
    with mock.patch.object(indexing, "embed_documents", failing(transient)):
        data = upload(auth_client, project, "auth.md", AUTH_TEXT)
    assert (data["status"], data["index_status"]) == ("processed", "failed")
    assert data["index_error"] and "text_preview" in data and data["chunk_count"] == 0
    assert DocumentChunk.objects.count() == 0


def test_a_failed_reindex_keeps_the_previous_chunks(auth_client, project):
    doc = Document.objects.get(pk=upload(auth_client, project, "auth.md", AUTH_TEXT)["id"])
    before = doc.chunks.count()
    with mock.patch.object(indexing, "embed_documents", failing(True)), pytest.raises(EmbeddingError):
        indexing.index_document(doc)
    assert doc.chunks.count() == before  # nothing was deleted before the new vectors were ready


def test_transient_errors_can_be_raised_for_a_task_queue_to_retry(auth_client, project):
    doc = Document.objects.get(pk=upload(auth_client, project, "auth.md", AUTH_TEXT)["id"])
    with mock.patch.object(indexing, "embed_documents", failing(True)), pytest.raises(EmbeddingError):
        run_pipeline(doc, raise_transient=True)


# --- search API ----------------------------------------------------------------------


def test_search_returns_cited_passages(auth_client, project):
    data = upload(auth_client, project, "auth.md", AUTH_TEXT)
    r = search(auth_client, project, "account locked after failed login attempts")
    assert r.status_code == 200
    assert r.data["embedding_model"] == "hashing-v1"
    top = r.data["results"][0]
    assert top["document_id"] == data["id"] and top["document_name"] == "auth.md"
    assert "failed login attempts" in top["excerpt"]
    assert set(top) == {
        "document_id",
        "document_name",
        "chunk_id",
        "chunk_index",
        "char_start",
        "char_end",
        "excerpt",
        "score",
    }
    doc = Document.objects.get(pk=data["id"])
    assert doc.extracted_text[top["char_start"] : top["char_end"]].startswith(top["excerpt"][:40])


def test_irrelevant_questions_return_nothing_rather_than_unrelated_text(auth_client, project):
    upload(auth_client, project, "auth.md", AUTH_TEXT)
    assert search(auth_client, project, "how to bake sourdough bread").data["results"] == []


def test_question_with_no_usable_words_returns_nothing(auth_client, project):
    upload(auth_client, project, "auth.md", AUTH_TEXT)
    assert search(auth_client, project, "the of and to").data["results"] == []


def test_search_in_a_project_without_documents_is_empty(auth_client, project):
    r = search(auth_client, project, "anything at all")
    assert r.status_code == 200 and r.data["results"] == []


def test_k_limits_the_number_of_results(auth_client, project, settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 120, 0
    upload(auth_client, project, "auth.md", AUTH_TEXT * 3 + b" REQ-AUTH-9 failed login attempts locked account")
    assert len(search(auth_client, project, "failed login attempts locked account", k=2).data["results"]) <= 2


@pytest.mark.parametrize(
    "body",
    [{}, {"query": ""}, {"query": "   "}, {"query": "x" * 501}, {"query": "ok", "k": 0}, {"query": "ok", "k": 21}],
)
def test_invalid_search_requests_are_rejected(auth_client, project, body):
    r = auth_client.post(reverse("project-search", args=[project.id]), body, format="json")
    assert r.status_code == 400 and r.data["error"]["code"] == "invalid"


def test_search_requires_authentication(api_client, project):
    assert search(api_client, project, "login").status_code == 401


def test_search_is_rate_limited(auth_client, project):
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"search": "2/min"}):
        codes = [search(auth_client, project, "login").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_provider_outage_gives_a_clean_503(auth_client, project):
    with mock.patch("apps.ai_engine.retrieval.embed_query", failing(True)):
        r = search(auth_client, project, "login")
    assert r.status_code == 503 and r.data["error"]["code"] == "embedding_unavailable"
    assert "provider" not in r.data["error"]["message"].lower()


# --- tenant isolation and model separation ---------------------------------------------


def test_search_never_returns_another_users_documents(auth_client, other_client, project, other_project):
    mine = upload(auth_client, project, "mine.md", SHOP_TEXT)
    theirs = upload(other_client, other_project, "theirs.md", SHOP_TEXT)  # identical text
    mine_hits = search(auth_client, project, "card charged exactly once").data["results"]
    their_hits = search(other_client, other_project, "card charged exactly once").data["results"]
    assert {h["document_id"] for h in mine_hits} == {mine["id"]}
    assert {h["document_id"] for h in their_hits} == {theirs["id"]}


def test_searching_someone_elses_project_is_a_404(other_client, project, auth_client):
    upload(auth_client, project, "mine.md", SHOP_TEXT)
    r = search(other_client, project, "card charged exactly once")
    assert r.status_code == 404


def test_vectors_from_a_different_model_are_never_compared(auth_client, project):
    data = upload(auth_client, project, "shop.md", SHOP_TEXT)
    DocumentChunk.objects.filter(document_id=data["id"]).update(embedding_model="some-other-model")
    assert search(auth_client, project, "card charged exactly once").data["results"] == []  # stale vectors are ignored
