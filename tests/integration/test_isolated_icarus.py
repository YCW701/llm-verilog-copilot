"""Live demo L3: qualification of the isolated Icarus worker on a real local
container runtime (Docker Desktop on the development Mac).

Skipped, with the reason shown, when the Docker CLI, the daemon or the locally
built worker image is unavailable, or when ``VC_ISOLATION_TESTS=off`` (to show
the skip path without stopping the runtime). These tests never build or pull an
image: build it explicitly first (``sandbox/Dockerfile``).

Only reviewed synthetic fixtures and trusted worker probes run here. The
registries enable exactly the LD-D5 profile; this suite's model-origin case
uses an altered, unqualified profile, so it never executes model-labelled bytes
(the live service path that does is tests/integration/test_live_verify_icarus.py).
"""

from __future__ import annotations

import os
import signal
import tempfile
from pathlib import Path

import pytest

from verilog_copilot import live_models as L
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.models import CandidateOrigin, FailureCategory, Verdict
from verilog_copilot.tools import isolated_simulation as V
from verilog_copilot.tools import isolation as I
from verilog_copilot.tools.icarus import find_tools
from verilog_copilot.tools.simulation import SimulationLimits, verify

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "adder4" / "candidates"
BUNDLE = local_fixtures.get_bundle("adder4")
LIMITS = V.IsolatedLimits(compile_timeout_s=10, simulation_timeout_s=3)

# Outcomes of the reviewed fixtures (identical under host M1 with Icarus 13.0).
EXPECTED = {
    "correct": (Verdict.PASS, FailureCategory.NONE),
    "syntax_error": (Verdict.FAIL, FailureCategory.COMPILE_ERROR),
    "wrong_behavior": (Verdict.FAIL, FailureCategory.TEST_MISMATCH),
    "hang_silent": (Verdict.UNKNOWN, FailureCategory.SIMULATION_TIMEOUT),
    "early_finish": (Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION),
    "fake_pass": (Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION),
    "hang": (Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION),
    "hierarchical_tamper": (Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION),
    "nonce_forgery": (Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION),
}


def _environment():
    if os.environ.get("VC_ISOLATION_TESTS") == "off":
        return None, "isolation tests disabled (VC_ISOLATION_TESTS=off)"
    runtime = I.find_docker()
    if runtime is None:
        return None, "no Docker CLI or daemon socket found"
    work = Path(tempfile.mkdtemp(prefix="vc-isolation-tests-"))
    try:
        profile = I.proposed_profile(runtime, work)
    except I.IsolationError as exc:
        return None, f"isolated worker unavailable: {exc}"
    return (runtime, profile, work), None


@pytest.fixture(scope="module")
def env():
    found, reason = _environment()
    if found is None:
        pytest.skip(f"SKIPPED: {reason}")
    runtime, profile, work = found
    yield found
    assert I.leftover_containers(runtime, work) == []  # nothing survives the module


def run_fixture(env, name, out_dir, *, origin=CandidateOrigin.TEAM_AUTHORED, limits=LIMITS):
    runtime, profile, _ = env
    result = V.verify_isolated((FIXTURES / f"{name}.v").read_bytes(), origin=origin, bundle=BUNDLE,
                               profile=profile, runtime=runtime, limits=limits, out_dir=out_dir)
    assert L.check_isolated_result(result, expected_checks=BUNDLE.expected_checks) == []
    return result


def test_this_hosts_profile_is_the_adopted_one(env):
    """LD-D5: on the qualified Mac the live profile reproduces the adopted digest,
    so the gate opens; on any other daemon/engine/image it would not."""
    _, profile, _ = env
    assert L.check_execution_profile(profile) == []
    if L.execution_profile_sha256(profile) not in L.QUALIFIED_EXECUTION_PROFILES:
        pytest.skip("SKIPPED: this runtime is not the LD-D5 qualified Mac; the gate stays closed here")
    assert L.execution_gate(profile) is None


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_reviewed_fixture_gets_its_expected_isolated_outcome(env, tmp_path, name):
    result = run_fixture(env, name, tmp_path)
    assert (result.verdict, result.failure_category) == EXPECTED[name]
    assert result.candidate_origin is CandidateOrigin.TEAM_AUTHORED
    if result.compile.process is not None:  # it ran: a receipt with the recorded limits and confirmed cleanup
        receipt = result.receipt
        assert receipt.cleanup_ok and receipt.enforced.network_disabled and receipt.enforced.swap_bytes == 0
        assert receipt.iverilog_version == env[1].iverilog_version
        for record in receipt.imported_files:
            assert (tmp_path / record.path).is_file()


@pytest.mark.parametrize("name", ["correct", "syntax_error", "wrong_behavior", "hang_silent"])
def test_isolated_outcomes_match_host_m1(env, tmp_path, name):
    tools = find_tools()
    if tools.missing:
        pytest.skip("SKIPPED: iverilog and/or vvp not found on PATH")
    host_dir = tmp_path / "host"
    host_dir.mkdir()
    host = verify(FIXTURES / f"{name}.v", BUNDLE, SimulationLimits(compile_timeout_s=10, simulation_timeout_s=3),
                  host_dir, tools, origin=CandidateOrigin.TEAM_AUTHORED)
    isolated_dir = tmp_path / "isolated"
    isolated_dir.mkdir()
    isolated = run_fixture(env, name, isolated_dir)
    assert (isolated.verdict, isolated.failure_category) == (host.verdict, host.failure_category)


@pytest.mark.parametrize("change", [dict(runtime_version="docker 0.0.0 linux/amd64"),
                                    dict(runtime=I.RUNTIME_PREFIX + "00000000-0000-0000-0000-000000000000")],
                         ids=["other-engine", "other-daemon"])
def test_a_profile_for_another_runtime_is_refused_by_the_actual_engine(env, tmp_path, change):
    import dataclasses
    runtime, profile, work = env
    claimed = dataclasses.replace(profile, **change)
    assert L.check_execution_profile(claimed) == []  # structurally valid, so only the live check can refuse it
    result = V.verify_isolated((FIXTURES / "correct.v").read_bytes(), origin=CandidateOrigin.TEAM_AUTHORED,
                               bundle=BUNDLE, profile=claimed, runtime=runtime, limits=LIMITS, out_dir=tmp_path)
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR and result.receipt is None
    assert "qualified on" in result.message and I.leftover_containers(runtime, work) == []


def test_the_profile_names_this_daemon_and_engine(env):
    runtime, profile, work = env
    assert profile.runtime == I.runtime_daemon(runtime, work) and profile.runtime.startswith(I.RUNTIME_PREFIX)
    assert profile.runtime_version == I.runtime_version(runtime, work)


def test_model_generated_rtl_under_an_unqualified_profile_never_reaches_the_runtime(env, tmp_path):
    """Model output is not run in this test suite: with an altered (unqualified)
    profile the gate refuses before any runtime call."""
    import dataclasses
    runtime, profile, work = env
    altered = dataclasses.replace(profile, pids_limit=32)
    result = V.verify_isolated((FIXTURES / "correct.v").read_bytes(), origin=CandidateOrigin.MODEL_GENERATED,
                               bundle=BUNDLE, profile=altered, runtime=runtime, limits=LIMITS, out_dir=tmp_path)
    assert (result.failure_category, result.blocked_reason) == (
        FailureCategory.EXECUTION_POLICY_BLOCKED, L.IsolationBlockedReason.PROFILE_UNQUALIFIED)
    assert result.compile.process is None and result.receipt is None and not list(tmp_path.iterdir())


# --- negative controls, each with a positive control under the same profile ------------------------


def probe(env, *command):
    runtime, profile, work = env
    data = I.run_worker(runtime, profile, ["probe", *command], work_dir=work)
    launch = data.pop("_launch")
    assert launch.cleanup_ok and launch.exit_code == 0
    return data


def test_only_loopback_networking_works(env):
    results = probe(env, "network")["results"]
    assert results["loopback"] == "connected"
    for target in ("external_ip", "external_dns_ip", "docker_desktop_host", "gateway", "bridge_gateway", "dns"):
        assert results[target].startswith("failed"), target


def test_identity_privileges_filesystem_and_environment(env, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0000000000000000")  # must not reach the worker
    data = probe(env, "identity")
    assert data["uid"] == data["euid"] == 10001 and data["gid"] == 10001
    status = data["status"]
    assert all(status[k] == "0000000000000000" for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"))
    assert (status["NoNewPrivs"], status["Seccomp"]) == ("1", "2")
    assert data["root_write"].startswith("refused")
    assert not any(name.startswith("ANTHROPIC") or name.startswith("DOCKER") for name in data["env_names"])
    assert set(data["env_names"]) <= {"HOME", "HOSTNAME", "LC_CTYPE", "PATH"}
    assert data["visible"]["/Users"] is False and data["visible"]["/var/run/docker.sock"] is False
    assert data["visible"]["/run/docker.sock"] is False
    assert not any(point.startswith("/Users") or "docker.sock" in point for point in data["mount_points"])
    assert (data["candidate_dir"], data["trusted_dir"]) == ([], [])


@pytest.mark.parametrize("mib,complete", [(200, True), (300, False)])
def test_scratch_is_capped_at_256_mib(env, mib, complete):
    data = probe(env, "scratch", str(mib))
    assert (data["written_mib"] == mib) is complete
    if not complete:
        assert data["written_mib"] <= 256 and "errno 28" in data["error"]


@pytest.mark.parametrize("count,complete", [(30, True), (100, False)])
def test_processes_are_capped_at_64(env, count, complete):
    data = probe(env, "pids", str(count))
    assert (data["started"] == count) is complete
    if not complete:
        assert data["started"] < 64 and data["error"]


@pytest.mark.parametrize("mib,killed", [(400, False), (600, True)])
def test_memory_is_capped_at_512_mib_without_swap(env, tmp_path, mib, killed):
    runtime, profile, _ = env
    mounts = {key: tmp_path / key for key in I.MOUNT_TARGETS}
    for path in mounts.values():
        path.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    outcome = I.launch(runtime, profile, mounts=mounts, command=["probe", "memory", str(mib)],
                       wall_deadline_s=120.0, max_stdout_bytes=1 << 20, work_dir=work)
    assert outcome.cleanup_ok and outcome.refused == []
    assert outcome.oom_killed is killed and (outcome.exit_code == 0) is not killed


# --- deadlines, interruption and cleanup -------------------------------------------------------------


def test_a_host_deadline_overrun_kills_and_removes_the_worker(env, tmp_path, monkeypatch):
    monkeypatch.setattr(V, "LAUNCH_OVERHEAD_S", -20.5)
    monkeypatch.setattr(V, "VERSION_PROBES_S", 0.0)
    # Host wall deadline 2 + 30 + 0 - 20.5 = 11.5 s, shorter than the worker's 30 s simulation deadline.
    limits = V.IsolatedLimits(compile_timeout_s=2, simulation_timeout_s=30)
    result = run_fixture(env, "hang_silent", tmp_path, limits=limits)
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR
    assert "wall-clock deadline" in result.message and result.receipt.cleanup_ok
    assert I.leftover_containers(env[0], env[2]) == []


def test_an_interrupted_verification_leaves_no_container(env, tmp_path):
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGALRM, interrupt)
    try:
        signal.setitimer(signal.ITIMER_REAL, 1.5)  # during the simulation of a silent hang
        with pytest.raises(KeyboardInterrupt):
            run_fixture(env, "hang_silent", tmp_path, limits=V.IsolatedLimits(compile_timeout_s=10,
                                                                                simulation_timeout_s=20))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    assert I.leftover_containers(env[0], env[2]) == []
