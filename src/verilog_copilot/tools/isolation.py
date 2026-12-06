"""Isolated worker launch on a local container runtime (live demo L3; Q05
proposal LD-P19). Host side only; the worker itself is ``sandbox/worker.py``.

Every Docker CLI call goes through the package's bounded process runner
(``tools.process.run_process``) with a minimal environment: the CLI's own
directory on PATH, ``DOCKER_HOST`` pointing at the local daemon socket and an
empty private ``DOCKER_CONFIG``, so no user credential or context is read and
nothing from ``os.environ`` (an API key included) reaches the CLI or the worker.

One launch (``launch``):

0. Runtime identity (review M3L3-R1-I1): ``docker version`` and ``docker info``
   must report exactly the profile's engine version/platform
   (``runtime_version``) and daemon installation ID (in ``runtime``), or the
   launch is refused before anything is created. The profile digest therefore
   binds one daemon on one host; another host, an upgrade or a reinstall needs
   a new, separately qualified profile.
1. ``docker create`` with the profile's controls (``create_argv``): no network,
   read-only root, non-root user, all capabilities dropped, no new privileges,
   the runtime's default seccomp profile, CPU/memory/swap/process limits, a
   size-limited ``noexec`` tmpfs scratch, and exactly two read-only bind mounts
   (candidate and trusted). The image is named by its local ID with
   ``--pull never``; nothing is ever pulled at run time. No environment is
   passed and the container carries an identifying label.
2. ``docker inspect`` of the created container: ``check_container`` refuses the
   launch unless the runtime's recorded configuration is exactly what was
   requested (no privileged mode, devices, host namespaces, extra mounts, ports,
   extra environment, unconfined seccomp ...). The ``EnforcedLimits`` built from
   it are the limits the runtime **recorded**; the qualification probes, not
   this record, show what the kernel actually enforces.
3. ``docker start -a``, capturing the worker's stdout with a byte bound.
   The attach process record is kept (review M3L3-R1-C1): a failed attach or
   capture is never mistaken for a clean run.
4. Always, even on interruption (including during ``docker create``): each of
   the exit-state read, ``docker rm -f`` and the confirming listing is attempted
   independently of the others' failures; an error in cleanup is recorded
   (``cleanup_errors``, ``cleanup_ok`` false) and never replaces the primary
   exception or cancellation (review M3L3-R1-I2). With an unreachable daemon the
   host can guarantee bounded attempts and a fail-closed result, not removal.

Time: one deadline covers steps 1-3 (every call there gets the smaller of its
own cap and the time left, and ``start`` gets the rest). The three cleanup
calls of step 4 then get ``CLEANUP_CALL_TIMEOUT_S`` each, even after the
deadline, so a launch ends within ``wall_deadline_s + CLEANUP_ALLOWANCE_S``
plus the runner's kill-and-reap time.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from verilog_copilot import live_models as L
from verilog_copilot.models import ProcessResult
from verilog_copilot.repair_storage import RecordLoadError, parse_strict_json
from verilog_copilot.tools.process import minimal_env, run_process

DOCKER_DESKTOP_CLI = "/Applications/Docker.app/Contents/Resources/bin/docker"
WORKER_IMAGE_TAG = "verilog-copilot-icarus-worker:1"
SANDBOX_DIR = Path(__file__).resolve().parents[3] / "sandbox"
PROPOSED_PROFILE_ID = "docker-desktop-icarus-v1"
CONTAINER_LABEL = "verilog-copilot.isolated-worker"
WORKER_USER = "10001:10001"
WORKER_ENTRYPOINT = ["/usr/bin/python3", "-I", "-S", "/opt/worker/worker.py"]
MOUNT_TARGETS = {"candidate": "/work/candidate", "trusted": "/work/trusted"}
SCRATCH_TARGET = "/scratch"
CLI_TIMEOUT_S = 60.0
CLEANUP_CALL_TIMEOUT_S = 10.0
CLEANUP_ALLOWANCE_S = 3 * CLEANUP_CALL_TIMEOUT_S  # state, rm, ps
CLI_MAX_BYTES = 1024 * 1024
_HEX64 = re.compile(r"[0-9a-f]{64}")
_DAEMON_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9:_-]{0,127}")
RUNTIME_PREFIX = "docker-desktop daemon "


class IsolationError(Exception):
    """The runtime or a launch could not be used safely; nothing is trusted."""


@dataclass(frozen=True)
class DockerRuntime:
    """A Docker CLI and the daemon it talks to."""

    cli: str
    host: str

    def env(self, config_dir: Path) -> dict[str, str]:
        env = minimal_env([str(Path(self.cli).parent)])
        env.update({"DOCKER_HOST": self.host, "DOCKER_CONFIG": str(config_dir), "DOCKER_CLI_HINTS": "false"})
        return env


def find_docker(cli: str | None = None, host: str | None = None) -> DockerRuntime | None:
    """The Docker CLI (explicit, on PATH, or Docker Desktop's bundled one) and the
    daemon socket (explicit, Docker Desktop's per-user socket, or the system
    socket). None when either is missing."""
    candidates = [cli] if cli else [shutil.which("docker"), DOCKER_DESKTOP_CLI]
    found = next((c for c in candidates if c and os.path.isfile(c) and os.access(c, os.X_OK)), None)
    if found is None:
        return None
    if host is None:
        for socket_path in (Path.home() / ".docker" / "run" / "docker.sock", Path("/var/run/docker.sock")):
            if socket_path.exists():
                host = f"unix://{socket_path}"
                break
    return DockerRuntime(found, host) if host else None


@dataclass
class CliResult:
    process: ProcessResult
    stdout: bytes
    stderr: bytes

    @property
    def ok(self) -> bool:
        p = self.process
        return p.exit_code == 0 and not p.timed_out and not p.spawn_error and not p.capture_errors \
            and not p.stdout_truncated


def docker(runtime: DockerRuntime, args: Sequence[str], *, work_dir: Path, timeout_s: float = CLI_TIMEOUT_S,
           max_bytes: int = CLI_MAX_BYTES, name: str = "docker") -> CliResult:
    """One bounded Docker CLI call. Output files live in ``work_dir``."""
    config = work_dir / "docker-config"
    config.mkdir(exist_ok=True)
    out, err = work_dir / f"{name}.stdout", work_dir / f"{name}.stderr"
    process = run_process([runtime.cli, *args], cwd=work_dir, timeout_s=timeout_s, stdout_path=out,
                          stderr_path=err, max_log_bytes=max_bytes, env=runtime.env(config))
    read = lambda p: p.read_bytes() if p.is_file() else b""  # noqa: E731
    return CliResult(process, read(out), read(err))


def runtime_version(runtime: DockerRuntime, work_dir: Path, timeout_s: float = CLI_TIMEOUT_S) -> str:
    result = docker(runtime, ["version", "--format", "{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"],
                    work_dir=work_dir, timeout_s=timeout_s, name="version")
    text = result.stdout.decode("utf-8", "replace").strip()
    if not result.ok or not text or "\n" in text or len(text) > 100:
        raise IsolationError("the container runtime did not report its version (is the daemon running?)")
    return f"docker {text}"


def runtime_daemon(runtime: DockerRuntime, work_dir: Path, timeout_s: float = CLI_TIMEOUT_S) -> str:
    """The ``runtime`` label of this daemon: its installation ID."""
    result = docker(runtime, ["info", "--format", "{{.ID}}"], work_dir=work_dir, timeout_s=timeout_s, name="info")
    text = result.stdout.decode("utf-8", "replace").strip()
    if not result.ok or not _DAEMON_ID.fullmatch(text):
        raise IsolationError("the container runtime did not report its daemon identity")
    return RUNTIME_PREFIX + text


def image_id(runtime: DockerRuntime, reference: str, work_dir: Path) -> str:
    """The local image ID (64 hex characters) of ``reference``."""
    result = docker(runtime, ["image", "inspect", "--format", "{{.Id}}", reference], work_dir=work_dir,
                    name="image")
    text = result.stdout.decode("ascii", "replace").strip().removeprefix("sha256:")
    if not result.ok or not _HEX64.fullmatch(text):
        raise IsolationError(f"the worker image {reference} is not available locally")
    return text


def _image_env(runtime: DockerRuntime, digest: str, work_dir: Path, timeout_s: float = CLI_TIMEOUT_S) -> list[str]:
    result = docker(runtime, ["image", "inspect", "--format", "{{json .Config.Env}}", f"sha256:{digest}"],
                    work_dir=work_dir, timeout_s=timeout_s, name="image-env")
    try:
        env = json.loads(result.stdout)
    except ValueError:
        env = None
    if not result.ok or not isinstance(env, list):
        raise IsolationError("the worker image's environment could not be read")
    return env


def build_worker_image(runtime: DockerRuntime, work_dir: Path, tag: str = WORKER_IMAGE_TAG) -> str:
    """Build the worker image from ``sandbox/`` only (never the repository).
    Downloads the pinned base image and packages; an explicit qualification
    step, never run by tests or by a verification."""
    result = docker(runtime, ["build", "--pull=false", "-t", tag, str(SANDBOX_DIR)], work_dir=work_dir,
                    timeout_s=1800.0, max_bytes=8 * 1024 * 1024, name="build")
    if not result.ok:
        raise IsolationError("the worker image build failed; see the build log")
    return image_id(runtime, tag, work_dir)


# --- launch -----------------------------------------------------------------------------------------


def _bytes_flag(value: int) -> str:
    return f"{value}b"


def scratch_options(profile: L.ExecutionProfile) -> str:
    return f"rw,nosuid,nodev,noexec,size={profile.scratch_bytes},mode=1777"


def create_argv(profile: L.ExecutionProfile, *, name: str, mounts: dict[str, Path],
                command: Sequence[str]) -> list[str]:
    """The exact ``docker create`` arguments for one isolated worker."""
    if set(mounts) != set(MOUNT_TARGETS):
        raise IsolationError("exactly the candidate and trusted mounts are required")
    argv = ["create", "--name", name, "--label", f"{CONTAINER_LABEL}=1", "--pull", "never",
            "--network", "none", "--read-only", "--user", WORKER_USER, "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--cpus", f"{profile.cpus:g}",
            "--memory", _bytes_flag(profile.memory_bytes),
            "--memory-swap", _bytes_flag(profile.memory_bytes + profile.swap_bytes),
            "--pids-limit", str(profile.pids_limit), "--tmpfs", f"{SCRATCH_TARGET}:{scratch_options(profile)}",
            "--ipc", "none", "--log-driver", "none"]
    for key in sorted(MOUNT_TARGETS):
        argv += ["--mount", f"type=bind,src={mounts[key]},dst={MOUNT_TARGETS[key]},readonly"]
    return argv + [f"sha256:{profile.image_digest}", *command]


def check_container(info: Any, profile: L.ExecutionProfile, *, mounts: dict[str, Path], image_env: list[str],
                    wall_deadline_s: float) -> tuple[L.EnforcedLimits | None, list[str]]:
    """Compare a created container's recorded configuration with the profile.
    Returns the recorded limits and every problem (empty when it matches)."""
    if not isinstance(info, dict) or not isinstance(info.get("HostConfig"), dict) \
            or not isinstance(info.get("Config"), dict):
        return None, ["the container inspection is malformed"]
    host, config, problems = info["HostConfig"], info["Config"], []

    def expect(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    expect(info.get("Image") == f"sha256:{profile.image_digest}", "the container uses a different image")
    expect(host.get("Privileged") is False, "the container is privileged")
    expect(host.get("Runtime") == "runc", "the container uses a non-standard runtime")
    expect(not host.get("Devices") and not host.get("DeviceRequests"), "the container has devices")
    expect(host.get("NetworkMode") == "none", "the container has a network")
    expect(not host.get("PortBindings") and not host.get("Links") and not host.get("ExtraHosts"),
           "the container has ports, links or extra hosts")
    expect(host.get("IpcMode") == "none", "the container has an IPC namespace to share")
    for mode in ("PidMode", "UTSMode", "UsernsMode", "CgroupnsMode"):
        expect(host.get(mode) in ("", None, "private"), f"{mode} shares a host namespace")
    expect(host.get("ReadonlyRootfs") is True, "the root filesystem is writable")
    expect(config.get("User") == WORKER_USER, "the worker does not run as the non-root worker user")
    expect(host.get("CapDrop") == ["ALL"] and not host.get("CapAdd"), "capabilities are not all dropped")
    security = host.get("SecurityOpt") or []
    expect("no-new-privileges" in security or "no-new-privileges:true" in security, "new privileges are allowed")
    expect(not any("unconfined" in opt or opt.startswith("seccomp=") for opt in security),
           "the default seccomp profile is replaced")
    expect(host.get("NanoCpus") == round(profile.cpus * 1e9), "the CPU limit differs")
    expect(host.get("Memory") == profile.memory_bytes, "the memory limit differs")
    expect(host.get("MemorySwap") == profile.memory_bytes + profile.swap_bytes, "swap is allowed")
    expect(host.get("PidsLimit") == profile.pids_limit, "the process limit differs")
    expect(host.get("OomKillDisable") in (False, None), "the OOM killer is disabled")
    expect(host.get("Tmpfs") == {SCRATCH_TARGET: scratch_options(profile)}, "the scratch tmpfs differs")
    expect(not host.get("Binds") and not host.get("VolumesFrom"), "the container has extra volumes")
    wanted = sorted((str(mounts[k]), MOUNT_TARGETS[k]) for k in MOUNT_TARGETS)
    actual = host.get("Mounts") or []
    expect(sorted((m.get("Source"), m.get("Target")) for m in actual if isinstance(m, dict)) == wanted
           and all(m.get("Type") == "bind" and m.get("ReadOnly") is True for m in actual),
           "the mounts are not exactly the two read-only binds")
    expect(not any("docker.sock" in str(m.get("Source", "")) for m in actual if isinstance(m, dict)),
           "the runtime socket is mounted")
    expect(config.get("Env") == image_env, "the worker environment differs from the image's own")
    expect(config.get("Entrypoint") == WORKER_ENTRYPOINT, "the worker entrypoint differs")
    if problems:
        return None, problems
    tmpfs_size = int(re.search(r"size=(\d+)", host["Tmpfs"][SCRATCH_TARGET]).group(1))
    return L.EnforcedLimits(
        cpus=host["NanoCpus"] / 1e9, memory_bytes=host["Memory"], swap_bytes=host["MemorySwap"] - host["Memory"],
        pids_limit=host["PidsLimit"], scratch_bytes=tmpfs_size, wall_deadline_s=wall_deadline_s,
        network_disabled=True, read_only_root=True, run_as_non_root=True, capabilities_dropped=True,
        no_new_privileges=True), []


@dataclass
class LaunchResult:
    """What the host observed for one worker launch."""

    stdout: bytes = b""
    stdout_truncated: bool = False
    exit_code: int | None = None
    oom_killed: bool | None = None
    timed_out: bool = False
    enforced: L.EnforcedLimits | None = None
    refused: list[str] = field(default_factory=list)
    started: bool = False  # docker start was invoked: the worker may have run
    attach: ProcessResult | None = None  # the host's docker start --attach process record
    cleanup_ok: bool = False
    cleanup_errors: list[str] = field(default_factory=list)
    create_s: float = 0.0
    run_s: float = 0.0
    cleanup_s: float = 0.0


def launch(runtime: DockerRuntime, profile: L.ExecutionProfile, *, mounts: dict[str, Path],
           command: Sequence[str], wall_deadline_s: float, max_stdout_bytes: int, work_dir: Path) -> LaunchResult:
    """Check the runtime, create, check, run and always try to remove one worker
    container, within ``wall_deadline_s`` plus the cleanup allowance (see the
    module docstring)."""
    result, name = LaunchResult(), f"vc-iso-{uuid.uuid4().hex}"
    attempted = False
    started = time.monotonic()
    deadline = started + wall_deadline_s

    def left(cap: float = CLI_TIMEOUT_S) -> float:
        return max(min(cap, deadline - time.monotonic()), 0.001)

    def bounded(args: Sequence[str], call: str, *, cap: float = CLI_TIMEOUT_S, **kw) -> CliResult | None:
        """A pre-cleanup CLI call within the time left; None (and timed_out) once it is spent."""
        if deadline - time.monotonic() <= 0:
            result.timed_out = True
            return None
        out = docker(runtime, args, work_dir=work_dir, timeout_s=left(cap), name=call, **kw)
        if out.process.timed_out:
            result.timed_out = True
            return None
        return out

    def spent() -> bool:
        if deadline - time.monotonic() <= 0:
            result.timed_out = True
            return True
        return False

    primary: BaseException | None = None
    try:
        try:
            daemon = runtime_daemon(runtime, work_dir, left())
            if spent():
                return result
            identity = (daemon, runtime_version(runtime, work_dir, left()))
        except IsolationError as exc:
            result.refused = [str(exc)]
            return result
        if identity != (profile.runtime, profile.runtime_version):
            result.refused = ["the runtime is not the one this profile was qualified on "
                              f"(found {identity[1]}, daemon differs: {identity[0] != profile.runtime})"]
            return result
        if spent():
            return result
        image_env = _image_env(runtime, profile.image_digest, work_dir, timeout_s=left())
        attempted = True  # from here on, an interrupted or failed create may still have left a container
        create = bounded(create_argv(profile, name=name, mounts=mounts, command=command), "create")
        if create is None:
            return result
        if not create.ok:
            result.refused = ["the worker container could not be created"]
            return result
        inspect = bounded(["container", "inspect", name], "inspect")
        if inspect is None:
            return result
        try:
            info = json.loads(inspect.stdout)[0] if inspect.ok else None
        except (ValueError, IndexError, TypeError):
            info = None
        result.enforced, result.refused = check_container(info, profile, mounts=mounts, image_env=image_env,
                                                          wall_deadline_s=wall_deadline_s)
        result.create_s = round(time.monotonic() - started, 6)
        if result.refused:
            return result
        run_started = time.monotonic()
        result.started = True
        run = bounded(["start", "--attach", name], "start", cap=wall_deadline_s, max_bytes=max_stdout_bytes)
        result.run_s = round(time.monotonic() - run_started, 6)
        if run is not None:
            result.attach = run.process
            result.stdout, result.stdout_truncated = run.stdout, run.process.stdout_truncated
    except BaseException as exc:
        primary = exc
        raise
    finally:
        cleanup_started = time.monotonic()
        if attempted:
            interrupt = _cleanup(runtime, name, work_dir, result)
            if interrupt is not None and primary is None:
                raise interrupt  # a cancellation during cleanup still propagates, after every step was tried
        result.cleanup_s = round(time.monotonic() - cleanup_started, 6)
    return result


def _cleanup(runtime: DockerRuntime, name: str, work_dir: Path, result: LaunchResult) -> BaseException | None:
    """Read the final state, force-remove and confirm, each attempted regardless of
    the others' failures. Ordinary errors are recorded; the first cancellation
    is returned for the caller to re-raise only if nothing else is propagating."""
    interrupt: BaseException | None = None

    def attempt(step: str, action):
        nonlocal interrupt
        try:
            return action()
        except Exception as exc:  # noqa: BLE001 - recorded; cleanup must not replace the primary outcome
            result.cleanup_errors.append(f"{step}: {type(exc).__name__}")
        except BaseException as exc:  # cancellation: finish the other steps first
            result.cleanup_errors.append(f"{step}: {type(exc).__name__}")
            interrupt = interrupt or exc
        return None

    state = attempt("state", lambda: _final_state(runtime, name, work_dir))
    if state is not None:
        result.exit_code, result.oom_killed = state
    attempt("remove", lambda: docker(runtime, ["rm", "--force", name], work_dir=work_dir,
                                     timeout_s=CLEANUP_CALL_TIMEOUT_S, name="rm"))
    confirmed = attempt("confirm", lambda: _absent(runtime, name, work_dir))
    result.cleanup_ok = confirmed is True and not result.cleanup_errors
    return interrupt


def _final_state(runtime: DockerRuntime, name: str, work_dir: Path) -> tuple[int | None, bool | None]:
    state = docker(runtime, ["container", "inspect", "--format", "{{json .State}}", name], work_dir=work_dir,
                   timeout_s=CLEANUP_CALL_TIMEOUT_S, name="state")
    try:
        data = json.loads(state.stdout) if state.ok else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return None, None
    code = data.get("ExitCode")
    return (code if isinstance(code, int) and not isinstance(code, bool) else None), data.get("OOMKilled") is True


def _absent(runtime: DockerRuntime, name: str, work_dir: Path) -> bool:
    listing = docker(runtime, ["ps", "--all", "--quiet", "--filter", f"name=^{name}$"], work_dir=work_dir,
                     timeout_s=CLEANUP_CALL_TIMEOUT_S, name="ps")
    return listing.ok and not listing.stdout.strip()


def leftover_containers(runtime: DockerRuntime, work_dir: Path) -> list[str]:
    """IDs of any worker containers still present (should always be empty)."""
    listing = docker(runtime, ["ps", "--all", "--quiet", "--filter", f"label={CONTAINER_LABEL}"],
                     work_dir=work_dir, name="ps-label")
    if not listing.ok:
        raise IsolationError("the runtime could not list worker containers")
    return listing.stdout.decode("ascii", "replace").split()


# --- profile ----------------------------------------------------------------------------------------


def read_tool_versions(runtime: DockerRuntime, digest: str, work_dir: Path) -> tuple[str, str]:
    """Run the worker's ``versions`` mode under the proposed limits."""
    probe_profile = L.ExecutionProfile(profile_id=PROPOSED_PROFILE_ID, policy_version=L.EXECUTION_POLICY_VERSION,
                                       runtime=runtime_daemon(runtime, work_dir),
                                       runtime_version=runtime_version(runtime, work_dir), image_digest=digest,
                                       iverilog_version="unknown", vvp_version="unknown")
    envelope = run_worker(runtime, probe_profile, ["versions"], work_dir=work_dir)
    iverilog, vvp = envelope.get("iverilog_version"), envelope.get("vvp_version")
    if not isinstance(iverilog, str) or not isinstance(vvp, str):
        raise IsolationError("the worker did not report its tool versions")
    return iverilog, vvp


def proposed_profile(runtime: DockerRuntime, work_dir: Path, *, image: str = WORKER_IMAGE_TAG) -> L.ExecutionProfile:
    """The LD-P19 profile for this host: the proposed limits, this runtime and
    the locally built image. Proposed, not qualified: building it grants nothing."""
    digest = image_id(runtime, image, work_dir)
    iverilog, vvp = read_tool_versions(runtime, digest, work_dir)
    return L.ExecutionProfile(profile_id=PROPOSED_PROFILE_ID, policy_version=L.EXECUTION_POLICY_VERSION,
                              runtime=runtime_daemon(runtime, work_dir), runtime_version=runtime_version(runtime, work_dir),
                              image_digest=digest, iverilog_version=iverilog, vvp_version=vvp)


def run_worker(runtime: DockerRuntime, profile: L.ExecutionProfile, command: Sequence[str], *, work_dir: Path,
               wall_deadline_s: float = 60.0, mounts: dict[str, Path] | None = None,
               max_stdout_bytes: int = CLI_MAX_BYTES) -> dict:
    """Run a trusted worker mode (versions or a probe) and return its envelope.
    Empty read-only mounts are staged when none are given."""
    with tempfile.TemporaryDirectory(prefix="vc-worker-", dir=work_dir) as tmp:
        stage = Path(tmp)
        if mounts is None:
            mounts = {key: stage / key for key in MOUNT_TARGETS}
            for path in mounts.values():
                path.mkdir()
        outcome = launch(runtime, profile, mounts=mounts, command=command, wall_deadline_s=wall_deadline_s,
                         max_stdout_bytes=max_stdout_bytes, work_dir=stage)
    if outcome.refused:
        raise IsolationError("the launch was refused: " + "; ".join(outcome.refused))
    envelope = parse_envelope(outcome.stdout)
    envelope["_launch"] = outcome
    return envelope


def parse_envelope(stdout: bytes) -> dict:
    """The worker's single JSON line, or ``IsolationError``."""
    lines = stdout.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    try:  # strict JSON: no duplicate keys, no NaN/Infinity, bounded integers (review M3L3-R1-I3)
        data = parse_strict_json(lines[0]) if len(lines) == 1 else None
    except RecordLoadError:
        data = None
    if not isinstance(data, dict) or data.get("worker") != "icarus-worker" or data.get("worker_version") != "1":
        raise IsolationError("the worker output is not one well-formed envelope")
    return data


__all__ = ["CLEANUP_ALLOWANCE_S", "CLEANUP_CALL_TIMEOUT_S", "CONTAINER_LABEL", "DOCKER_DESKTOP_CLI", "DockerRuntime", "IsolationError", "LaunchResult",
           "MOUNT_TARGETS", "PROPOSED_PROFILE_ID", "WORKER_IMAGE_TAG", "build_worker_image", "check_container",
           "create_argv", "docker", "find_docker", "image_id", "launch", "leftover_containers", "parse_envelope",
           "proposed_profile", "run_worker", "runtime_daemon", "runtime_version"]
