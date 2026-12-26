import hashlib
import logging
import math
import re
from collections import Counter

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for",
    "from", "have", "i", "in", "is", "it", "me", "my", "of", "on", "or",
    "our", "please", "the", "this", "that", "to", "was", "we", "with", "you",
    "your",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        return [v / norm for v in vec]
    return vec


def _fit_dimensions(vec: list[float], target_dim: int) -> list[float]:
    if len(vec) == target_dim:
        return _l2_normalize(vec)
    if len(vec) > target_dim:
        trimmed = vec[:target_dim]
    else:
        trimmed = list(vec) + [0.0] * (target_dim - len(vec))
    return _l2_normalize(trimmed)


def local_hash_embed(text: str, dimensions: int = 384) -> list[float]:
    """Deterministic L2-normalized local embedding (zero external API / OpenAI deps).

    Combines stemmed-lite unigrams, bigrams, and character 4-grams with signed
    feature hashing so semantically related policy/support terms align reliably
    across both PostgreSQL pgvector and SQLite test environments.
    """
    raw_tokens = _TOKEN_RE.findall(text.lower())
    tokens = [t for t in raw_tokens if len(t) > 1 and t not in _STOP_WORDS]
    if not tokens:
        tokens = raw_tokens or ["empty"]

    # Lightweight suffix normalization for better recall (charged/charge, refunds/refund)
    stems = []
    for tok in tokens:
        stem = tok
        for suffix in ("ation", "ment", "ness", "ing", "ied", "ies", "ed", "es", "s"):
            if len(stem) > len(suffix) + 3 and stem.endswith(suffix):
                stem = stem[: -len(suffix)]
                break
        stems.append(stem)

    features: Counter[str] = Counter()
    for tok in tokens:
        features[f"tok:{tok}"] += 1.5
    for stem in stems:
        features[f"stem:{stem}"] += 2.0
    for i in range(len(stems) - 1):
        features[f"bi:{stems[i]}_{stems[i + 1]}"] += 1.25
    for stem in stems:
        if len(stem) >= 4:
            for i in range(len(stem) - 3):
                features[f"c4:{stem[i:i+4]}"] += 0.35

    vec = [0.0] * dimensions
    for feature, weight in features.items():
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % dimensions
        sign = 1.0 if ((h >> 63) & 1) == 0 else -1.0
        vec[idx] += sign * (1.0 + math.log(1.0 + weight))

    return _l2_normalize(vec)


class EmbeddingService:
    """Provides non-OpenAI embeddings (Gemini when configured, local fallback)."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def dimensions(self) -> int:
        return self.settings.embedding_dimensions

    @property
    def provider_name(self) -> str:
        return self.settings.resolved_embedding_provider

    @property
    def model_label(self) -> str:
        if self.provider_name == "gemini":
            return f"gemini:{self.settings.gemini_embedding_model}"
        return f"local-hash-{self.dimensions}"

    def _build_gemini_client(self, task_type: str):
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=self.settings.gemini_embedding_model,
            google_api_key=self.settings.gemini_api_key,
            task_type=task_type,
            output_dimensionality=self.dimensions,
        )

    def embed_texts(self, texts: list[str]) -> tuple[list[list[float]], str]:
        if not texts:
            return [], self.model_label

        if self.provider_name == "gemini" and self.settings.gemini_api_key.strip():
            try:
                client = self._build_gemini_client("RETRIEVAL_DOCUMENT")
                raw_vectors = client.embed_documents(
                    texts, output_dimensionality=self.dimensions
                )
                return (
                    [_fit_dimensions(v, self.dimensions) for v in raw_vectors],
                    self.model_label,
                )
            except Exception as exc:
                logger.warning(
                    "Gemini embedding call failed (%s); falling back to local embeddings.",
                    exc,
                )

        vectors = [local_hash_embed(text, self.dimensions) for text in texts]
        return vectors, f"local-hash-{self.dimensions}"

    def embed_query_with_model(self, query: str) -> tuple[list[float], str]:
        if self.provider_name == "gemini" and self.settings.gemini_api_key.strip():
            try:
                client = self._build_gemini_client("RETRIEVAL_QUERY")
                raw_vec = client.embed_query(
                    query, output_dimensionality=self.dimensions
                )
                return _fit_dimensions(raw_vec, self.dimensions), self.model_label
            except Exception as exc:
                logger.warning(
                    "Gemini query embedding failed (%s); falling back to local embeddings.",
                    exc,
                )

        return local_hash_embed(query, self.dimensions), f"local-hash-{self.dimensions}"

    def embed_query(self, query: str) -> list[float]:
        vec, _ = self.embed_query_with_model(query)
        return vec


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def lexical_overlap_score(query: str, content: str) -> float:
    q_terms = {t for t in _TOKEN_RE.findall(query.lower()) if len(t) > 2 and t not in _STOP_WORDS}
    if not q_terms:
        return 0.0
    c_terms = {t for t in _TOKEN_RE.findall(content.lower()) if len(t) > 2 and t not in _STOP_WORDS}
    matches = 0.0
    for qt in q_terms:
        if qt in c_terms:
            matches += 1.0
        elif any(ct.startswith(qt[:4]) or qt.startswith(ct[:4]) for ct in c_terms if len(qt) >= 4 and len(ct) >= 4):
            matches += 0.5
    return min(1.0, matches / max(len(q_terms), 1))
