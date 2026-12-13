"""FastMCP server exposing the full Data Analyst Agent as a single tool."""

from typing import Any

from fastmcp import FastMCP

from backend.app.agent.graph import run_agent

mcp = FastMCP("Data Analyst Agent")


@mcp.tool()
def ask_data_analyst(question: str) -> dict[str, Any]:
    """Answer a plain-English question over the Pagila database."""
    state = run_agent(question, interactive=False)
    return {
        "ok": state.get("error") is None,
        "answer": state.get("final_answer", ""),
        "sql": state.get("sql", ""),
        "chart": state.get("chart", {"chart_type": "none", "data": []}),
        "total_tokens": state.get("total_tokens", 0),
    }


if __name__ == "__main__":
    mcp.run()