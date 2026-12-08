# Feature 09: Charting MCP Server

## Goal
Turn SQL query results into structured JSON chart specifications (`bar`, `line`, or `none`) via a FastMCP server, and attach them to the agent's final output.

## Components
- `mcp_servers/charts/builder.py`: Chart type detection and JSON spec builder.
- `mcp_servers/charts/server.py`: FastMCP server exposing `create_chart`.
- Agent integration in `state.py`, `nodes.py`, and `graph.py`.

## Success Criteria
- Single-row results return `chart_type = "none"`.
- Multi-row categorical/time-series results return `bar` or `line` chart specs.
- `pytest -q` and `ruff check .` pass.