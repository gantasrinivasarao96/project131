"""Explainable review-priority baseline using structural and static evidence."""

from pathlib import Path


def _relative_filename(filename, repository_root):
    """Convert an analyzer filename into a repository-relative path."""
    if not isinstance(filename, (str, Path)) or not filename:
        return None

    path = Path(filename)

    if repository_root is not None:
        try:
            root = Path(repository_root).resolve()

            if not path.is_absolute():
                path = root / path

            return path.resolve().relative_to(root).as_posix()
        except (ValueError, OSError):
            return None

    return path.as_posix()


def _collect_static_findings(static_analysis, repository_root):
    """Group valid Ruff and Bandit findings by repository-relative file."""
    findings = {}

    if not isinstance(static_analysis, dict):
        return findings

    for tool_name in ("ruff", "bandit"):
        tool_result = static_analysis.get(tool_name, {})

        if not isinstance(tool_result, dict):
            continue

        raw_findings = tool_result.get("findings", [])

        if not isinstance(raw_findings, list):
            continue

        for finding in raw_findings:
            if not isinstance(finding, dict):
                continue

            filename = _relative_filename(
                finding.get("filename"),
                repository_root,
            )

            if filename is None:
                continue

            entry = findings.setdefault(
                filename,
                {"ruff": [], "bandit": []},
            )
            entry[tool_name].append(finding)

    return findings


def calculate_risk_baseline(
    graph: dict,
    code_metrics: list[dict],
    git_history: dict | None = None,
    static_analysis: dict | None = None,
    repository_root: Path | None = None,
) -> dict:
    """Score review priority using structural, historical and static evidence."""

    nodes = graph["nodes"]
    known_nodes = set(nodes)

    if len(known_nodes) != len(nodes):
        raise ValueError("Graph contains duplicate nodes")

    in_degree = {node: 0 for node in nodes}
    out_degree = {node: 0 for node in nodes}

    for edge in graph["edges"]:
        source = edge["source"]
        target = edge["target"]

        if source not in known_nodes or target not in known_nodes:
            raise ValueError("Graph edge references an unknown node")

        out_degree[source] += 1
        in_degree[target] += 1

    metrics_by_file = {
        item["file"]: item
        for item in code_metrics
    }

    cochange_counts = {node: 0 for node in nodes}

    if git_history and git_history.get("status", "completed") == "completed":
        for pair in git_history.get("cochange_pairs", []):
            file_a = pair["file_a"]
            file_b = pair["file_b"]
            count = pair["cochange_count"]

            if count < 2:
                continue

            if file_a in cochange_counts:
                cochange_counts[file_a] += 1

            if file_b in cochange_counts:
                cochange_counts[file_b] += 1

    static_findings = _collect_static_findings(
        static_analysis,
        repository_root,
    )

    results = []

    for node in sorted(nodes):
        metrics = metrics_by_file.get(node, {})
        lines = metrics.get("lines_of_code", 0)
        evidence = []
        score = 0

        if in_degree[node] >= 3:
            score += 1
            evidence.append({
                "type": "high_in_degree",
                "description": (
                    f"{in_degree[node]} modules depend on this module."
                ),
            })

        if out_degree[node] >= 3:
            score += 1
            evidence.append({
                "type": "high_out_degree",
                "description": (
                    f"This module depends on {out_degree[node]} modules."
                ),
            })

        if lines >= 300:
            score += 1
            evidence.append({
                "type": "large_source_file",
                "description": f"Source file contains {lines} lines.",
            })

        if cochange_counts[node] > 0:
            score += 1
            evidence.append({
                "type": "repeated_cochange",
                "description": (
                    "This module repeatedly changed alongside "
                    "at least one other file."
                ),
            })

        file_findings = static_findings.get(
            node,
            {"ruff": [], "bandit": []},
        )

        ruff_findings = file_findings["ruff"]
        bandit_findings = file_findings["bandit"]

        if ruff_findings:
            score += 1
            evidence.append({
                "type": "static_analysis_ruff",
                "finding_count": len(ruff_findings),
                "codes": sorted({
                    str(item.get("code") or "unknown")
                    for item in ruff_findings
                }),
                "description": (
                    f"Ruff reported {len(ruff_findings)} "
                    "code-quality finding(s)."
                ),
            })

        if bandit_findings:
            score += 1

            severity_counts = {}
            for finding in bandit_findings:
                severity = str(
                    finding.get("issue_severity", "UNDEFINED")
                ).upper()
                severity_counts[severity] = (
                    severity_counts.get(severity, 0) + 1
                )

            evidence.append({
                "type": "static_analysis_bandit",
                "finding_count": len(bandit_findings),
                "severity_counts": severity_counts,
                "codes": sorted({
                    str(item.get("test_id") or "unknown")
                    for item in bandit_findings
                }),
                "description": (
                    f"Bandit reported {len(bandit_findings)} "
                    "security finding(s)."
                ),
            })

        if score >= 3:
            priority = "high"
        elif score >= 1:
            priority = "medium"
        else:
            priority = "low"

        results.append({
            "file": node,
            "review_score": score,
            "maximum_score": 6,
            "review_priority": priority,
            "evidence": evidence,
        })

    results.sort(
        key=lambda item: (
            -item["review_score"],
            item["file"],
        )
    )

    return {
        "method": "transparent_rule_based_review_baseline",
        "label": "review_priority_not_defect_probability",
        "module_count": len(results),
        "results": results,
        "interpretation": (
            "Scores prioritize manual review using structural, historical, "
            "Ruff and Bandit evidence. Static-analysis findings are "
            "indicators requiring human review, not confirmed defects. "
            "This is not a trained defect predictor or calibrated "
            "probability. Git history may be unavailable or incomplete."
        ),
    }
