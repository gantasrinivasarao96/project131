from pathlib import Path

from src.analysis.repository_analyzer import analyze_repository


def test_sample_repository_analysis():
    result = analyze_repository(
        Path("data/sample/demo_project")
    )

    assert result["repository"] == "demo_project"
    assert result["python_file_count"] == 3
    assert result["graph_metrics"]["node_count"] == 3
    assert result["graph_metrics"]["edge_count"] == 2
    assert len(result["code_metrics"]) == 3

    assert result["application_scope_status"] == "completed"
    assert result["application_scope_method"] == "static_import_reachability"
    assert result["application_entry_points"] == ["main.py"]

    application_graph = result["production_dependency_graph"]
    assert "main.py" in application_graph["nodes"]
    assert len(application_graph["nodes"]) == 3
    assert len(application_graph["edges"]) == 2
    assert result["parse_errors"] == []

    assert "risk_baseline" in result

    baseline = result["risk_baseline"]
    assert (
        baseline["method"]
        == "transparent_rule_based_review_baseline"
    )
    assert (
        baseline["label"]
        == "review_priority_not_defect_probability"
    )
    assert baseline["module_count"] == 3
    assert len(baseline["results"]) == 3

    for item in baseline["results"]:
        assert item["review_priority"] in {
            "low",
            "medium",
            "high",
        }
        assert 0 <= item["review_score"] <= 6
        assert isinstance(item["evidence"], list)

    print(
        "PASS: Repository analysis includes risk baseline "
        "with valid scores and priorities."
    )


def test_excludes_generated_and_virtual_environment_files(tmp_path):
    (tmp_path / "main.py").write_text(
        "def main():\n    return 1\n",
        encoding="utf-8",
    )

    for directory in (".venv", "build", "__pycache__"):
        excluded = tmp_path / directory
        excluded.mkdir()
        (excluded / "ignored.py").write_text(
            "def ignored():\n    return 0\n",
            encoding="utf-8",
        )

    result = analyze_repository(tmp_path)

    assert result["python_file_count"] == 1
    assert len(result["code_metrics"]) == 1
    assert result["dependency_graph"]["nodes"] == ["main.py"]

    assert result["application_scope_status"] == "completed"
    assert result["production_dependency_graph"]["nodes"] == ["main.py"]

if __name__ == "__main__":
    test_sample_repository_analysis()


def test_syntax_error_file_is_not_given_false_low_risk(tmp_path):
    (tmp_path / "valid.py").write_text(
        "def main():\n    return 1\n",
        encoding="utf-8",
    )
    (tmp_path / "broken.py").write_text(
        "def broken(\n    return 1\n",
        encoding="utf-8",
    )

    result = analyze_repository(tmp_path)

    assert result["python_file_count"] == 2
    assert set(result["dependency_graph"]["nodes"]) == {
        "valid.py",
        "broken.py",
    }

    assert result["parse_errors"] == [
        {"file": "broken.py", "error": "SyntaxError"}
    ]

    baseline = {
        item["file"]: item
        for item in result["risk_baseline"]["results"]
    }

    assert baseline["broken.py"]["assessment_status"] == "incomplete"
    assert baseline["broken.py"]["review_score"] is None
    assert baseline["broken.py"]["review_priority"] == "not_assessed"

    assert baseline["valid.py"]["assessment_status"] == "complete"

    assert result["risk_baseline"]["incomplete_module_count"] == 1
    assert result["structural_risk"]["incomplete_files"] == ["broken.py"]

    # No conventional application entry point exists in this repository.
    assert result["application_scope_status"] == "no_conventional_entry_point_found"
    assert result["application_entry_points"] == []
    assert result["production_dependency_graph"] == {
        "nodes": [],
        "edges": [],
    }

    # Whole-repository analysis must still assess both files.
    assert result["risk_baseline"]["module_count"] == 2
