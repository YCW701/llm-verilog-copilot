"""Live demo L3: isolated-worker launch and isolated verification, with a fake
Docker CLI (no container runtime, no Icarus, no network needed).

The real-runtime qualification lives in tests/integration/test_isolated_icarus.py.
"""

from __future__ import annotations

import base64
import dataclasses
import errno
import hashlib
import json
import os
from pathlib import Path

import pytest

from verilog_copilot import live_models as L
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.models import CandidateOrigin, FailureCategory, ProcessResult, StageStatus, Verdict
from verilog_copilot.tools import isolated_simulation as V
from verilog_copilot.tools import isolation as I

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "adder4" / "candidates"
BUNDLE = local_fixtures.get_bundle("adder4")
DIGEST = "b" * 64
IMAGE_ENV = ["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"]
PROFILE = L.ExecutionProfile(profile_id=I.PROPOSED_PROFILE_ID, policy_version=L.EXECUTION_POLICY_VERSION,
                             runtime=I.RUNTIME_PREFIX + "test-daemon-id", runtime_version="docker 29.9.3 linux/arm64",
                             image_digest=DIGEST, iverilog_version="Icarus Verilog version 11.0 (stable) ()",
                             vvp_version="Icarus Verilog runtime version 11.0 (stable) ()")
RUNTIME = I.DockerRuntime("/opt/fake/docker", "unix:///tmp/fake.sock")
LIMITS = V.IsolatedLimits(compile_timeout_s=10, simulation_timeout_s=3)


def fixture(name):
    return (FIXTURES / f"{name}.v").read_bytes()


# --- create flags and the inspection check ---------------------------------------------------------


MOUNTS = {"candidate": Path("/stage/candidate"), "trusted": Path("/stage/trusted")}


def test_create_argv_applies_every_control():
    argv = I.create_argv(PROFILE, name="vc-iso-x", mounts=MOUNTS, command=["verify"])
    joined = " ".join(argv)
    for flag in ("--pull never", "--network none", "--read-only", "--user 10001:10001", "--cap-drop ALL",
                 "--security-opt no-new-privileges", "--cpus 1", "--memory 536870912b",
                 "--memory-swap 536870912b", "--pids-limit 64", "--ipc none",
                 "--tmpfs /scratch:rw,nosuid,nodev,noexec,size=268435456,mode=1777",
                 "type=bind,src=/stage/candidate,dst=/work/candidate,readonly",
                 "type=bind,src=/stage/trusted,dst=/work/trusted,readonly"):
        assert flag in joined
    assert argv[-2:] == [f"sha256:{DIGEST}", "verify"]
    assert "--env" not in argv and "-e" not in argv and "--privileged" not in argv


def test_create_argv_requires_exactly_the_two_mounts():
    with pytest.raises(I.IsolationError):
        I.create_argv(PROFILE, name="x", mounts={"candidate": Path("/a")}, command=[])


def good_info():
    return {
        "Image": f"sha256:{DIGEST}",
        "Config": {"User": "10001:10001", "Env": list(IMAGE_ENV), "Entrypoint": list(I.WORKER_ENTRYPOINT)},
        "HostConfig": {
            "Privileged": False, "Runtime": "runc", "Devices": [], "DeviceRequests": None, "NetworkMode": "none",
            "PortBindings": {}, "Links": None, "ExtraHosts": None, "PidMode": "", "IpcMode": "none",
            "UTSMode": "", "UsernsMode": "", "CgroupnsMode": "private", "ReadonlyRootfs": True,
            "CapDrop": ["ALL"], "CapAdd": None, "SecurityOpt": ["no-new-privileges"], "NanoCpus": 1_000_000_000,
            "Memory": 536870912, "MemorySwap": 536870912, "PidsLimit": 64, "OomKillDisable": False,
            "Tmpfs": {"/scratch": I.scratch_options(PROFILE)}, "Binds": None, "VolumesFrom": None,
            "Mounts": [{"Type": "bind", "Source": "/stage/candidate", "Target": "/work/candidate", "ReadOnly": True},
                       {"Type": "bind", "Source": "/stage/trusted", "Target": "/work/trusted", "ReadOnly": True}],
        },
    }


def test_a_matching_container_yields_its_recorded_limits():
    enforced, problems = I.check_container(good_info(), PROFILE, mounts=MOUNTS, image_env=IMAGE_ENV,
                                           wall_deadline_s=63.0)
    assert problems == []
    assert enforced == L.EnforcedLimits(1.0, 536870912, 0, 64, 268435456, 63.0, True, True, True, True, True)


def _set(path, value):
    def change(info):
        target = info
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
    return change


MUTATIONS = {
    "other image": _set(("Image",), "sha256:" + "c" * 64),
    "privileged": _set(("HostConfig", "Privileged"), True),
    "other runtime": _set(("HostConfig", "Runtime"), "sysbox-runc"),
    "private ipc": _set(("HostConfig", "IpcMode"), "private"),
    "device": _set(("HostConfig", "Devices"), [{"PathOnHost": "/dev/kvm"}]),
    "bridge network": _set(("HostConfig", "NetworkMode"), "bridge"),
    "published port": _set(("HostConfig", "PortBindings"), {"80/tcp": [{}]}),
    "extra host": _set(("HostConfig", "ExtraHosts"), ["host.docker.internal:host-gateway"]),
    "host pid": _set(("HostConfig", "PidMode"), "host"),
    "host ipc": _set(("HostConfig", "IpcMode"), "host"),
    "writable root": _set(("HostConfig", "ReadonlyRootfs"), False),
    "root user": _set(("Config", "User"), "0:0"),
    "capability added": _set(("HostConfig", "CapAdd"), ["NET_RAW"]),
    "capabilities kept": _set(("HostConfig", "CapDrop"), []),
    "new privileges": _set(("HostConfig", "SecurityOpt"), []),
    "seccomp unconfined": _set(("HostConfig", "SecurityOpt"), ["no-new-privileges", "seccomp=unconfined"]),
    "more cpu": _set(("HostConfig", "NanoCpus"), 2_000_000_000),
    "more memory": _set(("HostConfig", "Memory"), 1 << 30),
    "swap": _set(("HostConfig", "MemorySwap"), 1 << 30),
    "more pids": _set(("HostConfig", "PidsLimit"), 0),
    "oom killer disabled": _set(("HostConfig", "OomKillDisable"), True),
    "bigger scratch": _set(("HostConfig", "Tmpfs"), {"/scratch": "rw,size=1073741824"}),
    "extra bind": _set(("HostConfig", "Binds"), ["/Users:/host"]),
    "writable mount": lambda info: info["HostConfig"]["Mounts"][0].update(ReadOnly=False),
    "home mount": lambda info: info["HostConfig"]["Mounts"].append(
        {"Type": "bind", "Source": "/Users/someone", "Target": "/home", "ReadOnly": True}),
    "runtime socket": lambda info: info["HostConfig"]["Mounts"].__setitem__(
        1, {"Type": "bind", "Source": "/var/run/docker.sock", "Target": "/work/trusted", "ReadOnly": True}),
    "extra env": lambda info: info["Config"]["Env"].append("ANTHROPIC_API_KEY=x"),
    "other entrypoint": _set(("Config", "Entrypoint"), ["/bin/sh"]),
    "malformed": lambda info: info.pop("HostConfig"),
}


@pytest.mark.parametrize("mutation", list(MUTATIONS))
def test_every_deviation_from_the_profile_is_refused(mutation):
    info = good_info()
    MUTATIONS[mutation](info)
    enforced, problems = I.check_container(info, PROFILE, mounts=MOUNTS, image_env=IMAGE_ENV, wall_deadline_s=63.0)
    assert enforced is None and problems


# --- the CLI environment and discovery ---------------------------------------------------------------


def test_the_docker_cli_never_sees_the_host_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0000000000000000")
    env = RUNTIME.env(tmp_path)
    assert set(env) == {"PATH", "LC_ALL", "LANG", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CLI_HINTS"}
    assert env["DOCKER_CONFIG"] == str(tmp_path) and "/opt/fake" in env["PATH"]


def test_no_runtime_without_a_cli(tmp_path):
    assert I.find_docker(cli=str(tmp_path / "missing-docker")) is None


# --- launch sequencing with a fake CLI ---------------------------------------------------------------


def _proc(exit_code=0, timed_out=False, truncated=False):
    return ProcessResult(["docker"], "/", None if timed_out else exit_code, None, 0.01, timed_out, "o", "e",
                         0, 0, truncated, False)


class FakeDocker:
    """Scripted Docker CLI: records every call; ``start`` may time out or raise."""

    def __init__(self, *, info=None, start_stdout=b"{}", start=None, state=None, create_ok=True, ps_after=b"",
                 create=None, clock=None, version=b"29.9.3 linux/arm64\n", daemon=b"test-daemon-id\n"):
        self.version, self.daemon = version, daemon
        self.calls, self.info = [], info if info is not None else good_info()
        self.timeouts, self.create, self.clock = [], create, clock
        self.start_stdout, self.start, self.create_ok = start_stdout, start, create_ok
        self.state = state if state is not None else {"ExitCode": 0, "OOMKilled": False}
        self.ps_after = ps_after

    def __call__(self, runtime, args, *, work_dir, timeout_s=60.0, max_bytes=0, name="docker"):
        self.calls.append(args[0] if args[0] not in ("container", "image") else f"{args[0]} {args[1]}")
        self.timeouts.append((self.calls[-1], timeout_s))
        if self.clock is not None:  # each pre-start call uses its whole allowance
            self.clock.spend(self.calls[-1], timeout_s)
        if args[0] == "version":
            return I.CliResult(_proc(), self.version, b"")
        if args[0] == "info":
            return I.CliResult(_proc(), self.daemon, b"")
        if args[:2] == ["image", "inspect"]:
            return I.CliResult(_proc(), json.dumps(IMAGE_ENV).encode(), b"")
        if args[0] == "create":
            if self.create is not None:
                return self.create()
            return I.CliResult(_proc(0 if self.create_ok else 1), b"id\n", b"")
        if args[:2] == ["container", "inspect"] and "--format" not in args:
            return I.CliResult(_proc(), json.dumps([self.info]).encode(), b"")
        if args[:2] == ["container", "inspect"]:
            return I.CliResult(_proc(), json.dumps(self.state).encode(), b"")
        if args[0] == "start":
            if self.start is not None:
                return self.start()
            return I.CliResult(_proc(), self.start_stdout, b"")
        if args[0] == "rm":
            return I.CliResult(_proc(), b"", b"")
        if args[0] == "ps":
            return I.CliResult(_proc(), self.ps_after, b"")
        raise AssertionError(args)


def _launch(monkeypatch, tmp_path, fake, **kw):
    monkeypatch.setattr(I, "docker", fake)
    return I.launch(RUNTIME, PROFILE, mounts=MOUNTS, command=["verify"], wall_deadline_s=63.0,
                    max_stdout_bytes=1 << 20, work_dir=tmp_path, **kw)


def test_a_normal_launch_runs_then_always_removes(monkeypatch, tmp_path):
    fake = FakeDocker()
    outcome = _launch(monkeypatch, tmp_path, fake)
    assert fake.calls == ["info", "version", "image inspect", "create", "container inspect", "start",
                          "container inspect", "rm", "ps"]
    assert outcome.cleanup_ok and outcome.exit_code == 0 and outcome.refused == []


def test_a_refused_inspection_never_starts_but_still_removes(monkeypatch, tmp_path):
    info = good_info()
    info["HostConfig"]["Privileged"] = True
    fake = FakeDocker(info=info)
    outcome = _launch(monkeypatch, tmp_path, fake)
    assert "start" not in fake.calls and fake.calls[-2:] == ["rm", "ps"] and outcome.refused


def test_a_failed_create_still_removes(monkeypatch, tmp_path):
    fake = FakeDocker(create_ok=False)
    outcome = _launch(monkeypatch, tmp_path, fake)
    assert outcome.refused and "start" not in fake.calls and fake.calls[-2:] == ["rm", "ps"]


def test_a_host_deadline_overrun_is_reported_and_removed(monkeypatch, tmp_path):
    fake = FakeDocker(start=lambda: I.CliResult(_proc(timed_out=True), b"", b""))
    outcome = _launch(monkeypatch, tmp_path, fake)
    assert outcome.timed_out and outcome.cleanup_ok and fake.calls[-2:] == ["rm", "ps"]


def test_an_interruption_during_the_run_still_removes(monkeypatch, tmp_path):
    def interrupt():
        raise KeyboardInterrupt
    fake = FakeDocker(start=interrupt)
    with pytest.raises(KeyboardInterrupt):
        _launch(monkeypatch, tmp_path, fake)
    assert fake.calls[-2:] == ["rm", "ps"]


def test_an_interrupted_create_is_still_followed_by_removal(monkeypatch, tmp_path):
    def interrupt():
        raise KeyboardInterrupt  # the daemon may already have created the container
    fake = FakeDocker(create=interrupt)
    with pytest.raises(KeyboardInterrupt):
        _launch(monkeypatch, tmp_path, fake)
    assert fake.calls[-2:] == ["rm", "ps"]


class SpendingClock:
    """time.monotonic for launch, where the listed Docker CLI calls use their whole timeout."""

    def __init__(self, slow=None):
        self.now, self.slow = 1000.0, slow

    def __call__(self):
        return self.now

    def spend(self, call, timeout_s):
        if self.slow is None or call in self.slow:
            self.now += timeout_s


def test_a_hung_runtime_stops_the_launch_at_its_deadline(monkeypatch, tmp_path):
    clock = SpendingClock()  # every call hangs until its timeout
    monkeypatch.setattr(I.time, "monotonic", clock)
    fake = FakeDocker(clock=clock)
    outcome = _launch(monkeypatch, tmp_path, fake)  # wall deadline 63 s
    assert sum(t for _, t in fake.timeouts) <= 63.0 + 1e-6  # info 60 s, version the 3 s left, then nothing
    assert outcome.timed_out and "create" not in fake.calls and outcome.cleanup_ok is False


def test_a_slow_runtime_after_create_cannot_stretch_a_launch_past_its_bound(monkeypatch, tmp_path):
    clock = SpendingClock(slow={"image inspect", "create", "container inspect", "start"})
    monkeypatch.setattr(I.time, "monotonic", clock)
    fake = FakeDocker(clock=clock)
    outcome = _launch(monkeypatch, tmp_path, fake)
    pre, cleanup = fake.timeouts[:-3], fake.timeouts[-3:]
    assert sum(t for call, t in pre if call in clock.slow) <= 63.0 + 1e-6
    assert [call for call, _ in cleanup] == ["container inspect", "rm", "ps"]
    assert all(t == I.CLEANUP_CALL_TIMEOUT_S for _, t in cleanup)
    assert outcome.timed_out and "start" not in fake.calls


def test_cleanup_calls_have_their_own_fixed_allowance(monkeypatch, tmp_path):
    fake = FakeDocker()
    _launch(monkeypatch, tmp_path, fake)
    assert [t for call, t in fake.timeouts[-3:]] == [I.CLEANUP_CALL_TIMEOUT_S] * 3
    assert I.CLEANUP_ALLOWANCE_S == 3 * I.CLEANUP_CALL_TIMEOUT_S
    pre = [t for _, t in fake.timeouts[:-3]]
    starts = [t for call, t in fake.timeouts if call == "start"]
    assert all(t <= max(I.CLI_TIMEOUT_S, 63.0) for t in pre) and starts == [pytest.approx(63.0, abs=1.0)]


def test_a_container_still_listed_after_removal_is_a_cleanup_failure(monkeypatch, tmp_path):
    outcome = _launch(monkeypatch, tmp_path, FakeDocker(ps_after=b"abc123\n"))
    assert outcome.cleanup_ok is False


# --- verify_isolated: gate, refusals and envelope handling (fake launch) ----------------------------


def _verify(monkeypatch, tmp_path, candidate=None, *, origin=CandidateOrigin.TEAM_AUTHORED, launch=None,
            profile=PROFILE, runtime=RUNTIME):
    def no_launch(*args, **kwargs):
        raise AssertionError("the worker must not be launched")
    monkeypatch.setattr(I, "launch", launch or no_launch)
    out = tmp_path / "out"
    out.mkdir(exist_ok=True)
    result = V.verify_isolated(candidate if candidate is not None else fixture("correct"), origin=origin,
                               bundle=BUNDLE, profile=profile, runtime=runtime, limits=LIMITS, out_dir=out)
    assert L.check_isolated_result(result, expected_checks=BUNDLE.expected_checks) == []
    return result


def test_model_generated_rtl_under_an_unqualified_profile_is_refused_before_any_runtime_call(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, origin=CandidateOrigin.MODEL_GENERATED)  # PROFILE is not qualified
    assert (result.verdict, result.failure_category, result.blocked_reason) == (
        Verdict.UNKNOWN, FailureCategory.EXECUTION_POLICY_BLOCKED, L.IsolationBlockedReason.PROFILE_UNQUALIFIED)
    assert result.compile.process is None and result.receipt is None
    assert result.candidate_origin is CandidateOrigin.MODEL_GENERATED


# --- registry enablement (DECISIONS LD-D5) ---------------------------------------------------------

ADOPTED_DIGEST = "f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952"
ADOPTED_PROFILE = L.ExecutionProfile(
    profile_id="docker-desktop-icarus-v1", policy_version="1",
    runtime="docker-desktop daemon a891c321-e764-4601-9158-4ccb514bb081",
    runtime_version="docker 29.9.3 linux/arm64",
    image_digest="bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a",
    iverilog_version="Icarus Verilog version 11.0 (stable) ()",
    vvp_version="Icarus Verilog runtime version 11.0 (stable) ()")


def test_the_registries_hold_exactly_the_ld_d5_policy_and_profile():
    assert L.ADOPTED_EXECUTION_POLICIES == frozenset({L.EXECUTION_POLICY_VERSION}) == frozenset({"1"})
    assert L.QUALIFIED_EXECUTION_PROFILES == frozenset({ADOPTED_DIGEST})
    assert L.check_execution_profile(ADOPTED_PROFILE) == []
    assert L.execution_profile_sha256(ADOPTED_PROFILE) == ADOPTED_DIGEST
    assert L.execution_gate(ADOPTED_PROFILE) is None


PROFILE_CHANGES = {
    "other daemon": dict(runtime=I.RUNTIME_PREFIX + "00000000-0000-0000-0000-000000000000"),
    "upgraded engine": dict(runtime_version="docker 29.9.4 linux/arm64"),
    "other platform": dict(runtime_version="docker 29.9.3 linux/amd64"),
    "other image": dict(image_digest="c" * 64),
    "other iverilog": dict(iverilog_version="Icarus Verilog version 12.0 (stable) ()"),
    "other vvp": dict(vvp_version="Icarus Verilog runtime version 12.0 (stable) ()"),
    "other profile id": dict(profile_id="docker-desktop-icarus-v2"),
    "lower memory": dict(memory_bytes=256 * 1024 * 1024),
    "fewer processes": dict(pids_limit=32),
    "smaller scratch": dict(scratch_bytes=128 * 1024 * 1024),
    "half a cpu": dict(cpus=0.5),
    "other policy version": dict(policy_version="2"),
    "network": dict(network="bridge"),
}


@pytest.mark.parametrize("change", list(PROFILE_CHANGES))
def test_any_change_to_the_adopted_profile_is_refused(change):
    """Even a stricter setting changes the digest, so it needs its own qualification."""
    changed = dataclasses.replace(ADOPTED_PROFILE, **PROFILE_CHANGES[change])
    assert L.execution_gate(changed) is L.IsolationBlockedReason.PROFILE_UNQUALIFIED


def test_model_generated_bytes_under_the_adopted_profile_reach_the_isolated_launcher(monkeypatch, tmp_path):
    """The enabled path, with a fake launcher: nothing executes. Any bytes are
    eligible (not only reviewed fixtures), the origin stays model_generated, and
    the verdict still comes from the host's checker rule."""
    launched = []

    def launch(*args, **kwargs):
        launched.append(kwargs["command"])
        return scripted_launch(passing)(*args, **kwargs)
    bytes_ = fixture("correct") + b"\n// model output, not a reviewed fixture\n"
    monkeypatch.setattr(I, "launch", launch)
    out = tmp_path / "out"
    out.mkdir()
    result = V.verify_isolated(bytes_, origin=CandidateOrigin.MODEL_GENERATED, bundle=BUNDLE, profile=ADOPTED_PROFILE,
                               runtime=RUNTIME, limits=LIMITS, out_dir=out)
    assert len(launched) == 1 and result.blocked_reason is None
    assert (result.verdict, result.candidate_origin) == (Verdict.PASS, CandidateOrigin.MODEL_GENERATED)
    assert result.receipt.profile_sha256 == ADOPTED_DIGEST
    assert L.check_isolated_result(result, expected_checks=BUNDLE.expected_checks) == []


def test_model_generated_bytes_failing_the_screen_never_launch_even_when_enabled(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, fixture("hierarchical_tamper"), origin=CandidateOrigin.MODEL_GENERATED,
                     profile=ADOPTED_PROFILE)
    assert result.failure_category is FailureCategory.CANDIDATE_POLICY_VIOLATION and result.receipt is None


def test_unreviewed_team_authored_bytes_stay_refused_under_the_adopted_profile(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, fixture("correct") + b"\n// edited\n", profile=ADOPTED_PROFILE)
    assert result.failure_category is FailureCategory.EXECUTION_POLICY_BLOCKED and result.receipt is None


def test_m1_verify_still_refuses_model_generated_rtl(tmp_path):
    from verilog_copilot.tools.icarus import IcarusTools
    from verilog_copilot.tools.simulation import SimulationLimits, verify
    tools = IcarusTools(iverilog="/nonexistent/iverilog", vvp="/nonexistent/vvp")
    candidate = tmp_path / "candidate.v"
    candidate.write_bytes(fixture("correct"))
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    result = verify(candidate, BUNDLE, SimulationLimits(), run_dir, tools, origin=CandidateOrigin.MODEL_GENERATED)
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.EXECUTION_POLICY_BLOCKED)
    assert result.compile.process is None and result.simulation.process is None


def test_unreviewed_team_authored_bytes_are_refused(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, fixture("correct") + b"\n// edited\n")
    assert result.failure_category is FailureCategory.EXECUTION_POLICY_BLOCKED and result.receipt is None


@pytest.mark.parametrize("profile,runtime,reason", [
    (None, RUNTIME, L.IsolationBlockedReason.RUNTIME_UNAVAILABLE),
    (PROFILE, None, L.IsolationBlockedReason.RUNTIME_UNAVAILABLE),
    (dataclasses.replace(PROFILE, network="bridge"), RUNTIME, L.IsolationBlockedReason.PROFILE_UNQUALIFIED),
    (dataclasses.replace(PROFILE, memory_bytes=1 << 30), RUNTIME, L.IsolationBlockedReason.PROFILE_UNQUALIFIED),
])
def test_no_runtime_or_a_weaker_profile_is_refused(monkeypatch, tmp_path, profile, runtime, reason):
    result = _verify(monkeypatch, tmp_path, profile=profile, runtime=runtime)
    assert result.blocked_reason is reason and result.compile.process is None


def test_a_screened_fixture_is_rejected_without_a_launch(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, fixture("hierarchical_tamper"))
    assert (result.verdict, result.failure_category) == (Verdict.FAIL, FailureCategory.CANDIDATE_POLICY_VIOLATION)


def _b64(data):
    return base64.b64encode(data).decode()


def stage_record(tool, *, exit_code=0, stdout=b"", stderr=b"", timed_out=False, signal=None, argv=None):
    return {"argv": argv or [tool, "x"], "exit_code": None if timed_out or signal else exit_code, "signal": signal,
            "timed_out": timed_out, "spawn_error": None, "duration_s": 0.1, "stdout_b64": _b64(stdout),
            "stderr_b64": _b64(stderr), "stdout_bytes": len(stdout), "stderr_bytes": len(stderr),
            "stdout_truncated": False, "stderr_truncated": False}


def envelope(*, compile_record=None, simulation=None, compiled=True, **extra):
    data = {"worker": "icarus-worker", "worker_version": "1", "mode": "verify",
            "iverilog_version": PROFILE.iverilog_version, "vvp_version": PROFILE.vvp_version,
            "compile": compile_record or stage_record("iverilog"), "compiled_output": compiled,
            "simulation": simulation}
    data.update(extra)
    return (json.dumps(data) + "\n").encode()


ENFORCED = L.EnforcedLimits(1.0, 536870912, 0, 64, 268435456, 63.0, True, True, True, True, True)


def scripted_launch(stdout=b"", **fields):
    """A fake launch that echoes the host's nonce into a passing checker line
    unless ``stdout`` is given."""
    def launch(runtime, profile, *, mounts, command, wall_deadline_s, max_stdout_bytes, work_dir):
        nonce = command[command.index("--nonce") + 1]
        body = stdout
        if callable(body):
            body = body(nonce)
        values = dict(stdout=body, exit_code=0, oom_killed=False, enforced=ENFORCED, cleanup_ok=True, started=True,
                      attach=_proc())
        values.update(fields)
        return I.LaunchResult(**values)
    return launch


def passing(nonce):
    line = f"CHECKER_RESULT nonce={nonce} checks=256 errors=0\n".encode()
    return envelope(simulation=stage_record("vvp", stdout=line))


def test_a_passing_worker_yields_a_receipted_pass(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(passing))
    assert (result.verdict, result.failure_category) == (Verdict.PASS, FailureCategory.NONE)
    receipt = result.receipt
    assert receipt.enforced == ENFORCED and receipt.cleanup_ok and receipt.issued_by == "host"
    assert sorted(r.path for r in receipt.imported_files) == sorted(
        [*L.stage_logs("compile"), *L.stage_logs("simulation")])
    assert receipt.profile_sha256 == L.execution_profile_sha256(PROFILE)
    assert (tmp_path / "out" / "simulation.stdout.log").read_bytes().startswith(b"CHECKER_RESULT")


def test_the_verdict_comes_from_the_host_rule_not_the_worker(monkeypatch, tmp_path):
    forged = envelope(simulation=stage_record("vvp", stdout=b"CHECKER_RESULT nonce=0000 checks=256 errors=0\n"),
                      verdict="pass", category="none")
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(forged))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.CHECKER_INCONCLUSIVE)


def test_compile_failure_and_simulation_timeout_follow_m1(monkeypatch, tmp_path):
    failed = envelope(compile_record=stage_record("iverilog", exit_code=1, stderr=b"syntax error"), compiled=False)
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(failed))
    assert (result.verdict, result.failure_category) == (Verdict.FAIL, FailureCategory.COMPILE_ERROR)
    assert sorted(r.path for r in result.receipt.imported_files) == sorted(L.stage_logs("compile"))
    second = tmp_path / "second"
    second.mkdir()
    hung = envelope(simulation=stage_record("vvp", timed_out=True))
    result = _verify(monkeypatch, second, launch=scripted_launch(hung))
    assert (result.verdict, result.failure_category, result.simulation.status) == (
        Verdict.UNKNOWN, FailureCategory.SIMULATION_TIMEOUT, StageStatus.TIMEOUT)


def test_a_negative_exit_code_is_canonicalized_to_a_signal(monkeypatch, tmp_path):
    record = stage_record("vvp")
    record["exit_code"] = -9
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(envelope(simulation=record)))
    assert result.simulation.process.signal == 9 and result.simulation.process.exit_code is None
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR


ENVELOPE_FAULTS = {
    "not json": dict(stdout=b"{not json"),
    "two lines": dict(stdout=passing),
    "wrong worker": dict(stdout=b'{"worker": "other", "worker_version": "1"}\n'),
    "invalid base64": dict(stdout=envelope(compile_record=dict(stage_record("iverilog"), stdout_b64="***"))),
    "wrong tool": dict(stdout=envelope(compile_record=stage_record("iverilog", argv=["/bin/sh", "-c", "x"]))),
    "version mismatch": dict(stdout=envelope(iverilog_version="Icarus Verilog version 99")),
    "oversized log": dict(stdout=lambda n: envelope(simulation=stage_record("vvp", stdout=b"x" * (2 << 20)))),
    "truncated output": dict(stdout=passing, stdout_truncated=True),
    "host deadline": dict(stdout=b"", timed_out=True),
    "oom kill": dict(stdout=b"", exit_code=137, oom_killed=True),
    "worker crash": dict(stdout=b"", exit_code=1),
    "cleanup unconfirmed": dict(stdout=passing, cleanup_ok=False),
}


@pytest.mark.parametrize("fault", list(ENVELOPE_FAULTS))
def test_every_worker_or_runtime_fault_is_an_infrastructure_error(monkeypatch, tmp_path, fault):
    fields = dict(ENVELOPE_FAULTS[fault])
    if fault == "two lines":
        fields["stdout"] = lambda n: passing(n) + passing(n)
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(**fields))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR)
    assert result.receipt is not None and result.receipt.issued_by == "host"


def test_a_refused_launch_is_an_infrastructure_error_without_a_receipt(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(refused=["the container has a network"],
                                                                     enforced=None))
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR and result.receipt is None


def test_a_deadline_before_the_worker_started_is_an_infrastructure_error_without_a_receipt(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(timed_out=True, enforced=None))
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR and result.receipt is None
    assert "before the worker started" in result.message


# --- review M3L3-R1: C1 attach/capture, I1 identity, I2 cleanup, I3 worker facts, N1 output dir ----


class PipelineDocker(FakeDocker):
    """The whole launch over a fake CLI whose identity matches the profile: the
    created container echoes its mounts, and the worker prints a passing line
    with the host's nonce. ``fault`` breaks one step."""

    def __init__(self, fault=None, **kw):
        super().__init__(**kw)
        self.fault = fault

    def __call__(self, runtime, args, **kw):
        if args[0] == "create":
            binds = []
            for index, arg in enumerate(args):
                if arg == "--mount":
                    options = dict(part.split("=", 1) for part in args[index + 1].split(",") if "=" in part)
                    binds.append({"Type": "bind", "Source": options["src"], "Target": options["dst"], "ReadOnly": True})
            self.info["HostConfig"]["Mounts"] = binds
            self.start_stdout = passing(args[args.index("--nonce") + 1])
        state_read = args[:2] == ["container", "inspect"] and "--format" in args
        if state_read and self.fault in ("state-io", "interrupt-then-state-io"):
            self.calls.append("container inspect")
            raise PermissionError("scripted state read failure")
        if args[0] == "start" and self.fault == "interrupt-then-state-io":
            self.calls.append("start")
            raise KeyboardInterrupt
        if args[0] == "rm" and self.fault == "rm-io":
            self.calls.append("rm")
            raise PermissionError("scripted removal failure")
        if args[0] == "ps" and self.fault == "ps-io":
            self.calls.append("ps")
            raise PermissionError("scripted confirmation failure")
        if args[0] == "rm" and self.fault in ("interrupt-in-cleanup", "two-interrupts"):
            self.calls.append("rm")
            raise KeyboardInterrupt("second")
        if args[0] == "start" and self.fault == "two-interrupts":
            self.calls.append("start")
            raise KeyboardInterrupt("first")
        result = super().__call__(runtime, args, **kw)
        if args[0] == "start":
            faults = {"capture": dict(capture_errors=["scripted capture close error"]), "cli-exit": dict(exit_code=125),
                      "cli-signal": dict(exit_code=None, signal=9), "spawn": dict(exit_code=None, spawn_error="E")}
            if self.fault in faults:
                result.process = dataclasses.replace(result.process, **faults[self.fault])
        return result


def pipeline(monkeypatch, tmp_path, fake, profile=PROFILE):
    monkeypatch.setattr(I, "docker", fake)
    out = tmp_path / "out"
    out.mkdir()
    result = V.verify_isolated(fixture("correct"), origin=CandidateOrigin.TEAM_AUTHORED, bundle=BUNDLE,
                               profile=profile, runtime=RUNTIME, limits=LIMITS, out_dir=out)
    assert L.check_isolated_result(result, expected_checks=BUNDLE.expected_checks) == []
    return result


def test_the_full_pipeline_control_passes(monkeypatch, tmp_path):
    assert pipeline(monkeypatch, tmp_path, PipelineDocker()).verdict is Verdict.PASS


@pytest.mark.parametrize("fault", ["capture", "cli-exit", "cli-signal", "spawn"])
def test_a_failed_host_attach_or_capture_is_never_a_pass(monkeypatch, tmp_path, fault):
    result = pipeline(monkeypatch, tmp_path, PipelineDocker(fault))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR)
    assert "attach" in result.message and result.receipt is not None


@pytest.mark.parametrize("fields", [dict(attach=None), dict(started=False)], ids=["no-attach-record", "not-started"])
def test_a_launch_without_attach_evidence_is_never_a_pass(monkeypatch, tmp_path, fields):
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(passing, **fields))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR)


@pytest.mark.parametrize("kw", [dict(version=b"999.0.0 linux/amd64\n"), dict(version=b"29.9.4 linux/arm64\n"),
                                dict(daemon=b"another-daemon\n"), dict(daemon=b"\n")],
                         ids=["other-platform", "upgraded-engine", "other-daemon", "no-daemon-id"])
def test_a_runtime_other_than_the_profiled_one_is_refused_before_create(monkeypatch, tmp_path, kw):
    fake = PipelineDocker(**kw)
    result = pipeline(monkeypatch, tmp_path, fake)
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR and result.receipt is None
    assert "create" not in fake.calls and "start" not in fake.calls


def test_a_profile_claiming_another_engine_is_refused(monkeypatch, tmp_path):
    claimed = dataclasses.replace(PROFILE, runtime_version="docker 0.0.0 linux/amd64")
    fake = PipelineDocker()
    result = pipeline(monkeypatch, tmp_path, fake, profile=claimed)
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR and "create" not in fake.calls


@pytest.mark.parametrize("fault", ["state-io", "rm-io", "ps-io"])
def test_each_cleanup_step_is_attempted_despite_the_others_failing(monkeypatch, tmp_path, fault):
    fake = PipelineDocker(fault)
    result = pipeline(monkeypatch, tmp_path, fake)
    assert fake.calls[-3:] == ["container inspect", "rm", "ps"]
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR and result.receipt.cleanup_ok is False


def test_a_cleanup_failure_never_replaces_an_interruption(monkeypatch, tmp_path):
    fake = PipelineDocker("interrupt-then-state-io")
    with pytest.raises(KeyboardInterrupt):
        pipeline(monkeypatch, tmp_path, fake)
    assert fake.calls[-3:] == ["container inspect", "rm", "ps"]


def test_an_interruption_during_cleanup_still_finishes_cleanup_then_propagates(monkeypatch, tmp_path):
    fake = PipelineDocker("interrupt-in-cleanup")
    with pytest.raises(KeyboardInterrupt):
        pipeline(monkeypatch, tmp_path, fake)
    assert fake.calls[-2:] == ["rm", "ps"]


def _mutated(fault):
    def body(nonce):
        doc = json.loads(passing(nonce))
        compile_record = doc["compile"]
        if fault == "nan-duration":
            return passing(nonce).replace(b'"duration_s": 0.1', b'"duration_s": NaN', 1)
        if fault == "duplicate-key":  # valid JSON apart from the repeated key
            text = passing(nonce).decode().rstrip("\n")
            return (text[:-1] + ', "compiled_output": true}\n').encode()
        changes = {"bool-duration": dict(duration_s=True), "infinite-duration": dict(duration_s=1e309),
                   "negative-duration": dict(duration_s=-1.0), "missing-exit": dict(exit_code=None),
                   "contradictory-exit": dict(signal=9), "timeout-with-exit": dict(timed_out=True),
                   "zero-signal": dict(exit_code=None, signal=0), "bool-exit": dict(exit_code=False),
                   "size-mismatch": dict(stdout_bytes=5), "false-truncation": dict(stdout_truncated=True),
                   "empty-spawn-error": dict(exit_code=None, spawn_error="")}[fault]
        compile_record.update(changes)
        return (json.dumps(doc) + "\n").encode()
    return body


MALFORMED_FACTS = ["nan-duration", "duplicate-key", "bool-duration", "infinite-duration", "negative-duration",
                   "missing-exit", "contradictory-exit", "timeout-with-exit", "zero-signal", "bool-exit",
                   "size-mismatch", "false-truncation", "empty-spawn-error"]


@pytest.mark.parametrize("fault", MALFORMED_FACTS)
def test_malformed_worker_facts_are_an_infrastructure_error(monkeypatch, tmp_path, fault):
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(_mutated(fault)))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR)


def test_a_non_boolean_compiled_output_flag_is_an_infrastructure_error(monkeypatch, tmp_path):
    body = lambda n: passing(n).replace(b'"compiled_output": true', b'"compiled_output": 1')  # noqa: E731
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(body))
    assert result.failure_category is FailureCategory.INFRASTRUCTURE_ERROR


@pytest.mark.parametrize("prepare", ["file", "symlink-file", "symlink-dir", "missing"])
def test_the_output_directory_must_be_empty_and_plain(monkeypatch, tmp_path, prepare):
    monkeypatch.setattr(I, "launch", scripted_launch(passing))
    sentinel = tmp_path / "outside"
    sentinel.write_bytes(b"preserve this outside file")
    out = tmp_path / "out"
    if prepare == "symlink-dir":
        (tmp_path / "real").mkdir()
        out.symlink_to(tmp_path / "real")
    elif prepare != "missing":
        out.mkdir()
        if prepare == "file":
            (out / "compile.stdout.log").write_bytes(b"earlier evidence")
        else:
            (out / "compile.stdout.log").symlink_to(sentinel)
    with pytest.raises(I.IsolationError, match="empty, plain directory"):
        V.verify_isolated(fixture("correct"), origin=CandidateOrigin.TEAM_AUTHORED, bundle=BUNDLE,
                          profile=PROFILE, runtime=RUNTIME, limits=LIMITS, out_dir=out)
    assert sentinel.read_bytes() == b"preserve this outside file"
    if prepare == "file":
        assert (out / "compile.stdout.log").read_bytes() == b"earlier evidence"


def test_a_second_interruption_during_cleanup_never_replaces_the_first(monkeypatch, tmp_path):
    fake = PipelineDocker("two-interrupts")
    with pytest.raises(KeyboardInterrupt) as raised:
        pipeline(monkeypatch, tmp_path, fake)
    assert raised.value.args == ("first",) and fake.calls[-2:] == ["rm", "ps"]


@pytest.mark.parametrize("existing", ["file", "symlink"])
def test_log_files_are_created_exclusively_without_following_links(tmp_path, existing):
    sentinel = tmp_path / "outside"
    sentinel.write_bytes(b"keep")
    target = tmp_path / "compile.stdout.log"
    if existing == "file":
        target.write_bytes(b"earlier")
    else:
        target.symlink_to(sentinel)
    with pytest.raises(V.LogWriteError, match="could not be created"):
        V._write_new(target, b"new bytes")
    assert sentinel.read_bytes() == b"keep"
    if existing == "file":
        assert target.read_bytes() == b"earlier"


# --- review M3L3-R2-N1: a late imported-log write or close failure ---------------------------------


class FailingHandle:
    """Wraps a real log handle; fails its write or its close like a full disk."""

    def __init__(self, real, fail):
        self.real, self.fail = real, fail

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.real.close()
        if self.fail == "close":
            raise OSError(errno.EIO, "close failed")
        return False

    def write(self, data):
        if self.fail == "write":
            raise OSError(errno.ENOSPC, "no space left")
        if self.fail == "cancel":
            raise KeyboardInterrupt("cancelled while writing a log")
        return self.real.write(data)


def fail_log(monkeypatch, number, fail):
    """Make the ``number``-th log the host writes (1-based) fail with ``fail``."""
    real_fdopen, opened = os.fdopen, []

    def fdopen(fd, *args, **kwargs):
        handle = real_fdopen(fd, *args, **kwargs)
        opened.append(fd)
        return FailingHandle(handle, fail) if len(opened) == number else handle
    monkeypatch.setattr(V.os, "fdopen", fdopen)
    return opened


@pytest.mark.parametrize("fail", ["write", "close"])
def test_a_failed_simulation_log_write_is_an_infrastructure_error(monkeypatch, tmp_path, fail):
    fail_log(monkeypatch, 3, fail)  # compile.stdout, compile.stderr, then simulation.stdout fails
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(passing))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR)
    assert "could not be written on the host" in result.message and "malformed" not in result.message
    assert result.compile.status is StageStatus.OK and result.simulation.status is StageStatus.NOT_RUN
    assert result.checker is None  # the checker never judged partial evidence
    assert sorted(r.path for r in result.receipt.imported_files) == sorted(L.stage_logs("compile"))


@pytest.mark.parametrize("fail", ["write", "close"])
def test_a_failed_compile_log_write_records_no_stage(monkeypatch, tmp_path, fail):
    fail_log(monkeypatch, 2, fail)  # compile.stderr fails after compile.stdout was written
    failed = envelope(compile_record=stage_record("iverilog", exit_code=1, stderr=b"syntax error"), compiled=False)
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(failed))
    assert (result.verdict, result.failure_category) == (Verdict.UNKNOWN, FailureCategory.INFRASTRUCTURE_ERROR)
    assert result.compile.status is StageStatus.NOT_RUN and result.compile.process is None
    assert result.receipt.imported_files == ()  # the partial compile.stdout.log is not evidence


def test_cancellation_while_writing_a_log_propagates(monkeypatch, tmp_path):
    fail_log(monkeypatch, 1, "cancel")
    monkeypatch.setattr(I, "launch", scripted_launch(passing))
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(KeyboardInterrupt, match="cancelled while writing"):
        V.verify_isolated(fixture("correct"), origin=CandidateOrigin.TEAM_AUTHORED, bundle=BUNDLE, profile=PROFILE,
                          runtime=RUNTIME, limits=LIMITS, out_dir=out)


def test_imported_log_hashes_are_those_of_the_bytes_written(monkeypatch, tmp_path):
    result = _verify(monkeypatch, tmp_path, launch=scripted_launch(passing))
    for record in result.receipt.imported_files:
        assert record.sha256 == hashlib.sha256((tmp_path / "out" / record.path).read_bytes()).hexdigest()
