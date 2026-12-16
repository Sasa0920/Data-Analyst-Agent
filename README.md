# Data Analyst Agent

A production-oriented, observable, and security-hardened **AI Data Analyst Agent** that answers plain-English business questions over a PostgreSQL (`pagila`) database using **LangGraph**, **MCP (Model Context Protocol)**, **Qdrant RAG**, and **React + FastAPI**.

---

## Architecture

```text
React + Vite UI (TypeScript)
        │  POST /ask
        ▼
FastAPI Backend (backend/app/main.py)
        │
        ▼
LangGraph Agent (PostgreSQL Checkpointing + HITL Interrupts)
  ├── 1. schema_lookup   ──► S2 Schema Selector (FastEmbed + FK Join Graph)
  │                      ──► Glossary MCP Server (Qdrant RAG)
  ├── 2. generate_sql    ──► LLM SQL Generation / Error-Guided Fix
  ├── 3. safety_check    ──► Agent-side sqlglot AST Validation (SELECT-only)
  ├── 4. human_approval  ──► LangGraph interrupt() for broad/unbounded queries
  ├── 5. execute_sql     ──► Database MCP Server (agent_readonly + PII redaction)
  └── 6. narrate_answer  ──► Plain-English Narration + Charting MCP Server
```

---

## Key AI Engineering Highlights

- **Controlled Ablation & Evaluation Harness:** Built a 40-question benchmark (`25 dev`, `10 test`, `5 unanswerable`) with an 8-rule execution-accuracy comparator (order-aware/multiset matching, float tolerance, alias-agnostic).
- **Schema-Aware Prompting (`S2`) + FK Join-Path Expansion:** Embedded table descriptions via `FastEmbed` (`BAAI/bge-small-en-v1.5`) and expanded missing bridge tables (`film -> inventory -> rental -> customer`) using a foreign-key BFS graph.
- **Self-Correction Loop:** Conditional LangGraph retry edges feed `sqlglot` or PostgreSQL errors back into `generate_sql`, bounded by `max_sql_retries` and `max_cost_usd`.
- **Business Glossary RAG (MCP):** Indexed curated metric definitions in **Qdrant** (`mcp_servers/glossary/server.py`) to resolve domain terminology.
- **Observability & Cost Control:** Step-by-step latency, token, and USD cost tracking exported to **Langfuse** and local JSON traces (never logging full result rows).
- **Persistence & Human-in-the-Loop:** PostgreSQL checkpointing (`langgraph-checkpoint-postgres`) keyed by `thread_id`, pausing on broad queries without `WHERE`/`LIMIT`/aggregates.
- **Defense-in-Depth Security:** Two-layer `sqlglot` `SELECT`-only enforcement, PostgreSQL `agent_readonly` role, input prompt-injection guardrails, and output PII redaction (`0%` attack success rate).

---

## Measured Evaluation Results

*(Controlled 3-repeat ablation on `dev` and held-out `test` using `openai/gpt-oss-120b` via Groq; initial baseline verified on `gemini-2.5-flash-lite` at `84.0%`.)*

| Configuration | Split | Execution Accuracy | Valid SQL | Avg Tokens / Run | Avg Cost / Run |
|---|---|---:|---:|---:|---:|
| **B0** (Plain full schema) | `dev` (3x) | `84.0%` | `100.0%` | 31,738 | $0.0193 |
| **S1** (Enriched full schema) | `dev` (3x) | `86.7%` | `100.0%` | 52,828 | $0.0317 |
| **S2** (Enriched `k=7` + FK joins) | `dev` (3x) | **`86.7%`** | `100.0%` | **24,496** (-53.6% vs S1) | **$0.0150** |
| **LangGraph Agent (Full)** | `test` (1x) | `7/10` (`70.0%`) | `100.0%` | 16,935 | $0.0105 |

See [`docs/04_evaluation_report.md`](docs/04_evaluation_report.md) for full cost and failure analysis.

---

## Quick Start

### 1. Start PostgreSQL
```powershell
docker compose up -d
```

### 2. Run Backend Tests & Linter
```powershell
.\analyst\Scripts\Activate.ps1
pytest -q
ruff check .
```

### 3. Start the Web App
```powershell
# Terminal 1: FastAPI backend
uvicorn backend.app.main:app --reload

# Terminal 2: React + Vite frontend
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Project Structure
- `backend/app/`: LangGraph agent, guardrails, tracing, checkpointer, FastAPI app
- `mcp_servers/`: `database`, `glossary` (Qdrant RAG), and `charts` + `agent` FastMCP servers
- `evaluation/`: 40-question benchmark, 8-rule comparator, variant & agent runners
- `prompts/`: Versioned prompt templates
- `frontend/`: React + TypeScript + Vite UI
- `tests/`: Unit, integration, security, and API test suites
- `docs/`: Architecture specs, experiment logs, and final evaluation report