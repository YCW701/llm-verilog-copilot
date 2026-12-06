"""Live demo L5: the local demo webpage (``demo/``).

Evidence types:
* REAL HTTP against the stdlib server on an ephemeral loopback port.
* FAKE CHILD COMMANDS: ``JobManager``'s ``popen`` is replaced so the reviewed
  CLI is not run; the argv, environment and options it *would* run with are
  recorded, and a small Python script stands in (exits, sleeps, ignores
  signals, prints the key). No API key, network, Docker or Icarus is used here
  (the real offline CLI child runs in tests/integration/test_demo_mock_icarus.py).
* Live runs for the views are written in-process by the real service with the
  fake provider (``test_live_service``), as in the L4 tests.

Grouped by the plan's LD-AC9 (one job, no calls on GET/refresh/double submit,
cancel) and LD-AC10 (escaping, downloads, key never shown, loopback only).
"""

from __future__ import annotations

import hashlib
import http.client
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if importlib.util.find_spec("demo") is None:  # demo/ is not an installed package; `python -m pytest` finds it
    sys.path.insert(0, str(REPO))

from demo import app as A  # noqa: E402
from demo import jobs as J  # noqa: E402
from demo import views as V  # noqa: E402
from verilog_copilot import live_models as L  # noqa: E402
from verilog_copilot.tools import isolation  # noqa: E402

from test_live_service import FakeProvider, run as run_live  # noqa: E402

KEY = "sk-ant-test-SENTINEL-0123456789"
EXIT = "import sys; sys.exit({code})"
SLEEP = "import time\ntry:\n    time.sleep(60)\nexcept KeyboardInterrupt:\n    raise SystemExit(130)\n"
STUBBORN = ("import signal, sys, time\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\n"
            "signal.signal(signal.SIGTERM, {term})\ntime.sleep(60)\n")
PRINT_KEY = "import os; print('key=' + os.environ.get('ANTHROPIC_API_KEY', 'absent'))"


class FakePopen:
    """Records what the job manager would launch, then runs ``script`` instead."""

    def __init__(self, script: str = EXIT.format(code=0)) -> None:
        self.script, self.calls = script, []

    def __call__(self, argv, **kw):
        self.calls.append((argv, kw))
        return subprocess.Popen([sys.executable, "-c", self.script], **{**kw, "env": {**kw["env"]}})


class Demo:
    def __init__(self, tmp_path, popen, *, live_session=None, sdk=True, grace_s=0.5):
        self.runs = tmp_path / "runs"
        self.runs.mkdir()
        self.popen = popen
        self.jobs = J.JobManager(self.runs, tmp_path / "work", repo_root=REPO, ledger_dir=tmp_path / "ledger",
                                 live_session=live_session, popen=popen, grace_s=grace_s,
                                 sdk_available=lambda: sdk)
        self.app = A.DemoApp(self.runs, self.jobs, 0, tmp_path / "ledger")
        self.server = A.make_server(self.app)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.host = f"127.0.0.1:{self.app.port}"

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=10)
        hdrs = {"Host": self.host}
        if body is not None:
            hdrs.update({"Content-Type": "application/x-www-form-urlencoded", "Origin": f"http://{self.host}"})
        hdrs.update(headers or {})
        conn.request(method, path, body=body, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), data.decode("utf-8", errors="replace")

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def form(self, mode="mock"):
        """The token and a fresh nonce from a rendered page, as a browser has them."""
        _, _, page = self.get(f"/?mode={mode}")
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        nonce = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
        return {"token": token, "nonce": nonce}

    def post(self, path, fields, headers=None):
        return self.request("POST", path, urllib.parse.urlencode(fields), headers)

    def wait(self, state="finished", timeout=15):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            snap = self.jobs.snapshot()
            if snap and snap["state"] == state:
                return snap
            time.sleep(0.05)
        raise AssertionError(f"job did not reach {state}: {self.jobs.snapshot()}")

    def close(self):
        self.jobs.shutdown()
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    made = []

    def build(popen=None, **kw):
        demo = Demo(tmp_path, popen or FakePopen(), **kw)
        made.append(demo)
        return demo
    yield build
    for demo in made:
        demo.close()


def job_url(demo):
    """Where an accepted start or cancel now redirects (demo_v1 §8.2, V1-D2): the tracked job's own view."""
    return f"/jobs/{demo.jobs.job.job_id}"


def cancel_fields(demo, page=None):
    """V1-D2 R2 (declared, review M3-V1D2-R1-I1): what the job view's Cancel form sends, read from the page as a
    browser has it: the token, a fresh nonce and the id of the job that page shows."""
    page = demo.get(job_url(demo))[2] if page is None else page
    form = re.search(r'<form method="post" action="/cancel">(.*?)</form>', page, re.S).group(1)
    return dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', form))


# --- LD-AC9: one job; GET, refresh and double submit never start another ---------------------------------


def test_get_requests_never_start_a_job(make):
    demo = make()
    for path in ("/", "/?mode=live", "/?mode=mock", "/?mode=recorded", "/api/status", "/static/app.js",
                 "/static/app.css", "/runs/nothing", "/download/nothing/summary", "/jobs", "/cancel"):
        status, _, _ = demo.get(path)
        assert status in (200, 404), path
    status, _, _ = demo.request("HEAD", "/")
    assert status == 200
    assert demo.popen.calls == [] and demo.jobs.snapshot() is None


def test_a_submitted_form_starts_one_job_and_redirects(make):
    demo = make()
    fields = {**demo.form(), "mode": "mock", "sequence": "syntax-error-then-correct"}
    status, headers, _ = demo.post("/jobs", fields)
    assert status == 303 and headers["Location"] == job_url(demo)  # Post/Redirect/Get (V1-D2: the job view)
    argv, kw = demo.popen.calls[0]
    assert argv[1:] == ["-m", "verilog_copilot", "repair", "--task", "adder4", "--sequence",
                        "syntax-error-then-correct", "--output", str(demo.runs.resolve() / demo.jobs.job.run_name)]
    assert argv[0] == sys.executable
    assert kw["cwd"] == str(REPO) and kw["start_new_session"] is True and kw["stdin"] == subprocess.DEVNULL
    assert kw["env"]["PYTHONPATH"] == str(REPO / "src")
    assert "ANTHROPIC_API_KEY" not in kw["env"]  # the mock child never gets the key
    assert demo.wait()["exit_code"] == 0


def test_a_double_submitted_form_starts_one_job(make):
    demo = make(FakePopen(EXIT.format(code=0)))
    fields = {**demo.form(), "mode": "mock", "sequence": "pass-first"}
    assert demo.post("/jobs", fields)[0] == 303
    demo.wait()  # the first job already finished: only the nonce stops the repeat
    status, headers, _ = demo.post("/jobs", fields)
    assert status == 303 and headers["Location"] == "/?notice=duplicate"
    assert len(demo.popen.calls) == 1


def test_a_second_tab_cannot_start_a_job_while_one_runs(make):
    demo = make(FakePopen(SLEEP))
    first, second = demo.form(), demo.form()  # two tabs, two valid nonces
    assert demo.post("/jobs", {**first, "mode": "mock", "sequence": "pass-first"})[0] == 303
    status, headers, _ = demo.post("/jobs", {**second, "mode": "mock", "sequence": "pass-first"})
    assert status == 303 and headers["Location"] == "/?mode=mock&notice=busy"
    assert len(demo.popen.calls) == 1
    _, _, page = demo.get("/?mode=mock")
    # V1-D2 (declared): the workspace links the running job; its active, polling region is on the job view
    assert "starting another is disabled" in page and f'href="{job_url(demo)}">View progress</a>' in page
    assert 'data-active="true"' in demo.get(job_url(demo))[2]


def test_cancel_sends_sigint_to_the_command_and_keeps_its_partial_state(make):
    demo = make(FakePopen(SLEEP))
    demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})
    time.sleep(0.3)
    status, headers, _ = demo.post("/cancel", cancel_fields(demo))
    assert status == 303 and headers["Location"] == job_url(demo)  # V1-D2: the cancelled job's view
    snap = demo.wait()
    assert snap["exit_code"] == 130 and snap["exit_meaning"] == "interrupted by SIGINT"
    assert snap["cancel_steps"] == ["SIGINT sent to the command"]
    _, _, page = demo.get("/")
    assert "ended without creating a run directory" in page  # nothing pretends to be a result


@pytest.mark.parametrize("term, expected, steps", [
    ("lambda *a: sys.exit(143)", 143, 2),
    ("signal.SIG_IGN", -9, 3),
], ids=["sigterm", "sigkill"])
def test_cancel_escalates_when_the_command_does_not_stop(make, term, expected, steps):
    demo = make(FakePopen(STUBBORN.format(term=term)), grace_s=0.4)
    demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})
    time.sleep(0.3)
    demo.jobs.cancel(demo.jobs.job.job_id)  # V1-D2 R2 (declared): a cancel names its job
    snap = demo.wait(timeout=10)
    assert snap["exit_code"] == expected and len(snap["cancel_steps"]) == steps
    if expected == -9:
        assert "may need manual cleanup" in snap["cancel_steps"][-1]


def test_the_signal_goes_to_the_command_pid_only(make, monkeypatch):
    demo = make(FakePopen(SLEEP))
    demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})
    sent, real_kill = [], os.kill
    monkeypatch.setattr(os, "kill", lambda pid, sig: (sent.append((pid, sig)), real_kill(pid, sig)))
    monkeypatch.setattr(os, "killpg", lambda *a: pytest.fail("a process group was signalled"))
    demo.jobs.cancel(demo.jobs.job.job_id)  # V1-D2 R2 (declared): a cancel names its job
    demo.wait()
    assert sent[0] == (demo.jobs.job.process.pid, signal.SIGINT)


# --- live runs: opt-in, confirmed, and exactly the reviewed command ---------------------------------------


@pytest.mark.parametrize("kw, env_key, reason", [
    ({}, True, "--live-session"),
    ({"live_session": "demo-1"}, False, "ANTHROPIC_API_KEY is not set"),
    ({"live_session": "demo-1", "sdk": False}, True, "SDK"),
])
def test_live_runs_are_unavailable_without_session_key_and_sdk(make, monkeypatch, kw, env_key, reason):
    if not env_key:
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    demo = make(**kw)
    _, _, page = demo.get("/?mode=live")  # V1-D2: Describe with the verified example open
    assert "Paid runs are unavailable" in page and reason in page and "Run the verified example" not in page
    # a hand-made POST (no live form is rendered) is refused on the server too
    status, headers, _ = demo.post("/jobs", {**demo.form("mock"), "mode": "live", "confirm": "yes"})
    assert headers["Location"] == "/?mode=live&notice=unavailable#verified-example" and demo.popen.calls == []


def test_a_live_run_needs_the_confirmation_box(make):
    demo = make(live_session="demo-1")
    status, headers, _ = demo.post("/jobs", {**demo.form("live"), "mode": "live"})
    assert headers["Location"] == "/?mode=live&notice=confirm#verified-example" and demo.popen.calls == []


def test_a_confirmed_live_run_is_the_reviewed_live_verify_command(make, tmp_path):
    demo = make(live_session="demo-1")
    status, headers, _ = demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    assert status == 303 and headers["Location"] == job_url(demo)
    argv, kw = demo.popen.calls[0]
    config_path = Path(argv[argv.index("--config") + 1])
    assert argv[1:4] == ["-m", "verilog_copilot", "live-verify"]
    assert argv[argv.index("--session") + 1] == "demo-1"
    assert argv[argv.index("--ledger-dir") + 1] == str(tmp_path / "ledger")
    assert argv[-1] == "--allow-paid-call" and argv.count("--allow-paid-call") == 1
    assert kw["env"]["ANTHROPIC_API_KEY"] == KEY  # only the live child inherits it
    config = L.load_live_config(json.loads(config_path.read_text()))
    assert config.mode is L.LiveMode.VERIFY_ISOLATED and config.task_id == "adder4"
    assert config.execution_profile_id == isolation.PROPOSED_PROFILE_ID
    assert config.output_dir == demo.runs.resolve() / demo.jobs.job.run_name and not config.output_dir.exists()
    assert (config.profile, config.limits, config.spend) == (L.LiveModelProfile(), L.PROPOSED_LIVE_LIMITS,
                                                             L.SpendPolicy())
    assert config_path.stat().st_mode & 0o077 == 0
    assert KEY not in config_path.read_text()


REFUSED = ("import sys; print('error: the isolated execution gate is closed on this host (runtime_unavailable); "
           "nothing is reserved and no paid call is made', file=sys.stderr); sys.exit(2)")


def test_a_refused_live_run_shows_the_commands_reason(make):
    """Demo-day failure: the CLI refuses (e.g. Docker is not running) before any request."""
    demo = make(FakePopen(REFUSED), live_session="demo-1")
    demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    assert demo.wait()["exit_code"] == 2
    _, _, page = demo.get("/?mode=live")
    assert "refused the run (exit status 2)" in page
    # History plan: the command's own message moved from the workspace to History's Latest command details,
    # linked from the compact warning; it is opened there, not folded away (the original assertion's intent).
    # V1-D2 (declared): the warning links the job view, which also shows the message, opened.
    assert f'href="{job_url(demo)}">View job</a>' in page and "View result" not in page
    job = demo.get(job_url(demo))[2]
    assert '<details class="more" open><summary>Its message</summary>' in job
    assert "the isolated execution gate is closed" in job and "View result" not in job
    _, _, history = demo.get("/?mode=recorded")
    assert "the isolated execution gate is closed" in history
    assert '<details class="more latest-command" id="latest-command" open>' in history
    assert "<details><summary>Command output" not in page + history


def test_a_page_load_never_creates_the_ledger(make, tmp_path):
    demo = make(live_session="demo-1")
    for path in ("/", "/?mode=live", "/?mode=mock", "/api/status"):
        assert demo.get(path)[0] == 200
    assert not (tmp_path / "ledger").exists()
    assert "no spend recorded yet" in demo.get("/?mode=live")[2]


def test_a_page_load_never_takes_the_ledger_lock_while_a_job_runs(make, tmp_path, monkeypatch):
    from verilog_copilot import live_ledger
    (tmp_path / "ledger").mkdir()
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    monkeypatch.setattr(live_ledger.SpendLedger, "acquire", lambda self: pytest.fail("ledger lock taken"))
    _, _, page = demo.get("/?mode=live")
    assert "shown when no job is running" in page


def test_the_live_config_matches_the_reviewed_contract_example(tmp_path):
    example = json.loads((REPO / "docs/contracts/live_demo_v1/live_config.verify_isolated.json").read_text())
    ours = J.live_config(tmp_path / "run", isolation.PROPOSED_PROFILE_ID)
    for name in ("profile", "limits", "mode", "task_id"):
        assert ours[name] == example[name], name
    # V1-B (declared change): the example keeps LD-D4's historical US$25 total; a new job carries the current
    # US$20 policy, and nothing else in its spend differs.
    assert example["spend"]["development_ceiling_microusd"] == 25_000_000
    assert ours["spend"] == {**example["spend"], "development_ceiling_microusd": 20_000_000}


# --- LD-AC10: request protections ---------------------------------------------------------------------


def test_the_server_listens_on_loopback_only(make):
    demo = make()
    assert demo.server.server_address[0] == "127.0.0.1"


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8765", "127.0.0.1:1", "0.0.0.0", ""])
def test_another_host_header_is_refused(make, host):
    demo = make()
    assert demo.get("/", headers={"Host": host})[0] == 421
    fields = {**demo.form(), "mode": "mock", "sequence": "pass-first"}
    assert demo.post("/jobs", fields, headers={"Host": host})[0] == 421
    assert demo.popen.calls == []


@pytest.mark.parametrize("change, status", [
    ({"headers": {"Origin": "http://evil.example"}}, 403),
    ({"headers": {"Origin": "null"}}, 403),
    ({"headers": {"Sec-Fetch-Site": "cross-site"}}, 403),
    ({"headers": {"Sec-Fetch-Site": "same-site"}}, 403),
    ({"headers": {"Content-Type": "multipart/form-data; boundary=x"}}, 415),
    ({"headers": {"Content-Type": "application/json"}}, 415),
    ({"token": ""}, 403),
    ({"token": "wrong"}, 403),
    ({"extra": "x" * 5000}, 413),
], ids=["origin", "null-origin", "cross-site", "same-site", "multipart", "json", "no-token", "bad-token", "big"])
def test_forged_or_malformed_posts_are_refused(make, change, status):
    demo = make()
    fields = {**demo.form(), "mode": "mock", "sequence": "pass-first"}
    if "token" in change:
        fields["token"] = change["token"]
    if "extra" in change:
        fields["extra"] = change["extra"]
    assert demo.post("/jobs", fields, headers=change.get("headers"))[0] == status
    assert demo.popen.calls == []


def test_a_repeated_field_and_an_unknown_sequence_are_refused(make):
    demo = make()
    form = demo.form()
    body = urllib.parse.urlencode([("token", form["token"]), ("nonce", form["nonce"]), ("mode", "mock"),
                                   ("sequence", "pass-first"), ("sequence", "cycle-back")])
    assert demo.request("POST", "/jobs", body)[0] == 400
    status, headers, _ = demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "../../etc"})
    assert headers["Location"] == "/?mode=mock&notice=invalid"
    assert demo.popen.calls == []


def test_every_response_carries_the_security_headers(make):
    demo = make()
    for method, path, body in (("GET", "/", None), ("GET", "/api/status", None), ("GET", "/static/app.js", None),
                               ("GET", "/missing", None), ("POST", "/jobs", "token=x")):
        _, headers, _ = demo.request(method, path, body)
        assert headers["Content-Security-Policy"] == A.CSP, path
        assert "'unsafe-inline'" not in A.CSP and "http" not in A.CSP
        for name in ("X-Content-Type-Options", "Referrer-Policy", "X-Frame-Options", "Cache-Control"):
            assert name in headers, (path, name)


def test_the_page_has_no_inline_script_style_or_handlers(make):
    demo = make()
    _, _, page = demo.get("/?mode=mock")
    assert "<script>" not in page and " style=" not in page and not re.search(r"\son[a-z]+=", page)
    assert re.findall(r'<script[^>]*src="([^"]+)"', page) == ["/static/app.js"]
    js = (REPO / "demo/static/app.js").read_text()
    assert ".innerHTML" not in js and "eval(" not in js and ".textContent" in js


# --- LD-AC10: the key never reaches a page, status or captured output ----------------------------------


def test_the_key_never_appears_in_pages_status_or_output(make):
    demo = make(FakePopen(PRINT_KEY), live_session="demo-1")
    demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    demo.wait()
    assert "key=[redacted]" in demo.jobs.log_tail()  # the child had it; the page never shows it
    for path in ("/", "/?mode=live", "/?mode=mock", "/api/status"):
        assert KEY not in demo.get(path)[2], path


# --- LD-AC10: stored runs, escaping and downloads -------------------------------------------------------

HOSTILE = ("```verilog\n// </code></pre><script>alert('x')</script><img src=x onerror=alert(1)>\n"
           "module adder4(input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\n"
           "  assign sum = a + b;\nendmodule\n```\n")


@pytest.fixture
def live_run(make):
    demo = make()
    outcome = run_live(demo.runs, FakeProvider(text=HOSTILE))  # generate-only, written by the real service
    assert outcome.run_root == demo.runs / "run"
    return demo, outcome


def test_model_text_is_rendered_escaped(live_run):
    demo, _ = live_run
    status, _, page = demo.get("/runs/run")
    assert status == 200
    assert "<script>alert" not in page and "<img src=x" not in page
    assert "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;" in page
    assert "Live Claude" in page and "UNKNOWN" in page  # generate-only: no verdict was established


def test_a_recorded_run_view_is_read_only(live_run, monkeypatch):
    demo, outcome = live_run
    before = {p: p.read_bytes() for p in outcome.run_root.rglob("*") if p.is_file()}
    demo.get("/?mode=recorded")
    demo.get("/runs/run")
    demo.get("/download/run/summary")
    assert {p: p.read_bytes() for p in outcome.run_root.rglob("*") if p.is_file()} == before
    assert demo.popen.calls == []


def test_downloads_are_the_allowlisted_candidate_and_summary(live_run):
    demo, outcome = live_run
    status, headers, body = demo.get("/download/run/candidate-0")
    stored = next(outcome.run_root.rglob("candidate.v")).read_bytes()
    assert status == 200 and body.encode() == stored
    assert headers["Content-Disposition"] == 'attachment; filename="run-attempt0-candidate.v"'
    status, headers, body = demo.get("/download/run/summary")
    summary = json.loads(body)
    assert summary["inspection_complete"] is True and summary["attempts"][0]["candidate_sha256"] == \
        hashlib.sha256(stored).hexdigest()
    for path in ("/download/run/result.json", "/download/run/manifest.json", "/download/run/candidate-1",
                 "/download/run/candidate-00x", "/download/run/..%2Fmanifest.json", "/download/../run/summary",
                 "/download/run/candidate-0/x", "/download/%2E%2E/summary", "/download/.hidden/summary"):
        assert demo.get(path)[0] == 404, path


def test_a_symlinked_or_hidden_run_is_never_opened(live_run, tmp_path):
    demo, outcome = live_run
    (demo.runs / "alias").symlink_to(outcome.run_root, target_is_directory=True)
    outside = tmp_path / "outside-run"
    outcome.run_root.rename(outside)
    (demo.runs / "run").symlink_to(outside, target_is_directory=True)
    for path in ("/runs/alias", "/runs/run", "/download/run/summary", "/download/alias/candidate-0"):
        assert demo.get(path)[0] == 404, path
    assert not {"run", "alias"} & set(V.list_runs(demo.runs))


def test_a_tampered_run_shows_no_verdict_and_offers_no_download(live_run):
    demo, outcome = live_run
    candidate = next(outcome.run_root.rglob("candidate.v"))
    candidate.write_bytes(candidate.read_bytes() + b"// changed\n")
    _, _, page = demo.get("/runs/run")
    assert "NO VERDICT" in page and "UNKNOWN" not in page and "changed" in page
    assert demo.get("/download/run/candidate-0")[0] == 404
    assert demo.get("/download/run/summary")[0] == 404


def test_a_candidate_changed_after_inspection_is_not_served(live_run, monkeypatch):
    """The download re-hashes at read time, closing the inspect-then-read gap."""
    demo, outcome = live_run
    stale = V.inspect_live_run(outcome.run_root)
    candidate = next(outcome.run_root.rglob("candidate.v"))
    candidate.write_bytes(b"module swapped; endmodule\n")
    monkeypatch.setattr(V, "inspect_live_run", lambda root: stale)
    assert V.download(demo.runs, "run", "candidate-0") is None


def test_an_unsupported_or_empty_run_is_not_interpreted(make):
    demo = make()
    (demo.runs / "empty").mkdir()
    (demo.runs / "offline").mkdir()
    (demo.runs / "offline" / "manifest.json").write_text(json.dumps({"schema_version": 3}))
    for name, needle in (("empty", "no readable manifest"), ("offline", "nothing in it was interpreted")):
        status, _, page = demo.get(f"/runs/{name}")
        assert status == 200 and needle in page and "NO VERDICT" in page


def test_status_reports_progress_by_file_presence_only(make):
    demo = make(FakePopen(SLEEP))
    demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})
    run_dir = demo.runs / demo.jobs.job.run_name
    attempt = run_dir / "tasks/adder4/samples/smp-1/attempts/000"
    attempt.mkdir(parents=True)
    (attempt / "request.json").write_text("not even json")
    (attempt / "response.json").symlink_to("/etc/hosts")
    data = json.loads(demo.get("/api/status")[2])
    assert data["job"]["state"] == "running"
    assert data["progress"] == {"result": False, "attempts": [{"index": 0, "files": ["request.json",
                                                                                     "response.json"]}]}


# --- Review R1 corrections: browser form origin (M3L5-R1-I1) and shutdown (M3L5-R1-I2) ------------------

# What a browser sends with the page's own form POST. Under ``Referrer-Policy: no-referrer`` Safari and
# Chrome both sent ``Origin: null`` (review R1; handoff R2's headless-Chrome walkthrough), which the origin
# check refuses. Under ``same-origin`` they send the page's real origin.
def test_the_referrer_policy_keeps_the_real_origin_on_the_pages_own_form_posts(make):
    demo = make()
    for path in ("/", "/?mode=mock", "/api/status", "/static/app.css", "/missing"):
        assert demo.get(path)[1]["Referrer-Policy"] == "same-origin", path
    assert ("Referrer-Policy", "no-referrer") not in A.SECURITY_HEADERS
    browser = {"Origin": f"http://{demo.host}", "Sec-Fetch-Site": "same-origin", "Referer": f"http://{demo.host}/"}
    status, headers, _ = demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"}, browser)
    assert status == 303 and headers["Location"] == job_url(demo)
    assert len(demo.popen.calls) == 1


def test_the_null_origin_a_no_referrer_page_produced_is_still_refused(make):
    demo = make()
    observed = {"Origin": "null", "Sec-Fetch-Site": "same-origin"}  # the exact pair captured in review R1
    status, _, page = demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"}, observed)
    assert status == 403 and "Cross-origin requests are refused" in page
    assert demo.popen.calls == []


# Children that install their signal handlers and only then write a ready marker, so a signal can never
# arrive before the handlers exist (review R1 asked for ready-synchronized lifecycle tests).
READY = ("import pathlib, signal, sys, time\n"
         "signal.signal(signal.SIGINT, {int})\nsignal.signal(signal.SIGTERM, {term})\n"
         "pathlib.Path({ready!r}).write_text('ready')\ntime.sleep(60)\n")
ON_INT = "lambda *a: sys.exit(130)"
IGNORE = "signal.SIG_IGN"


def ready_child(tmp_path, int_handler, term_handler):
    marker = tmp_path / f"ready-{time.monotonic_ns()}"
    return FakePopen(READY.format(int=int_handler, term=term_handler, ready=str(marker))), marker


def wait_for(marker, timeout=10):
    end = time.monotonic() + timeout
    while not marker.exists():
        assert time.monotonic() < end, "the child never became ready"
        time.sleep(0.02)


def alive(process):
    return process.poll() is None


@pytest.fixture
def quick_margin(monkeypatch):
    monkeypatch.setattr(J, "SHUTDOWN_MARGIN_S", 1.0, raising=False)


def test_shutdown_with_no_job_returns_and_no_job_can_start_afterwards(make):
    demo = make()
    stopped = demo.jobs.shutdown()
    status, headers, _ = demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})
    assert demo.popen.calls == []  # a request still in flight at server exit starts nothing
    assert status == 303 and headers["Location"] == "/?mode=mock&notice=failed"
    with pytest.raises(J.JobError, match="stopping"):
        demo.jobs.start_mock("pass-first")
    assert stopped is True


@pytest.mark.parametrize("int_handler, term_handler, exit_code, steps", [
    (ON_INT, IGNORE, 130, 1),   # stops on the first signal
    (IGNORE, IGNORE, -9, 3),    # needs the whole escalation
], ids=["obeys-sigint", "needs-sigkill"])
def test_shutdown_stops_a_running_job_and_waits_for_its_command(make, tmp_path, quick_margin, int_handler,
                                                                term_handler, exit_code, steps):
    popen, marker = ready_child(tmp_path, int_handler, term_handler)
    demo = make(popen, grace_s=0.3)
    demo.jobs.start_mock("pass-first")
    wait_for(marker)
    started = time.monotonic()
    stopped = demo.jobs.shutdown()
    assert time.monotonic() - started < 2 * 0.3 + 2 * 1.0
    process = demo.jobs.job.process
    assert not alive(process) and process.returncode == exit_code
    assert len(demo.jobs.job.cancel_steps) == steps
    assert stopped is True


def test_shutdown_waits_for_a_job_that_is_already_being_cancelled(make, tmp_path, quick_margin):
    """Codex's R1 reproduction: Cancel, then stop the server during the grace period."""
    popen, marker = ready_child(tmp_path, IGNORE, IGNORE)
    demo = make(popen, grace_s=0.3)
    demo.jobs.start_mock("pass-first")
    wait_for(marker)
    demo.jobs.cancel(demo.jobs.job.job_id)  # V1-D2 R2 (declared): a cancel names its job
    assert demo.jobs.snapshot()["state"] == "cancelling"
    stopped = demo.jobs.shutdown()
    process = demo.jobs.job.process
    assert not alive(process), "shutdown returned while the cancelling command was still running"
    assert process.returncode == -9
    assert demo.jobs.job.cancel_steps[0] == "SIGINT sent to the command"  # one SIGINT, not a second cancel
    assert sum("SIGINT" in step for step in demo.jobs.job.cancel_steps) == 1
    assert stopped is True


def test_shutdown_after_the_job_finished_sends_nothing(make, monkeypatch):
    demo = make(FakePopen(EXIT.format(code=0)))
    demo.jobs.start_mock("pass-first")
    demo.wait()
    sent = []
    monkeypatch.setattr(os, "kill", lambda *a: sent.append(a))
    stopped = demo.jobs.shutdown()
    assert sent == [] and stopped is True


def test_shutdown_kills_the_command_itself_if_the_escalation_was_lost(make, tmp_path, quick_margin, monkeypatch):
    popen, marker = ready_child(tmp_path, IGNORE, IGNORE)
    demo = make(popen, grace_s=0.2)
    monkeypatch.setattr(J.JobManager, "_escalate", lambda self, job: None)  # e.g. the daemon thread died
    demo.jobs.start_mock("pass-first")
    wait_for(marker)
    stopped = demo.jobs.shutdown()
    process = demo.jobs.job.process
    try:
        assert not alive(process), "shutdown returned while the command was still running"
        assert process.returncode == -9
        assert demo.jobs.job.cancel_steps[-1].startswith("SIGKILL sent at server exit")
        assert stopped is True
    finally:
        if alive(process):
            process.kill()
            process.wait()


def test_shutdown_reports_a_command_it_could_not_confirm_stopped(make, tmp_path, quick_margin, monkeypatch):
    popen, marker = ready_child(tmp_path, IGNORE, IGNORE)
    demo = make(popen, grace_s=0.2)
    monkeypatch.setattr(J.JobManager, "_escalate", lambda self, job: None)
    monkeypatch.setattr(J.JobManager, "_signal", lambda self, job, signum, note: None)  # signals never arrive
    demo.jobs.start_mock("pass-first")
    wait_for(marker)
    process = demo.jobs.job.process
    try:
        assert demo.jobs.shutdown() is False
        assert alive(process)
    finally:
        process.kill()
        process.wait()


# --- Review R3 follow-up M3L5-R3-N1: Cancel keeps the cancelled job's own tab ---------------------------


@pytest.mark.parametrize("mode, extra", [("mock", {"sequence": "pass-first"}), ("live", {"confirm": "yes"})])
def test_cancel_returns_to_the_cancelled_jobs_own_tab(make, mode, extra):
    """V1-D2 (declared): Cancel now returns to the cancelled job's own view (demo_v1 §8.2), still chosen from
    the job manager's record, never from the request's mode field."""
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    assert demo.post("/jobs", {**demo.form(mode), "mode": mode, **extra})[0] == 303
    time.sleep(0.3)
    status, headers, _ = demo.post("/cancel", {**cancel_fields(demo), "mode": "live" if mode == "mock" else "mock"})
    assert status == 303 and headers["Location"] == job_url(demo)  # not the request's field
    demo.wait()
    assert len(demo.popen.calls) == 1  # cancelling started nothing
    status, _, page = demo.get(headers["Location"])  # no run directory: the more basic warning, and its steps
    assert status == 200 and "The command ended without creating a run directory." in page
    assert "SIGINT sent to the command" in page


# --- Reviews M3L6-R1-N1 / M3L6-R2-N1: an exit-2 refusal is not evidence that nothing was reserved ---------

RACE = ("import sys; print('error: output path already exists, refusing to overwrite: runs/demo/x', "
        "file=sys.stderr); sys.exit(2)")


def test_a_live_refusal_with_a_retained_reservation_does_not_claim_none(make, tmp_path):
    """Codex's R2 race: the output directory appears after the pre-check and closing the reservation fails, so
    the CLI exits 2 with only the output-path message while a US$1 reservation stays open in the ledger."""
    from verilog_copilot.live_ledger import SpendLedger
    (tmp_path / "ledger").mkdir()
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        held.reserve(run_id="run-retained", session_id="demo-1", policy=L.SpendPolicy())
    demo = make(FakePopen(RACE), live_session="demo-1")
    demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    assert demo.wait()["exit_code"] == 2
    _, _, page = demo.get("/?mode=live")
    _, _, history = demo.get("/?mode=recorded")
    assert "output path already exists" in history  # the command's own message is shown (History plan: there)
    assert "View result" not in page  # the existing directory may belong to another command: never linked
    for shown in (page, history):
        assert "nothing was sent or reserved" not in shown and "reserved." not in shown
        assert "Exit 2 alone does not show whether a spend reservation was written" in shown
    assert "Exit 2 alone does not show whether a spend reservation was written" in page
    assert "check the ledger&#x27;s open reservations before retrying" in page
    assert re.search(r"<dt>Open reservations</dt><dd>1 \(held until reconciled", page)  # and the ledger shows it


def test_a_mock_refusal_names_no_ledger(make):
    demo = make(FakePopen("import sys; print('error: unknown sequence', file=sys.stderr); sys.exit(2)"))
    demo.post("/jobs", {**demo.form("mock"), "mode": "mock", "sequence": "pass-first"})
    assert demo.wait()["exit_code"] == 2
    _, _, page = demo.get("/?mode=mock")
    _, _, history = demo.get("/?mode=recorded")
    assert "The command refused the run (exit status 2)." in page and "unknown sequence" in history
    for shown in (page, history):
        assert "spend reservation" not in shown and "nothing was sent or reserved" not in shown
        assert "ledger" not in shown.replace("local spend ledger", "")


# --- Review M3L6-R3-N1: neither the status caption nor the status API calls exit 2 "before any request" -----


@pytest.mark.parametrize("mode, extra", [("live", {"confirm": "yes"}), ("mock", {"sequence": "pass-first"})])
def test_the_exit_2_status_label_makes_no_timing_claim(make, mode, extra):
    """An exit 2 can follow a provider response (artifact collision), so its label must not say when it stopped."""
    demo = make(FakePopen("import sys; print('error: artifact already exists: attempts/000/response.json', "
                          "file=sys.stderr); sys.exit(2)"), live_session="demo-1")
    demo.post("/jobs", {**demo.form(mode), "mode": mode, **extra})
    assert demo.wait()["exit_code"] == 2
    _, _, page = demo.get(job_url(demo))  # V1-D2 (declared): the caption is on the job view, not the workspace
    status = json.loads(demo.get("/api/status")[2])["job"]
    caption = re.search(r'<p id="job-status" data-active="false">(.*?)</p>', page, re.S).group(1)
    for text in (caption, json.dumps(status)):  # (the live form's own "reserved ... before any request" is true)
        assert "before any request" not in text and "nothing was sent" not in text
    assert status["exit_meaning"] == "refused or stopped; see its message"
    assert "exit status 2 (refused or stopped; see its message)" in page
    assert "artifact already exists" in demo.get("/?mode=recorded")[2]  # the message stays visible, in History


# --- Review M3L6-LIVE-R2-N1: a real sub-cent charge never displays as zero ----------------------------------


@pytest.mark.parametrize("micro, shown", [
    (None, "unavailable"), (0, "US$0.00"),                                   # true zero stays zero
    (3076, "US$0.003076"), (1, "US$0.000001"), (1500, "US$0.0015"),          # sub-cent: exact, never "0.00"
    (10_000, "US$0.01"), (100_000, "US$0.10"), (250_000, "US$0.25"),         # whole cents: two decimals
    (1_000_000, "US$1.00"), (5_000_000, "US$5.00"), (25_000_000, "US$25.00"),
    (4_996_924, "US$4.996924"), (24_996_924, "US$24.996924"),                # remainders are not rounded up
])
def test_usd_display_is_exact_below_a_cent_and_unchanged_for_whole_cents(micro, shown):
    assert V._usd(micro) == shown


def test_the_budget_panel_shows_a_real_sub_cent_charge(make, tmp_path):
    """The first real live run settled at 3076 µUSD; the page showed it as US$0.00 committed, US$5.00 left."""
    from verilog_copilot.live_ledger import SpendLedger
    (tmp_path / "ledger").mkdir()
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        entry = held.reserve(run_id="run-subcent", session_id="demo-1", policy=L.SpendPolicy())
        held.settle(entry.entry_id, 3076, "test: the recorded usage estimate")
    demo = make(live_session="demo-1")
    _, _, page = demo.get("/?mode=live")
    assert "<dt>Committed</dt><dd>US$0.003076 this session (demo-1), US$0.003076 in total</dd>" in page
    # V1-B (declared change): the remaining total is now measured against the current US$20 budget.
    assert "<dt>Remaining</dt><dd>US$4.996924 this session, US$19.996924 in total</dd>" in page
    assert "<dt>Reserved per run</dt><dd>US$1.00</dd>" in page  # whole-cent figures are unchanged


# --- UI redesign R1: rendering only (no route, job, ledger or security change) ------------------------------


@pytest.mark.parametrize("verdict, kind, label", [
    ("pass", "pass", "PASS"), ("fail", "fail", "FAIL"), ("unknown", "unknown", "UNKNOWN"),
    (None, "neutral", "NO VERDICT"), ("", "neutral", "NO VERDICT"), ("bogus", "neutral", "NO VERDICT"),
])
def test_each_verdict_keeps_its_own_text_label_and_icon(verdict, kind, label):
    badge = A.verdict_badge(verdict)
    assert badge.startswith(f'<span class="badge {kind}">') and f"</svg>{label}</span>" in badge
    assert A.ICONS[kind] in badge  # a distinct icon shape as well as the text: color is never the only cue


def test_the_workflow_explanation_claims_no_repair_and_its_legend_names_no_verdict(make):
    demo = make()
    _, _, page = demo.get("/?mode=mock")
    assert "How a run works" in page and "A candidate that passes first time is never repaired" in page
    for label in ("PASS", "FAIL", "UNKNOWN", "NO VERDICT"):
        assert f"<strong>{label}:</strong>" in page  # the legend explains every verdict ...
        assert f">{label}<" not in page.replace("</svg>", ">")  # ... without looking like a shown verdict
    assert "repair attempt recorded" not in page and "repair attempts recorded" not in page


def test_a_single_attempt_run_says_no_repair_was_recorded(live_run):
    demo, _ = live_run
    _, _, page = demo.get("/runs/run")
    assert "No repair request was made in this run." in page and "Repair 1" not in page
    assert "Recorded result:" in page and "Real Claude Messages API output" in page
    assert page.count('<article class="attempt"') == 1


def test_candidate_verilog_is_escaped_and_keeps_the_exact_text():
    # UI redesign R2: plain escaping replaced the R1 keyword highlighter (review M3L6-UI-R1-I1), so the R1
    # keyword/number-class assertions were replaced by the one-span-per-line assertion below
    import html as html_lib
    hostile = ('module <script>alert("x")</script>(input wire a); // </code></pre><img src=x onerror=alert(1)>\n'
               "  assign y = 4'b1010 + $random; /* <b>bold</b> */\nendmodule\n")
    out = A.verilog_html(hostile)
    assert "<script" not in out and "<img" not in out and "<b>" not in out and "</pre>" not in out
    assert set(re.findall(r"<(/?\w+)", out)) <= {"span", "/span"}
    assert set(re.findall(r'class="([^"]+)"', out)) == {"line"}
    assert html_lib.unescape(re.sub(r"<[^>]+>", "", out)) == hostile  # nothing added, dropped or reordered
    assert out.count('<span class="line">') == 3  # one per line; the final newline starts no extra line


def test_the_recorded_list_shows_source_and_inspected_verdict_without_starting_anything(live_run):
    demo, _ = live_run
    _, _, page = demo.get("/?mode=recorded")
    row = re.search(r'<li><a href="/runs/run"><span class="run-name">[^<]*</span></a><span class="run-meta">(.*?)</span></li>', page, re.S).group(1)
    assert "</svg>Live Claude<" in row and "</svg>UNKNOWN<" in row
    assert "Recorded evidence." in page and demo.popen.calls == []


def test_the_recorded_list_inspects_only_the_newest_runs(live_run, monkeypatch):
    demo, _ = live_run
    monkeypatch.setattr(A, "MAX_RECORDED_INSPECTED", 0)
    monkeypatch.setattr(V, "load_view", lambda *a: pytest.fail("the list must not inspect beyond the limit"))
    _, _, page = demo.get("/?mode=recorded")
    assert '<a href="/runs/run"><span class="run-name">Saved run</span></a>' in page and "open to inspect" in page


def test_an_empty_recorded_list_explains_itself_and_links_to_the_offline_mock(make):
    demo = make()
    _, _, page = demo.get("/?mode=recorded")
    assert "No stored runs yet" in page and '<a href="/?mode=mock">offline mock run</a>' in page


def test_the_mock_form_offers_every_reviewed_sequence_once(make):
    from verilog_copilot.benchmarks import repair_sequences
    demo = make()
    _, _, page = demo.get("/?mode=mock")
    # UI redesign R2: one native select (grouped options) replaced the R1 radio cards
    options = re.findall(r'<option value="([^"]+)"( selected)?>', page)
    assert sorted(v for v, _ in options) == sorted(repair_sequences.sequence_ids())
    assert [v for v, selected in options if selected] == ["syntax-error-then-correct"]


@pytest.mark.parametrize("mode, label", [("describe", "Generation only."), ("mock", "Offline evidence."),
                                         ("recorded", "Recorded evidence.")])  # V1-D2: Describe replaces live
def test_every_mode_labels_its_evidence_and_has_no_inline_style_or_script(make, mode, label):
    demo = make(live_session="demo-1")
    _, _, page = demo.get(f"/?mode={mode}")
    assert label in page and f'<a href="/?mode={mode}" aria-current=page>' in page
    assert "<script>" not in page and " style=" not in page and not re.search(r"\son[a-z]+=", page)


def _attempt(index, outcome, verdict=None):
    return V.AttemptView(index, outcome, None, verdict, None, (), None, (), None, None, None, None)


@pytest.mark.parametrize("attempts, says, never", [
    # a repair attempt prepared but stopped before its call (deadline, prompt budget) is not a repair
    ((_attempt(0, "completed", "fail"), _attempt(1, "not_invoked")),
     ["No repair request was made in this run.", "1 further repair attempt was prepared but not sent"],
     ["repair request was made after", "repair requests were made"]),
    # a repair whose provider call failed was made, but nothing about it was verified
    ((_attempt(0, "completed", "fail"), _attempt(1, "provider_failure", "unknown")),
     ["1 repair request was made after the initial generation"], ["No repair request", "verified."]),
    ((_attempt(0, "completed", "fail"), _attempt(1, "completed", "fail"), _attempt(2, "completed", "pass")),
     ["2 repair requests were made after the initial generation"], ["No repair request", "prepared but not sent"]),
])
def test_the_repair_line_counts_only_repair_requests_that_were_made(attempts, says, never):
    view = V.RunView("r", "live", True, (), task_id="adder4", verdict=attempts[-1].verdict, attempts=attempts)
    body = A.run_body(view, "r")
    line = re.search(r'<p class="small">(.*?)</p>', body, re.S).group(1)
    for text in says:
        assert text in line, line
    for text in never:
        assert text not in line, line


# --- UI redesign R2 (review M3L6-UI-R1): bounded code rendering, task-first page, focus order -------------------

def _long_comment_candidate():
    """A valid candidate whose long leading block comment closes only after the 64 KiB display limit."""
    body = "module adder4(input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\n" \
           "  assign sum = a + b;\nendmodule\n"
    return ("/*" + "/*x" * 22000 + "*/\n" + body).encode()


@pytest.mark.parametrize("text", [
    _long_comment_candidate()[:V.MAX_SHOWN_CANDIDATE_BYTES].decode(),  # the truncated preview: no closing */
    '"' + '\\"' * 21000,                                               # an unterminated string full of escapes
    "/*" * 32000 + "\n" + "//" * 32000,                                 # many unclosed comment openers
    ("assign y = 4'b" + "1" * 200 + ";\n") * 300,                       # many long lines
])
def test_code_rendering_stays_fast_and_exact_on_long_or_malformed_previews(text):
    import html as html_lib
    start = time.perf_counter()
    out = A.verilog_html(text)
    elapsed = time.perf_counter() - start
    assert elapsed < 0.5, elapsed  # the R1 highlighter took about 4.4 s on the first case (review R1, I1)
    assert html_lib.unescape(re.sub(r"<[^>]+>", "", out)) == text
    assert set(re.findall(r"<(/?\w+)", out)) <= {"span", "/span"}


def test_a_truncated_long_comment_preview_renders_quickly_on_the_result_page():
    full = _long_comment_candidate()
    assert len(full) > V.MAX_SHOWN_CANDIDATE_BYTES and full.rstrip().endswith(b"endmodule")
    shown = full[:V.MAX_SHOWN_CANDIDATE_BYTES].decode()
    attempt = V.AttemptView(0, "completed", None, "pass", None, (), None, (), "ab" * 32, shown,
                            f"showing the first {V.MAX_SHOWN_CANDIDATE_BYTES} of {len(full)} bytes", None)
    view = V.RunView("r", "live", True, (), task_id="adder4", verdict="pass", attempts=(attempt,))
    start = time.perf_counter()
    body = A.run_body(view, "r")
    assert time.perf_counter() - start < 0.5
    assert "/*x/*x" in body and "showing the first 65536 of" in body
    assert body.count('href="/download/r/candidate-0"') == 2  # the latest candidate and its attempt card


def test_the_latest_candidate_is_shown_first_with_its_own_verdict(live_run):
    demo, _ = live_run
    _, _, page = demo.get("/runs/run")
    latest = page.index('id="latest-h"')
    assert latest < page.index("All attempts, stages and feedback (1)") < page.index('<article class="attempt"')
    assert "Latest candidate: attempt 0 (Initial generation)" in page and "model_generated" in page


def test_the_idle_page_puts_the_primary_action_first_and_folds_the_explanations(make):
    """V1-D2 (declared): Describe is the default page; its form comes first, then the folded settings, the
    folded verified example and the help."""
    demo = make(live_session="demo-1")
    _, _, page = demo.get("/")
    assert 'id="job-status"' not in page  # idle: no empty job panel
    order = [page.index(marker) for marker in ('class="modes"', 'name="label"', 'name="description"',
                                               "Advanced options (optional)", 'name="confirm"', "Generate</button>",
                                               "Settings, budget and what is stored",
                                               "Try the verified adder example", "Run the verified example",
                                               "How a run works and how to read a result")]
    assert order == sorted(order)
    for summary in ("Advanced options (optional)", "Settings, budget and what is stored",
                    "Try the verified adder example", "Task description, ports and constraints",
                    "How a run works and how to read a result"):
        folded = rf'<details class="[a-z -]+"( id="[a-z-]+")?>\n?<summary>{re.escape(summary)}</summary>'
        assert re.search(folded, page), summary  # collapsed
    assert "Remaining budget: " in page or "Budget: no spend recorded yet." in page
    assert "a circuit you describe on the Describe tab is generated only, never verified" in page


def test_a_running_job_and_its_cancel_come_before_the_disabled_form(make):
    """V1-D2 (declared): Cancel moved to the job view; the workspace's running-job link comes first."""
    demo = make(FakePopen(SLEEP))
    assert demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})[0] == 303
    _, _, page = demo.get("/?mode=mock")
    assert page.index("View progress") < page.index('name="sequence"') < page.index("Start offline mock run")
    assert '<select id="sequence" name="sequence" disabled>' in page and "Start offline mock run</button>" in page
    assert "Cancel job" not in page and "Cancel job" in demo.get(job_url(demo))[2]
    css = re.sub(r"/\*.*?\*/", "", (A.STATIC_DIR / "app.css").read_text(), flags=re.S)  # rules, not comments
    assert "#job-status" not in css and not re.search(r"(^|[;{\s])order\s*:", css)  # visual order is DOM order


# --- L7 slice C1c -> C2b: the interim guard is replaced by the custom display (custom_spec v1 §7, §8.4) ----
# C2b replaced the two interim C1c tests here (declared): a complete custom run is now shown with its §7
# headline (tested row by row in the C2b section below), and registry runs are still shown as before.

from test_live_service import COUNTER, TWO_FENCES, pre_send_error, run_custom  # noqa: E402
from test_live_verify import CORRECT as CORRECT_ADDER  # noqa: E402


def test_registry_live_runs_are_still_shown(live_run):
    demo, _ = live_run
    view = V.load_view(demo.runs, "run")
    assert view.complete and view.verdict == "unknown" and view.custom is None


# --- L7 slice C2a: the "Describe a circuit" input path (custom_spec v1 §8.1-§8.3, §9.9) -----------------
# Fake child only (FakePopen): nothing here reaches the CLI, the provider or the network. The display of a
# finished custom run is C2b; until then the C1c interim guard above still applies.

from verilog_copilot import custom_spec as CS  # noqa: E402
from test_live_service import VECTOR_SPEC  # noqa: E402

VECTOR_FORM = {"description": VECTOR_SPEC.description, "top_module": "counter4",
               "ports": "input clk\ninput rst\ninput en\noutput [3:0] q", "clock": "clk", "reset": "rst"}
SECRET = "sk-ant-" + "A1b2C3d4E5f6G7h8"  # credential-shaped, never a real key
FORM_PROBLEMS = "The form has problems, so nothing was started."


DESCRIBE_LABEL = "Counter"
DESCRIBE_SPEC = CS.from_describe_form({"label": DESCRIBE_LABEL, **VECTOR_FORM})  # a declared version "2" spec


def custom_fields(demo, **changes):
    """V1-D2 (declared): the Describe form (``mode=describe``, a name, and the same five vector fields under
    Advanced) replaces the version "1" five-field custom form, which the page no longer accepts (demo_v1
    §8.3). The C2a checks below therefore run against the Describe form."""
    fields = {**demo.form("describe"), "mode": "describe", "confirm": "yes", "label": DESCRIBE_LABEL,
              **VECTOR_FORM, **changes}
    return {k: v for k, v in fields.items() if v is not None}


def nothing_started(demo, tmp_path):
    work = tmp_path / "work"
    return (demo.popen.calls == [] and demo.jobs.snapshot() is None and list(demo.runs.iterdir()) == []
            and (not work.exists() or list(work.iterdir()) == []) and not (tmp_path / "ledger").exists())


def shown_value(page, field):
    """The value a re-rendered field holds (an input's value, or a textarea's text after its leading newline)."""
    found = re.search(rf'<input id="cs-{field}"[^>]*value="([^"]*)"', page) or \
        re.search(rf'<textarea id="cs-{field}"[^>]*>\n(.*?)</textarea>', page, re.S)
    return found.group(1)


def field_error(page, field):
    found = re.search(rf'<ul class="field-error" id="cs-{field}-err">(.*?)</ul>', page, re.S)
    return re.sub(r"<[^>]+>", "", found.group(1)) if found else ""


def test_the_vector_form_is_the_contract_vector():
    assert CS.from_form(VECTOR_FORM) == VECTOR_SPEC


@pytest.mark.parametrize("kw, env_key, reason", [
    ({}, True, "--live-session"),
    ({"live_session": "demo-1"}, False, "ANTHROPIC_API_KEY is not set"),
    ({"live_session": "demo-1", "sdk": False}, True, "SDK"),
])
def test_the_custom_form_is_offered_only_when_live_runs_are(make, monkeypatch, tmp_path, kw, env_key, reason):
    if not env_key:
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    demo = make(**kw)
    _, _, page = demo.get("/?mode=custom")  # V1-D2 (declared): Describe, with the paid-runs wording
    assert "Paid runs are unavailable" in page and reason in page and 'name="description"' not in page
    fields = {**demo.form("mock"), "mode": "describe", "confirm": "yes", "label": DESCRIBE_LABEL,
              **VECTOR_FORM}  # no Describe form is rendered
    status, headers, _ = demo.post("/jobs", fields)
    assert status == 303 and headers["Location"] == "/?mode=describe&notice=unavailable"
    assert nothing_started(demo, tmp_path)


def test_the_custom_form_has_labelled_fields_and_the_paid_confirmation(make):
    demo = make(live_session="demo-1")
    _, _, page = demo.get("/?mode=custom")
    # V1-D2 (declared): the Describe fields, its consent text and button; only Name and Description required
    for name in CS.DESCRIBE_FORM_FIELDS:
        assert re.search(rf'<label class="field" for="cs-{name}">', page) and f'id="cs-{name}-help"' in page, name
        assert (re.search(rf'<(input|textarea) id="cs-{name}"[^>]* required', page) is not None) == (
            name in ("label", "description")), name
    assert A.esc(A.CUSTOM_CONFIRM) in page and "Do not include secrets." in A.CUSTOM_CONFIRM
    # V1-E (declared): the box now also carries autocomplete="off" (see test_demo_v1_pages)
    assert 'name="confirm" value="yes" autocomplete="off" required' in page and "Generate</button>" in page
    assert "never compiled, simulated or" in page and "Generate Verilog from a description" in page
    assert 'aria-current=page><svg' in page and "Describe a circuit" in page
    for mode in ("mock", "recorded"):  # the fixed-task tabs keep their own heading (live is now Describe)
        assert "<h1>Generate and verify Verilog</h1>" in demo.get(f"/?mode={mode}")[2]


def test_a_valid_custom_form_starts_the_reviewed_live_generate_command(make, tmp_path):
    demo = make(live_session="demo-1")
    status, headers, _ = demo.post("/jobs", custom_fields(demo))
    assert status == 303 and headers["Location"] == job_url(demo)
    argv, kw = demo.popen.calls[0]
    assert argv[0] == sys.executable and argv[1:4] == ["-m", "verilog_copilot", "live-generate"]
    assert "live-verify" not in argv and argv[-1] == "--allow-paid-call" and argv.count("--allow-paid-call") == 1
    assert argv[argv.index("--session") + 1] == "demo-1"
    assert argv[argv.index("--ledger-dir") + 1] == str(tmp_path / "ledger")
    assert kw["env"]["ANTHROPIC_API_KEY"] == KEY and kw["cwd"] == str(REPO)
    spec_path, config_path = Path(argv[argv.index("--spec") + 1]), Path(argv[argv.index("--config") + 1])
    # V1-D2 (declared): the page now writes the version "2" record of the Describe form
    assert spec_path.read_bytes() == DESCRIBE_SPEC.canonical_bytes()  # canonical bytes (§4.1)
    assert CS.from_record_json(spec_path.read_bytes()) == DESCRIBE_SPEC  # what the CLI will accept
    config = L.load_live_config(json.loads(config_path.read_text()))
    assert config.mode is L.LiveMode.GENERATE_ONLY and config.task_id == DESCRIBE_SPEC.task_id()
    assert config.execution_profile_id is None
    assert demo.jobs.job.kind == "custom" and demo.jobs.job.run_name.startswith("custom-")
    assert config.output_dir == demo.runs.resolve() / demo.jobs.job.run_name and not config.output_dir.exists()
    assert (config.profile, config.limits, config.spend) == (L.LiveModelProfile(), L.PROPOSED_LIVE_LIMITS,
                                                             L.SpendPolicy())
    for path in (spec_path, config_path):
        assert path.stat().st_mode & 0o077 == 0 and KEY not in path.read_text()


def test_different_descriptions_reach_different_spec_files(make):
    demo = make(live_session="demo-1")
    seen = []
    for description in ("A 4-bit up counter.", "A 4-bit down counter."):
        demo.post("/jobs", custom_fields(demo, description=description))
        demo.wait()
        argv = demo.popen.calls[-1][0]
        seen.append(CS.from_record_json(Path(argv[argv.index("--spec") + 1]).read_bytes()))
    assert [s.description for s in seen] == ["A 4-bit up counter.", "A 4-bit down counter."]
    assert seen[0].task_id() != seen[1].task_id()


def test_the_largest_legal_form_fits_the_jobs_limit_and_starts(make):
    name = lambda prefix: prefix.ljust(64, "x")  # noqa: E731
    lines = [f"\t\toutput signed [63:0] {name(f'o{i:02d}')}" for i in range(30)]
    lines += [f"input {name('clk')}", f"input {name('rst')}"]
    ports = "\n".join(lines)
    ports = ports + "\t" * (CS.MAX_PORT_TEXT_BYTES - len(ports))  # trailing tabs: legal, and 3 bytes encoded
    assert len(ports) == CS.MAX_PORT_TEXT_BYTES
    demo = make(live_session="demo-1")
    fields = custom_fields(demo, description="\U0001F600" * 1000, top_module=name("top"), ports=ports,
                           clock=name("clk"), reset=name("rst"))
    body = urllib.parse.urlencode(fields)
    assert A.MAX_BODY_BYTES < len(body) <= A.MAX_JOBS_BODY_BYTES
    status, headers, _ = demo.request("POST", "/jobs", body)
    assert status == 303 and headers["Location"] == job_url(demo)
    argv = demo.popen.calls[0][0]
    assert CS.from_record_json(Path(argv[argv.index("--spec") + 1]).read_bytes()) == CS.from_describe_form(
        {k: fields[k] for k in CS.DESCRIBE_FORM_FIELDS})


@pytest.mark.parametrize("change, field, message", [
    ({"description": ""}, "description", "description is empty"),
    ({"description": "   \r\n  "}, "description", "description is empty"),
    ({"description": "x" * 2001}, "description", "longer than 2000"),
    ({"description": "\U0001F600" * 1001}, "description", "longer than 4000"),
    ({"description": "A counter.\nBEGIN USER DESCRIPTION"}, "description", "reserved marker"),
    ({"top_module": "module"}, "top_module", "reserved Verilog-2005 word"),
    ({"top_module": "custom_counter"}, "top_module", "cannot start with custom_"),
    ({"top_module": "4bit"}, "top_module", "must be a Verilog identifier"),
    ({"ports": "inout x\noutput q"}, "ports", "ports line 1 does not match"),
    ({"ports": "input [0:0] a\noutput q"}, "ports", "ports line 1 does not match"),
    ({"ports": "input [64:0] a\noutput q"}, "ports", "ports line 1 does not match"),
    ({"ports": "input clk\ninput rst\ninput en"}, "ports", "declare at least one output"),
    ({"ports": "\n".join(f"output o{i}" for i in range(33))}, "ports", "between 1 and 32 ports"),
    ({"ports": "input a\ninput a\noutput q"}, "ports", "port names must be unique"),
    ({"ports": "input café\noutput q"}, "ports", "ASCII characters only"),
    ({"ports": "input a\n" + "x" * 4096}, "ports", "longer than 4096 bytes"),
    ({"clock": "missing"}, "clock", "clock must name a declared 1-bit unsigned input"),
    ({"clock": "q"}, "clock", "clock must name a declared 1-bit unsigned input"),
    ({"ports": "input [1:0] clk\ninput rst\noutput q"}, "clock", "1-bit unsigned input"),
    ({"ports": "input signed clk\ninput rst\noutput q"}, "clock", "1-bit unsigned input"),
    ({"reset": "clk"}, "reset", "different port from clock"),
    ({"confirm": None}, "confirm", "Tick this box to confirm the paid run."),
])
def test_a_field_error_re_renders_the_form_and_starts_nothing(make, tmp_path, change, field, message):
    demo = make(live_session="demo-1")
    fields = custom_fields(demo, **change)
    status, headers, page = demo.post("/jobs", fields)
    assert status == 422 and "Location" not in headers and headers["Content-Security-Policy"] == A.CSP
    assert FORM_PROBLEMS in page and message in field_error(page, field), field_error(page, field)
    assert f'id="cs-{field}"' not in page or re.search(rf'id="cs-{field}"[^>]*aria-invalid="true"', page) or \
        field == "confirm"
    fresh = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
    assert fresh != fields["nonce"] and f'name="token" value="{demo.app.token}"' in page
    assert nothing_started(demo, tmp_path)
    if field != "top_module":  # an unrelated, display-safe value is shown again
        assert 'value="counter4"' in page
    # the fresh nonce works; the consumed one is a duplicate
    assert demo.post("/jobs", custom_fields(demo, nonce=fields["nonce"]) | {"nonce": fields["nonce"]})[1][
        "Location"] == "/?notice=duplicate"
    assert demo.post("/jobs", {**fields, **custom_fields(demo), "nonce": fresh})[0] == 303
    assert len(demo.popen.calls) == 1


def test_a_hostile_display_safe_value_is_shown_again_escaped(make, tmp_path):
    demo = make(live_session="demo-1")
    hostile = "A counter </textarea><script>alert('x')</script> & \"quotes\" <b>bold</b>"
    status, _, page = demo.post("/jobs", custom_fields(demo, description=hostile, top_module="module"))
    assert status == 422 and "<script>alert" not in page and "</textarea><script>" not in page
    assert "&lt;/textarea&gt;&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt; &amp; &quot;quotes&quot;" in page
    assert nothing_started(demo, tmp_path)


@pytest.mark.parametrize("field", CS.FORM_FIELDS)
def test_credential_like_text_is_cleared_and_never_reflected(make, tmp_path, capfd, field):
    demo = make(live_session="demo-1")
    value = {"description": f"A counter. My key is {SECRET}.", "ports": f"input clk\noutput {SECRET}"}.get(
        field, SECRET)
    status, headers, page = demo.post("/jobs", custom_fields(demo, **{field: value}))
    assert status == 422
    assert field_error(page, field) == ("This field looks like it contains a credential; it was cleared. "
                                        "Remove it and try again.")
    assert SECRET not in page and SECRET not in json.dumps(headers)
    assert shown_value(page, field) == ""  # cleared
    out, err = capfd.readouterr()
    assert SECRET not in out and SECRET not in err and "POST /jobs -> 422" in err
    assert nothing_started(demo, tmp_path)


@pytest.mark.parametrize("field, value", [
    ("description", "A counter\x07 that beeps."), ("description", "A counter\x85 with a C1 control."),
    ("description", "A counter\x7f with DEL."), ("top_module", "counter\x1b"), ("ports", "input clk\x00\noutput q"),
    ("clock", "clk\t"), ("reset", "rst\n"),
])
def test_control_characters_clear_the_field(make, tmp_path, field, value):
    demo = make(live_session="demo-1")
    status, _, page = demo.post("/jobs", custom_fields(demo, **{field: value}))
    assert status == 422 and "it was cleared" in field_error(page, field)
    assert shown_value(page, field) == "" and nothing_started(demo, tmp_path)
    assert value.strip("\t\n") not in page or field in ("clock", "reset")  # clk/rst are also declared ports


MARK = "zzMARKzz"


def _body(demo, extra=""):
    return urllib.parse.urlencode(custom_fields(demo, description=f"A counter {MARK}.")) + extra


@pytest.mark.parametrize("make_body, headers, status, needle", [
    (lambda d: _body(d, "&description=again"), {}, 400, "appear once"),
    (lambda d: _body(d).replace("counter+zzMARKzz", "counter+%FF" + MARK), {}, 400, "could not be read"),
    (lambda d: _body(d).replace("counter+zzMARKzz", "counter+%E2%82" + MARK), {}, 400, "could not be read"),
    (lambda d: _body(d, "&extra=" + MARK), {}, 400, "could not be read"),
    (lambda d: _body(d, "&sequence=x&" + "&".join(f"f{i}=1" for i in range(3))), {}, 400, "could not be read"),
    (lambda d: _body(d).replace("counter+zzMARKzz", "counter+é" + MARK), {}, 400, "could not be read"),
    (lambda d: _body(d) + "&x", {}, 400, "could not be read"),
    (lambda d: _body(d), {"Content-Length": str(32 * 1024 + 1)}, 413, "too large"),
    (lambda d: _body(d), {"Content-Length": "-1"}, 413, "too large"),
    (lambda d: _body(d), {"Content-Length": "many"}, 411, "Content-Length is required"),
], ids=["duplicate", "invalid-utf8", "truncated-utf8", "unknown-field", "too-many-fields", "raw-non-ascii",
        "malformed", "over-32k", "negative-length", "bad-length"])
def test_transport_errors_are_generic_and_reflect_nothing(make, tmp_path, make_body, headers, status, needle):
    demo = make(live_session="demo-1")
    body = make_body(demo)
    if "Content-Length" in headers:
        conn = http.client.HTTPConnection("127.0.0.1", demo.app.port, timeout=10)
        conn.putrequest("POST", "/jobs", skip_accept_encoding=True)
        for k, v in {"Host": demo.host, "Origin": f"http://{demo.host}",
                     "Content-Type": "application/x-www-form-urlencoded", **headers}.items():
            conn.putheader(k, v)
        conn.endheaders()
        resp = conn.getresponse()
        got, page = resp.status, resp.read().decode()
        conn.close()
    else:
        raw = body.encode("utf-8")
        conn = http.client.HTTPConnection("127.0.0.1", demo.app.port, timeout=10)
        conn.request("POST", "/jobs", body=raw, headers={"Host": demo.host, "Origin": f"http://{demo.host}",
                                                         "Content-Type": "application/x-www-form-urlencoded"})
        resp = conn.getresponse()
        got, page = resp.status, resp.read().decode()
        conn.close()
    assert got == status and needle in page and MARK not in page and "counter" not in page
    assert nothing_started(demo, tmp_path)


def test_only_a_custom_form_may_exceed_the_old_limit(make, tmp_path):
    demo = make(live_session="demo-1")
    big = "x" * 5000
    for fields in ({**demo.form("live"), "mode": "live", "confirm": "yes", "sequence": big},
                   {**demo.form("mock"), "mode": "mock", "sequence": big}):
        assert demo.post("/jobs", fields)[0] == 413
    form = demo.form("custom")
    assert demo.post("/cancel", {**form, "mode": "custom", "description": big})[0] == 413  # /cancel keeps 4 KiB
    assert nothing_started(demo, tmp_path)


def test_a_custom_form_cannot_start_a_second_job(make, tmp_path):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", {**demo.form("mock"), "mode": "mock", "sequence": "pass-first"})
    _, _, page = demo.get("/?mode=custom")
    assert re.search(r'<textarea id="cs-description"[^>]* disabled', page) and "A job is running" in page
    status, headers, _ = demo.post("/jobs", custom_fields(demo))
    assert headers["Location"] == "/?mode=describe&notice=busy" and len(demo.popen.calls) == 1


def test_get_and_refresh_of_the_custom_tab_start_nothing(make, tmp_path):
    demo = make(live_session="demo-1")
    for _ in range(3):
        assert demo.get("/?mode=custom")[0] == 200
    assert nothing_started(demo, tmp_path)
    fields = custom_fields(demo)
    assert demo.post("/jobs", fields)[0] == 303
    demo.wait()
    assert demo.post("/jobs", fields)[1]["Location"] == "/?notice=duplicate"  # a resubmitted form
    assert len(demo.popen.calls) == 1


@pytest.mark.parametrize("code, meaning", [
    (3, "generated, not verified, or no usable reply"), (1, "output rejected before any verification"),
    (0, "impossible for a custom run; shown as an inconsistency"), (130, "interrupted by SIGINT"),
])
def test_a_finished_custom_job_uses_the_custom_exit_meanings(make, code, meaning):
    demo = make(FakePopen(EXIT.format(code=code)), live_session="demo-1")
    demo.post("/jobs", custom_fields(demo))
    snap = demo.wait()
    assert (snap["kind"], snap["exit_code"], snap["exit_meaning"]) == ("custom", code, meaning)
    _, _, page = demo.get(job_url(demo))  # V1-D2 (declared): the caption is on the job view
    assert "Custom · Live Claude command finished" in page and meaning in page and "verified pass" not in page


def test_a_refused_custom_job_names_the_ledger(make):
    demo = make(FakePopen(REFUSED), live_session="demo-1")
    demo.post("/jobs", custom_fields(demo))
    assert demo.wait()["exit_code"] == 2
    _, _, page = demo.get("/?mode=custom")
    assert "refused the run (exit status 2)" in page and "check the ledger" in page


def test_cancelling_a_custom_job_stays_on_its_tab_and_keeps_the_reservation_note(make):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", custom_fields(demo))
    _, _, page = demo.get(job_url(demo))  # V1-D2 (declared): progress and Cancel are on the job view
    assert "Custom · Live Claude" in page and "leaves its spend reservation open" in page
    time.sleep(0.3)  # as the mock cancel test: the fake child has installed its handler
    status, headers, _ = demo.post("/cancel", cancel_fields(demo))
    assert status == 303 and headers["Location"] == job_url(demo)
    assert demo.wait()["exit_code"] == 130


def test_the_key_never_appears_on_the_custom_pages(make):
    demo = make(FakePopen(PRINT_KEY), live_session="demo-1")
    assert KEY not in demo.get("/?mode=custom")[2]
    assert KEY not in demo.post("/jobs", custom_fields(demo, top_module="module"))[2]
    demo.post("/jobs", custom_fields(demo))
    demo.wait()
    for path in ("/?mode=custom", "/api/status", job_url(demo)):  # V1-D2: the job view too
        assert KEY not in demo.get(path)[2], path


def test_start_custom_refuses_without_a_validated_spec_or_live_conditions(tmp_path, monkeypatch):
    popen = FakePopen()
    manager = J.JobManager(tmp_path / "runs", tmp_path / "work", repo_root=REPO, ledger_dir=tmp_path / "ledger",
                           live_session="demo-1", popen=popen, sdk_available=lambda: True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    with pytest.raises(J.JobError, match="validated specification"):
        manager.start_custom(VECTOR_SPEC.to_record())
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(J.JobError, match="unavailable"):
        manager.start_custom(VECTOR_SPEC)
    assert popen.calls == [] and not (tmp_path / "work").exists()


@pytest.mark.parametrize("change, status", [
    ({"headers": {"Origin": "http://evil.example"}}, 403),
    ({"headers": {"Origin": "null"}}, 403),
    ({"headers": {"Sec-Fetch-Site": "cross-site"}}, 403),
    ({"headers": {"Sec-Fetch-Site": "same-site"}}, 403),
    ({"headers": {"Content-Type": "multipart/form-data; boundary=x"}}, 415),
    ({"headers": {"Content-Type": "application/json"}}, 415),
    ({"headers": {"Host": "evil.example:80"}}, 421),
    ({"token": ""}, 403),
    ({"token": "wrong"}, 403),
    ({"nonce": "used-or-forged"}, 303),
], ids=["origin", "null-origin", "cross-site", "same-site", "multipart", "json", "host", "no-token", "bad-token",
        "nonce"])
def test_the_existing_protections_cover_custom_posts_and_reflect_nothing(make, tmp_path, capfd, change, status):
    """§9.9: every existing request protection applies to a full custom form, and a refused
    request never echoes its text (§8.3) in the body, the headers or the server's output."""
    demo = make(live_session="demo-1")
    fields = custom_fields(demo, description=f"A counter {MARK}.", top_module="counter4")
    fields["ports"] = f"input clk\ninput rst\ninput en\noutput [3:0] q\n# {SECRET}"
    fields.update({k: v for k, v in change.items() if k != "headers"})
    got, headers, page = demo.post("/jobs", fields, headers=change.get("headers"))
    assert got == status
    if status == 303:
        assert headers["Location"] == "/?notice=duplicate"
    for value in (MARK, SECRET):
        assert value not in page and value not in json.dumps(headers)
    out, err = capfd.readouterr()
    assert MARK not in out + err and SECRET not in out + err
    assert nothing_started(demo, tmp_path)


# --- C2a correction R2: review M3L7-C2A-R1-I1 (malformed percent escapes) and I2 (description maxlength) -----

def _raw_post(demo, body: str):
    conn = http.client.HTTPConnection("127.0.0.1", demo.app.port, timeout=10)
    conn.request("POST", "/jobs", body=body.encode("ascii"), headers={
        "Host": demo.host, "Origin": f"http://{demo.host}", "Content-Type": "application/x-www-form-urlencoded"})
    resp = conn.getresponse()
    result = resp.status, dict(resp.getheaders()), resp.read().decode()
    conn.close()
    return result


@pytest.mark.parametrize("escape", ["%", "%2", "%GG", "%G1", "%1G", "%g0"])
@pytest.mark.parametrize("where", ["description", "ports", "end", "name"])
def test_a_malformed_percent_escape_is_a_generic_transport_error(make, tmp_path, capfd, escape, where):
    demo = make(live_session="demo-1")
    fields = custom_fields(demo, description=f"Read {MARK}.")
    body = urllib.parse.urlencode(fields)
    if where == "description":
        body = body.replace(f"Read+{MARK}", f"Read{escape}{MARK}")
    elif where == "ports":
        body = body.replace("input+clk", f"input+clk{escape}")
    elif where == "end":
        assert body.endswith("&reset=rst")  # urlencode keeps the field order: reset is last
        body += escape
    else:
        body = body.replace("top_module=", f"top{escape}_module=")
    assert escape in body
    status, headers, page = _raw_post(demo, body)
    assert status == 400 and "The form could not be read." in page
    assert MARK not in page and "Read" not in page and "Location" not in headers
    out, err = capfd.readouterr()
    assert MARK not in out + err
    assert nothing_started(demo, tmp_path)
    # the nonce was not consumed: the same form, correctly encoded, still starts exactly one job
    assert demo.post("/jobs", fields)[1]["Location"] == job_url(demo)
    assert len(demo.popen.calls) == 1


@pytest.mark.parametrize("description, stored", [
    ("Read %GG literally.", "Read %GG literally."),  # encoded as %25GG: a literal percent in the text
    ("100% of the time; %2 and %1G too.", "100% of the time; %2 and %1G too."),
    ("Café 中文 \U0001F600 counter.", "Café 中文 \U0001F600 counter."),  # multi-byte escapes
])
def test_correctly_encoded_percent_and_utf8_text_still_starts(make, description, stored):
    demo = make(live_session="demo-1")
    fields = custom_fields(demo, description=description)
    body = urllib.parse.urlencode(fields)
    assert "%25" in body or "%C3%A9" in body
    status, headers, _ = _raw_post(demo, body)
    assert status == 303 and headers["Location"] == job_url(demo)
    argv = demo.popen.calls[0][0]
    assert CS.from_record_json(Path(argv[argv.index("--spec") + 1]).read_bytes()).description == stored


MIXED_LEGAL = "a" * 1334 + "\U0001F600" * 666  # 2,000 code points, 3,998 UTF-8 bytes, 2,666 UTF-16 units


def utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def test_the_description_control_admits_every_legal_description(make):
    assert (len(MIXED_LEGAL), len(MIXED_LEGAL.encode()), utf16_units(MIXED_LEGAL)) == (2000, 3998, 2666)
    CS.from_form({**VECTOR_FORM, "description": MIXED_LEGAL})  # legal for the server
    demo = make(live_session="demo-1")
    _, _, page = demo.get("/?mode=custom")
    limit = int(re.search(r'<textarea id="cs-description"[^>]*maxlength="(\d+)"', page).group(1))
    # every legal description is at most 2,000 code points of at most 2 UTF-16 units each
    assert limit >= 2 * CS.MAX_DESCRIPTION_CHARS >= utf16_units(MIXED_LEGAL)
    assert limit >= utf16_units("\U0001F600" * CS.MAX_DESCRIPTION_CHARS)
    for name in ("top_module", "clock", "reset"):  # ASCII fields keep their exact limits
        assert f'id="cs-{name}" name="{name}" maxlength="{CS.MAX_IDENTIFIER_CHARS}"' in page
    assert f'id="cs-ports" name="ports" maxlength="{CS.MAX_PORT_TEXT_BYTES}"' in page


def test_a_mixed_unicode_boundary_description_round_trips_and_one_more_is_refused(make, tmp_path):
    demo = make(live_session="demo-1")
    status, headers, _ = demo.post("/jobs", custom_fields(demo, description=MIXED_LEGAL))
    assert status == 303 and headers["Location"] == job_url(demo)
    argv = demo.popen.calls[0][0]
    assert CS.from_record_json(Path(argv[argv.index("--spec") + 1]).read_bytes()).description == MIXED_LEGAL
    demo.wait()
    for over, message in ((MIXED_LEGAL + "a", "longer than 2000"),
                          ("a" * 1332 + "\U0001F600" * 668, "longer than 4000")):  # 2000 cp but 4004 bytes
        status, _, page = demo.post("/jobs", custom_fields(demo, description=over))
        assert status == 422 and message in field_error(page, "description")
    assert len(demo.popen.calls) == 1


# --- L7 slice C2b: the custom result display (custom_spec v1 §7, §8.4, §9.6; C2a review R2 §5) ------------
# Each stored run is written in-process by the real service with a fake provider (no network, no HDL tool);
# the page, list, downloads and job panel are read over real HTTP.

import dataclasses  # noqa: E402

import live_examples as LEX  # noqa: E402
from test_live_service import FakeRecord, custom_config  # noqa: E402
from verilog_copilot import models as M  # noqa: E402
from verilog_copilot.providers import anthropic as ADAPTER  # noqa: E402
from verilog_copilot.providers.base import error_response  # noqa: E402

NON_ANSI = ("```verilog\nmodule counter4(clk, rst, en, q);\ninput clk; input rst; input en; output [3:0] q; "
            "reg [3:0] q;\nalways @(posedge clk) q <= rst ? 4'd0 : q + en;\nendmodule\n```\n")
POLICY = COUNTER.replace("    always", '    initial $display("hi");\n    always')
VERDICT_BADGE = re.compile(r">\s*(PASS|FAIL|UNKNOWN|NO VERDICT)\s*<")


def truncated(request):
    response = FakeProvider(text=COUNTER[:60]).generate(request)
    return dataclasses.replace(response, finish_reason=M.FinishReason.LENGTH)


class TooLargeProvider(FakeProvider):
    """A response over the byte limit, recorded as the adapter records one."""

    def generate(self, request, *, timeout_s=None):
        self.timeouts.append(timeout_s)
        self.calls.append(FakeRecord("generate", request.request_id, 1,
                                     failure=ADAPTER.LiveFailureKind.RESPONSE_TOO_LARGE))
        return error_response(request, self.capabilities, M.ProviderError(M.ProviderErrorCode.RESPONSE_TOO_LARGE,
                                                                         "too large"),
                              response_id=M.new_id("rsp"), latency_s=0.0, created_at=LEX.T0)


def late():
    """A clock whose second read is past the deadline: nothing is counted or sent."""
    reads = []

    def monotonic():
        reads.append(1000.0 if not reads else 1600.0)
        return reads[-1]
    return monotonic


# (id, provider, extra run kwargs, candidate limit, headline label, stored verdict/category, reason, candidate kept)
CUSTOM_ROWS = [
    ("generated", lambda: FakeProvider(text=COUNTER), {}, None, "GENERATED — NOT VERIFIED",
     "unknown / generation_only", "it was not compiled, simulated or checked", True),
    ("extraction", lambda: FakeProvider(text=TWO_FENCES), {}, None, "NO USABLE CANDIDATE",
     "fail / extraction_error", "the reply had no single usable Verilog block", False),
    ("candidate-too-large", lambda: FakeProvider(text=COUNTER), {}, 150, "NO USABLE CANDIDATE",
     "unknown / candidate_too_large", "the module exceeded the size limit", False),
    ("interface-mismatch", lambda: FakeProvider(text=CORRECT_ADDER), {}, None, "NO USABLE CANDIDATE",
     "fail / interface_mismatch", "the module does not match your declared name or ports", True),
    ("unsupported-interface", lambda: FakeProvider(text=NON_ANSI), {}, None, "NO USABLE CANDIDATE",
     "unknown / unsupported_interface", "the module's port declarations could not be read", True),
    ("policy", lambda: FakeProvider(text=POLICY), {}, None, "NO USABLE CANDIDATE",
     "fail / candidate_policy_violation", "the module uses a construct the demo does not allow", True),
    ("provider-error", lambda: FakeProvider(response=pre_send_error), {}, None, "NO USABLE CANDIDATE",
     "unknown / provider_error", "the provider call did not return a usable reply", False),
    ("response-truncated", lambda: FakeProvider(response=truncated), {}, None, "NO USABLE CANDIDATE",
     "unknown / response_truncated", "the provider call did not return a usable reply", False),
    ("response-too-large", lambda: TooLargeProvider(), {}, None, "NO USABLE CANDIDATE",
     "unknown / response_too_large", "the provider call did not return a usable reply", False),
    ("token-count-failed", lambda: FakeProvider(counted=None), {}, None, "NO USABLE CANDIDATE",
     "unknown / none", "no generation request was sent (stop reason token_count_failed)", False),
    ("prompt-budget", lambda: FakeProvider(counted=20_000), {}, None, "NO USABLE CANDIDATE",
     "unknown / none", "no generation request was sent (stop reason prompt_budget_exceeded)", False),
    ("deadline", lambda: FakeProvider(), {"monotonic": "late"}, None, "NO USABLE CANDIDATE",
     "unknown / none", "no generation request was sent (stop reason deadline_exceeded)", False),
]


def store_custom(demo, provider, *, name="run", spec=None, limit=None, **kw):
    """A custom run written by the real service under the demo's runs root."""
    spec = spec or CS.from_form(VECTOR_FORM)
    cfg = custom_config(demo.runs.parent, spec)
    cfg = dataclasses.replace(cfg, output_dir=demo.runs / name)
    if limit is not None:
        cfg = dataclasses.replace(cfg, limits=dataclasses.replace(cfg.limits, max_candidate_bytes=limit))
    if kw.get("monotonic") == "late":
        kw["monotonic"] = late()
    return run_custom(demo.runs.parent, provider, spec=spec, cfg=cfg, **kw)


@pytest.mark.parametrize("provider, kw, limit, label, stored, reason, kept",
                         [row[1:] for row in CUSTOM_ROWS], ids=[row[0] for row in CUSTOM_ROWS])
def test_each_custom_outcome_gets_its_contract_headline_and_never_a_verdict(make, provider, kw, limit, label,
                                                                           stored, reason, kept):
    demo = make()
    outcome = store_custom(demo, provider(), limit=limit, **kw)
    assert L.is_custom_live_task_id(outcome.result.task_id)
    view = V.load_view(demo.runs, "run")
    assert view.complete and view.custom is not None and reason in view.custom.reason
    assert view.custom.description == VECTOR_SPEC.description and view.custom.top_module == "counter4"
    assert (view.custom.headline == V.CUSTOM_GENERATED) == (label == "GENERATED — NOT VERIFIED")
    status, _, page = demo.get("/runs/run")
    assert status == 200 and label in page and A.esc(reason[1:]) in page
    assert "Custom · Live Claude" in page and A.esc(VECTOR_SPEC.description) in page
    assert "<code>q</code></td><td>[3:0]</td><td>4 bits</td><td>unsigned</td>" in page  # the declared ports
    assert f"<dt>{A.STORED_OUTCOME}</dt><dd>{stored}</dd>" in page  # the stored outcome, labelled, in the details
    assert page.count(A.STORED_OUTCOME) == 1 and page.index(A.STORED_OUTCOME) > page.index("<summary>Run details")
    assert not VERDICT_BADGE.search(page)  # no PASS, FAIL, UNKNOWN or NO VERDICT badge for a custom run
    for fixed_task in ("Definite failure", "Verified pass by", "256-vector", "of 256 checks", "Verdict unknown", 'class="result fail',
                       'class="result unknown', "including after a pass", "repair request"):
        assert fixed_task not in page, fixed_task
    if label == "GENERATED — NOT VERIFIED":
        assert A.NOT_CHECKED in page and "Generated module <code>counter4</code>" in page
        assert page.index(A.NOT_CHECKED) < page.index("<summary>Attempt details (1)</summary>")  # up front
        assert A.REJECTED_OUTPUT not in page and 'class="result generated"' in page
    else:
        assert "Generated module" not in page and A.NOT_CHECKED not in page and 'class="result neutral"' in page
        assert (A.REJECTED_OUTPUT in page) == kept  # stored rejected text is shown only in the attempt details
        if kept:
            assert page.index(A.REJECTED_OUTPUT) > page.index("<summary>Attempt details (1)</summary>")
    _, _, listed = demo.get("/?mode=recorded")
    row = re.search(r'<li><a href="/runs/run"><span class="run-name">[^<]*</span></a><span class="run-meta">(.*?)</span></li>', listed, re.S).group(1)
    assert "Custom · Live Claude" in row and label in row and not VERDICT_BADGE.search(row)
    status, headers, body = demo.get("/download/run/summary")
    summary = json.loads(body)
    assert status == 200 and summary["custom"]["headline"] == view.custom.headline
    assert summary["custom"]["description"] == VECTOR_SPEC.description and "not a hardware result" in \
        summary["custom"]["note"]
    status, _, data = demo.get("/download/run/candidate-0")
    assert status == (200 if kept else 404)
    if kept:
        base = L.live_attempt_dir(outcome.result.task_id, outcome.result.sample_id, 0)
        assert data == (demo.runs / "run" / base / "candidate.v").read_text()
    assert demo.popen.calls == []


def test_the_custom_outcome_matrix_is_strict():
    for stop in ("token_count_failed", "prompt_budget_exceeded", "deadline_exceeded", "artifact_budget_exhausted"):
        assert V.custom_outcome("unknown", None, stop, "not_invoked")[0] == V.CUSTOM_UNUSABLE
    assert V.custom_outcome("unknown", "generation_only", "generated_not_verified", "completed")[0] == \
        V.CUSTOM_GENERATED
    for row in (("pass", "none", "passed", "completed"),  # never PASS
                ("fail", "generation_only", "generated_not_verified", "completed"),  # wrong verdict
                ("unknown", "interface_mismatch", "non_repairable_outcome", "completed"),  # §7 says fail
                ("fail", "candidate_too_large", "non_repairable_outcome", "completed"),  # §7 says unknown
                ("unknown", None, "token_count_failed", "completed"),  # sent, yet "not sent"
                ("unknown", "provider_error", "non_repairable_outcome", "completed"),
                ("unknown", None, "repair_budget_exhausted", "not_invoked")):
        assert V.custom_outcome(*row) is None, row


def test_a_complete_custom_run_outside_the_matrix_gets_no_verdict(make, monkeypatch):
    demo = make()
    store_custom(demo, FakeProvider(text=COUNTER))
    monkeypatch.setattr(V, "_CUSTOM_ROWS", {})
    view = V.load_view(demo.runs, "run")
    assert (view.complete, view.custom, view.problems) == (False, None, (V.CUSTOM_NOT_SHOWN,))
    page = demo.get("/runs/run")[2]
    assert "NO VERDICT" in page and "GENERATED" not in page and not re.search(r">\s*(PASS|FAIL|UNKNOWN)\s*<", page)
    for key in ("summary", "candidate-0"):
        assert demo.get(f"/download/run/{key}")[0] == 404


def test_a_public_task_that_no_longer_gives_the_run_id_is_not_shown(make, monkeypatch):
    demo = make()
    store_custom(demo, FakeProvider(text=COUNTER))
    other = CS.from_form({**VECTOR_FORM, "description": "A different circuit."})
    original = V._load

    def swapped(run_dir, rel, cls):  # as if public_task.json were replaced after the inspection
        return (other.to_task_spec(), []) if rel == "public_task.json" else original(run_dir, rel, cls)
    monkeypatch.setattr(V, "_load", swapped)
    view = V.load_view(demo.runs, "run")
    assert not view.complete and view.custom is None and "no longer gives" in view.problems[0]
    assert demo.get("/download/run/candidate-0")[0] == 404


def test_an_interrupted_custom_run_shows_no_verdict(make):
    demo = make()

    def interrupt():
        raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        store_custom(demo, FakeProvider(text=COUNTER, on_generate=interrupt))
    view = V.load_view(demo.runs, "run")
    assert not view.complete and view.custom is None
    page = demo.get("/runs/run")[2]
    assert "NO VERDICT" in page and "GENERATED" not in page and "NO USABLE CANDIDATE" not in page


HOSTILE_DESCRIPTION = ("A counter <script>alert('x')</script> & <b>bold</b>; é, 计数器, \U0001F600.\n"
                       "\tSecond line, after a TAB.")


def test_a_custom_description_is_escaped_and_kept_exactly(make):
    demo = make()
    spec = CS.from_form({**VECTOR_FORM, "description": HOSTILE_DESCRIPTION})
    store_custom(demo, FakeProvider(text=COUNTER), spec=spec)
    page = demo.get("/runs/run")[2]
    assert "<script>alert" not in page and "<b>bold" not in page
    assert f'<p class="spec-text">{A.esc(spec.description)}</p>' in page
    assert "计数器" in page and "\U0001F600" in page and "\tSecond line" in page
    assert json.loads(demo.get("/download/run/summary")[2])["custom"]["description"] == spec.description


def test_a_finished_custom_job_links_its_result_instead_of_repeating_it(make):
    # History plan: replaces test_a_finished_custom_job_shows_its_result_in_the_job_panel. The workspace now
    # shows a compact notice; the same result (and its escaping and no-verdict checks) is on the linked run page.
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    assert demo.post("/jobs", custom_fields(demo))[0] == 303
    demo.wait()
    run = demo.jobs.job.run_name
    spec = CS.from_form({**VECTOR_FORM, "description": HOSTILE_DESCRIPTION})
    store_custom(demo, FakeProvider(text=COUNTER), name=run, spec=spec)
    _, _, page = demo.get("/?mode=custom")
    panel = page[page.index("</nav>"):page.index('<section class="card" aria-labelledby="run-h">')]
    # review M3-HISTORY-R1-N1: an ordinary ending is one small row; the exit status moved to History
    assert "Custom · Live Claude run finished." in panel and "Last job" not in panel and "exit status" not in panel
    assert f'href="/runs/{run}">View result</a>' in panel and f'href="{A.LATEST_COMMAND}">History</a>' in panel
    assert "exit status 3 (generated, not verified, or no usable reply)" in demo.get("/?mode=recorded")[2]
    for repeated in ("GENERATED — NOT VERIFIED", A.NOT_CHECKED, "counter4", "计数器", "<pre", "attempt"):
        assert repeated not in panel, repeated  # no old description, RTL or attempts above the form
    assert not VERDICT_BADGE.search(panel) and "<script>alert" not in page
    _, _, result = demo.get(f"/runs/{run}")
    assert "GENERATED — NOT VERIFIED" in result and A.NOT_CHECKED in result and A.esc(spec.description) in result
    assert "<script>alert" not in result
    assert len(demo.popen.calls) == 1  # rendering and following the links started nothing


def test_the_legend_explains_the_custom_headlines(make):
    page = make().get("/?mode=custom")[2]
    assert "<strong>GENERATED — NOT VERIFIED:</strong>" in page and "<strong>NO USABLE CANDIDATE:</strong>" in page
    assert "This is not a hardware failure." in page


# --- L7 slice C2b correction: the source sentence follows what was sent (review M3L7-C2B-R1-N1) -------------

SENT_KIND = {"generated": "reply", "extraction": "reply", "candidate-too-large": "reply",
             "interface-mismatch": "reply", "unsupported-interface": "reply", "policy": "reply",
             "provider-error": "no_reply", "response-truncated": "no_reply", "response-too-large": "no_reply",
             "token-count-failed": "not_sent", "prompt-budget": "not_sent", "deadline": "not_sent"}


@pytest.mark.parametrize("provider, kw, limit, kind", [row[1:4] + (SENT_KIND[row[0]],) for row in CUSTOM_ROWS],
                         ids=[row[0] for row in CUSTOM_ROWS])
def test_the_custom_source_sentence_never_claims_a_reply_that_was_not_made(make, provider, kw, limit, kind):
    demo = make()
    outcome = store_custom(demo, provider(), limit=limit, **kw)
    assert (outcome.result.inference_calls == 0) == (kind == "not_sent")
    page = demo.get("/runs/run")[2]
    assert A.esc(A.CUSTOM_SOURCE_SENT[kind]) in page
    for other in set(A.CUSTOM_SOURCE_SENT) - {kind}:
        assert A.esc(A.CUSTOM_SOURCE_SENT[other]) not in page, other
    if kind != "reply":
        assert "Real Claude Messages API" not in page and " output for a described circuit" not in page
    assert "Custom · Live Claude" in page  # the short source badge is kept


# --- L7 slice C2b correction 2: a provider failure is not described as sent (review M3L7-C2B-R2-N1) ---------

import test_anthropic_provider as AFX  # noqa: E402
from test_live_service import Router, live  # noqa: E402

NO_REPLY = "The generation attempt for this described circuit produced no usable reply"


def generate_records(run_root):
    found = [json.loads(p.read_text()) for p in run_root.rglob("provider_calls.json")]
    return [r for doc in found for r in (doc["calls"] if isinstance(doc, dict) else doc)
            if r["operation"] == "generate"]


def clearing_count(env):
    """A successful mocked count that removes the key, so the generation call fails before any dispatch."""
    def count(request):
        env.clear()
        return AFX.httpx2.Response(200, json={"input_tokens": 600})
    return count


@AFX.needs_sdk
@pytest.mark.parametrize("dispatched", [False, True], ids=["before-dispatch", "dispatched"])
def test_a_provider_failure_is_described_neutrally_whether_or_not_it_was_dispatched(make, dispatched):
    demo = make()
    env = dict(AFX.ENV)
    router = (Router(message=lambda r: AFX.httpx2.Response(529, json=AFX._error_body("overloaded_error")))
              if dispatched else Router(count=clearing_count(env)))
    outcome = store_custom(demo, live(router, environ=env))  # the real adapter over a mocked transport
    result = outcome.result
    assert (result.stop_reason, result.inference_calls) == (L.LiveStopReason.PROVIDER_FAILURE, 1)
    [record] = generate_records(outcome.run_root)
    assert (record["sdk_calls"] > 0) == dispatched  # before dispatch, the SDK was never called
    if not dispatched:
        assert outcome.ledger_entry.charged_microusd == 0
    view = V.load_view(demo.runs, "run")
    assert view.complete and view.custom.headline == V.CUSTOM_UNUSABLE
    page = demo.get("/runs/run")[2]
    assert A.esc(NO_REPLY) in page and "NO USABLE CANDIDATE" in page
    for overclaim in ("request was sent", "was sent to the Claude", "returned no usable reply",
                      "Real Claude Messages API"):
        assert overclaim not in page, overclaim
    assert "Custom · Live Claude" in page and not VERDICT_BADGE.search(page)


def test_the_source_sentences_claim_no_delivery_they_cannot_show():
    assert A.CUSTOM_SOURCE_SENT["no_reply"] == NO_REPLY
    assert "sent" not in NO_REPLY and "returned" not in NO_REPLY and "API" not in NO_REPLY
    assert A.CUSTOM_SOURCE_SENT["not_sent"].startswith("No generation request was sent")


# --- Demo UI history plan (docs/milestones/M3_DEMO_HISTORY_PLAN.md): History is separate from the workspace ----
# Fake children (FakePopen) and fake-provider runs written by the real service; no CLI, network or API call.

from verilog_copilot.live_service import run_live_demo  # noqa: E402
from test_live_service import config as live_config  # noqa: E402

WORKSPACE_MODES = ("live", "custom", "mock")
DETAILS_CLOSED = '<details class="more latest-command" id="latest-command">'
DETAILS_OPEN = '<details class="more latest-command" id="latest-command" open>'


def job_notice(page):
    """Everything between the mode switch and the mode card: the finished-job row or warning card."""
    start, end = page.index("</nav>"), page.index('<section class="card" aria-labelledby="run-h">')
    assert start < end
    return page[start:end]


def finish_live_job_with_a_stored_run(demo, code=3):
    """A live job (fake child) whose run directory is then written by the real service with the fake provider."""
    demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    assert demo.wait()["exit_code"] == code
    run = demo.jobs.job.run_name
    run_live_demo(live_config(demo.runs, output_dir=demo.runs / run), session_id="s", provider=FakeProvider(),
                  ledger_dir=demo.runs.parent / "fake-ledger")
    return run


def test_a_finished_job_leaves_only_a_compact_notice_and_links_to_its_result(make):
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    run = finish_live_job_with_a_stored_run(demo)
    for mode in WORKSPACE_MODES:
        _, _, page = demo.get(f"/?mode={mode}")
        notice = job_notice(page)
        # review M3-HISTORY-R1-N1: one small row, no card or heading; exit status and inspection note in History
        assert "Live Claude run finished." in notice and 'class="actions job-done"' in notice
        assert "Last job" not in notice and "<section" not in notice and "exit status" not in notice
        assert f'<a class="button-link small" href="/runs/{run}">View result</a>' in notice
        assert f'<a class="button-link small" href="{A.LATEST_COMMAND}">History</a>' in notice
        for repeated in ("Latest candidate", "model_generated", "<pre", "attempt", "Command output", "UNKNOWN"):
            assert repeated not in notice, (mode, repeated)  # no previous result above the form
        assert 'class="notice blocked"' not in notice  # nothing needs attention
        assert 'data-active="true"' not in page  # no polling once finished
    _, _, history = demo.get("/?mode=recorded")
    assert 'aria-labelledby="job-h"' not in history  # the notice is not repeated in History
    assert DETAILS_CLOSED in history and "<summary>Latest command details</summary>" in history  # collapsed
    assert "Live Claude command finished with exit status 3 (verdict unknown)" in history
    assert "The verdict comes from the result&#x27;s inspected evidence, not the exit status." in history
    assert f'<a href="/runs/{run}">View result</a>' in history and f'<li><a href="/runs/{run}"><span class="run-name">' in history
    _, _, result = demo.get(f"/runs/{run}")
    assert "Latest candidate" in result and "UNKNOWN" in result and "Recorded result:" in result
    assert '<a href="/?mode=recorded">History</a>' in result and "Back to History" in result
    for path in (f"/runs/{run}", A.LATEST_COMMAND, "/api/status", f"/download/{run}/summary",
                 f"/download/{run}/candidate-0", "/?mode=live"):
        assert demo.get(path)[0] == 200, path
    assert len(demo.popen.calls) == 1 and demo.jobs.snapshot()["state"] == "finished"  # nothing new started


def test_history_is_the_renamed_recorded_tab_on_the_same_urls(live_run):
    demo, _ = live_run
    _, _, page = demo.get("/?mode=recorded")
    assert re.search(r'<a href="/\?mode=recorded" aria-current=page><svg[^>]*>.*?</svg><span>History</span></a>',
                     page, re.S)
    assert '<h2 id="run-h">History</h2>' in page and "Recorded runs" not in page and "<span>Recorded</span>" not in page
    assert "Recorded evidence." in page and '<a href="/runs/run"><span class="run-name">' in page
    assert "Latest command details" not in page  # no command has run on this server
    assert demo.get("/runs/run")[0] == 200 and demo.popen.calls == []


def test_history_lists_runs_newest_first(make):
    demo = make()
    for name in ("live-20261201-000000-aaaaaa", "live-20261205-000000-bbbbbb", "mock-20261203-000000-cccccc"):
        (demo.runs / name).mkdir()
    _, _, page = demo.get("/?mode=recorded")
    shown = re.findall(r'<li><a href="/runs/([^"]+)">', page)
    assert shown == V.list_runs(demo.runs) and len(shown) == 3


def test_a_running_job_keeps_progress_and_cancel_on_every_tab(make):
    """V1-D2 (declared): every tab links the running job before its card; progress, polling and Cancel are on
    the job view (demo_v1 §8.4)."""
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    assert demo.post("/jobs", {**demo.form(), "mode": "mock", "sequence": "pass-first"})[0] == 303
    link = f'<a href="{job_url(demo)}">View progress</a>'
    for mode in (*WORKSPACE_MODES, "recorded"):
        _, _, page = demo.get(f"/?mode={mode}")
        assert link in page and 'data-active="true"' not in page and "Cancel job" not in page, mode
        assert page.index(link) < page.index('<section class="card" aria-labelledby="run-h">'), mode
        assert "Latest command details" not in page and "View result" not in page, mode
    _, _, job = demo.get(job_url(demo))
    assert 'data-active="true"' in job and "Cancel job" in job and A.JOB_KEEPS_RUNNING in job
    status, headers, _ = demo.post("/jobs", {**demo.form("mock"), "mode": "mock", "sequence": "pass-first"})
    assert headers["Location"] == "/?mode=mock&notice=busy" and len(demo.popen.calls) == 1
    status, headers, _ = demo.post("/cancel", cancel_fields(demo, job))  # the job view's Cancel
    assert status == 303 and headers["Location"] == job_url(demo)
    assert demo.wait()["cancel_steps"][0] == "SIGINT sent to the command"  # (exit code depends on signal timing)


@pytest.mark.parametrize("partial", [False, True], ids=["no-run-directory", "partial-run-directory"])
@pytest.mark.parametrize("mode, extra", [("live", {"confirm": "yes"}), ("mock", {"sequence": "pass-first"})])
def test_a_cancelled_job_keeps_a_visible_warning_and_valid_links(make, mode, extra, partial):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", {**demo.form(mode), "mode": mode, **extra})
    run = demo.jobs.job.run_name
    if partial:
        (demo.runs / run).mkdir()  # the command got as far as its run directory
    time.sleep(0.3)
    demo.post("/cancel", cancel_fields(demo))
    assert demo.wait()["exit_code"] == 130
    _, _, page = demo.get(f"/?mode={mode}")
    notice = job_notice(page)
    what = ("The job was cancelled; its partial evidence is kept." if partial else
            "The command ended without creating a run directory.")
    ledger = "Check the ledger&#x27;s open reservations before retrying."
    # V1-D2 (declared): the workspace keeps the visible warning and its text, and links the job view; the
    # cancel steps, the command details and View result moved there
    assert 'class="notice blocked" role="status"' in notice and what in notice
    assert (ledger in notice) == (mode == "live")  # a paid job names the ledger; the mock never does
    assert f'href="{job_url(demo)}">View job</a>' in notice and "View result" not in notice
    _, _, job = demo.get(job_url(demo))
    assert 'class="notice blocked" role="status"' in job and what in job and "SIGINT sent to the command" in job
    assert (ledger in job) == (mode == "live")
    assert (f'href="/runs/{run}">View result</a>' in job) == partial  # never a link to a run that is not there
    assert '<a class="button-link" href="/">Back to Describe</a>' in job
    if partial:
        _, _, result = demo.get(f"/runs/{run}")
        assert "NO VERDICT" in result  # incomplete evidence: nothing inferred from the exit status
    _, _, history = demo.get("/?mode=recorded")
    assert DETAILS_OPEN in history and "SIGINT sent to the command" in history
    assert "exit status 130 (interrupted by SIGINT)" in history
    assert len(demo.popen.calls) == 1


def test_an_impossible_custom_exit_needs_attention_but_still_links_its_run(make):
    demo = make(FakePopen(EXIT.format(code=0)), live_session="demo-1")
    demo.post("/jobs", custom_fields(demo))
    demo.wait()
    run = demo.jobs.job.run_name
    store_custom(demo, FakeProvider(text=COUNTER), name=run)
    notice = job_notice(demo.get("/?mode=custom")[2])
    assert "The command did not end normally; read its message." in notice and "check the ledger" in notice.lower()
    # V1-D2 (declared): the caption and View result are on the job view, which the notice links
    assert f'href="{job_url(demo)}">View job</a>' in notice and not VERDICT_BADGE.search(notice)
    status, _, job = demo.get(job_url(demo))  # attention: shown, not redirected to the result
    assert status == 200 and "exit status 0 (impossible for a custom run; shown as an inconsistency)" in job
    assert f'href="/runs/{run}">View result</a>' in job and not VERDICT_BADGE.search(job)
    assert "verified pass" not in notice + job
    assert DETAILS_OPEN in demo.get("/?mode=recorded")[2]


def test_a_field_error_after_a_finished_job_keeps_the_form_behaviour_and_shows_no_old_result(make, tmp_path):
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    run = finish_live_job_with_a_stored_run(demo)
    status, headers, page = demo.post("/jobs", custom_fields(demo, reset="clk"))
    assert status == 422 and "Location" not in headers and FORM_PROBLEMS in page
    assert "different port from clock" in field_error(page, "reset") and 'value="counter4"' in page
    notice = job_notice(page)
    assert f'href="/runs/{run}">View result</a>' in notice and "Latest candidate" not in page
    assert len(demo.popen.calls) == 1


# --- Review M3-HISTORY-R1-I1: incomplete evidence after an ordinary exit still needs attention --------------------


@pytest.mark.parametrize("mode", WORKSPACE_MODES)
def test_incomplete_evidence_after_an_ordinary_exit_keeps_a_visible_warning(make, mode):
    """Codex's R1 reproduction: exit 3 and an existing run whose result.json is gone (failed or lost
    publication). The inspector shows NO VERDICT; the workspace and History must not look like a routine ending."""
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    extra = {"live": {"confirm": "yes"}, "mock": {"sequence": "pass-first"}}.get(mode)
    demo.post("/jobs", custom_fields(demo) if mode == "custom" else {**demo.form(mode), "mode": mode, **extra})
    assert demo.wait()["exit_code"] == 3
    run = demo.jobs.job.run_name
    if mode == "custom":
        store_custom(demo, FakeProvider(text=COUNTER), name=run)
    else:  # a live-format run under a live or mock job: only its completeness matters here
        run_live_demo(live_config(demo.runs, output_dir=demo.runs / run), session_id="s", provider=FakeProvider(),
                      ledger_dir=demo.runs.parent / "fake-ledger")
    for result_file in (demo.runs / run).rglob("result.json"):
        result_file.unlink()
    view = V.load_view(demo.runs, run)
    assert view is not None and not view.complete
    notice = job_notice(demo.get(f"/?mode={mode}")[2])
    assert 'class="notice blocked" role="status"' in notice and "job-done" not in notice
    assert "stored evidence is incomplete or inconsistent, so it shows NO VERDICT" in notice
    assert ("Check the ledger&#x27;s open reservations before retrying." in notice) == (mode in ("live", "custom"))
    # V1-D2 (declared): the notice links the job view, which links the result and never redirects to it
    assert f'href="{job_url(demo)}">View job</a>' in notice
    status, _, job = demo.get(job_url(demo))
    assert status == 200 and f'href="/runs/{run}">View result</a>' in job  # still linked: problems on the result
    assert "verified pass" not in notice + job and not VERDICT_BADGE.search(notice + job)
    history = demo.get("/?mode=recorded")[2]
    assert DETAILS_OPEN in history and "stored evidence is incomplete" in history
    result = demo.get(f"/runs/{run}")[2]
    assert "NO VERDICT" in result
    assert len(demo.popen.calls) == 1  # rendering and following the links started nothing


def test_the_more_specific_cancel_message_wins_over_incomplete_evidence(make):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", {**demo.form("live"), "mode": "live", "confirm": "yes"})
    (demo.runs / demo.jobs.job.run_name).mkdir()
    time.sleep(0.3)
    demo.post("/cancel", cancel_fields(demo))
    demo.wait()
    notice = job_notice(demo.get("/?mode=live")[2])
    assert "The job was cancelled; its partial evidence is kept." in notice
    assert "stored evidence is incomplete" not in notice


# --- demo v1 V1-B: the US$20 local project budget on the page (contract demo_v1 §10 item 5) ---------------


def seed_budget(tmp_path, count, *, session_of=lambda i: f"other{i // 5}", settle_last=None):
    """``count`` US$1 reservations through the real ledger; returns its bytes."""
    from verilog_copilot.live_ledger import SpendLedger
    (tmp_path / "ledger").mkdir(exist_ok=True)
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        made = [held.reserve(run_id=f"run-{i}", session_id=session_of(i), policy=L.CURRENT_SPEND_POLICY)
                for i in range(count)]
        if settle_last is not None:
            held.settle(made[-1].entry_id, settle_last, "test: recorded estimate")
    return (tmp_path / "ledger" / "spend_ledger.json").read_bytes()


def paid_controls(page):
    """The confirmation box and the submit button of every paid form on the page. V1-D2 (declared): Describe
    holds two paid forms, the Describe form and the verified example's own form, and both are checked."""
    found = []
    for mode in ("describe", "example"):
        start = page.index(f'<input type="hidden" name="mode" value="{mode}">')
        form = page[start:page.index("</form>", start)]
        found += [re.search(r'<input type="checkbox" name="confirm"[^>]*>', form).group(0),
                  re.search(r'<button type="submit"[^>]*>', form).group(0)]
    return found


def test_the_budget_reads_as_a_us20_local_project_budget(make, tmp_path):
    demo = make(live_session="demo-1")
    _, _, page = demo.get("/?mode=live")
    assert ("<dt>Local project budget</dt><dd>US$20.00 in total, US$5.00 per session (an estimate kept on this "
            "machine, not an Anthropic account balance)</dd>") in page
    assert "<dt>Committed</dt><dd>no spend recorded yet</dd>" in page and "US$25" not in page
    assert "Budget exhausted" not in page and " disabled" not in "".join(paid_controls(page))


@pytest.mark.parametrize("mode", ["live", "custom"])
def test_us19_committed_still_allows_one_paid_run(make, tmp_path, mode):
    seed_budget(tmp_path, 19)
    _, _, page = make(live_session="demo-1").get(f"/?mode={mode}")
    assert "<dt>Remaining</dt><dd>US$5.00 this session, US$1.00 in total</dd>" in page
    assert "Budget exhausted" not in page and " disabled" not in "".join(paid_controls(page))


@pytest.mark.parametrize("mode", ["live", "custom"])
@pytest.mark.parametrize("count, settle_last, session_of, text, remaining", [
    (20, None, lambda i: f"other{i // 5}",
     "Another US$1.00 reservation cannot fit in the US$20.00 local project budget (US$20.00 committed)",
     "US$5.00 this session, US$0.00 in total"),
    (20, 1, lambda i: f"other{i // 5}",
     "Another US$1.00 reservation cannot fit in the US$20.00 local project budget (US$19.000001 committed)",
     "US$5.00 this session, US$0.999999 in total"),
    (5, None, lambda i: "demo-1",
     "Another US$1.00 reservation cannot fit in this session&#x27;s US$5.00 ceiling (US$5.00 committed in demo-1)",
     "US$0.00 this session, US$15.00 in total"),
], ids=["total-full", "total-sub-cent-over", "session-full"])
def test_an_exhausted_budget_disables_the_paid_start(make, tmp_path, mode, count, settle_last, session_of, text,
                                                     remaining):
    before = seed_budget(tmp_path, count, session_of=session_of, settle_last=settle_last)
    _, _, page = make(live_session="demo-1").get(f"/?mode={mode}")
    assert f"<strong>Budget exhausted.</strong> {text}. Paid runs are disabled; nothing will be sent or reserved." \
        in page
    assert f"<dt>Remaining</dt><dd>{remaining}</dd>" in page
    controls = paid_controls(page)
    assert len(controls) == 4 and all(c.endswith(" disabled>") for c in controls)
    assert (tmp_path / "ledger" / "spend_ledger.json").read_bytes() == before  # reading changes nothing


def test_commitments_above_the_lowered_cap_never_show_a_negative_or_fresh_balance(make, tmp_path):
    """A ledger holding US$22 (possible under the earlier US$25 ceiling) is shown as it is."""
    seed_budget(tmp_path, 20)
    path = tmp_path / "ledger" / "spend_ledger.json"
    data = json.loads(path.read_text())
    data["entries"] += [dict(data["entries"][0], entry_id=f"spend-older{i}", run_id=f"older-{i}") for i in range(2)]
    path.write_text(json.dumps(data))
    before = path.read_bytes()
    _, _, page = make(live_session="demo-1").get("/?mode=live")
    assert ("<strong>Budget exhausted.</strong> US$22.00 is already committed, more than the US$20.00 local "
            "project budget.") in page
    assert "<dt>Remaining</dt><dd>US$5.00 this session, US$0.00 in total</dd>" in page
    assert "-US$" not in page and "US$20.00 in total</dd>" not in page.split("<dt>Remaining</dt>")[1][:80]
    assert path.read_bytes() == before


def test_an_exhausted_budget_leaves_the_mock_available(make, tmp_path):
    seed_budget(tmp_path, 20)
    _, _, page = make(live_session="demo-1").get("/?mode=mock")
    form = page[page.index('<form class="run'):page.index("</form>")]
    assert "Budget exhausted" not in page and "Start offline mock run" in form and " disabled" not in form

