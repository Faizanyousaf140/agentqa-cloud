"""Embedding providers behind one small interface.

Everything else in the project calls only embed_documents() / embed_query(). Adding a provider
means adding one branch in _backend(); no other code changes.

Errors are translated into two kinds so callers can decide what to do:
  transient  -> worth retrying (network problem, rate limit, provider outage)
  permanent  -> retrying will not help (bad key, bad request, misconfiguration)
Messages are generic on purpose: they must never contain keys or provider internals.
"""

import logging
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from langchain_core.embeddings import Embeddings

from .hashing import HashingEmbeddings

logger = logging.getLogger(__name__)

BATCH_SIZE = 64


class EmbeddingError(Exception):
    def __init__(self, message: str, *, transient: bool):
        super().__init__(message)
        self.transient = transient


@dataclass(frozen=True)
class Backend:
    embeddings: Embeddings
    model_name: str  # stored on every chunk; retrieval only compares vectors from the same model


def build_openai_embeddings(http_client=None) -> Embeddings:
    from langchain_openai import OpenAIEmbeddings  # imported lazily: only needed for this provider

    if not settings.OPENAI_API_KEY:
        raise ImproperlyConfigured("OPENAI_API_KEY must be set when EMBEDDINGS_PROVIDER=openai.")
    return OpenAIEmbeddings(
        model=settings.OPENAI_EMBEDDING_MODEL,
        dimensions=settings.EMBEDDING_DIMENSIONS,
        api_key=settings.OPENAI_API_KEY,
        check_embedding_ctx_length=False,  # skip client-side tokenisation (needs a vocabulary download)
        max_retries=0,  # retries are handled by the task queue with backoff
        timeout=30,
        http_client=http_client,
    )


def _backend(http_client=None) -> Backend:
    provider = settings.EMBEDDINGS_PROVIDER
    if provider == "hashing":
        return Backend(HashingEmbeddings(settings.EMBEDDING_DIMENSIONS), HashingEmbeddings.model_name)
    if provider == "openai":
        return Backend(build_openai_embeddings(http_client), f"openai:{settings.OPENAI_EMBEDDING_MODEL}")
    raise ImproperlyConfigured(f"Unknown EMBEDDINGS_PROVIDER {provider!r}. Use 'hashing' or 'openai'.")


def current_model_name() -> str:
    return _backend().model_name


def _translate(exc: Exception) -> EmbeddingError:
    try:
        import openai
    except ImportError:  # pragma: no cover
        return EmbeddingError("The embedding provider failed.", transient=False)
    transient_types = (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)
    if isinstance(exc, transient_types):
        return EmbeddingError("The embedding provider is temporarily unavailable.", transient=True)
    if isinstance(exc, openai.OpenAIError):
        return EmbeddingError("The embedding provider rejected the request.", transient=False)
    return EmbeddingError("The embedding provider failed.", transient=False)


def embed_documents(texts: list[str], *, http_client=None) -> tuple[list[list[float]], str]:
    backend = _backend(http_client)
    vectors: list[list[float]] = []
    try:
        for start in range(0, len(texts), BATCH_SIZE):
            vectors.extend(backend.embeddings.embed_documents(texts[start : start + BATCH_SIZE]))
    except ImproperlyConfigured:
        raise
    except Exception as exc:
        logger.warning("Embedding call failed: %s", type(exc).__name__)
        raise _translate(exc) from exc
    return vectors, backend.model_name


def embed_query(text: str, *, http_client=None) -> tuple[list[float], str]:
    backend = _backend(http_client)
    try:
        return backend.embeddings.embed_query(text), backend.model_name
    except ImproperlyConfigured:
        raise
    except Exception as exc:
        logger.warning("Embedding call failed: %s", type(exc).__name__)
        raise _translate(exc) from exc
