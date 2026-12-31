import json
import shutil
import subprocess
import zipfile

import pytest

from src.main import main


def test_cli_detects_wrapper_project_using_metadata(tmp_path):
    project = tmp_path / "my_project"
    source = project / "src"
    source.mkdir(parents=True)

    (project / "pyproject.toml").write_text(
        "[project]\nname = 'my-project'\n",
        encoding="utf-8",
    )
    (source / "main.py").write_text(
        "def main():\n    return 'hello'\n",
        encoding="utf-8",
    )

    archive_path = tmp_path / "project.zip"
    output_path = tmp_path / "report.json"

    with zipfile.ZipFile(archive_path, "w") as archive:
        for file_path in project.rglob("*"):
            if file_path.is_file():
                archive.write(
                    file_path,
                    file_path.relative_to(tmp_path),
                )

    exit_code = main([
        str(archive_path),
        "--output",
        str(output_path),
    ])

    assert exit_code == 0
    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert report["repository"] == "my_project"
    assert report["python_file_count"] == 1


@pytest.mark.skipif(
    shutil.which("git") is None,
    reason="Git executable is unavailable",
)
def test_cli_analyzes_zip_with_real_git_history(tmp_path):
    project = tmp_path / "legacy_project"
    source = project / "src"
    source.mkdir(parents=True)

    (source / "main.py").write_text(
        "def main():\n    return 'version one'\n",
        encoding="utf-8",
    )
    (source / "utils.py").write_text(
        "def helper():\n    return True\n",
        encoding="utf-8",
    )
    (project / "pyproject.toml").write_text(
        "[project]\nname = 'legacy-project'\n",
        encoding="utf-8",
    )

    def git(*args):
        subprocess.run(
            ["git", "-C", str(project), *args],
            check=True,
            capture_output=True,
            text=True,
        )

    subprocess.run(
        ["git", "init", "-q", str(project)],
        check=True,
        capture_output=True,
        text=True,
    )

    git("config", "user.name", "Project 131 Test")
    git("config", "user.email", "project131-test@example.com")
    git("add", ".")
    git("commit", "-m", "Initial project commit")

    archive_path = tmp_path / "legacy_project.zip"
    output_path = tmp_path / "git_report.json"

    with zipfile.ZipFile(archive_path, "w") as archive:
        for file_path in project.rglob("*"):
            if file_path.is_file():
                archive.write(
                    file_path,
                    file_path.relative_to(tmp_path),
                )

    exit_code = main([
        str(archive_path),
        "--output",
        str(output_path),
    ])

    assert exit_code == 0

    report = json.loads(output_path.read_text(encoding="utf-8"))

    assert report["repository"] == "legacy_project"
    assert report["python_file_count"] == 2
    assert report["git_history"]["status"] == "completed"
    assert report["git_history"]["commit_count"] >= 1
