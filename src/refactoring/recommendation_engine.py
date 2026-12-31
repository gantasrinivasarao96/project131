"""Rule-based, explainable refactoring recommendations."""

THRESHOLDS = {
    "high_fan_in": 3,
    "high_fan_out": 3,
    "large_source_file": 300,
}


def _classify_file(file_path):
    """Classify a repository-relative Python file by path."""
    parts = file_path.replace("\\", "/").lower().split("/")

    if "tests" in parts or any(
        part.startswith("test_") for part in parts
    ):
        return "test"

    if "examples" in parts or "example" in parts:
        return "example"

    if "docs" in parts or "documentation" in parts:
        return "documentation"

    if parts and parts[0] == "src":
        return "production"

    production_roots = {
        "app",
        "apps",
        "backend",
        "core",
        "lib",
        "libs",
        "package",
        "packages",
        "server",
    }

    if parts and parts[0] in production_roots:
        return "production"

    return "other"


def _build_grouped_guidance(file_type, triggers):
    """Create cautious guidance based on the combined evidence."""
    guidance = []

    if "high_fan_in" in triggers:
        guidance.append(
            "Review the module's public interface and dependent "
            "modules before changing it."
        )

    if "high_fan_out" in triggers:
        guidance.append(
            "Inspect whether the module has unrelated responsibilities "
            "or excessive coupling."
        )

    if "large_source_file" in triggers:
        if file_type == "test":
            guidance.append(
                "Review whether test cases can be organized into "
                "clearer test modules without reducing coverage."
            )
        else:
            guidance.append(
                "Inspect whether the file contains distinct "
                "responsibilities that could be separated."
            )

    if file_type == "production":
        guidance.append(
            "Run relevant regression tests and inspect change impact "
            "before modifying production code."
        )
    elif file_type == "test":
        guidance.append(
            "Preserve test coverage and test behavior during any "
            "reorganization."
        )
    elif file_type == "example":
        guidance.append(
            "Check whether the example's complexity is justified "
            "by its teaching or demonstration purpose."
        )
    elif file_type == "documentation":
        guidance.append(
            "Check whether the file is generated or configuration "
            "content before considering restructuring."
        )

    return " ".join(guidance)


def generate_refactoring_recommendations(
    graph: dict,
    code_metrics: list[dict],
) -> dict:
    """Generate legacy and grouped refactoring review suggestions."""
    nodes = graph["nodes"]
    edges = graph["edges"]

    in_degree = {node: 0 for node in nodes}
    out_degree = {node: 0 for node in nodes}

    for edge in edges:
        source = edge["source"]
        target = edge["target"]

        if source not in out_degree or target not in in_degree:
            raise ValueError(
                "Graph edge references an unknown node"
            )

        out_degree[source] += 1
        in_degree[target] += 1

    metrics_by_file = {
        item["file"]: item
        for item in code_metrics
    }

    recommendations = []
    grouped_recommendations = []

    for node in sorted(nodes):
        incoming = in_degree[node]
        outgoing = out_degree[node]
        metrics = metrics_by_file.get(node, {})
        lines = metrics.get("lines_of_code", 0)

        triggers = []
        evidence = {}

        if incoming >= THRESHOLDS["high_fan_in"]:
            triggers.append("high_fan_in")
            evidence["incoming_dependencies"] = incoming

            recommendations.append({
                "file": node,
                "type": "high_fan_in",
                "priority": "medium",
                "evidence": {
                    "incoming_dependencies": incoming,
                },
                "reason": (
                    "Multiple modules depend on this module, "
                    "so changes may affect several dependents."
                ),
                "recommendation": (
                    "Review the public interface, add focused tests, "
                    "and assess change impact before refactoring."
                ),
            })

        if outgoing >= THRESHOLDS["high_fan_out"]:
            triggers.append("high_fan_out")
            evidence["outgoing_dependencies"] = outgoing

            recommendations.append({
                "file": node,
                "type": "high_fan_out",
                "priority": "medium",
                "evidence": {
                    "outgoing_dependencies": outgoing,
                },
                "reason": (
                    "This module depends on several other modules, "
                    "which may increase coupling and maintenance effort."
                ),
                "recommendation": (
                    "Review its responsibilities and consider separating "
                    "unrelated concerns behind clear interfaces."
                ),
            })

        if lines >= THRESHOLDS["large_source_file"]:
            triggers.append("large_source_file")
            evidence["lines_of_code"] = lines

            recommendations.append({
                "file": node,
                "type": "large_source_file",
                "priority": "medium",
                "evidence": {
                    "lines_of_code": lines,
                },
                "reason": (
                    "The source file is large and may contain "
                    "multiple responsibilities."
                ),
                "recommendation": (
                    "Review the file and, where responsibilities are "
                    "distinct, split them into cohesive modules."
                ),
            })

        if not triggers:
            continue

        file_type = _classify_file(node)

        # Include available structural metrics without inventing values.
        for metric_name in (
            "function_count",
            "class_count",
            "import_count",
        ):
            if metric_name in metrics:
                evidence[metric_name] = metrics[metric_name]

        grouped_recommendations.append({
            "file": node,
            "file_type": file_type,
            "review_level": (
                "multiple_signals"
                if len(triggers) > 1
                else "single_signal"
            ),
            "trigger_count": len(triggers),
            "triggers": triggers,
            "evidence": evidence,
            "reason": (
                "Multiple independent structural indicators require "
                "review."
                if len(triggers) > 1
                else "A structural indicator requires review."
            ),
            "recommendation": _build_grouped_guidance(
                file_type,
                triggers,
            ),
        })

    return {
        "method": "rule_based_refactoring_recommendations",
        "recommendation_count": len(recommendations),
        "recommendations": recommendations,
        "grouped_recommendation_count": len(
            grouped_recommendations
        ),
        "grouped_recommendations": grouped_recommendations,
        "thresholds": THRESHOLDS.copy(),
        "interpretation": (
            "Recommendations are heuristic review suggestions, "
            "not proof of defects or guaranteed improvements. "
            "Review each suggestion before making code changes. "
            "Grouped review levels describe the number of triggered "
            "rules, not defect probability or severity."
        ),
    }
