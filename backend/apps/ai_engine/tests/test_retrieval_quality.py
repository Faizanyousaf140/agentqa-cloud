"""Measures retrieval on the synthetic corpus. The numbers are printed (run with -s) and recorded in the README.

These tests are regression guards for the pipeline, NOT evidence of accuracy on real documents.
"""

import pytest
from django.urls import reverse

from apps.documents.tests.helpers import upload_file

from .fixtures.requirements_corpus import DOCUMENTS, QUESTIONS

pytestmark = pytest.mark.django_db


@pytest.fixture
def corpus_project(auth_client, project, settings):
    settings.CHUNK_SIZE, settings.CHUNK_OVERLAP = 300, 40
    for name, text in DOCUMENTS.items():
        r = auth_client.post(
            reverse("document-list", args=[project.id]), {"file": upload_file(name, text.encode())}, format="multipart"
        )
        assert r.data["index_status"] == "indexed", name
    return project


def ask(client, project, question, k=3):
    r = client.post(reverse("project-search", args=[project.id]), {"query": question, "k": k}, format="json")
    return [hit["excerpt"] for hit in r.data["results"]]


def metrics(client, project):
    found = {"keyword": [0, 0], "paraphrase": [0, 0]}
    rejected = [0, 0]
    misses = []
    for kind, question, expected in QUESTIONS:
        excerpts = ask(client, project, question)
        if kind == "unanswerable":
            rejected[1] += 1
            rejected[0] += not excerpts
            if excerpts:
                misses.append((kind, question))
        else:
            found[kind][1] += 1
            hit = any(expected in text for text in excerpts)
            found[kind][0] += hit
            if not hit:
                misses.append((kind, question))
    return found, rejected, misses


def test_retrieval_measurements(auth_client, corpus_project, capsys):
    found, rejected, misses = metrics(auth_client, corpus_project)
    with capsys.disabled():
        print("\n--- retrieval on the synthetic corpus (hashing-v1, k=3) ---")
        for kind, (hits, total) in found.items():
            print(f"{kind:12s} answer found in top 3: {hits}/{total}")
        print(f"{'unanswerable':12s} correctly returned nothing: {rejected[0]}/{rejected[1]}")
        for kind, question in misses:
            print(f"  miss [{kind}] {question}")

    # Guards: these must not get worse. (Paraphrase is intentionally not asserted:
    # a lexical embedder is expected to be weak there, and that is the reason for the OpenAI provider.)
    assert found["keyword"][0] == found["keyword"][1]
    assert rejected[0] == rejected[1]
