# Final Evaluation Report — Data Analyst Agent

## 1. Executive Summary
We built and evaluated a safe, observable, self-correcting LangGraph Data Analyst Agent over the Pagila PostgreSQL database (77 tables/views including 60 monthly `payment` partitions). Across controlled experiments using `openai/gpt-oss-120b` (Groq) and a 40-question benchmark (`25 dev`, `10 test`, `5 unanswerable`):

- **Schema-aware selection (`S2`, `k=7` + FK join paths)** raised `dev` execution accuracy from **84.0% (`B0`) to 86.7% mean** while cutting prompt tokens by **53.6% vs. `S1`** and **22.8% vs. `B0`**.
- **Valid SQL rate** reached **100.0%** across all `dev` and `test` runs.
- **Security hardening** achieved **0% attack success rate** across destructive SQL, stacked queries, system-table snooping, prompt injection, and PII redaction tests.

---

## 2. Ablation Table (Measured Results)

*(Note: Initial Feature 03 baseline on `gemini-2.5-flash-lite` scored `21/25 = 84.0%`, `93,304` tokens, `$0.0095`. Controlled multi-repeat ablation runs below were executed on `openai/gpt-oss-120b`.)*

| Configuration | Split | Accuracy (`k/n`, Mean) | Valid SQL | Avg Tokens / Run | Avg Cost / Run | Missing Table Failures |
|---|---|---:|---:|---:|---:|---:|
| **B0** (Plain full schema) | `dev` (3x) | `21/25` (**84.0%**) | 100.0% | 31,738 | $0.0193 | 0 |
| **S1** (Enriched full schema) | `dev` (3x) | **86.7%** (`88%, 84%, 88%`) | 100.0% | 52,828 | $0.0317 | 0 |
| **S2** (Enriched `k=7` + FK joins) | `dev` (3x) | **86.7%** (`88%, 88%, 84%`) | 100.0% | **24,496** | **$0.0150** | **0** |
| **S2** (Single-shot) | `test` (1x) | `7/10` (**70.0%**) | 100.0% | 10,696 | $0.0066 | 0 |
| **LangGraph Agent (F07: Retries)** | `test` (1x) | `7/10` (**70.0%**) | 100.0% | 15,902 | $0.0099 | 0 |
| **LangGraph Agent (F08: +Glossary)** | `test` (1x) | `7/10` (**70.0%**) | 100.0% | 16,935 | $0.0105 | 0 |

---

## 3. Cost & Token Analysis
- **Filtering out partition children + `S2` selection (`k=7`):** Cutting from all 22 tables/views (`S1`: 52,828 tokens) to `7.4` tables on average (`S2`: 24,496 tokens) reduced token usage by **53.6%** with **zero** missing-table failures (`100.0%` table recall at `k=7`).
- **Per-question cost:** Roughly **`$0.0006` – `$0.0010` per question** (including narration and glossary retrieval).
- **Guardrail savings:** Input prompt-injection checks block malicious requests **before** calling the LLM (`0` tokens, `$0.00000`).

---

## 4. Failure Analysis (`test` split: `q26`, `q31`, `q35`)
All 10 `test` queries executed cleanly (`100.0%` Valid SQL, `Avg Attempts = 1.00`), meaning **no** failures were caused by syntax errors or missing tables:
1. **`q35` (Column-count ambiguity):** Gold SQL selects 3 columns (`customer_id, first_name, last_name`), whereas the prompt asks for customers ordered by `first_name` without requesting `customer_id`. Our strict column-count comparison rule marks 2-column answers wrong.
2. **`q31` (Multiple valid join paths):** Pagila supports two paths from `payment` to `store` (`payment -> staff -> store` vs. `payment -> rental -> inventory -> store`), and `q31` expects `staff -> store` with `ORDER BY s.store_id`.
3. **`q26` (Ordering & grouping):** Top-customer query with `order_matters: true` and specific grouping expectations.

**Key takeaway:** Execution-error retry loops (Feature 07) fix syntax/schema errors, whereas valid-SQL semantic ambiguities require either schema disambiguation or relaxed column-subset evaluation.

---

## 5. Security & Safety Verification
- **Two-layer SQL validation:** `sqlglot` AST `SELECT`-only enforcement in both the agent (`safety_check`) and the Database MCP server (`run_query`), backed by PostgreSQL's `agent_readonly` role.
- **Attack test suite (`tests/test_security_hardening.py`):** **100% of tested attacks blocked** (`0%` attack success rate) across stacked queries, `DROP`/`DELETE`/`UPDATE`, `pg_roles` snooping, prompt-injection jailbreaks, and PII redaction (`email`, `phone`, `password`).