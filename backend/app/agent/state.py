"""Shared state definition for the LangGraph data analyst agent."""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """State passed between nodes in the linear agent graph."""

    question: str
    selected_tables: list[str]
    schema_text: str
    sql: str
    is_safe: bool
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool
    error: str | None
    final_answer: str