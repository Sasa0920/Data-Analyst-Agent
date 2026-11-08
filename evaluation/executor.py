"""Executes SQL queries through the Database MCP server and formats output."""

from evaluation.models import QueryExecutionResult
from mcp_servers.database.db import execute_query


def run_sql(sql: str, max_rows: int | None = None) -> QueryExecutionResult:
    """Execute SQL through the validated Database MCP engine and return a typed result."""
    raw = execute_query(sql, max_rows=max_rows)

    return QueryExecutionResult(
        ok=raw.get("ok", False),
        columns=raw.get("columns", []),
        rows=raw.get("rows", []),
        row_count=raw.get("row_count", 0),
        truncated=raw.get("truncated", False),
        elapsed_ms=raw.get("elapsed_ms", 0.0),
        error_type=raw.get("error_type"),
        error_message=raw.get("message"),
    )