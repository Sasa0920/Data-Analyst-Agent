"""Build and load a reproducible JSON snapshot of the database schema."""

import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from backend.app.core.config import app_settings
from mcp_servers.database.server import describe_table, list_tables, run_query

_SKIP_SAMPLE_TYPES = frozenset(
    {"bytea", "tsvector", "ARRAY", "USER-DEFINED", "timestamp without time zone", "timestamp with time zone", "date"}
)
_PARTITION_PATTERN = re.compile(r"^payment_p\d{4}_\d{2}$")


class ColumnInfo(BaseModel):
    """Metadata for a single database column."""

    name: str
    data_type: str
    is_nullable: bool = True
    sample_values: list[str] = Field(default_factory=list)


class ForeignKeyInfo(BaseModel):
    """Foreign key relationship from this table to a referenced table."""

    column: str
    references_table: str
    references_column: str


class TableInfo(BaseModel):
    """Complete structural metadata for a single table or view."""

    name: str
    table_type: str
    columns: list[ColumnInfo] = Field(default_factory=list)
    primary_keys: list[str] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyInfo] = Field(default_factory=list)


class SchemaSnapshot(BaseModel):
    """Full database schema snapshot saved to disk for reproducible experiments."""

    tables: list[TableInfo] = Field(default_factory=list)

    def get_table(self, name: str) -> TableInfo | None:
        """Return a TableInfo by exact name, or None if missing."""
        for table in self.tables:
            if table.name == name:
                return table
        return None


def _should_sample_column(
    col_name: str,
    data_type: str,
    pk_cols: set[str],
    fk_cols: set[str],
) -> bool:
    """Return True if a column is a good candidate for low-cardinality sampling."""
    if col_name in pk_cols or col_name in fk_cols:
        return False
    if col_name.endswith("_id") or col_name == "last_update":
        return False
    return data_type not in _SKIP_SAMPLE_TYPES


def _fetch_sample_values(table_name: str, col_name: str) -> list[str]:
    """Fetch bounded distinct sample values via the Database MCP run_query tool."""
    max_distinct = app_settings.sample_value_max_distinct
    max_chars = app_settings.sample_value_max_chars
    sql = (
        f'SELECT DISTINCT "{col_name}" FROM "{table_name}" '
        f'WHERE "{col_name}" IS NOT NULL '
        f"ORDER BY 1 LIMIT {max_distinct + 1}"
    )
    res = run_query(sql, max_rows=max_distinct + 1)
    if not res.get("ok"):
        return []

    rows = res.get("rows", [])
    # Skip high-cardinality columns that exceed max_distinct
    if len(rows) > max_distinct:
        return []

    samples: list[str] = []
    for row in rows:
        raw = str(row[0]).replace("\n", " ").strip()
        if len(raw) > max_chars:
            raw = raw[:max_chars] + "..."
        samples.append(raw)
    return samples


def build_snapshot(
    output_path: Path | None = None,
    include_views: bool = True,
) -> SchemaSnapshot:
    """Read schema and low-cardinality samples via MCP and save to JSON."""
    tables_res = list_tables()
    if not tables_res.get("ok"):
        raise RuntimeError(f"Failed to list tables: {tables_res}")

    table_infos: list[TableInfo] = []
    for entry in tables_res.get("tables", []):
        table_name: str = entry["table_name"]
        table_type: str = entry["table_type"]

        # Skip monthly payment_pYYYY_MM partition child tables (covered by 'payment')
        if _PARTITION_PATTERN.match(table_name):
            continue
        if not include_views and table_type == "VIEW":
            continue

        desc: dict[str, Any] = describe_table(table_name)
        if not desc.get("ok"):
            continue

        pks = list(desc.get("primary_keys", []))
        fks = [
            ForeignKeyInfo(
                column=fk["column_name"],
                references_table=fk["foreign_table_name"],
                references_column=fk["foreign_column_name"],
            )
            for fk in desc.get("foreign_keys", [])
        ]

        pk_set = set(pks)
        fk_set = {fk.column for fk in fks}
        is_base_table = table_type == "BASE TABLE"

        cols: list[ColumnInfo] = []
        for col in desc.get("columns", []):
            col_name = col["column_name"]
            data_type = col["data_type"]
            samples = (
                _fetch_sample_values(table_name, col_name)
                if is_base_table
                and _should_sample_column(col_name, data_type, pk_set, fk_set)
                else []
            )
            cols.append(
                ColumnInfo(
                    name=col_name,
                    data_type=data_type,
                    is_nullable=(col.get("is_nullable") == "YES"),
                    sample_values=samples,
                )
            )

        table_infos.append(
            TableInfo(
                name=table_name,
                table_type=table_type,
                columns=cols,
                primary_keys=pks,
                foreign_keys=fks,
            )
        )

    snapshot = SchemaSnapshot(tables=table_infos)
    target = output_path or app_settings.schema_snapshot_file
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")
    return snapshot


def load_snapshot(path: Path | None = None) -> SchemaSnapshot:
    """Load a previously saved SchemaSnapshot from disk."""
    target = path or app_settings.schema_snapshot_file
    data = json.loads(target.read_text(encoding="utf-8"))
    return SchemaSnapshot.model_validate(data)


if __name__ == "__main__":
    snap = build_snapshot()
    print(f"Snapshot saved with {len(snap.tables)} tables to {app_settings.schema_snapshot_file}")