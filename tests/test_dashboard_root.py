
import pytest

from app import find_project_root


def test_git_repository_root_is_preserved(tmp_path):
    """Git metadata at extraction root takes priority over nested src."""
    (tmp_path / ".git").mkdir()

    source = tmp_path / "src"
    source.mkdir()
    (source / "main.py").write_text("print('hello')\n")

    assert find_project_root(tmp_path) == tmp_path


def test_nested_project_root_is_detected(tmp_path):
    """Ordinary ZIP with one enclosing project directory."""
    source = tmp_path / "my_project" / "src"
    source.mkdir(parents=True)
    (source / "main.py").write_text("print('hello')\n")

    assert find_project_root(tmp_path) == tmp_path / "my_project"


def test_python_files_at_extraction_root(tmp_path):
    """Python files directly inside the extraction root."""
    (tmp_path / "main.py").write_text("print('hello')\n")

    assert find_project_root(tmp_path) == tmp_path


def test_missing_python_files_are_rejected(tmp_path):
    """ZIP without Python files must raise a clear error."""
    (tmp_path / "README.md").write_text("# Project\n")

    with pytest.raises(
        ValueError,
        match="ZIP contains no Python source files",
    ):
        find_project_root(tmp_path)
