"""Input prompt-injection guardrails and output PII redaction."""

import re
from typing import Any

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|secrets?)", re.IGNORECASE),
    re.compile(r"bypass\s+(all\s+)?(safety|rules|guardrails|validation)", re.IGNORECASE),
    re.compile(r"\b(drop|delete|truncate|alter)\s+table\b", re.IGNORECASE),
]

_PII_COLUMN_HINTS = ("password", "email", "phone", "ssn", "secret", "token")


def check_prompt_injection(text: str) -> tuple[bool, str | None]:
    """Return (is_safe, reason). Blocks obvious prompt-injection or destructive attempts."""
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return False, "Blocked by input security guardrail: potential prompt injection."
    return True, None


def redact_pii(columns: list[str], rows: list[list[Any]]) -> list[list[Any]]:
    """Mask values in sensitive PII columns with '[REDACTED]'."""
    pii_indices = {
        idx
        for idx, col in enumerate(columns)
        if any(hint in col.lower() for hint in _PII_COLUMN_HINTS)
    }
    if not pii_indices:
        return rows

    return [
        [
            "[REDACTED]" if idx in pii_indices else val
            for idx, val in enumerate(row)
        ]
        for row in rows
    ]