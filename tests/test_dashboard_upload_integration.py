import json
import threading
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

import app


def test_dashboard_upload_detects_wrapper_project_root(
    tmp_path,
    monkeypatch,
):
    archive_path = tmp_path / "project.zip"
    output_path = tmp_path / "dashboard_report.json"

    # Build a ZIP with a wrapper folder and project metadata.
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "my_project/pyproject.toml",
            "[project]\nname = 'my-project'\n",
        )
        archive.writestr(
            "my_project/src/main.py",
            "def main():\n    return 'hello'\n",
        )

    analyzed_roots = []

    def fake_analyze_repository(project_root):
        project_root = Path(project_root)
        analyzed_roots.append(project_root)

        assert project_root.name == "my_project"
        assert (project_root / "pyproject.toml").is_file()
        assert (project_root / "src/main.py").is_file()

        return {
            "repository": project_root.name,
            "python_file_count": 1,
        }

    monkeypatch.setattr(
        app,
        "analyze_repository",
        fake_analyze_repository,
    )
    monkeypatch.setattr(
        app,
        "save_json_report",
        lambda report, path: output_path,
    )

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        app.DashboardHandler,
    )
    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True,
    )
    thread.start()

    try:
        boundary = "Project131IntegrationBoundary"
        archive_bytes = archive_path.read_bytes()

        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; '
            'name="repository"; filename="project.zip"\r\n'
            "Content-Type: application/zip\r\n"
            "\r\n"
        ).encode("ascii")

        body += archive_bytes
        body += f"\r\n--{boundary}--\r\n".encode("ascii")

        request = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}/analyze",
            data=body,
            headers={
                "Content-Type": (
                    f"multipart/form-data; boundary={boundary}"
                ),
            },
            method="POST",
        )

        with urllib.request.urlopen(request, timeout=15) as response:
            response_body = response.read().decode("utf-8")
            result = json.loads(response_body)

            assert response.status == 200
            assert result["status"] == "success"
            assert result["report"]["repository"] == "my_project"
            assert result["report"]["python_file_count"] == 1
            assert result["saved_report"] == str(output_path)

        assert len(analyzed_roots) == 1
        assert analyzed_roots[0].name == "my_project"

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
