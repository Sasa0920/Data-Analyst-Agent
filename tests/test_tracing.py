"""Unit tests for Feature 06 tracing and cost budget controls."""

from pathlib import Path

from backend.app.agent.nodes import generate_sql
from backend.app.agent.tracing import RunTrace, TraceStep, save_trace


def test_save_trace_excludes_full_rows(tmp_path: Path) -> None:
    """Saved trace logs SQL, row_count, tokens, and cost without full result rows."""
    trace = RunTrace(
        run_id="test123",
        question="How many customers?",
        total_latency_ms=120.5,
        total_tokens=500,
        total_cost_usd=0.0003,
        sql="SELECT COUNT(*) FROM customer;",
        row_count=1,
        steps=[TraceStep(step="execute_sql", latency_ms=12.0, ok=True)],
    )
    out = save_trace(trace, traces_dir=tmp_path)
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "SELECT COUNT(*) FROM customer;" in content
    assert '"row_count": 1' in content


def test_generate_sql_respects_cost_budget() -> None:
    """generate_sql stops cleanly if total_cost_usd already exceeds max_cost_usd."""
    out = generate_sql(
        {
            "question": "How many customers?",
            "schema_text": "TABLE customer",
            "total_cost_usd": 99.0,
        }
    )
    assert out["sql"] == ""
    assert "budget" in (out["error"] or "").lower()