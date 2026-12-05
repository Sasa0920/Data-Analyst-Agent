"""Structured step tracing, cost accounting, and optional Langfuse export."""

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from backend.app.core.config import app_settings

logger = logging.getLogger(__name__)


class TraceStep(BaseModel):
    """Single node execution record (no full result rows logged)."""

    step: str
    latency_ms: float = 0.0
    tokens: int = 0
    cost_usd: float = 0.0
    ok: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunTrace(BaseModel):
    """Complete trace summary for a single agent run."""

    run_id: str
    question: str
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    total_latency_ms: float = 0.0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    sql: str = ""
    row_count: int = 0
    error: str | None = None
    steps: list[TraceStep] = Field(default_factory=list)


def save_trace(trace: RunTrace, traces_dir: Path | None = None) -> Path:
    """Save RunTrace as JSON in logs/traces/<run_id>.json."""
    target_dir = traces_dir or app_settings.traces_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{trace.run_id}.json"
    out_path.write_text(trace.model_dump_json(indent=2), encoding="utf-8")
    return out_path


def export_to_langfuse(trace: RunTrace) -> bool:
    """Send RunTrace to Langfuse if LANGFUSE_PUBLIC_KEY and SECRET_KEY are set."""
    pub = app_settings.langfuse_public_key
    sec = app_settings.langfuse_secret_key
    if not pub or not sec:
        return False

    try:
        from langfuse import Langfuse

        client = Langfuse(
            public_key=pub,
            secret_key=sec,
            host=app_settings.langfuse_host,
        )
        with client.start_as_current_observation(
            as_type="span",
            name="data-analyst-agent",
            input={"question": trace.question},
            metadata={
                "run_id": trace.run_id,
                "total_tokens": trace.total_tokens,
                "total_cost_usd": trace.total_cost_usd,
                "total_latency_ms": trace.total_latency_ms,
            },
        ) as root_span:
            root_span.update(
                output={
                    "sql": trace.sql,
                    "row_count": trace.row_count,
                    "error": trace.error,
                }
            )
            for s in trace.steps:
                with client.start_as_current_observation(
                    as_type="span",
                    name=s.step,
                    metadata={
                        "latency_ms": s.latency_ms,
                        "tokens": s.tokens,
                        "cost_usd": s.cost_usd,
                        "ok": s.ok,
                        **s.metadata,
                    },
                ):
                    pass
        client.flush()
    except Exception as err:  # noqa: BLE001
        logger.warning("Langfuse export failed: %s", err)
        return False
    else:
        return True