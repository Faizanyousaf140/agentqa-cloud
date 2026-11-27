"""A free, offline, deterministic embedder based on feature hashing.

HONEST DESCRIPTION: this is a *lexical* embedder. Texts that share words (and word pairs) land
close together; texts that mean the same thing with different words do not. It is good enough
to build and test the whole RAG pipeline without an API key, and it is a reasonable fallback for
keyword-heavy requirement documents. For semantic search, use the OpenAI provider.
"""

import hashlib
import math
import re
from collections import Counter

from langchain_core.embeddings import Embeddings

_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an and are as at be been by can do does for from has have if in into is it its of on or "
    "shall should that the their then there these this to was were will with would must may".split()
)
_SUFFIXES = ("ing", "edly", "ed", "es", "ly", "s")


def _stem(token: str) -> str:
    """Very light stemming so 'locked', 'locks' and 'locking' meet at 'lock'."""
    for suffix in _SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]


class HashingEmbeddings(Embeddings):
    model_name = "hashing-v1"

    def __init__(self, dimensions: int = 1536):
        self.dimensions = dimensions

    def _embed(self, text: str) -> list[float]:
        tokens = tokenize(text)
        # Single words plus adjacent pairs: pairs make "reset password" differ from "password reset policy".
        features = Counter(tokens) + Counter(f"{a} {b}" for a, b in zip(tokens, tokens[1:], strict=False))
        vector = [0.0] * self.dimensions
        for feature, count in features.items():
            digest = int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "big")
            sign = 1.0 if (digest >> 63) & 1 else -1.0  # signed hashing: collisions tend to cancel out
            weight = (1.0 + math.log(count)) * (0.6 if " " in feature else 1.0)
            vector[digest % self.dimensions] += sign * weight
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0.0:
            return vector  # no usable words: a zero vector (callers skip these)
        return [v / norm for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)
