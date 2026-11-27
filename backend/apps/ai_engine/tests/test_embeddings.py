import json
import math

import httpx
import pytest
from django.core.exceptions import ImproperlyConfigured

from apps.ai_engine.embeddings import EmbeddingError, embed_documents, embed_query
from apps.ai_engine.embeddings.hashing import HashingEmbeddings, tokenize


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


# --- the offline hashing embedder ----------------------------------------------------


def test_hashing_is_deterministic_normalised_and_the_right_size():
    emb = HashingEmbeddings(1536)
    a, b = emb.embed_query("Users can reset their password"), emb.embed_query("Users can reset their password")
    assert a == b
    assert len(a) == 1536
    assert math.isclose(math.sqrt(sum(v * v for v in a)), 1.0, rel_tol=1e-9)


def test_similar_texts_score_higher_than_unrelated_texts():
    emb = HashingEmbeddings()
    q = emb.embed_query("password reset link expires")
    near = emb.embed_documents(["A password reset link is emailed and expires after 24 hours."])[0]
    far = emb.embed_documents(["Refunds are issued to the original payment method."])[0]
    assert cosine(q, near) > 0.3 > cosine(q, far)


def test_light_stemming_connects_word_forms():
    assert tokenize("locked locks locking") == ["lock", "lock", "lock"]


def test_text_without_usable_words_gives_a_zero_vector():
    assert not any(HashingEmbeddings().embed_query("the of and to"))


# --- provider selection and errors ---------------------------------------------------


def test_unknown_provider_is_a_clear_configuration_error(settings):
    settings.EMBEDDINGS_PROVIDER = "magic"
    with pytest.raises(ImproperlyConfigured, match="magic"):
        embed_query("hello")


def test_openai_provider_requires_a_key(settings):
    settings.EMBEDDINGS_PROVIDER, settings.OPENAI_API_KEY = "openai", ""
    with pytest.raises(ImproperlyConfigured, match="OPENAI_API_KEY"):
        embed_query("hello")


# --- OpenAI wiring, tested against a MOCK server (no real API call is made) ----------


def mock_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def ok_handler(captured):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        captured.append((request, body))
        inputs = body["input"] if isinstance(body["input"], list) else [body["input"]]
        data = [{"object": "embedding", "index": i, "embedding": [0.5] * 1536} for i in range(len(inputs))]
        return httpx.Response(
            200,
            json={
                "object": "list",
                "data": data,
                "model": body["model"],
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            },
        )

    return handler


def test_openai_request_is_built_correctly(settings):
    settings.EMBEDDINGS_PROVIDER, settings.OPENAI_API_KEY = "openai", "sk-test-key-not-real"
    captured = []
    vectors, model = embed_documents(["first passage", "second passage"], http_client=mock_client(ok_handler(captured)))
    request, body = captured[0]
    assert model == "openai:text-embedding-3-small"
    assert len(vectors) == 2 and len(vectors[0]) == 1536
    assert body["model"] == "text-embedding-3-small" and body["dimensions"] == 1536
    assert body["input"] == ["first passage", "second passage"]
    assert request.headers["authorization"] == "Bearer sk-test-key-not-real"


@pytest.mark.parametrize(
    ("status", "transient"),
    [(429, True), (500, True), (503, True), (401, False), (400, False)],
)
def test_openai_errors_are_classified_and_never_leak_the_key(settings, status, transient):
    settings.EMBEDDINGS_PROVIDER, settings.OPENAI_API_KEY = "openai", "sk-secret-value-123"
    client = mock_client(
        lambda request: httpx.Response(status, json={"error": {"message": "sk-secret-value-123 is bad"}})
    )
    with pytest.raises(EmbeddingError) as excinfo:
        embed_documents(["x"], http_client=client)
    assert excinfo.value.transient is transient
    assert "sk-secret" not in str(excinfo.value)


def test_network_failure_is_transient(settings):
    settings.EMBEDDINGS_PROVIDER, settings.OPENAI_API_KEY = "openai", "sk-test"

    def handler(request):
        raise httpx.ConnectError("connection refused")

    with pytest.raises(EmbeddingError) as excinfo:
        embed_query("hello", http_client=mock_client(handler))
    assert excinfo.value.transient is True


def test_large_inputs_are_sent_in_batches(settings):
    settings.EMBEDDINGS_PROVIDER, settings.OPENAI_API_KEY = "openai", "sk-test"
    captured = []
    vectors, _ = embed_documents([f"passage {i}" for i in range(150)], http_client=mock_client(ok_handler(captured)))
    assert len(vectors) == 150
    assert [len(body["input"]) for _, body in captured] == [64, 64, 22]
