
"""Project 131 - Local Code Intelligence Dashboard."""

import json
import tempfile
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from src.analysis.repository_analyzer import analyze_repository
from src.ingestion.zip_ingestion import extract_source_zip
from src.reporting.json_report import save_json_report

HOST = "127.0.0.1"
PORT = 8000
MAX_UPLOAD = 100 * 1024 * 1024
MAX_REQUEST = MAX_UPLOAD + 1024 * 1024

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
}


HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Project 131 | Code Intelligence</title>

<style>
:root {
    --bg:#0b1020;
    --panel:#141d32;
    --panel2:#1b2740;
    --text:#edf2ff;
    --muted:#9eacc8;
    --accent:#6ea8fe;
    --border:#293653;
    --green:#42d392;
    --yellow:#f5c451;
    --red:#ff7272;
}

* {
    box-sizing:border-box;
}

body {
    margin:0;
    background:var(--bg);
    color:var(--text);
    font-family:system-ui,Arial,sans-serif;
}

header {
    padding:24px 5%;
    border-bottom:1px solid var(--border);
    background:#10182b;
}

header h1 {
    margin:0;
    font-size:23px;
}

header p {
    color:var(--muted);
    margin:7px 0 0;
    font-size:13px;
}

main {
    max-width:1150px;
    margin:auto;
    padding:24px 16px;
}

.panel {
    background:var(--panel);
    border:1px solid var(--border);
    border-radius:13px;
    padding:18px;
    margin-bottom:18px;
}

h2 {
    font-size:17px;
    margin:0 0 15px;
}

h3 {
    font-size:14px;
    margin:18px 0 9px;
}

.muted {
    color:var(--muted);
    font-size:13px;
}

.upload {
    display:flex;
    flex-wrap:wrap;
    gap:12px;
    align-items:center;
}

input[type=file] {
    max-width:100%;
    background:var(--panel2);
    color:var(--text);
    padding:12px;
    border-radius:8px;
}

button {
    border:0;
    border-radius:8px;
    padding:12px 20px;
    color:#071326;
    background:var(--accent);
    font-weight:700;
    cursor:pointer;
}

button:disabled {
    opacity:.5;
    cursor:wait;
}

.grid {
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(145px,1fr));
    gap:12px;
}

.metric {
    background:var(--panel2);
    padding:16px;
    border-radius:10px;
    border:1px solid var(--border);
    overflow-wrap:anywhere;
}

.metric strong {
    display:block;
    font-size:25px;
    margin-top:7px;
}

.metric span {
    color:var(--muted);
    font-size:12px;
}

table {
    width:100%;
    border-collapse:collapse;
    font-size:13px;
}

th,td {
    text-align:left;
    padding:10px 8px;
    border-bottom:1px solid var(--border);
    overflow-wrap:anywhere;
}

th {
    color:var(--muted);
}

pre {
    background:#080e1b;
    padding:14px;
    border-radius:8px;
    overflow:auto;
    max-height:450px;
    font-size:12px;
    white-space:pre-wrap;
    overflow-wrap:anywhere;
}

.status {
    margin-top:12px;
    color:var(--muted);
    font-size:13px;
}

.good {
    color:var(--green);
}

.warn {
    color:var(--yellow);
}

.bad {
    color:var(--red);
}

.hidden {
    display:none;
}

.table-wrapper {
    overflow-x:auto;
}

@media(max-width:600px) {
    header {
        padding:18px;
    }

    main {
        padding:15px 10px;
    }

    .panel {
        padding:14px;
    }
}
</style>
</head>

<body>

<header>
    <h1>PROJECT 131</h1>
    <p>Automated Code Review · Dependency Analysis · Risk Intelligence</p>
</header>

<main>

<section class="panel">
    <h2>Analyze a Python Repository</h2>

    <p class="muted">
        Upload a ZIP archive containing Python source code.
        Maximum upload size: 100 MB.
    </p>

    <form id="uploadForm">
        <div class="upload">
            <input
                type="file"
                name="repository"
                accept=".zip"
                required
            >

            <button id="analyzeButton" type="submit">
                Analyze Repository
            </button>
        </div>
    </form>

    <div id="status" class="status">
        Waiting for repository upload.
    </div>
</section>

<section id="results" class="hidden">

    <section class="panel">
        <h2>Repository Overview</h2>
        <div class="grid" id="metrics"></div>
    </section>

    <section class="panel">
        <h2>Static Analysis</h2>
        <div id="static"></div>
    </section>

    <section class="panel">
        <h2>Review Priority Baseline</h2>

        <p class="muted">
            Rule-based review prioritization.
            Scores are not defect probabilities.
        </p>

        <div id="risk"></div>
    </section>

    <section class="panel">
        <h2>Dependency Analysis</h2>
        <div id="dependencies"></div>
    </section>

    <section class="panel">
        <h2>Refactoring Recommendations</h2>
        <div id="refactoring"></div>
    </section>

    <section class="panel">
        <h2>Complete JSON Report</h2>

        <button id="download" type="button">
            Download JSON Report
        </button>

        <pre id="json"></pre>
    </section>

</section>

</main>
"""

HTML += r"""
<script>
const $ = id => document.getElementById(id);

function element(tag, text, className) {
    const el = document.createElement(tag);
    el.textContent = text ?? "";

    if (className) {
        el.className = className;
    }

    return el;
}

function metric(label, value) {
    const card = element("div", "", "metric");

    card.append(element("span", label));
    card.append(element("strong", value ?? 0));

    return card;
}

function showTable(container, headers, rows) {
    container.replaceChildren();

    if (!rows.length) {
        container.append(
            element("p", "No results available.", "muted")
        );
        return;
    }

    const wrapper = element("div", "", "table-wrapper");
    const table = element("table");
    const thead = element("thead");
    const headRow = element("tr");

    headers.forEach(header => {
        headRow.append(element("th", header));
    });

    thead.append(headRow);
    table.append(thead);

    const tbody = element("tbody");

    rows.forEach(row => {
        const tr = element("tr");

        row.forEach(value => {
            tr.append(element("td", value ?? "—"));
        });

        tbody.append(tr);
    });

    table.append(tbody);
    wrapper.append(table);
    container.append(wrapper);
}

let currentReport = null;

$("uploadForm").addEventListener("submit", async event => {
    event.preventDefault();
    console.log("[PROJECT131] SUBMIT HANDLER FIRED");
    $("status").textContent = "Submit handler fired. Testing upload...";

    const file = event.target.repository.files[0];

    if (!file) {
        return;
    }

    if (!file.name.toLowerCase().endsWith(".zip")) {
        $("status").textContent =
            "Please select a ZIP archive.";
        $("status").className = "status bad";
        return;
    }

    if (file.size > 100 * 1024 * 1024) {
        $("status").textContent =
            "ZIP file exceeds the 100 MB limit.";
        $("status").className = "status bad";
        return;
    }

    $("analyzeButton").disabled = true;
    $("status").textContent =
        "Analyzing repository. Please wait...";
    $("status").className = "status";

    $("results").classList.add("hidden");

    try {
        const response = await fetch("/analyze", {
            method: "POST",
            body: new FormData(event.target)
        });

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error(
                "Server returned an invalid response."
            );
        }

        if (!response.ok) {
            throw new Error(
                data.error || "Analysis failed."
            );
        }

        if (!data.report) {
            throw new Error(
                "Analysis response does not contain a report."
            );
        }

        currentReport = data.report;
        render(currentReport);

        $("status").textContent =
            "Analysis completed successfully.";

        $("status").className = "status good";
        $("results").classList.remove("hidden");

    } catch (error) {
        $("status").textContent =
            "Error: " + error.message;

        $("status").className = "status bad";

    } finally {
        $("analyzeButton").disabled = false;
    }
});

function render(report) {
    const graph = report.graph_metrics || {};
    const risk = report.risk_baseline || {};
    const priorities = risk.results || [];

    const high = priorities.filter(
        item => item.review_priority === "high"
    ).length;

    const medium = priorities.filter(
        item => item.review_priority === "medium"
    ).length;

    const low = priorities.filter(
        item => item.review_priority === "low"
    ).length;

    const recommendations =
        report.refactoring_recommendations || {};

    const history = report.git_history || {};
    const historyAvailable = history.status === "completed";

    const historyMetric = metric(
        "Git history",
        historyAvailable
            ? `Available · ${history.commit_count ?? 0} commits`
            : "Unavailable"
    );

    if (!historyAvailable) {
        historyMetric.append(
            element(
                "small",
                history.reason || "Git history could not be analyzed.",
                "muted"
            )
        );
    }

    $("metrics").replaceChildren(
        metric("Repository", report.repository),
        metric("Python files", report.python_file_count),
        metric("Dependency nodes", graph.node_count),
        metric("Dependency edges", graph.edge_count),
        metric("High review priority", high),
        metric(
            "Grouped refactoring suggestions",
            (
                recommendations.grouped_recommendation_count ??
                recommendations.recommendation_count ??
                0
            )
        ),
        historyMetric
    );

    const staticBox = $("static");
    staticBox.replaceChildren();

    const staticData = report.static_analysis || {};

    ["ruff", "bandit"].forEach(name => {
        const result = staticData[name] || {};
        const count = (result.findings || []).length;

        const line = element(
            "p",
            name.toUpperCase() + ": " +
            (result.status || "unknown") +
            " · Findings: " + count,
            result.status === "completed" ? "good" : "warn"
        );

        staticBox.append(line);
    });

    const prioritySummary = element(
        "p",
        "High: " + high +
        " · Medium: " + medium +
        " · Low: " + low,
        "muted"
    );

    $("risk").replaceChildren(prioritySummary);

    showTable(
        $("risk"),
        ["Module", "Score", "Priority", "Evidence"],
        priorities.map(item => [
            item.file,
            item.review_score + "/" + item.maximum_score,
            item.review_priority,
            (item.evidence || [])
                .map(x => x.description)
                .join(" ")
        ])
    );

    const edges =
        (report.dependency_graph || {}).edges || [];

    showTable(
        $("dependencies"),
        ["Source module", "Target module"],
        edges.map(edge => [
            edge.source,
            edge.target
        ])
    );

    const groupedRecommendations =
        recommendations.grouped_recommendations;

    const recommendationRows = Array.isArray(groupedRecommendations)
        ? groupedRecommendations.map(item => {
            const evidence = Object.entries(item.evidence || {})
                .map(([key, value]) => `${key}: ${value}`)
                .join("; ");

            return [
                item.file || "—",
                item.file_type || "other",
                (item.triggers || []).join(", "),
                evidence || "—",
                item.recommendation || item.reason || "—"
            ];
        })
        : (recommendations.recommendations || []).map(item => [
            item.file || item.module || "—",
            "unclassified",
            item.type || "—",
            JSON.stringify(item.evidence || {}),
            item.recommendation || item.description || "—"
        ]);

    showTable(
        $("refactoring"),
        [
            "Module",
            "File type",
            "Triggered signals",
            "Evidence",
            "Review guidance"
        ],
        recommendationRows
    );

    $("json").textContent =
        JSON.stringify(report, null, 2);
}

$("download").addEventListener("click", () => {
    if (!currentReport) {
        return;
    }

    const blob = new Blob(
        [JSON.stringify(currentReport, null, 2)],
        {type: "application/json"}
    );

    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");

    anchor.href = url;
    anchor.download = "project131_report.json";

    document.body.append(anchor);
    anchor.click();
    anchor.remove();

    setTimeout(() => {
        URL.revokeObjectURL(url);
    }, 1000);
});
</script>

</body>
</html>
"""


def find_project_root(root: Path) -> Path:
    """Find the Python project inside the extracted ZIP."""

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

    # Preserve the actual repository root when Git metadata
    # is present, even if all Python files are inside src/.
    if (root / ".git").exists():
        return root

    if any(path.parent == root for path in python_files):
        return root

    first_parts = {
        path.relative_to(root).parts[0]
        for path in python_files
    }

    if len(first_parts) == 1:
        candidate = root / next(iter(first_parts))

        if candidate.is_dir():
            return candidate

    return root


def get_uploaded_zip(
    content_type: str,
    body: bytes,
) -> bytes:
    """Extract the uploaded ZIP bytes from a multipart request."""

    try:
        content_type_bytes = content_type.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError(
            "Invalid upload content type."
        ) from exc

    message = BytesParser(policy=default).parsebytes(
        b"Content-Type: " + content_type_bytes
        + b"\r\nMIME-Version: 1.0\r\n\r\n"
        + body
    )

    if not message.is_multipart():
        raise ValueError(
            "Expected a multipart file upload."
        )

    for part in message.iter_parts():
        if (
            part.get_content_disposition() == "form-data"
            and part.get_param(
                "name",
                header="content-disposition",
            ) == "repository"
        ):
            filename = part.get_filename() or ""

            if not filename.lower().endswith(".zip"):
                raise ValueError(
                    "Only ZIP files are supported."
                )

            payload = part.get_payload(decode=True)

            if not payload:
                raise ValueError(
                    "Uploaded ZIP file is empty."
                )

            if len(payload) > MAX_UPLOAD:
                raise ValueError(
                    "ZIP exceeds the 100 MB upload limit."
                )

            return payload

    raise ValueError(
        "No repository ZIP file was uploaded."
    )

class DashboardHandler(BaseHTTPRequestHandler):
    """HTTP handler for the local Project 131 dashboard."""

    def send_bytes(
        self,
        status: int,
        payload: bytes,
        content_type: str,
    ) -> None:
        self.send_response(status)

        self.send_header(
            "Content-Type",
            content_type,
        )

        self.send_header(
            "Content-Length",
            str(len(payload)),
        )

        self.send_header(
            "Connection",
            "close",
        )

        self.send_header(
            "X-Content-Type-Options",
            "nosniff",
        )

        self.close_connection = True
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()

    def send_json(
        self,
        status: int,
        data: dict,
    ) -> None:
        payload = json.dumps(data).encode("utf-8")

        self.send_bytes(
            status,
            payload,
            "application/json; charset=utf-8",
        )

    def do_GET(self) -> None:
        if urlparse(self.path).path != "/":
            self.send_error(404)
            return

        self.send_bytes(
            200,
            HTML.encode("utf-8"),
            "text/html; charset=utf-8",
        )

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/analyze":
            self.send_error(404)
            return

        try:
            content_length = int(
                self.headers.get("Content-Length", "0")
            )

            if (
                content_length <= 0
                or content_length > MAX_REQUEST
            ):
                raise ValueError(
                    "Upload is empty or exceeds the 100 MB limit."
                )

            body = self.rfile.read(content_length)

            if len(body) != content_length:
                raise ValueError(
                    "Incomplete upload received."
                )

            archive_bytes = get_uploaded_zip(
                self.headers.get("Content-Type", ""),
                body,
            )

            with tempfile.TemporaryDirectory(
                prefix="project131_dashboard_"
            ) as workspace:

                workspace_path = Path(workspace)

                archive_path = (
                    workspace_path / "repository.zip"
                )

                archive_path.write_bytes(archive_bytes)

                extracted = extract_source_zip(
                    archive_path,
                    workspace_path / "extracted",
                )

                project_root = find_project_root(
                    Path(extracted)
                )

                report = analyze_repository(
                    project_root
                )

                report_path = save_json_report(
                    report,
                    Path("reports/dashboard_report.json"),
                )

                self.send_json(
                    200,
                    {
                        "status": "success",
                        "report": report,
                        "saved_report": str(report_path),
                    },
                )

        except ValueError as exc:
            self.send_json(
                400,
                {"error": str(exc)},
            )
        except Exception:  # noqa: BLE001
            self.log_error(
                "Dashboard analysis failed due to a server error."
            )
            self.send_json(
                500,
                {
                    "error": (
                        "An unexpected server error occurred. "
                        "Check the Termux terminal for details."
                    )
                },
            )

    def log_message(
        self,
        format_string: str,
        *args,
    ) -> None:
        print(
            "[Project 131]",
            format_string % args,
        )


def main() -> None:
    """Start the local dashboard server."""

    server = ThreadingHTTPServer(
        (HOST, PORT),
        DashboardHandler,
    )

    print("=" * 55)
    print("PROJECT 131 - CODE INTELLIGENCE DASHBOARD")
    print("=" * 55)

    print(
        f"Open in your Android browser: http://127.0.0.1:{PORT}"
    )

    print("Press CTRL+C to stop the dashboard.")

    try:
        server.serve_forever()

    except KeyboardInterrupt:
        print("\nDashboard stopped.")

    finally:
        server.server_close()


if __name__ == "__main__":
    main()
