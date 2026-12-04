"""Node functions for the linear LangGraph data analyst agent."""

from pathlib import Path
from typing import Any

from backend.app.agent.schema_context.notes import load_notes
from backend.app.agent.schema_context.render import render_schema
from backend.app.agent.schema_context.select import select_tables
from backend.app.agent.schema_context.snapshot import load_snapshot
from backend.app.agent.state import AgentState
from evaluation.baseline import extract_sql
from evaluation.llm import LLMClient
from mcp_servers.database.config import db_mcp_settings
from mcp_servers.database.server import run_query
from mcp_servers.database.validator import validate_sql

_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


def schema_lookup(state: AgentState) -> dict[str, Any]:
    """Select relevant tables via S2 and render enriched schema text."""
    snapshot = load_snapshot()
    notes = load_notes()
    selected = select_tables(state["question"], snapshot, notes=notes)
    schema_text = render_schema(
        snapshot,
        notes=notes,
        mode="enriched",
        selected_tables=selected,
    )
    return {"selected_tables": selected, "schema_text": schema_text}


def generate_sql(state: AgentState) -> dict[str, Any]:
    """Generate a PostgreSQL SELECT query from the question and schema."""
    template = (_PROMPTS_DIR / "agent_sql_gen.txt").read_text(encoding="utf-8")
    prompt = (
        template.replace("{schema}", state.get("schema_text", ""))
        .replace("{question}", state["question"])
    )
    llm_res = LLMClient().complete(prompt)
    sql = extract_sql(llm_res["text"]) or ""
    return {"sql": sql}


def safety_check(state: AgentState) -> dict[str, Any]:
    """Validate SQL in the agent before calling the Database MCP server."""
    sql = state.get("sql", "").strip()
    if not sql:
        return {"is_safe": False, "error": "No SQL query was generated."}

    validation = validate_sql(sql, allowed_schema=db_mcp_settings.allowed_schema)
    if not validation.is_valid:
        return {
            "is_safe": False,
            "error": validation.error_message or "SQL failed agent safety check.",
        }
    return {"is_safe": True, "error": None}


def execute_sql(state: AgentState) -> dict[str, Any]:
    """Execute validated SQL through the Database MCP run_query tool."""
    if not state.get("is_safe", False):
        return {}

    result = run_query(state["sql"])
    if not result.get("ok"):
        return {
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "error": result.get("message", "Database execution failed."),
        }

    return {
        "columns": result.get("columns", []),
        "rows": result.get("rows", []),
        "row_count": result.get("row_count", 0),
        "truncated": result.get("truncated", False),
        "error": None,
    }


def narrate_answer(state: AgentState) -> dict[str, Any]:
    """Turn query results (or an error) into a clear plain-English answer."""
    if state.get("error"):
        return {
            "final_answer": f"I could not complete that query safely: {state['error']}"
        }

    template = (_PROMPTS_DIR / "agent_narrate.txt").read_text(encoding="utf-8")
    rows_preview = state.get("rows", [])[:20]
    prompt = (
        template.replace("{question}", state["question"])
        .replace("{sql}", state.get("sql", ""))
        .replace("{columns}", str(state.get("columns", [])))
        .replace("{row_count}", str(state.get("row_count", 0)))
        .replace("{truncated}", str(state.get("truncated", False)))
        .replace("{rows}", str(rows_preview))
    )
    llm_res = LLMClient().complete(prompt)
    return {"final_answer": llm_res["text"].strip()}