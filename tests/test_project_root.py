import pytest

from src.ingestion.project_root import find_python_project_root


def test_detects_wrapper_folder_with_project_metadata(tmp_path):
    project = tmp_path / "my_project"
    source = project / "src"
    source.mkdir(parents=True)

    (project / "pyproject.toml").write_text("[project]\nname = 'demo'\n")
    (source / "main.py").write_text("print('hello')\n")

    assert find_python_project_root(tmp_path) == project


def test_does_not_mistake_src_for_project_root(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "main.py").write_text("print('hello')\n")

    assert find_python_project_root(tmp_path) == tmp_path


def test_detects_single_nested_git_repository(tmp_path):
    project = tmp_path / "repository"
    source = project / "src"
    source.mkdir(parents=True)

    (project / ".git").mkdir()
    (source / "main.py").write_text("print('hello')\n")

    assert find_python_project_root(tmp_path) == project


def test_rejects_multiple_nested_git_repositories(tmp_path):
    for name in ("repo_one", "repo_two"):
        project = tmp_path / name
        project.mkdir()
        (project / ".git").mkdir()
        (project / "main.py").write_text("print('hello')\n")

    with pytest.raises(ValueError, match="multiple Git repositories"):
        find_python_project_root(tmp_path)


def test_ignores_python_files_inside_excluded_directories(tmp_path):
    virtual_env = tmp_path / ".venv" / "lib"
    virtual_env.mkdir(parents=True)
    (virtual_env / "installed_package.py").write_text("print('ignored')\n")

    with pytest.raises(ValueError, match="no Python source files"):
        find_python_project_root(tmp_path)


def test_preserves_git_metadata_at_extraction_root(tmp_path):
    (tmp_path / ".git").mkdir()
    source = tmp_path / "src"
    source.mkdir()
    (source / "main.py").write_text("print('hello')\n")

    assert find_python_project_root(tmp_path) == tmp_path


def test_python_file_at_extraction_root_takes_priority(tmp_path):
    project = tmp_path / "wrapper"
    project.mkdir()
    (project / "main.py").write_text("print('hello')\n")

    assert find_python_project_root(project) == project
