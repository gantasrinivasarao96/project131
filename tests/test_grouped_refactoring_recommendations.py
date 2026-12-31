from src.refactoring.recommendation_engine import (
    generate_refactoring_recommendations,
)


def test_grouped_recommendations_combine_signals():
    graph = {
        "nodes": [
            "src/core.py",
            "tests/test_core.py",
            "examples/demo.py",
            "src/helper.py",
        ],
        "edges": [
            {"source": "tests/test_core.py", "target": "src/core.py"},
            {"source": "examples/demo.py", "target": "src/core.py"},
            {"source": "src/helper.py", "target": "src/core.py"},
            {"source": "src/core.py", "target": "examples/demo.py"},
            {"source": "src/core.py", "target": "tests/test_core.py"},
            {"source": "src/core.py", "target": "examples/demo.py"},
        ],
    }

    metrics = [
        {
            "file": "src/core.py",
            "lines_of_code": 350,
            "function_count": 12,
            "class_count": 3,
            "import_count": 8,
        },
        {
            "file": "tests/test_core.py",
            "lines_of_code": 320,
        },
    ]

    result = generate_refactoring_recommendations(
        graph,
        metrics,
    )

    grouped = {
        item["file"]: item
        for item in result["grouped_recommendations"]
    }

    core = grouped["src/core.py"]

    assert core["file_type"] == "production"
    assert set(core["triggers"]) == {
        "high_fan_in",
        "high_fan_out",
        "large_source_file",
    }
    assert core["trigger_count"] == 3
    assert core["review_level"] == "multiple_signals"
    assert core["evidence"]["function_count"] == 12

    test_file = grouped["tests/test_core.py"]

    assert test_file["file_type"] == "test"
    assert "large_source_file" in test_file["triggers"]
    assert "test coverage" in test_file["recommendation"].lower()


def test_grouped_recommendations_classify_paths():
    graph = {
        "nodes": [
            "docs/conf.py",
            "examples/demo.py",
            "src/app.py",
            "tests/test_app.py",
            "app.py",
        ],
        "edges": [],
    }

    metrics = [
        {"file": node, "lines_of_code": 350}
        for node in graph["nodes"]
    ]

    result = generate_refactoring_recommendations(
        graph,
        metrics,
    )

    types = {
        item["file"]: item["file_type"]
        for item in result["grouped_recommendations"]
    }

    assert types["docs/conf.py"] == "documentation"
    assert types["examples/demo.py"] == "example"
    assert types["src/app.py"] == "production"
    assert types["tests/test_app.py"] == "test"
    assert types["app.py"] == "other"


def test_legacy_recommendations_are_preserved():
    graph = {
        "nodes": ["main.py", "core.py"],
        "edges": [
            {"source": "main.py", "target": "core.py"},
            {"source": "main.py", "target": "core.py"},
            {"source": "main.py", "target": "core.py"},
        ],
    }

    result = generate_refactoring_recommendations(
        graph,
        [{"file": "main.py", "lines_of_code": 350}],
    )

    assert result["recommendation_count"] == 3
    assert len(result["recommendations"]) == 3
    assert result["grouped_recommendation_count"] == 2
    grouped_files = {
        item["file"]
        for item in result["grouped_recommendations"]
    }
    assert grouped_files == {"main.py", "core.py"}


def test_no_recommendations_for_small_unconnected_files():
    graph = {
        "nodes": ["main.py", "utils.py"],
        "edges": [],
    }

    result = generate_refactoring_recommendations(
        graph,
        [
            {"file": "main.py", "lines_of_code": 20},
            {"file": "utils.py", "lines_of_code": 40},
        ],
    )

    assert result["recommendation_count"] == 0
    assert result["grouped_recommendation_count"] == 0


def test_unknown_graph_node_raises_error():
    graph = {
        "nodes": ["main.py"],
        "edges": [
            {"source": "main.py", "target": "missing.py"},
        ],
    }

    try:
        generate_refactoring_recommendations(graph, [])
    except ValueError as exc:
        assert "unknown node" in str(exc)
    else:
        raise AssertionError(
            "Expected ValueError for an unknown graph node"
        )


def test_common_production_package_layouts():
    graph = {
        "nodes": [
            "src/flask/app.py",
            "package/core.py",
            "backend/service.py",
            "app/routes.py",
            "tests/test_app.py",
            "examples/demo.py",
            "docs/conf.py",
            "standalone.py",
        ],
        "edges": [],
    }

    metrics = [
        {"file": node, "lines_of_code": 350}
        for node in graph["nodes"]
    ]

    result = generate_refactoring_recommendations(graph, metrics)

    types = {
        item["file"]: item["file_type"]
        for item in result["grouped_recommendations"]
    }

    assert types["src/flask/app.py"] == "production"
    assert types["package/core.py"] == "production"
    assert types["backend/service.py"] == "production"
    assert types["app/routes.py"] == "production"
    assert types["tests/test_app.py"] == "test"
    assert types["examples/demo.py"] == "example"
    assert types["docs/conf.py"] == "documentation"
    assert types["standalone.py"] == "other"
