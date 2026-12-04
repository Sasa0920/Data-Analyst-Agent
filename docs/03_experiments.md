# Experiments Log

All experiments are evaluated against the Feature 03 harness using the same LLM model, temperature (`0.0`), SQL extractor, and dataset split.

---

## Feature 03: Single-Shot Baseline (Reference Run)
- **Run ID:** `baseline_dev_20261201T083622`
- **Model:** `gemini-2.5-flash-lite` (Free Tier)
- **Split:** `dev` (25 answerable questions)
- **Execution Accuracy:** `21/25` (`84.0%`) | **Valid SQL Rate:** `25/25` (`100.0%`)
- **Total Tokens:** `93,304` | **Avg Latency:** `1402.6 ms` | **Total Cost:** `$0.0095`
- **Note:** Switched to Groq `openai/gpt-oss-120b` for controlled multi-repeat Feature 04+ experiments due to Gemini Free Tier's 20 requests/day cap.

---

## Feature 04: Schema-Aware Prompting

### Hypotheses
- **H1 (Enrichment):** Adding table/column descriptions, explicit PK/FK links, and bounded low-cardinality sample values improves execution accuracy over the plain schema (`B0`).
- **H2 (Selection):** Showing only the top-`k` relevant tables plus FK join-path tables (`S2`) maintains or improves accuracy while reducing prompt tokens and cost.

---

### Experiment 4.1: Table Selection Recall at `k` (`dev` split, 25 answerable questions)

Command: `python -m evaluation.selection_eval --split dev`

| `k` | Join Expansion | Table Recall | Table Precision | Avg Tables Shown |
|---:|:---:|---:|---:|---:|
| 3 | False | 82.0% | 36.0% | 3.0 |
| 3 | True | 82.0% | 35.0% | 3.1 |
| 5 | False | 91.3% | 24.0% | 5.0 |
| 5 | True | 92.7% | 23.7% | 5.2 |
| **7** | **True** | **100.0%** | **18.8%** | **7.4** |
| 10 | False | 100.0% | 13.6% | 10.0 |
| 10 | True | 100.0% | 13.4% | 10.2 |

**Chosen `SCHEMA_TOP_K = 7`:** Smallest `k` achieving `100.0%` table recall on `dev` (zero missing-table failures) while cutting the schema from 22 tables/views to `7.4` tables on average.

---

### Experiment 4.2: Schema Variants Comparison (`dev` split, 3 repeats each)

Command: `python -m evaluation.variants --split dev --repeats 3`  
Model: `openai/gpt-oss-120b` (Groq) | `SCHEMA_TOP_K = 7`

| Variant | Description | Rep 1 | Rep 2 | Rep 3 | Mean | Spread | Valid SQL | Avg Tokens | Avg Cost | Missing Table |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **B0** | Plain full schema | 84.0% | 84.0% | 84.0% | 84.0% | 0.0% | 100.0% | 31,738 | $0.0193 | 0 |
| **S1** | Enriched full schema | 88.0% | 84.0% | 88.0% | 86.7% | 4.0% | 100.0% | 52,828 | $0.0317 | 0 |
| **S2** | Enriched selected (`k=7`) + join paths | 88.0% | 88.0% | 84.0% | **86.7%** | 4.0% | 100.0% | **24,496** | **$0.0150** | **0** |

**What helped:**
- Filtering to `k = 7` relevant tables plus FK join-path expansion (`S2`) matched `S1`'s `86.7%` mean accuracy (`+2.7%` over `B0`) while cutting tokens by **53.6% vs. `S1`** and **22.8% vs. `B0`**, with zero missing-table failures.

**What did not help / caveats:**
- Enriching all 22 tables/views (`S1`) increased prompt tokens by 66.5% over `B0` without outperforming `S2`.

---

### Experiment 4.3: Final `test` Split Verification (Run Once)

Command: `python -m evaluation.variants --split test --variants S2 --repeats 1`

| Variant | Split | Execution Accuracy (`k/n`) | 95% Wilson CI | Valid SQL Rate | Total Tokens | Cost (USD) | Missing Table Failures |
|---|---|---:|---:|---:|---:|---:|---:|
| **S2** | `test` | `7/10` (`70.0%`) | `[39.7%, 89.2%]` | `100.0%` | `10,696` | `$0.0066` | `0` |



