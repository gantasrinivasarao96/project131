"""Detect the Python project root inside an extracted source archive."""

from pathlib import Path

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
    "dist",
    "build",
    ".tox",
    ".nox",
}

SOURCE_DIR_NAMES = {
    "src",
    "tests",
    "test",
    "app",
    "apps",
    "lib",
    "scripts",
}

PROJECT_MARKERS = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "Pipfile",
    "poetry.lock",
    "uv.lock",
    "tox.ini",
    "pytest.ini",
}


def _contains_project_marker(directory: Path) -> bool:
    """Check whether a directory contains common Python project metadata."""
    return any(
        (directory / marker).is_file()
        for marker in PROJECT_MARKERS
    )


def _find_nested_git_roots(
    root: Path,
    python_files: list[Path],
) -> set[Path]:
    """Find Git roots containing discovered Python files."""
    git_roots = set()

    for python_file in python_files:
        for parent in python_file.parents:
            if parent == root.parent:
                break

            if (parent / ".git").exists():
                git_roots.add(parent)
                break

            if parent == root:
                break

    return git_roots


def find_python_project_root(extraction_root: Path) -> Path:
    """
    Detect the most defensible Python project root.

    Priority:
    1. Git metadata at extraction root.
    2. One unambiguous nested Git repository.
    3. Project metadata at extraction root.
    4. One enclosing project directory.
    5. Extraction root as a safe fallback.
    """
    root = Path(extraction_root).expanduser().resolve()

    if not root.is_dir():
        raise NotADirectoryError(
            f"Extraction directory not found: {root}"
        )

    python_files = [
        path
        for path in root.rglob("*.py")
        if not any(
            part in EXCLUDED_DIRS
            for part in path.relative_to(root).parts
        )
    ]

    if not python_files:
        raise ValueError(
            "ZIP contains no Python source files."
        )

    # Preserve the actual repository root when Git metadata is present.
    if (root / ".git").exists():
        return root

    # Detect nested Git repositories.
    git_roots = _find_nested_git_roots(root, python_files)

    if len(git_roots) == 1:
        return next(iter(git_roots))

    if len(git_roots) > 1:
        raise ValueError(
            "ZIP contains multiple Git repositories. "
            "Upload one repository at a time."
        )

    # Explicit project metadata at extraction root takes priority.
    if _contains_project_marker(root):
        return root

    # Python files directly inside extraction root indicate a project root.
    if any(path.parent == root for path in python_files):
        return root

    first_parts = {
        path.relative_to(root).parts[0]
        for path in python_files
    }

    # A single enclosing directory often means the ZIP has a wrapper folder.
    if len(first_parts) == 1:
        candidate = root / next(iter(first_parts))

        if candidate.is_dir():
            # Metadata identifies a project even if its directory is named src.
            if _contains_project_marker(candidate):
                return candidate

            # Do not mistake conventional source folders for project roots.
            if candidate.name.lower() not in SOURCE_DIR_NAMES:
                return candidate

    # Multiple top-level source/package directories usually belong to root.
    return root
