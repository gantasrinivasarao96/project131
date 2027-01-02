
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

from src.analysis.static_analysis import (
    _run_json_command,
    run_static_analysis,
)


def test_static_analysis():
    """Integration test using the actual installed Ruff and Bandit tools."""
    results = run_static_analysis(
        Path("data/sample/demo_project")
    )

    assert results["ruff"]["status"] == "completed", results
    assert results["bandit"]["status"] == "completed", results

    assert isinstance(results["ruff"]["findings"], list)
    assert isinstance(results["bandit"]["findings"], list)

    print("PASS: Static analysis integration verified.")


def test_ruff_findings_exit_code_one(monkeypatch):
    """Ruff exit code 1 can indicate findings, not execution failure."""
    result = SimpleNamespace(
        stdout=json.dumps([
            {"filename": "main.py", "code": "F401"}
        ]),
        returncode=1,
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: result,
    )

    output = _run_json_command(["ruff"], "ruff")

    assert output["status"] == "completed"
    assert len(output["findings"]) == 1


def test_invalid_json_returns_error(monkeypatch):
    """Invalid JSON must not be treated as successful analysis."""
    result = SimpleNamespace(
        stdout="invalid json",
        returncode=0,
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: result,
    )

    output = _run_json_command(["ruff"], "ruff")

    assert output["status"] == "error"
    assert output["findings"] == []


def test_ruff_unexpected_json_structure(monkeypatch):
    """Ruff output must have the expected list structure."""
    result = SimpleNamespace(
        stdout=json.dumps({"results": []}),
        returncode=0,
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: result,
    )

    output = _run_json_command(["ruff"], "ruff")

    assert output["status"] == "error"
    assert output["findings"] == []


def test_bandit_unexpected_findings_structure(monkeypatch):
    """Bandit results must be a list."""
    result = SimpleNamespace(
        stdout=json.dumps({"results": None}),
        returncode=0,
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: result,
    )

    output = _run_json_command(["bandit"], "bandit")

    assert output["status"] == "error"
    assert output["findings"] == []


def test_tool_timeout_is_reported(monkeypatch):
    """A tool timeout must produce timeout status."""
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("ruff", 120)

    monkeypatch.setattr(subprocess, "run", timeout)

    output = _run_json_command(["ruff"], "ruff")

    assert output["status"] == "timeout"
    assert output["findings"] == []


def test_unexpected_exit_code_preserves_valid_findings(monkeypatch):
    """Valid findings should be retained even when the exit code is unexpected."""
    result = SimpleNamespace(
        stdout=json.dumps([
            {"filename": "main.py", "code": "F401"}
        ]),
        returncode=2,
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: result,
    )

    output = _run_json_command(["ruff"], "ruff")

    assert output["status"] == "error"
    assert len(output["findings"]) == 1


def test_executable_not_found_returns_error(monkeypatch):
    """A missing executable must not crash the analyzer."""
    def missing_executable(*args, **kwargs):
        raise FileNotFoundError("ruff executable not found")

    monkeypatch.setattr(
        subprocess,
        "run",
        missing_executable,
    )

    output = _run_json_command(["ruff"], "ruff")

    assert output["status"] == "error"
    assert output["findings"] == []


if __name__ == "__main__":
    test_static_analysis()
    print("PASS: Static analysis integration test completed.")


def test_bandit_unexpected_metrics_structure(monkeypatch):
    result = SimpleNamespace(stdout=json.dumps({"results": [], "metrics": []}), returncode=0)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: result)
    output = _run_json_command(["bandit"], "bandit")
    assert output["status"] == "error"
    assert output["findings"] == []
