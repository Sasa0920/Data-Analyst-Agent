"""Run controlled Feature 04 schema variants (B0, S1, S2) through the eval harness."""

import argparse
import math
from datetime import UTC, datetime
from typing import Literal

from backend.app.agent.schema_context.notes import SchemaNotes, load_notes
from backend.app.agent.schema_context.render import render_schema
from backend.app.agent.schema_context.select import select_tables
from backend.app.agent.schema_context.snapshot import SchemaSnapshot, load_snapshot
from backend.app.agent.schema_context.tables_used import extract_tables_used
from backend.app.core.config import app_settings
from evaluation.baseline import build_prompt, extract_sql
from evaluation.compare import compare_results
from evaluation.config import eval_settings
from evaluation.dataset import load_questions
from evaluation.executor import run_sql
from evaluation.llm import LLMClient
from evaluation.metrics import compute_summary
from evaluation.models import QueryExecutionResult, QuestionEvaluation

VariantName = Literal["B0", "S1", "S2"]


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Compute a 95% Wilson score confidence interval for k/n accuracy."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + (z**2) / n
    center = (p + (z**2) / (2 * n)) / denom
    margin = (z * math.sqrt((p * (1 - p) + (z**2) / (4 * n)) / n)) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def _build_variant_schema(
    variant: VariantName,
    question_text: str,
    snapshot: SchemaSnapshot,
    notes: SchemaNotes,
) -> tuple[str, list[str]]:
    """Build schema text and return (schema_text, shown_table_names)."""
    if variant == "B0":
        shown = [t.name for t in snapshot.tables]
        return render_schema(snapshot, mode="plain"), shown
    if variant == "S1":
        shown = [t.name for t in snapshot.tables]
        return render_schema(snapshot, notes=notes, mode="enriched"), shown

    # S2: enriched + selected tables + join-path expansion
    shown = select_tables(question_text, snapshot, notes=notes)
    text = render_schema(
        snapshot,
        notes=notes,
        mode="enriched",
        selected_tables=shown,
    )
    return text, shown


def run_variant_once(
    variant: VariantName,
    split: str,
    repeat_idx: int,
    use_cache: bool,
) -> dict[str, float | int | str]:
    """Execute one full evaluation pass for a single variant."""
    snapshot = load_snapshot()
    notes = load_notes()
    llm_client = LLMClient(use_cache=use_cache)
    questions = [q for q in load_questions(split=split) if q.answerable]

    run_id = f"{variant}_{split}_r{repeat_idx}_{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}"
    timestamp = datetime.now(UTC).isoformat()
    results_dir = eval_settings.results_dir / run_id
    results_dir.mkdir(parents=True, exist_ok=True)

    evaluations: list[QuestionEvaluation] = []
    missing_table_failures = 0

    for q in questions:
        schema_text, shown_tables = _build_variant_schema(
            variant, q.question, snapshot, notes
        )
        prompt = build_prompt(
            q.question,
            schema_text,
            prompt_file=app_settings.schema_aware_prompt_file,
        )
        llm_res = llm_client.complete(prompt)
        predicted_sql = extract_sql(llm_res["text"])

        gold_res = run_sql(q.gold_sql, max_rows=200)
        if predicted_sql:
            pred_res = run_sql(predicted_sql, max_rows=200)
            is_valid_sql = pred_res.ok
        else:
            pred_res = QueryExecutionResult(
                ok=False,
                error_type="extraction",
                error_message="No SQL query found in LLM output.",
            )
            is_valid_sql = False

        comp = compare_results(gold_res, pred_res, order_matters=q.order_matters)
        is_correct = comp.is_correct and comp.is_valid_comparison

        error_type = pred_res.error_type
        if not is_correct:
            needed = extract_tables_used(q.gold_sql)
            if not needed.issubset(set(shown_tables)):
                error_type = "needed_table_not_shown"
                missing_table_failures += 1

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
                latency_ms=llm_res["latency_ms"],
                tokens_used=llm_res["total_tokens"],
                estimated_cost_usd=llm_res["cost_usd"],
                error_type=error_type,
                error_message=pred_res.error_message,
            )
        )

    pred_path = results_dir / "predictions.jsonl"
    with open(pred_path, "w", encoding="utf-8") as f:
        f.writelines(ev.model_dump_json() + "\n" for ev in evaluations)

    summary = compute_summary(
        evaluations=evaluations,
        run_id=run_id,
        model=llm_client.model,
        split=split,
        timestamp=timestamp,
    )
    (results_dir / "summary.json").write_text(
        summary.model_dump_json(indent=2), encoding="utf-8"
    )

    lo, hi = wilson_interval(summary.correct_count, summary.total_questions)
    return {
        "variant": variant,
        "repeat": repeat_idx,
        "correct": summary.correct_count,
        "total": summary.total_questions,
        "accuracy": summary.execution_accuracy,
        "ci_low": lo,
        "ci_high": hi,
        "valid_sql_rate": summary.valid_sql_rate,
        "tokens": summary.total_tokens,
        "cost_usd": summary.estimated_total_cost_usd,
        "missing_table_failures": missing_table_failures,
    }


def main() -> None:
    """CLI entrypoint for comparing B0, S1, and S2 variants."""
    parser = argparse.ArgumentParser(description="Run Feature 04 schema variants.")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument(
        "--variants",
        nargs="+",
        default=["B0", "S1", "S2"],
        choices=["B0", "S1", "S2"],
    )
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args()

    print(
        f"\n{'Variant':>7} | {'Rep':>3} | {'Acc (k/n)':>13} | {'95% CI':>15} | "
        f"{'Valid':>6} | {'Tokens':>8} | {'Cost':>8} | {'MissingTbl':>10}"
    )
    print("-" * 92)

    for variant in args.variants:
        for rep in range(1, args.repeats + 1):
            # Disable cache on repeat > 1 if measuring true repeat spread
            use_cache = (not args.no_cache) and (rep == 1)
            row = run_variant_once(variant, args.split, rep, use_cache=use_cache)
            acc_str = f"{row['correct']}/{row['total']} ({row['accuracy']:.1%})"
            ci_str = f"[{row['ci_low']:.1%}, {row['ci_high']:.1%}]"
            print(
                f"{row['variant']:>7} | {row['repeat']:>3} | {acc_str:>13} | "
                f"{ci_str:>15} | {row['valid_sql_rate']:>5.1%} | {row['tokens']:>8,} | "
                f"${row['cost_usd']:>7.4f} | {row['missing_table_failures']:>10}"
            )


if __name__ == "__main__":
    main()