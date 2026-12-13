"""FastAPI backend exposing the Data Analyst Agent."""

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.app.agent.graph import run_agent

app = FastAPI(title="Data Analyst Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    """Request body for asking a plain-English database question."""

    question: str
    thread_id: str | None = None


class AskResponse(BaseModel):
    """Structured response returned to the frontend."""

    run_id: str
    question: str
    final_answer: str
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    chart: dict[str, Any]
    trace_steps: list[dict[str, Any]]
    total_tokens: int
    total_cost_usd: float
    error: str | None = None


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    """Run the LangGraph Data Analyst Agent on a user question."""
    state = run_agent(payload.question, thread_id=payload.thread_id, interactive=False)
    return AskResponse(
        run_id=state.get("run_id", ""),
        question=payload.question,
        final_answer=state.get("final_answer", ""),
        sql=state.get("sql", ""),
        columns=state.get("columns", []),
        rows=state.get("rows", []),
        chart=state.get("chart", {"chart_type": "none", "data": []}),
        trace_steps=state.get("trace_steps", []),
        total_tokens=state.get("total_tokens", 0),
        total_cost_usd=state.get("total_cost_usd", 0.0),
        error=state.get("error"),
    )