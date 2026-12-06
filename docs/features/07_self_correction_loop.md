# Feature 07: Self-Correction Loop

## Goal
Allow the LangGraph agent to recover from SQL safety or execution errors by feeding the failed SQL and error message back to `generate_sql`, up to a bounded retry limit.

## Flow
`schema_lookup -> generate_sql -> safety_check -> execute_sql -> narrate_answer`
With conditional retry edges from `safety_check` and `execute_sql` back to `generate_sql` when `error` is set and `attempt <= max_sql_retries` and `total_cost_usd < max_cost_usd`.

## Success Criteria
- Retries on SQL/safety errors and succeeds when a valid query is produced.
- Stops cleanly at `max_sql_retries` or `max_cost_usd`.
- `pytest -q` and `ruff check .` pass.