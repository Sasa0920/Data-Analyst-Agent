"""Embedding-based relevance selection of tables plus FK join-path expansion."""

from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

from backend.app.agent.schema_context.fk_graph import build_fk_graph, expand_join_paths
from backend.app.agent.schema_context.notes import SchemaNotes
from backend.app.agent.schema_context.snapshot import SchemaSnapshot, TableInfo
from backend.app.core.config import app_settings


@lru_cache(maxsize=1)
def _get_embedder(model_name: str) -> TextEmbedding:
    """Load and cache the local FastEmbed model."""
    return TextEmbedding(model_name=model_name)


def _table_to_text(table: TableInfo, notes: SchemaNotes) -> str:
    """Build a searchable text summary for a table to embed."""
    note = notes.get_table_note(table.name)
    col_names = ", ".join(c.name for c in table.columns)
    parts = [f"Table {table.name} ({table.table_type})."]
    if note.description:
        parts.append(note.description)
    parts.append(f"Columns: {col_names}.")
    return " ".join(parts)


def select_tables(
    question: str,
    snapshot: SchemaSnapshot,
    notes: SchemaNotes | None = None,
    top_k: int | None = None,
    expand_joins: bool = True,
) -> list[str]:
    """Select the top_k most relevant tables for a question and expand FK join paths."""
    k = top_k if top_k is not None else app_settings.schema_top_k
    schema_notes = notes or SchemaNotes()

    if not snapshot.tables:
        return []

    embedder = _get_embedder(app_settings.embedding_model)
    table_names = [t.name for t in snapshot.tables]
    table_texts = [_table_to_text(t, schema_notes) for t in snapshot.tables]

    q_vec = next(embedder.embed([question]))
    t_vecs = list(embedder.embed(table_texts))

    q_arr = np.asarray(q_vec, dtype=np.float32)
    t_mat = np.asarray(t_vecs, dtype=np.float32)

    # Cosine similarity (FastEmbed outputs normalized vectors, but normalize safely)
    q_norm = np.linalg.norm(q_arr) or 1.0
    t_norms = np.linalg.norm(t_mat, axis=1)
    t_norms[t_norms == 0] = 1.0
    scores = (t_mat @ q_arr) / (t_norms * q_norm)

    ranked_indices = np.argsort(-scores)[:k]
    top_tables = [table_names[int(idx)] for idx in ranked_indices]

    if not expand_joins:
        return top_tables

    graph = build_fk_graph(snapshot)
    return expand_join_paths(graph, top_tables)