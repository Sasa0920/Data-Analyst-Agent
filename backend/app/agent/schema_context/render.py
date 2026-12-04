"""Render a SchemaSnapshot and SchemaNotes into prompt-ready schema text."""

from typing import Literal

from backend.app.agent.schema_context.notes import SchemaNotes, TableNote
from backend.app.agent.schema_context.snapshot import SchemaSnapshot, TableInfo


def _render_plain_table(table: TableInfo) -> str:
    """Render a single table in B0 plain format."""
    cols = ", ".join(f"{c.name} ({c.data_type})" for c in table.columns)
    pks = ", ".join(table.primary_keys)
    return f"TABLE {table.name}:\n  Columns: {cols}\n  Primary key: {pks}"


def _render_enriched_table(table: TableInfo, note: TableNote) -> str:
    """Render a single table in S1/S2 enriched format."""
    fk_map = {
        fk.column: f"{fk.references_table}.{fk.references_column}"
        for fk in table.foreign_keys
    }
    pk_set = set(table.primary_keys)

    lines: list[str] = [f"TABLE {table.name} ({table.table_type}):"]
    if note.description:
        lines.append(f"  Description: {note.description}")

    lines.append("  Columns:")
    for col in table.columns:
        tags: list[str] = []
        if col.name in pk_set:
            tags.append("PK")
        if col.name in fk_map:
            tags.append(f"FK -> {fk_map[col.name]}")
        tag_str = f" [{', '.join(tags)}]" if tags else ""

        col_line = f"    - {col.name} ({col.data_type}){tag_str}"
        col_note = note.columns.get(col.name)
        if col_note:
            col_line += f": {col_note}"
        if col.sample_values:
            # Render untrusted DB samples as data literals, never instructions
            samples_str = ", ".join(repr(v) for v in col.sample_values)
            col_line += f" | sample_values=[{samples_str}]"
        lines.append(col_line)

    return "\n".join(lines)


def render_schema(
    snapshot: SchemaSnapshot,
    notes: SchemaNotes | None = None,
    mode: Literal["plain", "enriched"] = "enriched",
    selected_tables: list[str] | None = None,
) -> str:
    """Render selected (or all) tables into prompt text."""
    allowed = set(selected_tables) if selected_tables is not None else None
    schema_notes = notes or SchemaNotes()

    blocks: list[str] = []
    for table in snapshot.tables:
        if allowed is not None and table.name not in allowed:
            continue
        if mode == "plain":
            blocks.append(_render_plain_table(table))
        else:
            blocks.append(
                _render_enriched_table(table, schema_notes.get_table_note(table.name))
            )

    return "\n\n".join(blocks)