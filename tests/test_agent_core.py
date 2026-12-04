"""Unit tests for Feature 05 linear LangGraph agent core."""

from backend.app.agent.graph import build_graph
from backend.app.agent.nodes import (
    execute_sql,
    narrate_answer,
    safety_check,
    schema_lookup,
)


def test_schema_lookup_returns_tables_and_text() -> None:
    """schema_lookup populates selected_tables and schema_text."""
    out = schema_lookup({"question": "How many active customers are there?"})
    assert "customer" in out["selected_tables"]
    assert "TABLE customer" in out["schema_text"]


def test_safety_check_blocks_destructive_sql() -> None:
    """Agent-side safety_check rejects DML/DDL statements."""
    bad = safety_check({"sql": "DROP TABLE customer;"})
    assert bad["is_safe"] is False
    assert bad["error"] is not None

    good = safety_check({"sql": "SELECT COUNT(*) FROM customer;"})
    assert good["is_safe"] is True
    assert good["error"] is None


def test_execute_sql_skips_when_unsafe() -> None:
    """execute_sql does not run if is_safe is False."""
    out = execute_sql({"sql": "DROP TABLE customer;", "is_safe": False})
    assert out == {}


def test_narrate_answer_reports_error_cleanly() -> None:
    """narrate_answer returns a safe message when error is present."""
    out = narrate_answer({"question": "test", "error": "Unsafe SQL"})
    assert "Unsafe SQL" in out["final_answer"]


def test_graph_compiles() -> None:
    """The 5-node LangGraph workflow compiles without errors."""
    graph = build_graph()
    assert graph is not None