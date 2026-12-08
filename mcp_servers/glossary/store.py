"""FastEmbed + Qdrant vector store for business glossary definitions."""

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from backend.app.core.config import app_settings

_GLOSSARY_FILE = Path(__file__).resolve().parent / "data" / "glossary.toml"
_COLLECTION = "business_glossary"


@lru_cache(maxsize=1)
def _get_embedder() -> TextEmbedding:
    """Load and cache the local FastEmbed model."""
    return TextEmbedding(model_name=app_settings.embedding_model)


def load_glossary_terms(path: Path | None = None) -> list[dict[str, str]]:
    """Load glossary term entries from TOML."""
    target = path or _GLOSSARY_FILE
    data = tomllib.loads(target.read_text(encoding="utf-8"))
    return list(data.get("terms", []))


@lru_cache(maxsize=1)
def _get_qdrant_client() -> QdrantClient:
    """Build and cache an in-memory Qdrant index of all glossary terms."""
    terms = load_glossary_terms()
    embedder = _get_embedder()

    texts = [
        f"{t['term']}: {t['definition']} (SQL: {t.get('sql_hint', '')})"
        for t in terms
    ]
    vectors = [v.tolist() for v in embedder.embed(texts)]
    dim = len(vectors[0]) if vectors else 384

    client = QdrantClient(":memory:")
    client.create_collection(
        collection_name=_COLLECTION,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    points = [
        PointStruct(id=idx, vector=vec, payload=term)
        for idx, (vec, term) in enumerate(zip(vectors, terms, strict=True))
    ]
    if points:
        client.upsert(collection_name=_COLLECTION, points=points)
    return client


def search_terms(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Return top_k glossary definitions most relevant to the query."""
    if not query.strip():
        return []
    embedder = _get_embedder()
    q_vec = next(embedder.embed([query])).tolist()
    client = _get_qdrant_client()

    hits = client.query_points(
        collection_name=_COLLECTION,
        query=q_vec,
        limit=top_k,
    ).points

    return [
        {
            "term": (hit.payload or {}).get("term", ""),
            "definition": (hit.payload or {}).get("definition", ""),
            "sql_hint": (hit.payload or {}).get("sql_hint", ""),
            "score": round(float(hit.score), 4),
        }
        for hit in hits
    ]