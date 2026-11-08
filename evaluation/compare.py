"""Result-set comparison engine implementing the 8 evaluation rules."""

import math
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from evaluation.config import eval_settings
from evaluation.models import ComparisonResult, QueryExecutionResult


def normalize_cell(val: Any, float_tolerance: float = 1e-4) -> Any:
    """Normalize a database cell into a canonical hashable form for comparison."""
    if val is None:
        return None

    # Booleans are left as bool
    if isinstance(val, bool):
        return val

    # Numbers: int, float, Decimal
    if isinstance(val, (int, float, Decimal)):
        f_val = float(val)
        # Round floats to tolerance bucket so 42.00001 == 42.0
        decimals = max(0, -int(math.log10(float_tolerance)))
        rounded = round(f_val, decimals)
        # Return int if it's effectively a whole number
        if rounded.is_integer():
            return int(rounded)
        return rounded

    # Dates and Timestamps
    if isinstance(val, (datetime, date)):
        return val.isoformat()

    # Strings: strip leading/trailing whitespace
    return str(val).strip()


def normalize_rows(
    rows: list[list[Any]], float_tolerance: float = 1e-4
) -> list[tuple[Any, ...]]:
    """Convert raw database rows into lists of normalized tuples."""
    return [
        tuple(normalize_cell(cell, float_tolerance) for cell in row)
        for row in rows
    ]


def compare_results(
    gold: QueryExecutionResult,
    pred: QueryExecutionResult,
    order_matters: bool = False,
    float_tolerance: float | None = None,
) -> ComparisonResult:
    """Compare predicted query execution against gold execution using the 8 rules."""
    tolerance = (
        float_tolerance
        if float_tolerance is not None
        else eval_settings.float_tolerance
    )

    # Rule 8: Gold result must be successful and non-empty
    if not gold.ok:
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=False,
            reason=f"Gold query failed: {gold.error_message}",
        )
    if gold.row_count == 0:
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=False,
            reason="Gold query returned 0 rows (invalid test question).",
        )

    # Rule 7: Truncation check
    if gold.truncated:
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=False,
            reason="Gold query result was truncated by database row limit.",
        )
    if pred.truncated:
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=False,
            reason="Predicted query result was truncated by database row limit.",
        )

    # If predicted query threw an error
    if not pred.ok:
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=True,
            reason=f"Predicted query execution failed: {pred.error_message}",
        )

    # Rule 4: Column count mismatch
    if len(gold.columns) != len(pred.columns):
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=True,
            reason=f"Column count mismatch: expected {len(gold.columns)}, got {len(pred.columns)}.",
        )

    # Normalize rows into tuples
    gold_tuples = normalize_rows(gold.rows, tolerance)
    pred_tuples = normalize_rows(pred.rows, tolerance)

    # Row count mismatch
    if len(gold_tuples) != len(pred_tuples):
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=True,
            reason=f"Row count mismatch: expected {len(gold_tuples)}, got {len(pred_tuples)}.",
        )

    # Rule 2: Order matters
    if order_matters:
        if gold_tuples == pred_tuples:
            return ComparisonResult(is_correct=True, reason="Exact match (ordered).")
        return ComparisonResult(
            is_correct=False,
            is_valid_comparison=True,
            reason="Rows match out of order, but order_matters was specified.",
        )

    # Rule 3: Multisets comparison (order ignored, duplicates count)
    if Counter(gold_tuples) == Counter(pred_tuples):
        return ComparisonResult(
            is_correct=True, reason="Multiset match (unordered)."
        )

    return ComparisonResult(
        is_correct=False,
        is_valid_comparison=True,
        reason="Row contents do not match gold result.",
    )