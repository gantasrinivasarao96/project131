from pathlib import Path

from src.graph.dependency_extractor import extract_repository_imports

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "site-packages",
    "node_modules",
    "build",
    "dist",
}


def _is_excluded(path: Path) -> bool:
    """Return True if any path component is an excluded directory."""
    return any(part in EXCLUDED_DIRS for part in path.parts)


def _module_names(root: Path, file_path: Path) -> set[str]:
    """Return importable module names for a Python file."""
    relative = file_path.relative_to(root).with_suffix("")
    parts = list(relative.parts)

    if parts[-1] == "__init__":
        parts.pop()

    if not parts:
        return set()

    names = {".".join(parts)}

    # Also support imports that omit the repository's top-level package.
    if len(parts) > 1:
        names.add(".".join(parts[1:]))

    return names


def _resolve_relative_import(
    module_name: str,
    imported_module: str,
    level: int,
    is_package_initializer: bool = False,
) -> str | None:
    """Resolve a relative import using its containing package."""
    package_parts = module_name.split(".") if module_name else []

    if not is_package_initializer:
        package_parts.pop()

    remove_count = level - 1

    if remove_count > len(package_parts):
        return None

    if remove_count:
        package_parts = package_parts[:-remove_count]

    if imported_module:
        package_parts.extend(imported_module.split("."))

    return ".".join(package_parts) or None


def build_dependency_graph(root: Path) -> dict:
    """Build a directed import dependency graph for a Python repository."""
    root = root.resolve()

    imports_by_file = extract_repository_imports(root)
    imports_by_file = {
        relative_path: imports
        for relative_path, imports in imports_by_file.items()
        if not _is_excluded(Path(relative_path))
    }

    module_to_files: dict[str, set[str]] = {}

    for relative_path in sorted(imports_by_file):
        file_path = root / relative_path

        for module_name in _module_names(root, file_path):
            module_to_files.setdefault(module_name, set()).add(
                relative_path
            )

    nodes = sorted(imports_by_file)
    edges: set[tuple[str, str]] = set()

    for relative_path in nodes:
        file_path = root / relative_path
        module_names = _module_names(root, file_path)
        is_initializer = file_path.name == "__init__.py"

        # Resolve deeper module candidates before their parent packages.
        ordered_imports = sorted(
            imports_by_file[relative_path],
            key=lambda value: (
                len(value.lstrip(".").split(".")),
                len(value),
            ),
            reverse=True,
        )

        for imported in ordered_imports:
            candidate_targets: set[str] = set()

            # Count leading dots: ".module" = level 1, "..module" = level 2.
            level = len(imported) - len(imported.lstrip("."))
            imported_module = imported[level:]

            if level:
                # Relative imports must use the canonical module name.
                # Shortened compatibility aliases are only for absolute imports.
                canonical_module_name = (
                    max(
                        module_names,
                        key=lambda name: (name.count("."), len(name)),
                    )
                    if module_names
                    else ""
                )

                resolved = _resolve_relative_import(
                    canonical_module_name,
                    imported_module,
                    level,
                    is_initializer,
                )

                if resolved:
                    candidate_targets.update(
                        module_to_files.get(resolved, set())
                    )
            else:
                candidate_targets.update(
                    module_to_files.get(imported, set())
                )

            # Never create an edge from an ambiguous module alias.
            if len(candidate_targets) == 1:
                target_file = next(iter(candidate_targets))

                if target_file != relative_path:
                    edges.add((relative_path, target_file))

    return {
        "nodes": nodes,
        "edges": [
            {"source": source, "target": target}
            for source, target in sorted(edges)
        ],
    }
