"""FastMCP server exposing automatic chart specification generation."""

from typing import Any

from fastmcp import FastMCP

from mcp_servers.charts.builder import build_chart_spec

mcp = FastMCP("Chart Builder")


@mcp.tool()
def create_chart(
    columns: list[str],
    rows: list[list[Any]],
    title: str = "",
) -> dict[str, Any]:
    """Generate a JSON chart specification from SQL query results."""
    spec = build_chart_spec(columns=columns, rows=rows, title=title)
    return {"ok": True, **spec}


if __name__ == "__main__":
    mcp.run()