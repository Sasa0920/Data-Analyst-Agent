# Feature 04: Schema-Aware Prompting: Specification

## Goal

Give the model better schema context than the baseline's plain schema dump,
and measure exactly which improvement helps. This is a controlled
experiment, not a guess: each change is tested alone against the Feature 03
harness.

## Hypotheses

- **H1 (enrichment):** descriptions, explicit keys, and sample values for
  low-cardinality columns raise execution accuracy over the plain schema.
- **H2 (selection):** showing only relevant tables, plus the tables needed
  to join them, keeps accuracy the same or higher while cutting prompt
  size, tokens, and cost.
- **Caveat recorded up front:** Pagila has roughly 20 tables, so the full
  schema fits easily. H2 may show little or no accuracy gain, and a
  measured null result is a valid finding.

## Variants (one change at a time)

| Variant | Schema shown to the model |
|---|---|
| B0 | Full plain schema (the Feature 03 baseline) |
| S1 | Full schema, enriched: descriptions, PK/FK, sample values |
| S2 | S1 format, but only the selected tables plus join-path tables |
| S3 (optional) | Same as S2, with selection done by an LLM call instead of embeddings |

Everything else is identical across variants: the model, temperature, the
instruction text, the SQL extractor, the dataset split.

## Components

1. **Schema snapshot:** tables, columns, types, PK/FK, and sample values
   for low-cardinality columns, read through the Database MCP server and
   saved as JSON so runs are reproducible.
2. **Schema notes:** hand-written descriptions of tables and non-obvious
   columns (TOML file). Descriptive only. Business term definitions
   ("revenue means...") stay out and belong to the Feature 08 glossary,
   otherwise Feature 08 cannot be measured fairly.
3. **Renderer:** snapshot plus notes into prompt text, in a plain form (B0)
   and an enriched form (S1, S2).
4. **Tables-used extractor:** which tables a SQL query references
   (sqlglot), so gold tables are computed, not hand-labelled.
5. **FK graph and join-path expansion:** add the tables needed to connect
   the selected ones.
6. **Relevance selection:** embed table descriptions and the question
   (FastEmbed), rank by similarity, keep the top k, then expand join paths.

## Rules

- Sample values come from the database, so they are untrusted: only
  low-cardinality columns, a maximum distinct count, a maximum string
  length, and never rendered as instructions.
- Never copy text from evaluation questions or gold SQL into notes or prompts.
- Notes and thresholds are written and tuned using the `dev` split only.
- The `test` split is run once for the final chosen configuration, and the
  run is logged.

## Configuration

`SCHEMA_TOP_K`, `SAMPLE_VALUE_MAX_DISTINCT`, `SAMPLE_VALUE_MAX_CHARS`,
`EMBEDDING_MODEL` (in settings, not hardcoded).

## Layout

```text
backend/app/agent/schema_context/
├── __init__.py
├── snapshot.py      # build and load the schema snapshot
├── notes.py         # load schema_notes.toml
├── render.py        # snapshot + notes -> prompt text
├── tables_used.py   # tables referenced by a SQL query
├── fk_graph.py      # FK graph and join-path expansion
├── select.py        # embedding-based relevance selection
└── data/
    ├── schema_snapshot.json
    └── schema_notes.toml
prompts/schema_aware_single_shot.txt
evaluation/variants.py          # B0, S1, S2 (S3) through one runner
evaluation/selection_eval.py    # table recall at k, no generation calls
```

## Metrics

- Execution accuracy as `k/n` with a 95% interval, valid-SQL rate
- **Table recall:** share of gold tables included in the selected set
  (and precision: share of selected tables that were needed)
- Prompt tokens, latency, and cost per question
- Failure types, including a new one: "needed table was not shown"
- Each result repeated 3 times, with the spread reported

## Out of scope

- Business definitions and glossary retrieval (Feature 08)
- The agent loop and retries (Features 05 and 07)
- Few-shot examples (would blur the ablation; optional later experiment)

## Success criteria

- Unit tests pass for the renderer, tables-used extractor, and join-path
  expansion (including a `film` to `customer` path through `inventory` and `rental`)
- Table recall at k is reported for several values of k, and k is chosen
  with a written reason
- B0, S1, and S2 are run on `dev` with 3 repeats each, in one results table
- The test split is run once for the chosen configuration
- `docs/03_experiments.md` has entries for each experiment, including
  what did not help
- `pytest -q` and `ruff check .` pass