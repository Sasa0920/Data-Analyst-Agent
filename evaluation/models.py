"""Pydantic data models for evaluation questions, predictions, and summaries."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class EvalQuestion(BaseModel):
    """A single verified evaluation question."""

    id: str
    question: str
    gold_sql: str
    category: Literal[
        "filter", "aggregation", "join", "subquery", "business_logic", "unanswerable"
    ]
    difficulty: Literal["simple", "moderate", "challenging"]
    order_matters: bool = False
    needs_glossary: bool = False
    answerable: bool = True
    split: Literal["dev", "test"] = "dev"
    notes: str = ""


class QueryExecutionResult(BaseModel):
    """Raw execution result of a SQL query from the database."""

    ok: bool
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    elapsed_ms: float = 0.0
    error_type: str | None = None
    error_message: str | None = None


class ComparisonResult(BaseModel):
    """Outcome of comparing predicted query results against gold results."""

    is_correct: bool
    is_valid_comparison: bool = True
    reason: str = ""


class QuestionEvaluation(BaseModel):
    """Complete evaluation report for a single question."""

    question_id: str
    question: str
    gold_sql: str
    predicted_sql: str | None
    is_valid_sql: bool
    is_correct: bool
    category: str
    difficulty: str
    split: str
    latency_ms: float = 0.0
    tokens_used: int = 0
    estimated_cost_usd: float = 0.0
    error_type: str | None = None
    error_message: str | None = None


class RunSummary(BaseModel):
    """Summary statistics for a complete evaluation run."""

    run_id: str
    model: str
    split: str
    timestamp: str
    total_questions: int
    valid_sql_count: int
    valid_sql_rate: float
    correct_count: int
    execution_accuracy: float
    avg_latency_ms: float
    total_tokens: int
    estimated_total_cost_usd: float
    accuracy_by_category: dict[str, float] = Field(default_factory=dict)
    accuracy_by_difficulty: dict[str, float] = Field(default_factory=dict)