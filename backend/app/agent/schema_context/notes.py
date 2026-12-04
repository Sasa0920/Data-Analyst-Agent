"""Load hand-written schema notes from TOML."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

from backend.app.core.config import app_settings


class TableNote(BaseModel):
    """Plain-English descriptions for a table and its non-obvious columns."""

    description: str = ""
    columns: dict[str, str] = Field(default_factory=dict)


class SchemaNotes(BaseModel):
    """Collection of table notes keyed by table name."""

    tables: dict[str, TableNote] = Field(default_factory=dict)

    def get_table_note(self, table_name: str) -> TableNote:
        """Return the TableNote for a table, or an empty TableNote if absent."""
        return self.tables.get(table_name, TableNote())


def load_notes(path: Path | None = None) -> SchemaNotes:
    """Load and validate schema_notes.toml."""
    target = path or app_settings.schema_notes_file
    if not target.exists():
        return SchemaNotes()
    raw = tomllib.loads(target.read_text(encoding="utf-8"))
    return SchemaNotes.model_validate(raw)