"""Baseline single-shot prompt builder and SQL extractor."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from evaluation.config import eval_settings
from evaluation.llm import LLMClient
from evaluation.models import EvalQuestion
from mcp_servers.database.server import describe_table, list_tables


def build_schema_text() -> str:
    """Call Database MCP tools to build a schema string for the prompt."""
    tables_result = list_tables()
    if not tables_result.get("ok"):
        raise RuntimeError(f"Failed to list tables: {tables_result}")

    schema_parts: list[str] = []
    for table in tables_result.get("tables", []):
        table_name = table["table_name"]
        desc = describe_table(table_name)
        if not desc.get("ok"):
            continue

        cols = ", ".join(
            f"{c['column_name']} ({c['data_type']})"
            for c in desc.get("columns", [])
        )
        pks = ", ".join(desc.get("primary_keys", []))
        schema_parts.append(
            f"TABLE {table_name}:\n  Columns: {cols}\n  Primary key: {pks}"
        )

    return "\n\n".join(schema_parts)


def build_prompt(
    question: str,
    schema_text: str,
    prompt_file: Path | None = None,
) -> str:
    """Fill the baseline prompt template with schema and question."""
    target = prompt_file or eval_settings.baseline_prompt_file
    template = target.read_text(encoding="utf-8")
    return template.replace("{schema}", schema_text).replace("{question}", question)


def extract_sql(llm_response: str) -> str | None:
    """Extract SQL from LLM response text, stripping markdown code fences."""
    # Match markdown code fences like ```sql ... ``` or ``` ... ```
    fenced = re.search(
        r"```(?:sql)?\s*(.*?)```",
        llm_response,
        re.DOTALL | re.IGNORECASE,
    )
    if fenced:
        extracted = fenced.group(1).strip()
        return extracted if extracted else None

    cleaned = llm_response.strip()
    return cleaned if cleaned else None


def run_baseline_on_question(
    question: EvalQuestion,
    schema_text: str,
    llm_client: LLMClient,
) -> dict[str, Any]:
    """Run baseline prediction for a single question and return metadata."""
    prompt = build_prompt(question.question, schema_text)
    result = llm_client.complete(prompt)
    sql = extract_sql(result["text"])
    return {
        "predicted_sql": sql,
        "latency_ms": result["latency_ms"],
        "total_tokens": result["total_tokens"],
        "cost_usd": result["cost_usd"],
        "from_cache": result["from_cache"],
    }