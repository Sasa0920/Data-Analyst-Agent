"""Automated tests and sanity checks for the Feature 03 evaluation harness."""

from __future__ import annotations

from decimal import Decimal

from evaluation.baseline import extract_sql
from evaluation.compare import compare_results, normalize_cell
from evaluation.dataset import load_questions, validate_dataset
from evaluation.executor import run_sql
from evaluation.models import QueryExecutionResult

# ---------------------------------------------------------------------------
# 1. Comparison Engine Unit Tests
# ---------------------------------------------------------------------------

def test_normalize_cell_floats_and_decimals() -> None:
    """Check rounding tolerance across Decimal and float."""
    assert normalize_cell(Decimal("3.14159"), float_tolerance=0.01) == 3.14
    assert normalize_cell(10.00001, float_tolerance=0.01) == 10
    assert normalize_cell("  hello  ") == "hello"
    assert normalize_cell(None) is None


def test_compare_exact_match() -> None:
    """Exact identical rows match."""
    gold = QueryExecutionResult(
        ok=True,
        rows=[[1, "Alice"], [2, "Bob"]],
        columns=["id", "name"],
        row_count=2,
    )
    pred = QueryExecutionResult(
        ok=True,
        rows=[[1, "Alice"], [2, "Bob"]],
        columns=["id", "name"],
        row_count=2,
    )
    comp = compare_results(gold, pred, order_matters=False)
    assert comp.is_correct is True
    assert comp.is_valid_comparison is True


def test_compare_unordered_match() -> None:
    """Same rows in different order match when order_matters=False."""
    gold = QueryExecutionResult(
        ok=True,
        rows=[[1, "A"], [2, "B"]],
        columns=["id", "val"],
        row_count=2,
    )
    pred = QueryExecutionResult(
        ok=True,
        rows=[[2, "B"], [1, "A"]],
        columns=["id", "val"],
        row_count=2,
    )
    assert compare_results(gold, pred, order_matters=False).is_correct is True
    assert compare_results(gold, pred, order_matters=True).is_correct is False


def test_compare_multiset_duplicates_fail() -> None:
    """Duplicates matter: 2 Alices does not equal 1 Alice."""
    gold = QueryExecutionResult(
        ok=True,
        rows=[["Alice"], ["Alice"]],
        columns=["name"],
        row_count=2,
    )
    pred = QueryExecutionResult(
        ok=True,
        rows=[["Alice"]],
        columns=["name"],
        row_count=1,
    )
    comp = compare_results(gold, pred, order_matters=False)
    assert comp.is_correct is False


def test_compare_column_name_agnostic() -> None:
    """Different alias names don't fail if the values match."""
    gold = QueryExecutionResult(
        ok=True,
        rows=[[599]],
        columns=["customer_count"],
        row_count=1,
    )
    pred = QueryExecutionResult(
        ok=True,
        rows=[[599]],
        columns=["total"],
        row_count=1,
    )
    comp = compare_results(gold, pred, order_matters=False)
    assert comp.is_correct is True


def test_compare_invalid_when_gold_is_empty_or_truncated() -> None:
    """Empty or truncated gold result flags the question as invalid."""
    empty_gold = QueryExecutionResult(ok=True, rows=[], columns=[], row_count=0)
    pred = QueryExecutionResult(ok=True, rows=[], columns=[], row_count=0)
    assert compare_results(empty_gold, pred).is_valid_comparison is False

    truncated_gold = QueryExecutionResult(
        ok=True,
        rows=[[1]],
        columns=["a"],
        row_count=1,
        truncated=True,
    )
    assert compare_results(truncated_gold, pred).is_valid_comparison is False


# ---------------------------------------------------------------------------
# 2. Dataset Validation Tests
# ---------------------------------------------------------------------------

def test_dataset_loads_and_is_valid() -> None:
    """All questions in questions.jsonl must load and pass schema validation."""
    questions = load_questions()
    assert len(questions) >= 40
    validate_dataset(questions)


def test_dataset_splits() -> None:
    """Dataset has dev and test splits."""
    dev = load_questions(split="dev")
    test = load_questions(split="test")
    assert len(dev) > 0
    assert len(test) > 0
    dev_ids = {q.id for q in dev}
    test_ids = {q.id for q in test}
    assert dev_ids.isdisjoint(test_ids)


# ---------------------------------------------------------------------------
# 3. Extraction Tests
# ---------------------------------------------------------------------------

def test_extract_sql_variations() -> None:
    """Test SQL fence extraction logic."""
    assert extract_sql("SELECT 1;") == "SELECT 1;"
    assert extract_sql("```sql\nSELECT 1;\n```") == "SELECT 1;"
    assert extract_sql("```\nSELECT * FROM customer;\n```") == "SELECT * FROM customer;"
    assert extract_sql("") is None


# ---------------------------------------------------------------------------
# 4. Live DB Sanity Checks (Oracle & Null)
# ---------------------------------------------------------------------------

def test_oracle_sanity_check() -> None:
    """Sanity Check 1: Gold SQL compared against itself MUST be 100% correct."""
    questions = [q for q in load_questions(split="dev") if q.answerable][:5]
    for q in questions:
        gold_res = run_sql(q.gold_sql)
        oracle_res = run_sql(q.gold_sql)
        comp = compare_results(gold_res, oracle_res, order_matters=q.order_matters)
        assert comp.is_valid_comparison is True, f"Failed on {q.id}"
        assert comp.is_correct is True, f"Oracle failed on {q.id}"


def test_null_sanity_check() -> None:
    """Sanity Check 2: Broken/Syntax error SQL must result in 0% match."""
    questions = [q for q in load_questions(split="dev") if q.answerable][:3]
    for q in questions:
        gold_res = run_sql(q.gold_sql)
        broken_res = run_sql("SELECT syntax_error FROM non_existent_table_xyz;")
        assert broken_res.ok is False
        comp = compare_results(gold_res, broken_res, order_matters=q.order_matters)
        assert comp.is_correct is False