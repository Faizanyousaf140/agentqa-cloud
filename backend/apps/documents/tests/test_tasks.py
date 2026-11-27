import os
from unittest import mock

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings
from django.urls import reverse
from kombu.exceptions import OperationalError

from apps.ai_engine import indexing
from apps.ai_engine.embeddings import EmbeddingError
from apps.documents import pipeline, services, tasks
from apps.documents.models import Document

from .helpers import upload_file

pytestmark = pytest.mark.django_db

TEXT = b"REQ-1: Users can reset their password by email. The link expires after 24 hours."


def post(client, project, name="reqs.md", content=TEXT):
    return client.post(
        reverse("document-list", args=[project.id]), {"file": upload_file(name, content)}, format="multipart"
    )


def flaky_embedder(failures: int, *, transient=True):
    """Fails `failures` times, then behaves normally. `.calls` counts every attempt."""
    real = indexing.embed_documents

    def embed(texts, **kwargs):
        embed.calls += 1
        if embed.calls <= failures:
            raise EmbeddingError("The embedding provider is temporarily unavailable.", transient=transient)
        return real(texts, **kwargs)

    embed.calls = 0
    return embed


# --- retries ---------------------------------------------------------------------------


def test_a_transient_provider_error_is_retried_and_then_succeeds(auth_client, project):
    embed = flaky_embedder(failures=2)
    with mock.patch.object(indexing, "embed_documents", embed):
        data = post(auth_client, project).data
    assert embed.calls == 3
    assert (data["status"], data["index_status"]) == ("processed", "indexed")
    assert data["chunk_count"] >= 1 and data["index_error"] == ""


def test_retries_do_not_extract_the_text_again(auth_client, project):
    with (
        mock.patch.object(indexing, "embed_documents", flaky_embedder(failures=2)),
        mock.patch.object(pipeline, "process_document", wraps=pipeline.process_document) as extract,
    ):
        post(auth_client, project)
    assert extract.call_count == 1


def test_it_gives_up_after_the_retry_limit_and_says_so(auth_client, project):
    embed = flaky_embedder(failures=99)
    with mock.patch.object(indexing, "embed_documents", embed):
        data = post(auth_client, project).data
    assert embed.calls == tasks.MAX_RETRIES + 1  # the first try plus three retries
    assert (data["status"], data["index_status"]) == ("processed", "failed")
    assert "Gave up after 4 attempts" in data["index_error"]


def test_a_permanent_provider_error_is_not_retried(auth_client, project):
    embed = flaky_embedder(failures=99, transient=False)
    with mock.patch.object(indexing, "embed_documents", embed):
        data = post(auth_client, project).data
    assert embed.calls == 1
    assert data["index_status"] == "failed"


# --- other task behaviour ----------------------------------------------------------------


def test_a_task_for_a_deleted_document_does_nothing():
    assert tasks.process_document_task.apply(args=[999999]).get() is None


def test_a_time_limit_marks_the_document_failed_instead_of_hanging(auth_client, project):
    with mock.patch.object(pipeline, "process_document", side_effect=SoftTimeLimitExceeded()):
        data = post(auth_client, project).data
    assert data["status"] == "failed" and "took too long" in data["error_message"]
    assert data["index_status"] == "skipped"


def test_a_bug_inside_the_task_is_not_swallowed_when_running_inline(auth_client, project):
    client = auth_client
    client.raise_request_exception = False
    with mock.patch.object(pipeline, "process_document", side_effect=RuntimeError("boom")):
        response = post(client, project)
    assert response.status_code == 500  # not a misleading "processing unavailable"
    doc = Document.objects.get(project=project)  # the upload is kept, and not stuck in "processing"
    assert doc.status == "failed" and doc.index_status == "skipped"


def test_a_worker_never_leaves_a_document_stuck_after_an_unexpected_error(auth_client, project):
    doc = Document.objects.get(pk=post(auth_client, project).data["id"])
    Document.objects.filter(pk=doc.pk).update(status="pending", index_status="pending")
    with mock.patch.object(pipeline, "process_document", side_effect=RuntimeError("internal detail: /srv/secret/path")):
        tasks.process_document_task(doc.pk)  # called directly, like a real worker: no exception escapes
    doc.refresh_from_db()
    assert doc.status == "failed" and doc.index_status == "skipped"
    assert "Processing failed unexpectedly" in doc.error_message
    assert "secret" not in doc.error_message  # the user sees a generic message, never internals


def test_a_missing_stored_file_is_reported_clearly(auth_client, project):
    doc = Document.objects.get(pk=post(auth_client, project).data["id"])
    doc.file.storage.delete(doc.file.name)  # e.g. the worker cannot see the API's upload storage
    Document.objects.filter(pk=doc.pk).update(status="pending", index_status="pending")
    tasks.process_document_task(doc.pk)
    doc.refresh_from_db()
    assert doc.status == "failed" and "could not be found" in doc.error_message
    assert doc.index_status == "skipped"


# --- the queue itself is down ---------------------------------------------------------------


def test_when_the_broker_is_down_the_upload_is_refused_and_nothing_is_left_behind(auth_client, project):
    with mock.patch.object(tasks.process_document_task, "delay", side_effect=OperationalError("redis down")):
        r = post(auth_client, project)
    assert r.status_code == 503 and r.data["error"]["code"] == "processing_unavailable"
    assert Document.objects.count() == 0
    folder = os.path.join(settings.MEDIA_ROOT, "documents", str(project.id))
    assert [name for _, _, files in os.walk(folder) for name in files] == []  # the stored file was removed too
    # and the same file can be uploaded again once the queue is back
    assert post(auth_client, project).status_code == 201


# --- re-indexing --------------------------------------------------------------------------


def test_a_failed_index_can_be_retried_without_uploading_again(auth_client, project):
    with mock.patch.object(indexing, "embed_documents", flaky_embedder(failures=99, transient=False)):
        data = post(auth_client, project).data
    assert data["index_status"] == "failed"

    r = auth_client.post(reverse("document-reindex", args=[project.id, data["id"]]))  # provider is healthy now
    assert r.status_code == 202
    assert (r.data["index_status"], r.data["index_error"]) == ("indexed", "")
    assert r.data["chunk_count"] >= 1


@pytest.mark.parametrize("name,content", [("ok.md", TEXT)])
def test_reindexing_an_already_indexed_document_is_a_conflict(auth_client, project, name, content):
    data = post(auth_client, project, name, content).data
    r = auth_client.post(reverse("document-reindex", args=[project.id, data["id"]]))
    assert r.status_code == 409 and r.data["error"]["code"] == "invalid_state"


def test_reindexing_someone_elses_document_is_a_404(auth_client, other_client, project):
    data = post(auth_client, project).data
    assert other_client.post(reverse("document-reindex", args=[project.id, data["id"]])).status_code == 404


def test_reindex_when_the_broker_is_down_is_a_clean_503(auth_client, project):
    with mock.patch.object(indexing, "embed_documents", flaky_embedder(failures=99, transient=False)):
        data = post(auth_client, project).data
    with mock.patch.object(services, "enqueue_processing", side_effect=OperationalError("down")):
        r = auth_client.post(reverse("document-reindex", args=[project.id, data["id"]]))
    assert r.status_code == 503
