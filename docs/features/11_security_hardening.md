# Feature 11: Security Hardening

## Goal
Protect the agent against prompt injection, destructive SQL bypasses, and PII leaks, and verify 0% attack success rate with an automated attack test suite.

## Components
- `backend/app/agent/guardrails.py`: `check_prompt_injection()` and `redact_pii()`.
- `backend/app/agent/nodes.py` & `graph.py`: Enforce input guardrails before LLM calls and redact PII before narration.
- `tests/test_security_hardening.py`: Automated attack test suite.