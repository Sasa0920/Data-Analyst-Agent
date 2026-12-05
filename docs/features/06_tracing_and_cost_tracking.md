# Feature 06: Tracing and Cost Tracking

## Goal
Record step-by-step latency, token usage, and USD cost for every agent run, enforce a per-run cost budget, and optionally export traces to Langfuse.

## Rules
- Log SQL, row counts, timings, and token usage. Never log full result rows.
- Every run enforces a `max_cost_usd` budget.
- Traces are always saved locally to `logs/traces/<run_id>.json` and exported to Langfuse when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set.