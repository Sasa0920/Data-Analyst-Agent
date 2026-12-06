"""Evaluate the LangGraph agent (with self-correction) on dev or test split."""

import argparse
from datetime import UTC, datetime

from backend.app.agent.graph import run_agent
from evaluation.compare import compare_results
from evaluation.config import eval_settings
from evaluation.dataset import load_questions
from evaluation.executor import run_sql
from evaluation.metrics import compute_summary
from evaluation.models import QueryExecutionResult, QuestionEvaluation


def evaluate_agent(split: str = "test") -> None:
    """Run the compiled LangGraph agent on all answerable questions in split."""
    run_id = f"agent_{split}_{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}"
    timestamp = datetime.now(UTC).isoformat()
    results_dir = eval_settings.results_dir / run_id
    results_dir.mkdir(parents=True, exist_ok=True)

    questions = [q for q in load_questions(split=split) if q.answerable]
    evaluations: list[QuestionEvaluation] = []
    attempts_list: list[int] = []

    print(f"\nRunning LangGraph Agent on {len(questions)} '{split}' questions...\n")

    for i, q in enumerate(questions, start=1):
        state = run_agent(q.question)
        predicted_sql = state.get("sql", "")
        attempts = state.get("attempt", 1)
        attempts_list.append(attempts)

        gold_res = run_sql(q.gold_sql, max_rows=200)
        if predicted_sql:
            pred_res = run_sql(predicted_sql, max_rows=200)
            is_valid_sql = pred_res.ok
        else:
            pred_res = QueryExecutionResult(
                ok=False,
                error_type="agent_error",
                error_message=state.get("error") or "No SQL generated.",
            )
            is_valid_sql = False

        comp = compare_results(gold_res, pred_res, order_matters=q.order_matters)
        is_correct = comp.is_correct and comp.is_valid_comparison

        evaluations.append(
            QuestionEvaluation(
                question_id=q.id,
                question=q.question,
                gold_sql=q.gold_sql,
                predicted_sql=predicted_sql,
                is_valid_sql=is_valid_sql,
                is_correct=is_correct,
                category=q.category,
                difficulty=q.difficulty,
                split=q.split,
                latency_ms=0.0,
                tokens_used=state.get("total_tokens", 0),
                estimated_cost_usd=state.get("total_cost_usd", 0.0),
                error_type=pred_res.error_type,
                error_message=pred_res.error_message,
            )
        )
        mark = "✓" if is_correct else "✗"
        print(f"[{i}/{len(questions)}] {q.id}: {mark} (attempts={attempts})")

    summary = compute_summary(
        evaluations=evaluations,
        run_id=run_id,
        model=eval_settings.groq_model,
        split=split,
        timestamp=timestamp,
    )
    (results_dir / "summary.json").write_text(
        summary.model_dump_json(indent=2), encoding="utf-8"
    )

    avg_attempts = sum(attempts_list) / len(attempts_list) if attempts_list else 0.0
    print(f"\n{'='*55}")
    print(f"AGENT EVAL COMPLETE: {run_id}")
    print(f"Execution Accuracy: {summary.correct_count}/{summary.total_questions} ({summary.execution_accuracy:.1%})")
    print(f"Valid SQL Rate:      {summary.valid_sql_count}/{summary.total_questions} ({summary.valid_sql_rate:.1%})")
    print(f"Avg Attempts:       {avg_attempts:.2f}")
    print(f"Total Tokens:       {summary.total_tokens:,}")
    print(f"Total Cost:         ${summary.estimated_total_cost_usd:.4f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate LangGraph agent.")
    parser.add_argument("--split", default="test", choices=["dev", "test"])
    args = parser.parse_args()
    evaluate_agent(split=args.split)