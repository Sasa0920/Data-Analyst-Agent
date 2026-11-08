"""CLI entry point for running evaluation and recording results."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime

from evaluation.baseline import build_schema_text, run_baseline_on_question
from evaluation.compare import compare_results
from evaluation.config import eval_settings
from evaluation.dataset import load_questions
from evaluation.executor import run_sql
from evaluation.llm import LLMClient
from evaluation.metrics import compute_summary
from evaluation.models import QueryExecutionResult, QuestionEvaluation


def run_evaluation(split: str = "dev", use_cache: bool = True) -> None:
    """Run baseline evaluation on the given dataset split."""
    run_id = f"baseline_{split}_{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}"
    timestamp = datetime.now(UTC).isoformat()
    results_dir = eval_settings.results_dir / run_id
    results_dir.mkdir(parents=True, exist_ok=True)

    llm_client = LLMClient(use_cache=use_cache)
    questions = load_questions(split=split)
    answerable = [q for q in questions if q.answerable]

    print(f"\nLoaded {len(answerable)} answerable questions for split='{split}'")
    print("Building schema from MCP tools...")
    schema_text = build_schema_text()
    print(f"Schema text generated ({len(schema_text)} chars).\n")

    evaluations: list[QuestionEvaluation] = []

    for i, question in enumerate(answerable, start=1):
        print(f"[{i}/{len(answerable)}] {question.id}: {question.question[:60]}...")

        # 1. LLM prediction
        prediction = run_baseline_on_question(question, schema_text, llm_client)
        predicted_sql = prediction["predicted_sql"]

        # 2. Execute Gold SQL
        gold_result = run_sql(question.gold_sql, max_rows=200)

        # 3. Execute Predicted SQL
        if predicted_sql:
            pred_result = run_sql(predicted_sql, max_rows=200)
            is_valid_sql = pred_result.ok
        else:
            pred_result = QueryExecutionResult(
                ok=False,
                error_type="extraction",
                error_message="No SQL query found in LLM output.",
            )
            is_valid_sql = False

        # 4. Compare results
        comparison = compare_results(
            gold=gold_result,
            pred=pred_result,
            order_matters=question.order_matters,
        )

        evaluation = QuestionEvaluation(
            question_id=question.id,
            question=question.question,
            gold_sql=question.gold_sql,
            predicted_sql=predicted_sql,
            is_valid_sql=is_valid_sql,
            is_correct=comparison.is_correct and comparison.is_valid_comparison,
            category=question.category,
            difficulty=question.difficulty,
            split=question.split,
            latency_ms=prediction["latency_ms"],
            tokens_used=prediction["total_tokens"],
            estimated_cost_usd=prediction["cost_usd"],
            error_type=pred_result.error_type,
            error_message=pred_result.error_message,
        )
        evaluations.append(evaluation)

        mark = "✓" if evaluation.is_correct else "✗"
        print(f"  {mark} valid_sql={evaluation.is_valid_sql} correct={evaluation.is_correct}")

    # Save predictions.jsonl
    pred_path = results_dir / "predictions.jsonl"
    with open(pred_path, "w", encoding="utf-8") as f:
        f.writelines(ev.model_dump_json() + "\n" for ev in evaluations)

    # Compute and save summary.json
    summary = compute_summary(
        evaluations=evaluations,
        run_id=run_id,
        model=llm_client.model,
        split=split,
        timestamp=timestamp,
    )
    summary_path = results_dir / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(summary.model_dump_json(indent=2))

    # Print summary dashboard
    print(f"\n{'='*55}")
    print(f"EVALUATION COMPLETE: {run_id}")
    print(f"Model: {summary.model} | Split: {split}")
    print(f"Execution Accuracy: {summary.correct_count}/{summary.total_questions} ({summary.execution_accuracy:.1%})")
    print(f"Valid SQL Rate:      {summary.valid_sql_count}/{summary.total_questions} ({summary.valid_sql_rate:.1%})")
    print(f"Average Latency:    {summary.avg_latency_ms:.1f} ms")
    print(f"Total Tokens:       {summary.total_tokens:,}")
    print(f"Total Cost:         ${summary.estimated_total_cost_usd:.4f}")
    print(f"\nAccuracy by Category:   {summary.accuracy_by_category}")
    print(f"Accuracy by Difficulty: {summary.accuracy_by_difficulty}")
    print(f"\nArtifacts saved to: {results_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run evaluation against baseline LLM.")
    parser.add_argument(
        "--split",
        default="dev",
        choices=["dev", "test"],
        help="Dataset split to evaluate (default: dev)",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass disk cache for LLM calls",
    )
    args = parser.parse_args()
    run_evaluation(split=args.split, use_cache=not args.no_cache)