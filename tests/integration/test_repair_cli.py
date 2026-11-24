"""M3-E2 ``repair`` CLI through the public command line.

REAL: every run uses the production defaults (scripted reviewed provider, closed
registry trust, real M1 ``verify`` with Icarus, ``RepairRun`` storage). Real-tool
cases skip when Icarus is missing; the missing-tool case deliberately removes it.
Provenance denial is not reachable through the CLI with reviewed fixtures; its
evidence stays at controller level (DOUBLE and REAL Popen-spy tests in
``tests/unit/test_repair_controller.py``)."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from verilog_copilot import repair_models as r
from verilog_copilot import repair_storage as rs
from verilog_copilot.benchmarks import repair_sequences as seqs

needs_icarus = pytest.mark.skipif(not (shutil.which("iverilog") and shutil.which("vvp")),
                                  reason="iverilog and/or vvp not found on PATH")


def repair(output: Path, sequence: str, *, env=None, timeout=120) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "verilog_copilot", "repair", "--task", "adder4", "--sequence",
                           sequence, "--output", str(output)], capture_output=True, text=True, timeout=timeout,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {})})


EXIT_FOR = {"pass": 0, "fail": 1, "unknown": 3}
EXPECTED = {  # sequence -> (exit code, final category); stops and calls come from the reviewed sequence
    "pass-first": (0, "none"),
    "wrong-behavior-then-correct": (0, "none"),
    "syntax-error-then-correct": (0, "none"),
    "repeat-wrong-behavior": (1, "test_mismatch"),
    "cycle-back": (1, "compile_error"),
    "exhausted-one-repair": (1, "compile_error"),
    "provider-failure-on-repair": (3, "provider_error"),
    "provider-failure-initial": (3, "provider_error"),
    "timeout-not-repaired": (3, "simulation_timeout"),
    "policy-violation-not-repaired": (1, "candidate_policy_violation"),
    "extraction-error-not-repaired": (1, "extraction_error"),
    "interface-mismatch-not-repaired": (1, "interface_mismatch"),
}


def test_every_reviewed_sequence_has_an_expected_cli_outcome():
    assert set(EXPECTED) == set(seqs.sequence_ids())


@needs_icarus
@pytest.mark.parametrize("sid", sorted(EXPECTED))
def test_real_cli_reproduces_each_reviewed_trajectory(tmp_path, sid):
    output = tmp_path / "run"
    done = repair(output, sid)
    code, category = EXPECTED[sid]
    assert done.returncode == code, (done.stdout, done.stderr)
    result = json.loads((output / "result.json").read_bytes())
    seq = seqs.SEQUENCES[sid]
    assert (result["stop_reason"], result["provider_calls"]) == (seq.expected_stop.value, seq.expected_cases_consumed)
    assert (result["final_category"], EXIT_FOR[result["final_verdict"]]) == (category, code)
    assert result["limits"]["max_repairs"] == seq.max_repairs
    assert f"stop:      {seq.expected_stop.value}" in done.stdout
    inspection = rs.inspect_repair_run(output)
    assert inspection.complete, inspection.problems


@needs_icarus
def test_real_cli_repaired_mismatch_lineage(tmp_path):
    output = tmp_path / "run"
    assert repair(output, "wrong-behavior-then-correct").returncode == 0
    result = json.loads((output / "result.json").read_bytes())
    a0, a1 = result["attempts"]
    assert (a0["category"], a1["category"]) == ("test_mismatch", "none")
    assert a1["parent_candidate_id"] == a0["candidate_id"] and a0["verification"]["checker"]["errors"] > 0
    assert a1["verification"]["checker"]["checks"] == 256 and a1["verification"]["checker"]["errors"] == 0
    feedback = json.loads(next(output.rglob("attempts/001/feedback.json")).read_bytes())
    assert feedback["category"] == "test_mismatch" and feedback["entries"][0]["checks"] == 256


def test_missing_tools_is_unknown_and_inspects_complete(tmp_path):
    output = tmp_path / "run"
    done = repair(output, "pass-first", env={"PATH": "/usr/bin:/bin"})
    assert done.returncode == 3, (done.stdout, done.stderr)
    result = json.loads((output / "result.json").read_bytes())
    assert (result["final_category"], result["stop_reason"]) == ("missing_tool", "non_repairable_outcome")
    assert rs.inspect_repair_run(output).complete


@pytest.mark.parametrize("args,needle", [
    (["--sequence", "no-such-sequence"], "invalid choice"),
    (["--task", "no-such-task"], "invalid choice"),
])
def test_unknown_choices_are_usage_errors(tmp_path, args, needle):
    base = {"--task": "adder4", "--sequence": "pass-first", "--output": str(tmp_path / "run")}
    base[args[0]] = args[1]
    argv = [x for pair in base.items() for x in pair]
    done = subprocess.run([sys.executable, "-m", "verilog_copilot", "repair", *argv], capture_output=True, text=True,
                          timeout=60)
    assert done.returncode == 2 and needle in done.stderr and not (tmp_path / "run").exists()


def test_existing_output_is_refused_and_untouched(tmp_path):
    output = tmp_path / "run"
    output.mkdir()
    (output / "keep.txt").write_text("keep")
    done = repair(output, "pass-first")
    assert done.returncode == 2 and "already exists" in done.stderr
    assert [p.name for p in output.iterdir()] == ["keep.txt"]


def test_unusable_output_parent_is_a_usage_error(tmp_path):
    parent = tmp_path / "file"
    parent.write_text("keep")
    done = repair(parent / "run", "pass-first")
    assert done.returncode == 2 and "cannot create output directory" in done.stderr
    assert parent.read_text() == "keep"


def test_existing_commands_are_still_registered():
    done = subprocess.run([sys.executable, "-m", "verilog_copilot", "--help"], capture_output=True, text=True,
                          timeout=60)
    assert done.returncode == 0 and all(cmd in done.stdout for cmd in ("verify", "generate", "repair"))


_SIGNAL_DRIVER = """
import json, os, signal, subprocess, sys, time
from pathlib import Path
out, signame = Path(sys.argv[1]), sys.argv[2]

def table():
    rows = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,comm="], capture_output=True, text=True).stdout
    return [(int(a), int(b), os.path.basename(c.strip())) for a, b, c in
            (r.strip().split(None, 2) for r in rows.splitlines() if len(r.split()) >= 3)]

def descendants(root):
    rows, found, frontier = table(), {}, {root}
    while frontier:
        kids = {pid: name for pid, ppid, name in rows if ppid in frontier and pid not in found}
        found.update(kids); frontier = set(kids)
    return found

def alive(pids):
    return [pid for pid, ppid, name in table() if pid in pids and name != "<defunct>"]

proc = subprocess.Popen([sys.executable, "-m", "verilog_copilot", "repair", "--task", "adder4",
                         "--sequence", "timeout-not-repaired", "--output", str(out)],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
deadline, children = time.monotonic() + 30, {}
while time.monotonic() < deadline and "vvp" not in children.values():
    children = descendants(proc.pid)
    time.sleep(0.05)
vvp_seen = "vvp" in children.values()
time.sleep(0.5)  # vvp is running the hanging simulation (its cap is 10 s)
children.update(descendants(proc.pid))
proc.send_signal(getattr(signal, signame))
stdout, stderr = proc.communicate(timeout=30)
time.sleep(0.3)
matches = subprocess.run(["pgrep", "-f", str(out)], capture_output=True, text=True).stdout.split()
print(json.dumps({"code": proc.returncode, "stderr": stderr, "vvp_seen": vvp_seen,
                  "children": sorted(set(children.values())), "children_left": alive(set(children)),
                  "path_matches_left": [p for p in matches if int(p) != os.getpid()]}))
"""


@needs_icarus
@pytest.mark.skipif(os.name != "posix", reason="POSIX signals")
@pytest.mark.parametrize("signame,code", [("SIGINT", 130), ("SIGTERM", 143)])
def test_real_cli_interruption_keeps_partial_evidence_and_no_result(tmp_path, signame, code):
    """REAL: a Python driver (not a bash background job, which ignores SIGINT)
    waits until it sees vvp among the CLI's descendants (``ps`` table), records
    every descendant PID, signals the CLI, and checks none of them remains. vvp
    runs with a relative ``sim.vvp`` argument, so a path-based ``pgrep`` alone
    could not see it."""
    output = tmp_path / "run"
    driver = subprocess.run([sys.executable, "-c", _SIGNAL_DRIVER, str(output), signame], capture_output=True,
                            text=True, timeout=90, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert driver.returncode == 0, driver.stderr
    report = json.loads(driver.stdout.strip().splitlines()[-1])
    assert report["vvp_seen"], report  # the signal really lands while vvp runs
    assert report["code"] == code and "no result written" in report["stderr"], report
    assert report["children_left"] == [], report  # every child seen before the signal is gone
    assert report["path_matches_left"] == [], report  # nothing naming the run directory remains
    inspection = rs.inspect_repair_run(output)
    assert not inspection.complete and "result.json" not in inspection.files
    kept = {Path(f).name for f in inspection.files}
    assert {"manifest.json", "public_task.json", "request.json", "response.json", "candidate.json",
            "candidate.v"} <= kept


# --- M3E2-R1-N2: the interruption message reports what was actually saved ---------

_BOUNDARY_DRIVER = """
import os, signal, sys, time
from pathlib import Path
from verilog_copilot import cli
mode, signame, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
real_run = cli.run_repair

def send():
    os.kill(os.getpid(), getattr(signal, signame))
    time.sleep(5)  # the handler raises at once; reaching the end means no signal arrived
    raise SystemExit("signal was not delivered")

def wrapped(*args, **kwargs):
    if mode == "before-run":
        send()
    outcome = real_run(*args, **kwargs)
    if mode == "result-altered":
        candidate = next(out.rglob("candidate.v"))
        candidate.write_bytes(candidate.read_bytes() + b"// altered")
    if mode in ("after-commit", "result-altered"):
        send()
    return outcome

calls = []
def first_print_signals(*args, **kwargs):
    calls.append(1)
    if len(calls) == 1:
        send()
    return print(*args, **kwargs)

cli.run_repair = wrapped
if mode == "while-printing":
    cli.print = first_print_signals  # module global shadows the builtin inside cli
sys.exit(cli.main(["repair", "--task", "adder4", "--sequence", "pass-first", "--output", str(out)]))
"""


@pytest.mark.skipif(os.name != "posix", reason="POSIX signals")
@pytest.mark.parametrize("mode,signame,code,needle", [
    ("after-commit", "SIGINT", 130, "already completed"),
    ("after-commit", "SIGTERM", 143, "already completed"),
    ("while-printing", "SIGINT", 130, "already completed"),
    ("before-run", "SIGTERM", 143, "no run directory at"),
    ("result-altered", "SIGINT", 130, "does not inspect complete"),
])
def test_interruption_message_matches_saved_state(tmp_path, mode, signame, code, needle):
    """DOUBLE (signal timing only): a wrapper around the real ``run_repair`` and
    real ``cli.main`` sends an actual signal to its own process at a controlled
    boundary. The run itself uses production defaults (real Icarus when present;
    a complete ``missing_tool`` run otherwise), so this runs in both environments."""
    output = tmp_path / "run"
    done = subprocess.run([sys.executable, "-c", _BOUNDARY_DRIVER, mode, signame, str(output)], capture_output=True,
                          text=True, timeout=120, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert done.returncode == code and needle in done.stderr, (done.returncode, done.stdout, done.stderr)
    if mode in ("after-commit", "while-printing"):
        assert "no result written" not in done.stderr
        assert rs.inspect_repair_run(output).complete  # the committed result is preserved
    elif mode == "result-altered":
        inspection = rs.inspect_repair_run(output)
        assert "result.json" in inspection.files and not inspection.complete
    else:
        assert not output.exists()
