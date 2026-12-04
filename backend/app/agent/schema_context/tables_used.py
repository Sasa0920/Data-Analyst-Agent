"""Extract database table names referenced in a SQL query using sqlglot."""

import sqlglot
from sqlglot import exp


def extract_tables_used(sql: str, dialect: str = "postgres") -> set[str]:
    """Return lowercase table names referenced in a SQL query, excluding CTE names."""
    if not sql.strip():
        return set()

    parsed = sqlglot.parse_one(sql, read=dialect)

    # Collect CTE names (e.g., WITH cte_name AS (...)) so they aren't treated as DB tables
    cte_names = {
        cte.alias_or_name.lower()
        for cte in parsed.find_all(exp.CTE)
        if cte.alias_or_name
    }

    tables: set[str] = set()
    for table in parsed.find_all(exp.Table):
        name = table.name.lower()
        if name and name not in cte_names:
            tables.add(name)

    return tables