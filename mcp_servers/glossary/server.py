"""FastMCP server exposing business glossary semantic search."""

from typing import Any

from fastmcp import FastMCP

from mcp_servers.glossary.store import search_terms

mcp = FastMCP("Business Glossary")


@mcp.tool()
def search_glossary(query: str, top_k: int = 3) -> dict[str, Any]:
    """Search business metric definitions relevant to a user question."""
    matches = search_terms(query, top_k=top_k)
    return {"ok": True, "matches": matches}


if __name__ == "__main__":
    mcp.run()