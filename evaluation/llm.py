"""LLM client for Gemini with disk caching, token tracking, and cost estimation."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from evaluation.config import eval_settings

logger = logging.getLogger(__name__)

# Estimated Gemini Flash pricing per 1M tokens (USD)
PRICE_PER_1M_INPUT_TOKENS = 0.10
PRICE_PER_1M_OUTPUT_TOKENS = 0.40


def get_prompt_hash(prompt: str, model: str, temperature: float) -> str:
    """Compute an SHA-256 hash representing a specific model call."""
    content = f"{model}:{temperature}:{prompt}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def calculate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Calculate cost in USD based on input and output tokens."""
    input_cost = (input_tokens / 1_000_000) * PRICE_PER_1M_INPUT_TOKENS
    output_cost = (output_tokens / 1_000_000) * PRICE_PER_1M_OUTPUT_TOKENS
    return round(input_cost + output_cost, 6)


class LLMClient:
    """Client for generating completions with local disk caching and usage tracking."""

    def __init__(
        self,
        model: str | None = None,
        temperature: float | None = None,
        api_key: str | None = None,
        use_cache: bool = True,
    ) -> None:
        self.model = model or eval_settings.gemini_model
        self.temperature = (
            temperature
            if temperature is not None
            else eval_settings.temperature
        )
        self.api_key = (
            api_key or eval_settings.google_api_key or os.getenv("GOOGLE_API_KEY", "")
        )
        self.use_cache = use_cache
        self.cache_dir = eval_settings.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def complete(self, prompt: str) -> dict[str, Any]:
        """Generate a completion for the prompt, using local disk cache if available."""
        prompt_hash = get_prompt_hash(prompt, self.model, self.temperature)
        cache_file = self.cache_dir / f"{prompt_hash}.json"

        # Check local cache
        if self.use_cache and cache_file.exists():
            try:
                with open(cache_file, encoding="utf-8") as f:
                    cached_data = json.load(f)
                    cached_data["from_cache"] = True
                    return cached_data
            except (OSError, json.JSONDecodeError) as err:
                logger.warning("Cache read failed for %s: %s", cache_file, err)

        if not self.api_key:
            raise ValueError(
                "GOOGLE_API_KEY is not set in .env. Please add your Gemini API key."
            )

        llm = ChatGoogleGenerativeAI(
            model=self.model,
            temperature=self.temperature,
            google_api_key=self.api_key,
        )

        start_time = time.perf_counter()
        response = llm.invoke([HumanMessage(content=prompt)])
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # Extract tokens from response metadata
        token_usage = response.response_metadata.get("token_usage", {})
        prompt_tokens = token_usage.get(
            "prompt_token_count", len(prompt.split()) * 2
        )
        completion_tokens = token_usage.get(
            "candidates_token_count", len(str(response.content).split()) * 2
        )
        total_tokens = prompt_tokens + completion_tokens

        cost_usd = calculate_cost_usd(prompt_tokens, completion_tokens)

        result_payload = {
            "text": str(response.content),
            "model": self.model,
            "latency_ms": elapsed_ms,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "cost_usd": cost_usd,
            "from_cache": False,
        }

        # Write to cache
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(result_payload, f, indent=2)
        except OSError as err:
            logger.warning("Cache write failed for %s: %s", cache_file, err)

        return result_payload