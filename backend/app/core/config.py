"""Application-wide configuration settings."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Typed settings loaded from environment variables and .env."""

    # Schema-aware prompting (Feature 04)
    schema_top_k: int = 7
    sample_value_max_distinct: int = 10
    sample_value_max_chars: int = 40
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    # Paths
    schema_context_dir: Path = (
        Path(__file__).resolve().parents[1] / "agent" / "schema_context"
    )
    schema_snapshot_file: Path = (
        Path(__file__).resolve().parents[1]
        / "agent"
        / "schema_context"
        / "data"
        / "schema_snapshot.json"
    )
    schema_notes_file: Path = (
        Path(__file__).resolve().parents[1]
        / "agent"
        / "schema_context"
        / "data"
        / "schema_notes.toml"
    )
    schema_aware_prompt_file: Path = (
        Path(__file__).resolve().parents[3]
        / "prompts"
        / "schema_aware_single_shot.txt"
    )

    # Tracing & Cost Budget (Feature 06)
    max_cost_usd: float = 0.05
    max_sql_retries: int = 2 # Feature 07
    traces_dir: Path = Path(__file__).resolve().parents[3] / "logs" / "traces"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    # Persistence (Feature 10)
    app_db_url: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


app_settings = AppSettings()