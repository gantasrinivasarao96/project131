import pytest

from src.analysis.application_scope import (
    build_reachable_graph,
    find_application_entry_points,
)


def test_finds_conventional_entry_points():
    graph = {
        "nodes": [
            "app.py",
            "src/main.py",
            "src/service.py",
            "tests/test_main.py",
        ],
        "edges": [],
    }

    assert find_application_entry_points(graph) == [
        "app.py",
        "src/main.py",
    ]


def test_builds_transitive_reachable_graph():
    graph = {
        "nodes": [
            "app.py",
            "src/service.py",
            "src/database.py",
            "tests/test_service.py",
            "tools/report.py",
        ],
        "edges": [
            {"source": "app.py", "target": "src/service.py"},
            {"source": "src/service.py", "target": "src/database.py"},
            {"source": "tests/test_service.py", "target": "src/service.py"},
            {"source": "tools/report.py", "target": "src/database.py"},
        ],
    }

    result = build_reachable_graph(graph, ["app.py"])

    assert result["nodes"] == [
        "app.py",
        "src/database.py",
        "src/service.py",
    ]
    assert result["edges"] == [
        {"source": "app.py", "target": "src/service.py"},
        {"source": "src/service.py", "target": "src/database.py"},
    ]


def test_keeps_isolated_entry_point():
    graph = {
        "nodes": ["main.py", "unused.py"],
        "edges": [],
    }

    result = build_reachable_graph(graph, ["main.py"])

    assert result == {
        "nodes": ["main.py"],
        "edges": [],
    }


def test_handles_multiple_entry_points():
    graph = {
        "nodes": ["app.py", "main.py", "service.py"],
        "edges": [
            {"source": "app.py", "target": "service.py"},
            {"source": "main.py", "target": "service.py"},
        ],
    }

    result = build_reachable_graph(
        graph,
        ["app.py", "main.py"],
    )

    assert result["nodes"] == [
        "app.py",
        "main.py",
        "service.py",
    ]
    assert len(result["edges"]) == 2


def test_returns_empty_graph_without_entry_points():
    graph = {
        "nodes": ["service.py", "tests/test_service.py"],
        "edges": [
            {
                "source": "tests/test_service.py",
                "target": "service.py",
            },
        ],
    }

    assert build_reachable_graph(graph) == {
        "nodes": [],
        "edges": [],
    }


def test_rejects_missing_entry_point():
    graph = {
        "nodes": ["main.py"],
        "edges": [],
    }

    with pytest.raises(ValueError, match="entry points not found"):
        build_reachable_graph(graph, ["missing.py"])


def test_rejects_duplicate_nodes():
    graph = {
        "nodes": ["main.py", "main.py"],
        "edges": [],
    }

    with pytest.raises(ValueError, match="duplicate nodes"):
        build_reachable_graph(graph, ["main.py"])


def test_rejects_edges_with_unknown_nodes():
    graph = {
        "nodes": ["main.py"],
        "edges": [
            {"source": "main.py", "target": "missing.py"},
        ],
    }

    with pytest.raises(ValueError, match="unknown node"):
        build_reachable_graph(graph, ["main.py"])


def test_does_not_mutate_original_graph():
    graph = {
        "nodes": ["main.py", "service.py", "unused.py"],
        "edges": [
            {"source": "main.py", "target": "service.py"},
        ],
    }

    original = {
        "nodes": list(graph["nodes"]),
        "edges": [edge.copy() for edge in graph["edges"]],
    }

    build_reachable_graph(graph, ["main.py"])

    assert graph == original
