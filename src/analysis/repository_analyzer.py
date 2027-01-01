"""Orchestrate repository analysis for Project 131."""

import os
from pathlib import Path

from src.analysis.application_scope import (
    build_reachable_graph,
    find_application_entry_points,
)
from src.analysis.change_impact import analyze_change_impact
from src.analysis.code_metrics import calculate_code_metrics
from src.analysis.dependency_cycles import detect_dependency_cycles
from src.analysis.git_history import analyze_git_history
from src.analysis.graph_metrics import calculate_graph_metrics
from src.analysis.risk_analysis import calculate_structural_risk
from src.analysis.static_analysis import run_static_analysis
from src.graph.graph_builder import (
    EXCLUDED_DIRS,
    build_dependency_graph,
)
from src.prediction.prefix_features import extract_prefix_features
from src.prediction.risk_baseline import calculate_risk_baseline
from src.refactoring.recommendation_engine import (
    generate_refactoring_recommendations,
)


def analyze_repository(
    root: Path,
    changed_module: str | None = None,
    fixing_commit: str | None = None,
) -> dict:
    """Analyze repository structure, code metrics, and static findings."""
    root = Path(root).resolve()

    if not root.is_dir():
        raise NotADirectoryError(
            f"Repository directory not found: {root}"
        )

    python_files = []

    for current_dir, dir_names, file_names in os.walk(root):
        dir_names[:] = sorted(
            name for name in dir_names
            if name not in EXCLUDED_DIRS
        )

        for file_name in sorted(file_names):
            if file_name.endswith(".py"):
                python_files.append(Path(current_dir) / file_name)

    python_files.sort()

    try:
        git_history = {
            "status": "completed",
            **analyze_git_history(root),
        }
    except (ValueError, RuntimeError, OSError, TimeoutError) as exc:
        git_history = {
            "status": "unavailable",
            "reason": str(exc),
        }

    # Preserve the complete repository dependency graph.
    graph = build_dependency_graph(root)

    change_impact = (
        analyze_change_impact(graph, changed_module)
        if changed_module is not None
        else None
    )

    dependency_cycles = detect_dependency_cycles(graph)
    graph_metrics = calculate_graph_metrics(graph)

    code_metrics = []
    parse_errors = []

    for file_path in python_files:
        relative_path = file_path.relative_to(root).as_posix()

        try:
            metrics = calculate_code_metrics(file_path)
            code_metrics.append({
                **metrics,
                "file": relative_path,
            })
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            parse_errors.append({
                "file": relative_path,
                "error": type(exc).__name__,
            })

    static_analysis = run_static_analysis(root)

    # Preserve the existing whole-repository analysis.
    structural_risk = calculate_structural_risk(
        graph,
        code_metrics,
    )

    refactoring_recommendations = (
        generate_refactoring_recommendations(
            graph,
            code_metrics,
        )
    )

    risk_baseline = calculate_risk_baseline(
        graph,
        code_metrics,
        git_history,
        static_analysis,
        root,
    )

    # Build an application-reachable graph from conventional entry points.
    application_entry_points = find_application_entry_points(graph)
    production_graph = build_reachable_graph(
        graph,
        application_entry_points,
    )

    application_scope_status = (
        "completed"
        if application_entry_points
        else "no_conventional_entry_point_found"
    )

    production_nodes = set(production_graph["nodes"])

    production_code_metrics = [
        item for item in code_metrics
        if item["file"] in production_nodes
    ]

    production_graph_metrics = calculate_graph_metrics(
        production_graph,
    )

    production_structural_risk = calculate_structural_risk(
        production_graph,
        production_code_metrics,
    )

    production_refactoring_recommendations = (
        generate_refactoring_recommendations(
            production_graph,
            production_code_metrics,
        )
    )

    production_risk_baseline = calculate_risk_baseline(
        production_graph,
        production_code_metrics,
        git_history,
        static_analysis,
        root,
    )

    prefix_features = None

    if fixing_commit is not None:
        prefix_features = extract_prefix_features(
            root,
            fixing_commit,
        )

    return {
        "repository": root.name,
        "python_file_count": len(python_files),

        # Complete repository view.
        "dependency_graph": graph,
        "git_history": git_history,
        "change_impact": change_impact,
        "dependency_cycles": dependency_cycles,
        "graph_metrics": graph_metrics,
        "code_metrics": code_metrics,
        "parse_errors": parse_errors,
        "static_analysis": static_analysis,
        "structural_risk": structural_risk,
        "risk_baseline": risk_baseline,
        "refactoring_recommendations": (
            refactoring_recommendations
        ),

        # Application-reachable architecture and risk view.
        "application_entry_points": application_entry_points,
        "application_scope_method": "static_import_reachability",
        "application_scope_status": application_scope_status,

        # Legacy production keys retained for compatibility.
        "production_dependency_graph": production_graph,
        "production_graph_metrics": production_graph_metrics,
        "production_structural_risk": production_structural_risk,
        "production_risk_baseline": production_risk_baseline,
        "production_refactoring_recommendations": (
            production_refactoring_recommendations
        ),

        "prefix_features": prefix_features,
    }
