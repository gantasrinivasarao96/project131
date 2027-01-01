"""Identify application files through static dependency reachability."""

ENTRY_POINT_CANDIDATES = (
    "app.py",
    "main.py",
    "server.py",
    "src/app.py",
    "src/main.py",
    "src/server.py",
)


def find_application_entry_points(graph: dict) -> list[str]:
    """Find conventional application entry points present in a graph."""
    nodes = set(graph["nodes"])
    return sorted(
        path for path in ENTRY_POINT_CANDIDATES
        if path in nodes
    )


def build_reachable_graph(
    graph: dict,
    entry_points: list[str] | None = None,
) -> dict:
    """Build a graph containing entry points and their reachable dependencies."""
    nodes = set(graph["nodes"])

    if len(nodes) != len(graph["nodes"]):
        raise ValueError("Graph contains duplicate nodes")

    for edge in graph["edges"]:
        if edge["source"] not in nodes or edge["target"] not in nodes:
            raise ValueError("Graph edge references an unknown node")

    roots = (
        find_application_entry_points(graph)
        if entry_points is None
        else sorted(set(entry_points))
    )

    missing = set(roots) - nodes
    if missing:
        raise ValueError(
            f"Application entry points not found in graph: {sorted(missing)}"
        )

    adjacency = {node: set() for node in nodes}
    for edge in graph["edges"]:
        adjacency[edge["source"]].add(edge["target"])

    reachable = set()
    pending = list(roots)

    while pending:
        current = pending.pop()

        if current in reachable:
            continue

        reachable.add(current)
        pending.extend(adjacency[current] - reachable)

    edges = [
        edge.copy()
        for edge in graph["edges"]
        if edge["source"] in reachable
        and edge["target"] in reachable
    ]

    return {
        "nodes": sorted(reachable),
        "edges": edges,
    }
