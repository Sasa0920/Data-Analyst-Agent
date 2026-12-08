"""Build structured JSON chart specifications from SQL query results."""

from typing import Any

_DATE_HINTS = ("date", "time", "month", "year", "day", "week")


def _is_numeric(val: Any) -> bool:
    """Return True if val is an int or float (excluding bool)."""
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _find_axes(columns: list[str], rows: list[list[Any]]) -> tuple[str | None, str | None]:
    """Pick (x_key, y_key) from columns and sample row values."""
    first_row = rows[0]
    numeric_cols = [
        col for col, val in zip(columns, first_row, strict=True) if _is_numeric(val)
    ]
    non_numeric_cols = [
        col for col, val in zip(columns, first_row, strict=True) if not _is_numeric(val)
    ]

    if not numeric_cols:
        return None, None

    # Prefer a non-ID numeric column for y-axis if available
    non_id_nums = [c for c in numeric_cols if not c.lower().endswith("_id")]
    y_key = non_id_nums[0] if non_id_nums else numeric_cols[-1]

    if non_numeric_cols:
        x_key = non_numeric_cols[0]
    else:
        other_cols = [c for c in columns if c != y_key]
        x_key = other_cols[0] if other_cols else None

    return x_key, y_key


def build_chart_spec(
    columns: list[str],
    rows: list[list[Any]],
    title: str = "",
) -> dict[str, Any]:
    """Convert query results into a bar, line, or none chart specification."""
    if len(rows) < 2 or len(columns) < 2:
        return {"chart_type": "none", "title": title, "data": []}

    x_key, y_key = _find_axes(columns, rows)
    if not x_key or not y_key:
        return {"chart_type": "none", "title": title, "data": []}

    x_idx = columns.index(x_key)
    y_idx = columns.index(y_key)

    is_time = any(hint in x_key.lower() for hint in _DATE_HINTS)
    chart_type = "line" if is_time else "bar"

    data = [
        {x_key: row[x_idx], y_key: row[y_idx]}
        for row in rows[:50]
    ]
    return {
        "chart_type": chart_type,
        "title": title,
        "x_key": x_key,
        "y_key": y_key,
        "data": data,
    }