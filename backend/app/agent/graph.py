"""Compiled linear LangGraph workflow for the data analyst agent."""

import argparse

from langgraph.graph import END, START, StateGraph

from backend.app.agent.nodes import (
    execute_sql,
    generate_sql,
    narrate_answer,
    safety_check,
    schema_lookup,
)
from backend.app.agent.state import AgentState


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
    workflow.add_edge("safety_check", "execute_sql")
    workflow.add_edge("execute_sql", "narrate_answer")
    workflow.add_edge("narrate_answer", END)

    return workflow.compile()


def run_agent(question: str) -> AgentState:
    """Run the compiled agent on a single plain-English question."""
    graph = build_graph()
    return graph.invoke({"question": question})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask the Data Analyst Agent a question.")
    parser.add_argument("question", help="Plain-English question about Pagila.")
    args = parser.parse_args()

    result = run_agent(args.question)
    print(f"\nTables: {result.get('selected_tables')}")
    print(f"SQL:    {result.get('sql')}")
    print(f"Rows:   {result.get('row_count', 0)}")
    print(f"\nAnswer:\n{result.get('final_answer')}\n")