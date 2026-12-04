"""Unit tests for Feature 04 schema_context components."""

from backend.app.agent.schema_context.fk_graph import build_fk_graph, expand_join_paths
from backend.app.agent.schema_context.notes import SchemaNotes, TableNote
from backend.app.agent.schema_context.render import render_schema
from backend.app.agent.schema_context.select import select_tables
from backend.app.agent.schema_context.snapshot import (
    ColumnInfo,
    ForeignKeyInfo,
    SchemaSnapshot,
    TableInfo,
)
from backend.app.agent.schema_context.tables_used import extract_tables_used


def _sample_snapshot() -> SchemaSnapshot:
    """Build a small in-memory snapshot covering film -> inventory -> rental -> customer."""
    return SchemaSnapshot(
        tables=[
            TableInfo(
                name="film",
                table_type="BASE TABLE",
                columns=[
                    ColumnInfo(name="film_id", data_type="integer"),
                    ColumnInfo(
                        name="rating",
                        data_type="mpaa_rating",
                        sample_values=["G", "PG", "R"],
                    ),
                ],
                primary_keys=["film_id"],
            ),
            TableInfo(
                name="inventory",
                table_type="BASE TABLE",
                columns=[
                    ColumnInfo(name="inventory_id", data_type="integer"),
                    ColumnInfo(name="film_id", data_type="integer"),
                ],
                primary_keys=["inventory_id"],
                foreign_keys=[
                    ForeignKeyInfo(
                        column="film_id",
                        references_table="film",
                        references_column="film_id",
                    )
                ],
            ),
            TableInfo(
                name="rental",
                table_type="BASE TABLE",
                columns=[
                    ColumnInfo(name="rental_id", data_type="integer"),
                    ColumnInfo(name="inventory_id", data_type="integer"),
                    ColumnInfo(name="customer_id", data_type="integer"),
                ],
                primary_keys=["rental_id"],
                foreign_keys=[
                    ForeignKeyInfo(
                        column="inventory_id",
                        references_table="inventory",
                        references_column="inventory_id",
                    ),
                    ForeignKeyInfo(
                        column="customer_id",
                        references_table="customer",
                        references_column="customer_id",
                    ),
                ],
            ),
            TableInfo(
                name="customer",
                table_type="BASE TABLE",
                columns=[
                    ColumnInfo(name="customer_id", data_type="integer"),
                    ColumnInfo(name="active", data_type="integer", sample_values=["0", "1"]),
                ],
                primary_keys=["customer_id"],
            ),
        ]
    )


def test_render_plain_and_enriched() -> None:
    """Renderer outputs plain B0 format and enriched S1/S2 format with samples."""
    snap = _sample_snapshot()
    notes = SchemaNotes(
        tables={
            "customer": TableNote(
                description="Registered customers.",
                columns={"active": "1 = active, 0 = inactive"},
            )
        }
    )

    plain = render_schema(snap, mode="plain", selected_tables=["customer"])
    assert "TABLE customer:" in plain
    assert "Registered customers." not in plain
    assert "sample_values" not in plain

    enriched = render_schema(snap, notes=notes, mode="enriched", selected_tables=["customer"])
    assert "Description: Registered customers." in enriched
    assert "1 = active, 0 = inactive" in enriched
    assert "sample_values=['0', '1']" in enriched


def test_extract_tables_used_ignores_ctes() -> None:
    """Tables-used extractor finds real tables and ignores CTE alias names."""
    sql = """
    WITH active_cust AS (
        SELECT customer_id FROM customer WHERE active = 1
    )
    SELECT ac.customer_id, COUNT(r.rental_id)
    FROM active_cust ac
    JOIN rental r ON r.customer_id = ac.customer_id
    GROUP BY ac.customer_id;
    """
    assert extract_tables_used(sql) == {"customer", "rental"}


def test_fk_join_path_expansion_film_to_customer() -> None:
    """Expanding [film, customer] adds inventory and rental as bridge tables."""
    snap = _sample_snapshot()
    graph = build_fk_graph(snap)
    expanded = expand_join_paths(graph, ["film", "customer"])
    assert set(expanded) == {"film", "customer", "inventory", "rental"}


def test_select_tables_finds_relevant_and_expands() -> None:
    """Embedding selector picks relevant tables for a question."""
    snap = _sample_snapshot()
    notes = SchemaNotes(
        tables={
            "film": TableNote(description="Movies available to rent."),
            "customer": TableNote(description="Registered DVD rental customers."),
        }
    )
    selected = select_tables(
        "Which customers rented films?",
        snap,
        notes=notes,
        top_k=2,
        expand_joins=True,
    )
    assert len(selected) >= 2
    assert "film" in selected or "customer" in selected