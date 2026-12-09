"""PostgreSQL checkpointing helper for LangGraph persistence."""

from collections.abc import Iterator
from contextlib import contextmanager

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres import PostgresSaver

from backend.app.core.config import app_settings


@contextmanager
def get_checkpointer() -> Iterator[BaseCheckpointSaver]:
    """Yield a PostgresSaver backed by APP_DB_URL, or MemorySaver if unset."""
    if not app_settings.app_db_url:
        yield MemorySaver()
        return

    with PostgresSaver.from_conn_string(app_settings.app_db_url) as saver:
        saver.setup()
        yield saver