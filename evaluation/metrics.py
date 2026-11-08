"""Compute evaluation metrics from a list of QuestionEvaluation results."""

from __future__ import annotations

from collections import defaultdict

from evaluation.models import QuestionEvaluation, RunSummary


def compute_summary(
    evaluations: list[QuestionEvaluation],
    run_id: str,
    model: str,
    split: str,
    timestamp: str,
) -> RunSummary:
    """Compute aggregate RunSummary metrics from individual evaluations."""
    answerable = [e for e in evaluations if e.error_type != "unanswerable"]
    total = len(answerable)
    correct = sum(1 for e in answerable if e.is_correct)
    valid_sql = sum(1 for e in answerable if e.is_valid_sql)

    avg_latency = (
        sum(e.latency_ms for e in answerable) / total if total > 0 else 0.0
    )
    total_tokens = sum(e.tokens_used for e in evaluations)
    total_cost = sum(e.estimated_cost_usd for e in evaluations)

    cat_groups: dict[str, list[bool]] = defaultdict(list)
    diff_groups: dict[str, list[bool]] = defaultdict(list)
    for e in answerable:
        cat_groups[e.category].append(e.is_correct)
        diff_groups[e.difficulty].append(e.is_correct)

    acc_by_cat = {
        k: (sum(v) / len(v) if v else 0.0) for k, v in cat_groups.items()
    }
    acc_by_diff = {
        k: (sum(v) / len(v) if v else 0.0) for k, v in diff_groups.items()
    }

    return RunSummary(
        run_id=run_id,
        model=model,
        split=split,
        timestamp=timestamp,
        total_questions=total,
        valid_sql_count=valid_sql,
        valid_sql_rate=valid_sql / total if total > 0 else 0.0,
        correct_count=correct,
        execution_accuracy=correct / total if total > 0 else 0.0,
        avg_latency_ms=round(avg_latency, 2),
        total_tokens=total_tokens,
        estimated_total_cost_usd=round(total_cost, 6),
        accuracy_by_category=acc_by_cat,
        accuracy_by_difficulty=acc_by_diff,
    )