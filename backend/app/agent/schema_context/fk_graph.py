"""Foreign-key graph construction and shortest join-path expansion."""

from collections import defaultdict, deque

from backend.app.agent.schema_context.snapshot import SchemaSnapshot


def build_fk_graph(snapshot: SchemaSnapshot) -> dict[str, set[str]]:
    """Build an undirected adjacency graph of tables connected by foreign keys."""
    graph: dict[str, set[str]] = defaultdict(set)
    for table in snapshot.tables:
        # Ensure every table exists as a node even if it has no FKs
        graph.setdefault(table.name, set())
        for fk in table.foreign_keys:
            target = fk.references_table
            graph[table.name].add(target)
            graph[target].add(table.name)
    return dict(graph)


def shortest_path(
    graph: dict[str, set[str]],
    start: str,
    goal: str,
) -> list[str] | None:
    """Find the shortest path of tables between start and goal using BFS."""
    if start not in graph or goal not in graph:
        return None
    if start == goal:
        return [start]

    queue: deque[list[str]] = deque([[start]])
    visited: set[str] = {start}

    while queue:
        path = queue.popleft()
        current = path[-1]
        for neighbor in sorted(graph.get(current, set())):
            if neighbor == goal:
                return [*path, neighbor]
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append([*path, neighbor])

    return None


def expand_join_paths(
    graph: dict[str, set[str]],
    selected_tables: list[str],
) -> list[str]:
    """Add intermediate bridge tables needed to connect all selected tables."""
    if len(selected_tables) <= 1:
        return list(selected_tables)

    expanded: list[str] = list(dict.fromkeys(selected_tables))
    expanded_set = set(expanded)

    # Connect each selected table to the first selected table via shortest FK path
    anchor = expanded[0]
    for target in list(expanded[1:]):
        path = shortest_path(graph, anchor, target)
        if path:
            for node in path:
                if node not in expanded_set:
                    expanded_set.add(node)
                    expanded.append(node)

    return expanded