"""Unit tests for Feature 10 Human-in-the-Loop and persistence."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from backend.app.agent.graph import build_graph
from backend.app.agent.nodes import is_broad_query


def test_is_broad_query_detection() -> None:
    """Broad queries without WHERE, LIMIT, or aggregates are flagged."""
    assert is_broad_query("SELECT * FROM rental;") is True
    assert is_broad_query("SELECT * FROM rental LIMIT 10;") is False
    assert is_broad_query("SELECT * FROM rental WHERE customer_id = 1;") is False
    assert is_broad_query("SELECT COUNT(*) FROM rental;") is False


def test_graph_compiles_with_memory_checkpointer() -> None:
    """Graph compiles cleanly with a checkpointer."""
    graph = build_graph(checkpointer=MemorySaver())
    assert graph is not None
    assert Command(resume=True).resume is True