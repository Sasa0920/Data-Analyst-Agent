# Feature 05: LangGraph Agent Core

## Goal
Connect the schema context (Feature 04) and Database MCP tools (Feature 02) into a linear LangGraph agent that answers plain-English questions safely and narrates the result.

## Flow (Linear)
`schema_lookup` -> `generate_sql` -> `safety_check` -> `execute_sql` -> `narrate_answer`

## Components
- `backend/app/agent/state.py`: `AgentState` TypedDict shared across nodes.
- `backend/app/agent/nodes.py`: 5 focused node functions.
- `backend/app/agent/graph.py`: Compiled LangGraph `StateGraph` + `run_agent()` helper.
- `prompts/agent_sql_gen.txt` & `prompts/agent_narrate.txt`: Prompt templates.

## Success Criteria
- SELECT-only validation runs in both the agent (`safety_check`) and the Database MCP server (`run_query`).
- `pytest -q` and `ruff check .` pass.