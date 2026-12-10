"""Node functions for the LangGraph data analyst agent with step tracing."""
import time
from pathlib import Path
from typing import Any

import sqlglot
from langgraph.types import interrupt
from sqlglot import exp

from backend.app.agent.guardrails import check_prompt_injection, redact_pii
from backend.app.agent.schema_context.notes import load_notes
from backend.app.agent.schema_context.render import render_schema
from backend.app.agent.schema_context.select import select_tables
from backend.app.agent.schema_context.snapshot import load_snapshot
from backend.app.agent.state import AgentState
from backend.app.agent.tracing import TraceStep
from backend.app.core.config import app_settings
from evaluation.baseline import extract_sql
from evaluation.llm import LLMClient
from mcp_servers.charts.server import create_chart
from mcp_servers.database.config import db_mcp_settings
from mcp_servers.database.server import run_query
from mcp_servers.database.validator import validate_sql
from mcp_servers.glossary.server import search_glossary

_PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"
_AGG_FUNCS = (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max)


def _append_step(
    state: AgentState,
    step: TraceStep,
) -> tuple[list[dict[str, Any]], int, float]:
    """Append a TraceStep and update cumulative tokens and cost."""
    steps = list(state.get("trace_steps", []))
    steps.append(step.model_dump())
    tokens = state.get("total_tokens", 0) + step.tokens
    cost = round(state.get("total_cost_usd", 0.0) + step.cost_usd, 6)
    return steps, tokens, cost


def schema_lookup(state: AgentState) -> dict[str, Any]:
    """Select relevant tables via S2 and render enriched schema text."""
    t0 = time.perf_counter()
    is_safe_input, reason = check_prompt_injection(state["question"])
    if not is_safe_input:
        return {"is_safe": False, "error": reason}
    snapshot = load_snapshot()
    notes = load_notes()
    selected = select_tables(state["question"], snapshot, notes=notes)
    schema_text = render_schema(
        snapshot,
        notes=notes,
        mode="enriched",
        selected_tables=selected,
    )
    glossary_res = search_glossary(state["question"], top_k=3)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    steps, tokens, cost = _append_step(
        state,
        TraceStep(
            step="schema_lookup",
            latency_ms=ms,
            metadata={"table_count": len(selected)},
        ),
    )
    glossary_lines = [
        f"- {m['term']}: {m['definition']} (Hint: {m['sql_hint']})"
        for m in glossary_res.get("matches", [])
    ]
    glossary_text = "\n".join(glossary_lines) if glossary_lines else "None."
    return {
        "selected_tables": selected,
        "schema_text": schema_text,
        "glossary_text": glossary_text,
        "trace_steps": steps,
        "total_tokens": tokens,
        "total_cost_usd": cost,
    }


def generate_sql(state: AgentState) -> dict[str, Any]:
    """Generate (or fix) a PostgreSQL SELECT query from the question and schema."""
    attempt = state.get("attempt", 0) + 1
    if state.get("total_cost_usd", 0.0) >= app_settings.max_cost_usd:
        return {
            "attempt": attempt,
            "sql": "",
            "error": "Cost budget exceeded before SQL generation.",
        }

    t0 = time.perf_counter()
    prev_error = state.get("error")
    prev_sql = state.get("sql", "")

    if prev_error and prev_sql:
        template = (_PROMPTS_DIR / "agent_sql_fix.txt").read_text(encoding="utf-8")
        prompt = (
            template.replace("{schema}", state.get("schema_text", ""))
            .replace("{question}", state["question"])
            .replace("{previous_sql}", prev_sql)
            .replace("{error}", prev_error)
        )
    else:
        template = (_PROMPTS_DIR / "agent_sql_gen.txt").read_text(encoding="utf-8")
        prompt = (
            template.replace("{glossary}", state.get("glossary_text", "None."))
            .replace("{schema}", state.get("schema_text", ""))
            .replace("{question}", state["question"])
        )

    llm_res = LLMClient().complete(prompt)
    sql = extract_sql(llm_res["text"]) or ""
    ms = round((time.perf_counter() - t0) * 1000, 2)

    steps, tokens, cost = _append_step(
        state,
        TraceStep(
            step="generate_sql",
            latency_ms=ms,
            tokens=llm_res["total_tokens"],
            cost_usd=llm_res["cost_usd"],
            ok=bool(sql),
            metadata={"attempt": attempt, "from_cache": llm_res["from_cache"]},
        ),
    )
    return {
        "attempt": attempt,
        "sql": sql,
        "trace_steps": steps,
        "total_tokens": tokens,
        "total_cost_usd": cost,
    }


def safety_check(state: AgentState) -> dict[str, Any]:
    """Validate SQL in the agent before calling the Database MCP server."""
    t0 = time.perf_counter()
    sql = state.get("sql", "").strip()
    if not sql:
        err = state.get("error") or "No SQL query was generated."
        ms = round((time.perf_counter() - t0) * 1000, 2)
        steps, tokens, cost = _append_step(
            state, TraceStep(step="safety_check", latency_ms=ms, ok=False)
        )
        return {
            "is_safe": False,
            "error": err,
            "trace_steps": steps,
            "total_tokens": tokens,
            "total_cost_usd": cost,
        }

    validation = validate_sql(sql, allowed_schema=db_mcp_settings.allowed_schema)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    if not validation.is_valid:
        err = validation.error_message or "SQL failed agent safety check."
        steps, tokens, cost = _append_step(
            state, TraceStep(step="safety_check", latency_ms=ms, ok=False)
        )
        return {
            "is_safe": False,
            "error": err,
            "trace_steps": steps,
            "total_tokens": tokens,
            "total_cost_usd": cost,
        }

    steps, tokens, cost = _append_step(
        state, TraceStep(step="safety_check", latency_ms=ms, ok=True)
    )
    return {
        "is_safe": True,
        "error": None,
        "trace_steps": steps,
        "total_tokens": tokens,
        "total_cost_usd": cost,
    }

def is_broad_query(sql: str) -> bool:
    """Return True if SQL has no WHERE, no LIMIT, and no aggregate function."""
    if not sql.strip():
        return False
    parsed = sqlglot.parse_one(sql, read="postgres")
    has_where = parsed.find(exp.Where) is not None
    has_limit = parsed.find(exp.Limit) is not None
    has_agg = any(parsed.find(fn) is not None for fn in _AGG_FUNCS)
    return not (has_where or has_limit or has_agg)


def human_approval(state: AgentState) -> dict[str, Any]:
    """Pause for human approval if the validated SQL is broad/unbounded."""
    if not state.get("is_safe", False):
        return {}

    sql = state.get("sql", "")
    if not is_broad_query(sql):
        return {}

    approved = interrupt(
        {
            "message": "This query has no WHERE or LIMIT clause and may scan many rows. Approve?",
            "sql": sql,
        }
    )
    if not approved:
        return {"is_safe": False, "error": "Query cancelled by user."}
    return {}

def execute_sql(state: AgentState) -> dict[str, Any]:
    """Execute validated SQL through the Database MCP run_query tool."""
    if not state.get("is_safe", False):
        return {}

    t0 = time.perf_counter()
    result = run_query(state["sql"])
    ms = round((time.perf_counter() - t0) * 1000, 2)

    if not result.get("ok"):
        steps, tokens, cost = _append_step(
            state, TraceStep(step="execute_sql", latency_ms=ms, ok=False)
        )
        return {
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "error": result.get("message", "Database execution failed."),
            "trace_steps": steps,
            "total_tokens": tokens,
            "total_cost_usd": cost,
        }

    row_count = result.get("row_count", 0)
    steps, tokens, cost = _append_step(
        state,
        TraceStep(
            step="execute_sql",
            latency_ms=ms,
            ok=True,
            metadata={"row_count": row_count},
        ),
    )
    safe_rows = redact_pii(result.get("columns", []), result.get("rows", []))
    return {
        "columns": result.get("columns", []),
        "rows": safe_rows,
        "row_count": row_count,
        "truncated": result.get("truncated", False),
        "error": None,
        "trace_steps": steps,
        "total_tokens": tokens,
        "total_cost_usd": cost,
    }


def narrate_answer(state: AgentState) -> dict[str, Any]:
    """Turn query results (or an error) into a clear plain-English answer."""
    t0 = time.perf_counter()
    if state.get("error"):
        ms = round((time.perf_counter() - t0) * 1000, 2)
        steps, tokens, cost = _append_step(
            state, TraceStep(step="narrate_answer", latency_ms=ms, ok=False)
        )
        return {
            "final_answer": f"I could not complete that query safely: {state['error']}",
            "trace_steps": steps,
            "total_tokens": tokens,
            "total_cost_usd": cost,
        }

    if state.get("total_cost_usd", 0.0) >= app_settings.max_cost_usd:
        return {"final_answer": "Query succeeded, but cost budget reached before narration."}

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
    chart_res = create_chart(
        columns=state.get("columns", []),
        rows=state.get("rows", []),
        title=state["question"],
    )
    ms = round((time.perf_counter() - t0) * 1000, 2)

    steps, tokens, cost = _append_step(
        state,
        TraceStep(
            step="narrate_answer",
            latency_ms=ms,
            tokens=llm_res["total_tokens"],
            cost_usd=llm_res["cost_usd"],
            ok=True,
        ),
    )
    return {
        "final_answer": llm_res["text"].strip(),
        "trace_steps": steps,
        "total_tokens": tokens,
        "total_cost_usd": cost,
        "chart": chart_res,
    }