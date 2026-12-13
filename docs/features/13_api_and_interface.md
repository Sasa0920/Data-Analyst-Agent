# Feature 13: API and Interface

## Goal
Expose the Data Analyst Agent over HTTP (`FastAPI`), provide a modern React + Vite UI showing live step traces and charts, and expose the agent as an MCP server.

## Components
- `backend/app/main.py`: FastAPI app with `GET /health` and `POST /ask`.
- `mcp_servers/agent/server.py`: FastMCP server exposing `ask_data_analyst`.
- `frontend/src/App.tsx`: Modern React + TypeScript UI.
- `tests/test_api.py`: FastAPI `TestClient` tests.