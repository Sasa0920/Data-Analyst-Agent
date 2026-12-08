"""Compiled linear LangGraph workflow for the data analyst agent."""

import argparse
import time
import uuid

from langgraph.graph import END, START, StateGraph

from backend.app.agent.nodes import (
    execute_sql,
    generate_sql,
    narrate_answer,
    safety_check,
    schema_lookup,
)
from backend.app.agent.state import AgentState
from backend.app.agent.tracing import (
    RunTrace,
    TraceStep,
    export_to_langfuse,
    save_trace,
)
from backend.app.core.config import app_settings


def _can_retry(state: AgentState) -> bool:
    """Return True if an error occurred and retries/budget remain."""
    if not state.get("error"):
        return False
    within_retries = state.get("attempt", 1) <= app_settings.max_sql_retries
    within_budget = state.get("total_cost_usd", 0.0) < app_settings.max_cost_usd
    return within_retries and within_budget

def route_after_safety(state: AgentState) -> str:
    """Route to execute_sql if safe, retry generate_sql, or stop at narrate_answer."""
    if state.get("is_safe"):
        return "execute_sql"
    return "generate_sql" if _can_retry(state) else "narrate_answer"

def route_after_execution(state: AgentState) -> str:
    """Route to generate_sql on DB error if retries remain, else narrate_answer."""
    if _can_retry(state):
        return "generate_sql"
    return "narrate_answer"

def build_graph():
    """Build and compile the linear 5-node LangGraph agent."""
    workflow = StateGraph(AgentState)

    workflow.add_node("schema_lookup", schema_lookup)
    workflow.add_node("generate_sql", generate_sql)
    workflow.add_node("safety_check", safety_check)
    workflow.add_node("execute_sql", execute_sql)
    workflow.add_node("narrate_answer", narrate_answer)

    workflow.add_edge(START, "schema_lookup")
    workflow.add_edge("schema_lookup", "generate_sql")
    workflow.add_edge("generate_sql", "safety_check")
    workflow.add_conditional_edges(
        "safety_check",
        route_after_safety,
        {
            "execute_sql": "execute_sql",
            "generate_sql": "generate_sql",
            "narrate_answer": "narrate_answer",
        },
    )
    workflow.add_conditional_edges(
        "execute_sql",
        route_after_execution,
        {
            "generate_sql": "generate_sql",
            "narrate_answer": "narrate_answer",
        },
    )
    workflow.add_edge("narrate_answer", END)

    return workflow.compile()


def run_agent(question: str) -> AgentState:
    """Run the compiled agent, save its RunTrace, and optionally export to Langfuse."""
    run_id = uuid.uuid4().hex[:12]
    t0 = time.perf_counter()
    graph = build_graph()
    result: AgentState = graph.invoke(
        {
            "run_id": run_id,
            "question": question,
            "trace_steps": [],
            "total_tokens": 0,
            "total_cost_usd": 0.0,
            "attempt": 0,
        }
    )
    total_ms = round((time.perf_counter() - t0) * 1000, 2)

    trace = RunTrace(
        run_id=run_id,
        question=question,
        total_latency_ms=total_ms,
        total_tokens=result.get("total_tokens", 0),
        total_cost_usd=result.get("total_cost_usd", 0.0),
        sql=result.get("sql", ""),
        row_count=result.get("row_count", 0),
        error=result.get("error"),
        steps=[TraceStep.model_validate(s) for s in result.get("trace_steps", [])],
    )
    save_trace(trace)
    export_to_langfuse(trace)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask the Data Analyst Agent a question.")
    parser.add_argument("question", help="Plain-English question about Pagila.")
    args = parser.parse_args()

    result = run_agent(args.question)
    print(f"\nRun ID: {result.get('run_id')}")
    print(f"Tables: {result.get('selected_tables')}")
    print(f"SQL:    {result.get('sql')}")
    print(f"Rows:   {result.get('row_count', 0)}")
    print(
        f"Tokens: {result.get('total_tokens', 0):,} | "
        f"Cost: ${result.get('total_cost_usd', 0.0):.5f}"
    )
    print(f"\nAnswer:\n{result.get('final_answer')}\n")
    print(f"Chart:  {result.get('chart', {}).get('chart_type', 'none')}")