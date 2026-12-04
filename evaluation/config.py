"""Configuration settings for the evaluation harness."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class EvalSettings(BaseSettings):
    """Settings controlling evaluation runs, model parameters, and storage paths."""

    # LLM Settings
    llm_provider: str = "gemini"
    google_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    temperature: float = 0.0

    # Paths
    base_dir: Path = Path(__file__).resolve().parent
    questions_file: Path = Path(__file__).resolve().parent / "data" / "questions.jsonl"
    cache_dir: Path = Path(__file__).resolve().parent / "cache"
    results_dir: Path = Path(__file__).resolve().parent / "results"
    baseline_prompt_file: Path = (
        Path(__file__).resolve().parents[1] / "prompts" / "baseline_single_shot.txt"
    )

    # Comparison tolerances
    float_tolerance: float = 1e-4

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


eval_settings = EvalSettings()