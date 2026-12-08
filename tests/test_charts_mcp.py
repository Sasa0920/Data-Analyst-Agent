"""Unit tests for Feature 09 Charting MCP server."""

from mcp_servers.charts.builder import build_chart_spec
from mcp_servers.charts.server import create_chart


def test_single_row_returns_none_chart() -> None:
    """Single-value results should not produce a chart."""
    spec = build_chart_spec(["count"], [[966]], title="Active customers")
    assert spec["chart_type"] == "none"


def test_categorical_rows_return_bar_chart() -> None:
    """Multi-row category + number returns a bar chart spec."""
    spec = build_chart_spec(
        ["rating", "film_count"],
        [["G", 178], ["PG", 194], ["R", 195]],
        title="Films by rating",
    )
    assert spec["chart_type"] == "bar"
    assert spec["x_key"] == "rating"
    assert spec["y_key"] == "film_count"
    assert len(spec["data"]) == 3


def test_time_series_returns_line_chart() -> None:
    """Date/month column + numeric column returns a line chart spec."""
    res = create_chart(
        columns=["payment_month", "revenue"],
        rows=[["2022-01", 1200.5], ["2022-02", 1450.0]],
        title="Monthly revenue",
    )
    assert res["ok"] is True
    assert res["chart_type"] == "line"