# Feature 03: Evaluation Harness and Baseline: Specification

## Goal

Build the measuring instrument before the thing it measures. This feature
produces (1) a trusted question set with verified answers, (2) a harness
that scores any "question to SQL" system the same way, and (3) the
baseline number every later feature must beat.

## Definitions

- **Gold SQL:** a hand-written, hand-verified query that answers a question.
- **Execution accuracy (EX):** share of questions whose predicted SQL
  returns the same result set as the gold SQL. The SQL text does not matter.
- **Valid-SQL rate:** share of predictions that pass validation and execute
  without a database error (valid does not mean correct).
- **Baseline (B0):** one LLM call per question, with the full schema in the
  prompt, no retries, no tools beyond schema lookup.

## Result-set comparison rules (write these down and test every one)

1. Compare rows as tuples, ignoring column names and aliases.
2. Row order is ignored unless the question sets `order_matters: true`.
3. Duplicate rows count (compare as multisets, not sets).
4. Column order must match the gold query.
5. Numbers are normalized (Decimal, int, float) and compared with a stated
   tolerance. Dates and timestamps are compared as ISO strings.
6. `NULL` equals `NULL`.
7. If either result is truncated by the row limit, the comparison is
   marked **invalid**, not correct or wrong, and the question must be fixed.
8. Gold results must be non-empty (an empty gold result would let any
   empty prediction pass).

## Dataset

- File: `evaluation/data/questions.jsonl`, one question per line, validated
  with a pydantic model.
- Fields: `id`, `question`, `gold_sql`, `category`, `difficulty`,
  `order_matters`, `needs_glossary`, `answerable`, `split` (`dev` or `test`),
  `notes`.
- Target: 40 to 60 questions, plus about 5 unanswerable ones (reported
  separately, used later for the honesty metric).
- Categories to cover: single-table filter, aggregation and group-by,
  multi-table join, subquery or window or date logic, and questions that
  depend on a business definition (for example, what "revenue" means).
- Every question has one unambiguous reading, stated in the question text
  where needed.
- **Split policy:** `dev` is for building and tuning. `test` is held out.
  The split is fixed before any model is run and is never changed
  afterward. Test-set runs are logged, and kept rare.

## Baseline

- Prompt in `prompts/baseline_single_shot.txt`.
- Schema text is built by calling the Database MCP server's `list_tables`
  and `describe_table` tools, so the harness exercises the real tool path.
- Generated SQL executes through the Database MCP server's `run_query`.
- Same model, temperature, and settings will be used for every variant in
  the later ablation. The exact model ID is recorded with every run.

## Layout

```text
evaluation/
├── __init__.py
├── config.py        # settings
├── models.py        # EvalQuestion, Prediction, RunSummary
├── dataset.py       # load and validate questions
├── compare.py       # normalize and compare result sets
├── executor.py      # run SQL through the Database MCP server
├── llm.py           # model calls: rate limit, retry, cache, token usage
├── baseline.py      # prompt building and SQL extraction
├── metrics.py       # accuracy, intervals, breakdowns, cost
├── run.py           # command-line entry point
├── data/questions.jsonl
├── cache/           # raw model responses (gitignored)
└── results/         # config.json + summary.json per run (committed)
prompts/baseline_single_shot.txt
```

## Outputs of a run

`evaluation/results/<run_id>/` with: `config.json` (variant, model ID,
prompt hash, temperature, split, date, git commit), `predictions.jsonl`
(per question: SQL, outcome, correct or not, error type, timings, tokens),
and `summary.json`. The console prints execution accuracy as `k/n` with a
95% interval, valid-SQL rate, breakdown by category, average latency, token
totals, and estimated cost.

## Sanity checks (must pass before any model result is believed)

- **Oracle:** feeding the gold SQL in as the prediction gives 100%.
- **Null:** an empty or garbage prediction gives 0%.
- **Mutation:** a gold query with one deliberate change (for example a
  different filter value) is scored wrong.
- Every gold SQL passes the Database server's validator, executes, is
  non-empty, and is not truncated.

## Out of scope

- Schema-aware prompting, the agent, retries, and tracing (later features)
- A public benchmark subset (optional stretch, after Feature 07)

## Success criteria

- Comparison unit tests cover every rule above and pass
- Dataset validation passes for every question
- Oracle, null, and mutation checks pass
- Baseline run completed on the dev and test splits, results saved
- Failures from the baseline run are labelled by type, and the first entry
  is written in `docs/03_experiments.md`
- `pytest -q` and `ruff check .` pass