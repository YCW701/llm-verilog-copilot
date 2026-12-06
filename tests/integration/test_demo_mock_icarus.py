"""Live demo L5: the webpage's offline mock mode end to end.

Evidence type: REAL HTTP + REAL CLI CHILD + REAL HOST ICARUS. The server starts
the reviewed ``python -m verilog_copilot repair`` command as its child; the
reviewed fixture sequence supplies the responses and the team-authored fixtures
are compiled and simulated by host Icarus (M1's gate, unchanged). No API key,
network or container is used. Skipped without iverilog/vvp on PATH.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from conftest import requires_icarus

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from test_demo_app import Demo  # noqa: E402

pytestmark = [pytest.mark.integration, requires_icarus]


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    made = Demo(tmp_path, subprocess.Popen)  # the real child: python -m verilog_copilot repair ...
    yield made
    made.close()


@pytest.mark.parametrize("sequence, verdict, attempts", [
    ("syntax-error-then-correct", "PASS", 2),
    ("repeat-wrong-behavior", "FAIL", 2),
])
def test_an_offline_mock_job_runs_the_reviewed_cli_and_shows_inspected_evidence(demo, sequence, verdict, attempts):
    status, headers, _ = demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": sequence})
    assert status == 303
    snap = demo.wait(timeout=120)
    assert snap["exit_code"] == {"PASS": 0, "FAIL": 1}[verdict]
    view = demo.jobs.job.run_name
    _, _, page = demo.get("/")
    # History plan: the workspace keeps a compact notice that links the result; the verdict is on the run page
    assert "Offline mock run finished." in page and f'href="/runs/{view}">View result</a>' in page
    _, _, run_page = demo.get(f"/runs/{view}")
    assert "Offline mock" in run_page and f">{verdict}<" in run_page.replace("</svg>", ">")
    assert run_page.count('<article class="attempt"') == attempts
    assert "256 of 256 checks" in run_page and "no new inference" in run_page.lower()
    status, _, body = demo.get(f"/download/{view}/candidate-{attempts - 1}")
    assert status == 200 and "module adder4" in body
