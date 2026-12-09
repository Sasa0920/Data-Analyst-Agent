"""Unit tests for Feature 07 self-correction routing and retry bounds."""

from backend.app.agent.graph import (
     build_graph,
     route_after_execution,
     route_after_safety,
)


def test_route_after_safety_retries_then_stops() -> None:
    """Unsafe SQL retries while attempts remain, then stops at narrate_answer."""
    assert route_after_safety({"is_safe": True}) == "human_approval"
    assert (
        route_after_safety(
            {"is_safe": False, "error": "bad", "attempt": 1, "total_cost_usd": 0.0}
        )
        == "generate_sql"
    )
    assert (
        route_after_safety(
            {"is_safe": False, "error": "bad", "attempt": 3, "total_cost_usd": 0.0}
        )
        == "narrate_answer"
    )


def test_route_after_execution_retries_on_db_error() -> None:
    """DB error retries while attempts and budget remain, then stops."""
    assert route_after_execution({"error": None, "attempt": 1}) == "narrate_answer"
    assert (
        route_after_execution({"error": "column missing", "attempt": 1, "total_cost_usd": 0.0})
        == "generate_sql"
    )
    assert (
        route_after_execution({"error": "column missing", "attempt": 3, "total_cost_usd": 0.0})
        == "narrate_answer"
    )


def test_self_correcting_graph_compiles() -> None:
    """Compiled graph with conditional retry edges builds cleanly."""
    assert build_graph() is not None