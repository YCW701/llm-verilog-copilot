"""Live demo L5: stopping the actual demo server process while a job runs or is
being cancelled (review M3L5-R1-I2).

Evidence type: REAL SERVER PROCESS + REAL HTTP + REAL SIGNALS, FAKE CHILD COMMAND.
The server is ``demo.app.main`` in its own process, started through a small
wrapper that changes only two things in the job manager: the grace period (short,
so the test is quick) and the command it starts (a Python script that installs its
signal handlers, writes its pid and a ready marker, then sleeps, instead of the
reviewed CLI). Everything else (request handling, Cancel, the SIGINT/SIGTERM
handlers and the shutdown wait) is the unchanged server code. No API key, network,
Docker or Icarus is used, so this file has no ``integration`` marker.

Each test checks that when the server has exited, its child command has exited too:
if the server left it behind, the child would be re-parented and still alive.
"""

from __future__ import annotations

import http.client
import importlib.util
import os
import re
import signal
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_DEMO = importlib.util.find_spec("demo")
# The directory holding the demo/ package this pytest run imports (normally the repository root), so the
# server process runs the same demo code as the rest of the session.
DEMO_ROOT = Path(_DEMO.origin).parents[1] if _DEMO is not None and _DEMO.origin else REPO
GRACE_S = 0.5
MARGIN_S = 5.0  # demo.jobs.SHUTDOWN_MARGIN_S
SERVER_EXIT_LIMIT_S = 2 * GRACE_S + 2 * MARGIN_S + 10  # the documented bound, plus process start-up slack

WRAPPER = """\
import subprocess, sys
from demo import app as A, jobs as J
child, grace = sys.argv[1], float(sys.argv[2])

class ShortGraceFakeCommand(J.JobManager):
    def __init__(self, *args, **kwargs):
        kwargs.update(grace_s=grace, popen=lambda argv, **kw: subprocess.Popen([sys.executable, child], **kw))
        super().__init__(*args, **kwargs)

J.JobManager = ShortGraceFakeCommand
raise SystemExit(A.main(sys.argv[3:]))
"""

CHILD = """\
import os, pathlib, signal, sys, time
signal.signal(signal.SIGINT, {int})
signal.signal(signal.SIGTERM, {term})
pathlib.Path({pid!r}).write_text(str(os.getpid()))
pathlib.Path({ready!r}).write_text("ready")
time.sleep(60)
"""
IGNORE = "signal.SIG_IGN"
ON_INT = "lambda *a: sys.exit(130)"


def gone(pid: int, timeout: float = 3.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


class Server:
    def __init__(self, tmp_path: Path, int_handler: str, term_handler: str) -> None:
        self.pid_file, self.ready = tmp_path / "child.pid", tmp_path / "child.ready"
        wrapper, child = tmp_path / "wrapper.py", tmp_path / "child.py"
        wrapper.write_text(WRAPPER)
        child.write_text(CHILD.format(int=int_handler, term=term_handler, pid=str(self.pid_file),
                                      ready=str(self.ready)))
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "PYTHONPATH")}
        env.update(PYTHONPATH=f"{DEMO_ROOT}{os.pathsep}{REPO / 'src'}", PYTHONDONTWRITEBYTECODE="1")
        self.stderr_path = tmp_path / "server.err"
        self.process = subprocess.Popen(
            [sys.executable, "-u", str(wrapper), str(child), str(GRACE_S), "--port", "0",
             "--runs-dir", str(tmp_path / "runs"), "--ledger-dir", str(tmp_path / "ledger")],
            cwd=REPO, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=self.stderr_path.open("w"), text=True)
        line = self.process.stdout.readline()
        match = re.search(r"http://127\.0\.0\.1:(\d+)/", line)
        assert match, f"no start-up line: {line!r}; stderr: {self.stderr_path.read_text()}"
        self.port = int(match.group(1))
        self.host = f"127.0.0.1:{self.port}"
        self.child_pid: int | None = None

    def request(self, method: str, path: str, fields: dict | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": self.host}
        body = None
        if fields is not None:
            body = urllib.parse.urlencode(fields)
            headers.update({"Content-Type": "application/x-www-form-urlencoded", "Origin": f"http://{self.host}",
                            "Sec-Fetch-Site": "same-origin"})
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read().decode("utf-8", errors="replace")
        conn.close()
        return resp.status, dict(resp.getheaders()), data

    def form(self) -> dict:
        page = self.request("GET", "/?mode=mock")[2]
        return {name: re.search(rf'name="{name}" value="([^"]+)"', page).group(1) for name in ("token", "nonce")}

    def start_job(self) -> None:
        status, headers, _ = self.request("POST", "/jobs", {**self.form(), "mode": "mock", "sequence": "pass-first"})
        # demo v1 V1-D2 (declared): an accepted start redirects to the job's own view
        assert status == 303 and re.fullmatch(r"/jobs/[0-9a-f]{16}", headers["Location"])
        self.job_url = headers["Location"]
        end = time.monotonic() + 10
        while not self.ready.exists():
            assert time.monotonic() < end, "the child never became ready"
            time.sleep(0.02)
        self.child_pid = int(self.pid_file.read_text())

    def cancel(self) -> None:
        # V1-D2 R2 (declared, review M3-V1D2-R1-I1): post the job view's own Cancel form, which names its job
        page = self.request("GET", self.job_url)[2]
        form = re.search(r'<form method="post" action="/cancel">(.*?)</form>', page, re.S).group(1)
        fields = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', form))
        assert fields["job"] == self.job_url.rsplit("/", 1)[1]
        status, headers, _ = self.request("POST", "/cancel", fields)
        assert status == 303 and headers["Location"] == self.job_url  # V1-D2 (declared): the cancelled job's view

    def wait_exit(self) -> int:
        return self.process.wait(timeout=SERVER_EXIT_LIMIT_S)

    def stderr(self) -> str:
        return self.stderr_path.read_text()

    def cleanup(self) -> None:
        for pid in (self.child_pid, self.process.pid):
            if pid is not None:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        self.process.stdout.close()


@pytest.fixture
def server(tmp_path):
    made = []

    def build(int_handler: str, term_handler: str) -> Server:
        made.append(Server(tmp_path, int_handler, term_handler))
        return made[-1]
    yield build
    for srv in made:
        srv.cleanup()


@pytest.mark.parametrize("stop_signal", [signal.SIGTERM, signal.SIGINT, signal.SIGHUP],
                         ids=["sigterm", "ctrl-c", "sighup"])
def test_stopping_the_server_while_a_job_is_cancelling_waits_for_the_command(server, stop_signal):
    """Codex's R1 interleaving, on the real server: Cancel, then stop the server within the grace period."""
    srv = server(IGNORE, IGNORE)  # the command ignores SIGINT and SIGTERM: only SIGKILL stops it
    srv.start_job()
    srv.cancel()
    srv.process.send_signal(stop_signal)
    assert srv.wait_exit() == 0, srv.stderr()
    assert gone(srv.child_pid), "the server exited and left its command running"
    assert "stopped." in srv.stderr()


def test_stopping_the_server_while_a_job_runs_cancels_it_first(server):
    srv = server(ON_INT, IGNORE)  # the command stops on SIGINT, as the CLI does
    srv.start_job()
    srv.process.send_signal(signal.SIGINT)
    code = srv.wait_exit()
    assert gone(srv.child_pid)
    assert code == 0, srv.stderr()
    assert "cancelling the mock job" in srv.stderr()


def test_a_second_ctrl_c_does_not_cut_the_shutdown_wait_short(server):
    srv = server(IGNORE, IGNORE)
    srv.start_job()
    srv.process.send_signal(signal.SIGINT)
    time.sleep(GRACE_S / 2)
    srv.process.send_signal(signal.SIGINT)  # impatient second Ctrl-C during the wait
    assert srv.wait_exit() == 0, srv.stderr()
    assert gone(srv.child_pid)
    assert "still stopping" in srv.stderr()


def test_stopping_an_idle_server_exits_at_once(server):
    srv = server(IGNORE, IGNORE)
    started = time.monotonic()
    srv.process.send_signal(signal.SIGTERM)
    assert srv.wait_exit() == 0, srv.stderr()
    assert time.monotonic() - started < 5
