"""LLM client supporting Gemini and Groq with disk caching and token tracking."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any

import httpx
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from evaluation.config import eval_settings

logger = logging.getLogger(__name__)

# Estimated pricing per 1M tokens (USD)
_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini": (0.10, 0.40),
    "groq": (0.59, 0.79),
}
_GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


def get_prompt_hash(prompt: str, model: str, temperature: float) -> str:
    """Compute an SHA-256 hash representing a specific model call."""
    content = f"{model}:{temperature}:{prompt}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def calculate_cost_usd(
    input_tokens: int,
    output_tokens: int,
    provider: str = "gemini",
) -> float:
    """Calculate estimated cost in USD based on input and output tokens."""
    in_price, out_price = _PRICING_PER_1M.get(provider, (0.10, 0.40))
    input_cost = (input_tokens / 1_000_000) * in_price
    output_cost = (output_tokens / 1_000_000) * out_price
    return round(input_cost + output_cost, 6)


class LLMClient:
    """Client for generating completions with local disk caching and usage tracking."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        api_key: str | None = None,
        use_cache: bool = True,
    ) -> None:
        self.provider = (provider or eval_settings.llm_provider).lower()
        self.temperature = (
            temperature if temperature is not None else eval_settings.temperature
        )
        self.use_cache = use_cache
        self.cache_dir = eval_settings.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        if self.provider == "groq":
            self.model = model or eval_settings.groq_model
            self.api_key = (
                api_key or eval_settings.groq_api_key or os.getenv("GROQ_API_KEY", "")
            )
        else:
            self.model = model or eval_settings.gemini_model
            self.api_key = (
                api_key
                or eval_settings.google_api_key
                or os.getenv("GOOGLE_API_KEY", "")
            )

    def _call_groq(self, prompt: str) -> tuple[str, int, int]:
        """Call Groq's OpenAI-compatible chat endpoint and return (text, in_tok, out_tok)."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        with httpx.Client(timeout=60.0) as client:
            for attempt in range(5):
                try:
                    resp = client.post(_GROQ_CHAT_URL, headers=headers, json=payload)
                except httpx.RequestError as err:
                    if attempt < 4:
                        logger.warning("Groq network error (%s); retrying in 5s...", err)
                        time.sleep(5)
                        continue
                    raise
                if resp.status_code == 429 and attempt < 4:
                    wait_sec = float(resp.headers.get("retry-after", "15")) + 1.0
                    logger.warning("Groq 429 rate limit; sleeping %.1fs...", wait_sec)
                    time.sleep(wait_sec)
                    continue
                resp.raise_for_status()
                data = resp.json()
                break

        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        in_tok = int(usage.get("prompt_tokens", len(prompt.split()) * 2))
        out_tok = int(usage.get("completion_tokens", len(text.split()) * 2))
        return text, in_tok, out_tok

    def _call_gemini(self, prompt: str) -> tuple[str, int, int]:
        """Call Google Gemini via LangChain and return (text, in_tok, out_tok)."""
        llm = ChatGoogleGenerativeAI(
            model=self.model,
            temperature=self.temperature,
            google_api_key=self.api_key,
        )
        response = llm.invoke([HumanMessage(content=prompt)])
        text = str(response.content)
        usage = response.response_metadata.get("token_usage", {})
        in_tok = int(usage.get("prompt_token_count", len(prompt.split()) * 2))
        out_tok = int(usage.get("candidates_token_count", len(text.split()) * 2))
        return text, in_tok, out_tok

    def complete(self, prompt: str) -> dict[str, Any]:
        """Generate a completion for the prompt, using local disk cache if available."""
        prompt_hash = get_prompt_hash(prompt, self.model, self.temperature)
        cache_file = self.cache_dir / f"{prompt_hash}.json"

        if self.use_cache and cache_file.exists():
            try:
                with open(cache_file, encoding="utf-8") as f:
                    cached_data = json.load(f)
                    cached_data["from_cache"] = True
                    return cached_data
            except (OSError, json.JSONDecodeError) as err:
                logger.warning("Cache read failed for %s: %s", cache_file, err)

        if not self.api_key:
            key_name = "GROQ_API_KEY" if self.provider == "groq" else "GOOGLE_API_KEY"
            raise ValueError(f"{key_name} is not set in .env.")

        start_time = time.perf_counter()
        if self.provider == "groq":
            text, prompt_tokens, completion_tokens = self._call_groq(prompt)
        else:
            text, prompt_tokens, completion_tokens = self._call_gemini(prompt)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

        total_tokens = prompt_tokens + completion_tokens
        cost_usd = calculate_cost_usd(prompt_tokens, completion_tokens, self.provider)

        result_payload = {
            "text": text,
            "model": self.model,
            "latency_ms": elapsed_ms,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "cost_usd": cost_usd,
            "from_cache": False,
        }

        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(result_payload, f, indent=2)
        except OSError as err:
            logger.warning("Cache write failed for %s: %s", cache_file, err)

        # Stay safely under free-tier per-minute token/request limits
        time.sleep(8 if self.provider == "groq" else 13)

        return result_payload