# Feature 10: Human-in-the-Loop and Persistence

## Goal
Persist LangGraph agent state in PostgreSQL (`agent_app`) by `thread_id` and pause for human approval before executing broad/unbounded queries.

## Components
- `backend/app/agent/checkpointer.py`: `PostgresSaver` setup against `APP_DB_URL` (with `MemorySaver` fallback for unit tests).
- `backend/app/agent/nodes.py`: `is_broad_query()` detector and `human_approval` node using `interrupt()`.
- `backend/app/agent/graph.py`: Checkpointed graph + interactive CLI resume via `Command(resume=...)`.

## Success Criteria
- Broad queries (no `WHERE`, no `LIMIT`, no aggregate) pause and resume cleanly.
- `pytest -q` and `ruff check .` pass.