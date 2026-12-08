"""Unit tests for Feature 08 Business Glossary MCP server and RAG retrieval."""

from backend.app.agent.nodes import schema_lookup
from mcp_servers.glossary.server import search_glossary
from mcp_servers.glossary.store import load_glossary_terms


def test_glossary_loads_terms() -> None:
    """Glossary TOML loads curated business terms."""
    terms = load_glossary_terms()
    assert len(terms) >= 5
    assert any(t["term"] == "Total Revenue" for t in terms)


def test_search_glossary_retrieves_revenue() -> None:
    """Semantic search returns Total Revenue for a revenue question."""
    res = search_glossary("What is our total revenue from payments?", top_k=2)
    assert res["ok"] is True
    terms = [m["term"] for m in res["matches"]]
    assert "Total Revenue" in terms


def test_schema_lookup_includes_glossary_text() -> None:
    """Agent schema_lookup populates glossary_text from Glossary MCP."""
    out = schema_lookup({"question": "How many active customers are there?"})
    assert "Active Customer" in out["glossary_text"]