"""Evaluate table selection recall and precision across values of k (no LLM calls)."""

import argparse

from backend.app.agent.schema_context.notes import load_notes
from backend.app.agent.schema_context.select import select_tables
from backend.app.agent.schema_context.snapshot import load_snapshot
from backend.app.agent.schema_context.tables_used import extract_tables_used
from evaluation.dataset import load_questions


def evaluate_selection(split: str = "dev", k_values: list[int] | None = None) -> None:
    """Measure table recall and precision for multiple top-k settings."""
    ks = k_values or [3, 5, 7, 10]
    snapshot = load_snapshot()
    notes = load_notes()
    questions = [q for q in load_questions(split=split) if q.answerable]

    print(f"\nEvaluating table selection on {len(questions)} '{split}' questions...\n")
    print(f"{'k':>3} | {'Join Exp':>8} | {'Recall':>8} | {'Precision':>9} | {'Avg Tables':>10}")
    print("-" * 50)

    for k in ks:
        for expand in (False, True):
            recalls: list[float] = []
            precisions: list[float] = []
            selected_counts: list[int] = []

            for q in questions:
                gold_tables = extract_tables_used(q.gold_sql)
                if not gold_tables:
                    continue
                selected = set(
                    select_tables(
                        q.question,
                        snapshot,
                        notes=notes,
                        top_k=k,
                        expand_joins=expand,
                    )
                )
                hits = len(gold_tables & selected)
                recalls.append(hits / len(gold_tables))
                precisions.append(hits / len(selected) if selected else 0.0)
                selected_counts.append(len(selected))

            avg_rec = sum(recalls) / len(recalls)
            avg_prec = sum(precisions) / len(precisions)
            avg_cnt = sum(selected_counts) / len(selected_counts)
            print(
                f"{k:>3} | {expand!s:>8} | {avg_rec:>7.1%} | {avg_prec:>8.1%} | {avg_cnt:>10.1f}"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate table selection recall at k.")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    args = parser.parse_args()
    evaluate_selection(split=args.split)