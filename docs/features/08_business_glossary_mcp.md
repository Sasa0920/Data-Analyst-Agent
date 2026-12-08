# Feature 08: Business-Glossary MCP Server

## Goal
Embed curated business metric definitions into Qdrant using FastEmbed, expose them via a FastMCP server (`search_glossary`), and inject relevant definitions into the agent's SQL generation prompt.

## Components
- `mcp_servers/glossary/data/glossary.toml`: Business term definitions and SQL rules.
- `mcp_servers/glossary/store.py`: FastEmbed + Qdrant indexing and similarity search.
- `mcp_servers/glossary/server.py`: FastMCP server exposing `search_glossary`.
- Agent integration in `state.py`, `nodes.py`, and `prompts/agent_sql_gen.txt`.

## Success Criteria
- `search_glossary("total revenue")` returns the revenue definition.
- `pytest -q` and `ruff check .` pass.