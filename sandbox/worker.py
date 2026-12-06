"""Isolated Icarus worker (live demo L3). Runs inside the container only.

Trusted, standard-library code baked into the image, read-only and root-owned.
It prints exactly one JSON line (the envelope) on stdout and nothing else; the
host decodes it, writes the allowed logs itself and decides every verdict.

Modes (argv[1]):

* ``versions``: ``iverilog -V`` and ``vvp -V`` first version lines.
* ``verify``: compile the mounted candidate with the mounted trusted testbench,
  then simulate with the nonce plusarg the host chose. Each tool runs in its own
  session with a deadline; on expiry its process group is killed. Logs are read
  back at most ``--max-log`` bytes each and returned base64-encoded. No verdict
  is computed here.
* ``probe <name> [arg]``: negative and positive controls for qualification
  (identity, network, scratch, pids, memory). They exercise the container's
  limits with trusted code; they never run candidate RTL.

Inputs: ``/work/candidate`` and ``/work/trusted`` (read-only binds), scratch
``/scratch`` (a size-limited tmpfs). Child processes get a fixed environment.
"""

import base64
import json
import os
import signal
import socket
import subprocess
import sys
import time

SCRATCH = "/scratch"
CHILD_ENV = {"PATH": "/usr/bin:/bin", "TMPDIR": SCRATCH, "HOME": SCRATCH, "LC_ALL": "C", "LANG": "C"}
WORKER_VERSION = "1"
VERSION_TIMEOUT_S = 10.0


def emit(payload):
    payload = dict(payload, worker="icarus-worker", worker_version=WORKER_VERSION)
    sys.stdout.write(json.dumps(payload, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def run_bounded(argv, timeout_s, max_log, name):
    """Run ``argv`` in a new session; kill its group at the deadline. Returns a
    process record with the logs read back under ``max_log`` bytes each."""
    out_path, err_path = os.path.join(SCRATCH, f".{name}.out"), os.path.join(SCRATCH, f".{name}.err")
    record = {"argv": argv, "exit_code": None, "signal": None, "timed_out": False, "spawn_error": None}
    start = time.monotonic()
    with open(out_path, "wb") as out, open(err_path, "wb") as err:
        try:
            proc = subprocess.Popen(argv, cwd=SCRATCH, env=CHILD_ENV, stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=err, start_new_session=True)
        except OSError as exc:
            record["spawn_error"] = f"{type(exc).__name__}: {exc.strerror or exc}"
            proc = None
        if proc is not None:
            try:
                proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                proc.wait()
            if not record["timed_out"]:
                rc = proc.returncode
                record["exit_code"], record["signal"] = (rc, None) if rc >= 0 else (None, -rc)
    record["duration_s"] = round(time.monotonic() - start, 6)
    for key, path in (("stdout", out_path), ("stderr", err_path)):
        size = os.path.getsize(path)
        with open(path, "rb") as handle:
            data = handle.read(max_log)
        os.unlink(path)
        record[f"{key}_bytes"] = size
        record[f"{key}_truncated"] = size > max_log
        record[f"{key}_b64"] = base64.b64encode(data).decode("ascii")
    return record


def version_line(tool):
    record = run_bounded([tool, "-V"], VERSION_TIMEOUT_S, 64 * 1024, f"{tool}-version")
    if record["exit_code"] is None and record["signal"] is None:
        return None, record
    text = (base64.b64decode(record["stdout_b64"]) + base64.b64decode(record["stderr_b64"])).decode("utf-8", "replace")
    for line in text.splitlines():
        if "version" in line.lower():
            return line.strip(), record
    return None, record


def mode_versions():
    iverilog, _ = version_line("iverilog")
    vvp, _ = version_line("vvp")
    emit({"mode": "versions", "iverilog_version": iverilog, "vvp_version": vvp})


def mode_verify(args):
    opts = {"source": []}
    it = iter(args)
    for key in it:
        value = next(it)
        name = key.lstrip("-").replace("-", "_")
        if name == "source":
            opts["source"].append(value)
        else:
            opts[name] = value
    max_log = int(opts["max_log"])
    iverilog, _ = version_line("iverilog")
    vvp, _ = version_line("vvp")
    compiled = os.path.join(SCRATCH, "sim.vvp")
    compile_record = run_bounded(["iverilog", opts["lang"], "-Wall", "-s", opts["top"], "-o", compiled,
                                  *opts["source"]], float(opts["compile_timeout"]), max_log, "compile")
    has_output = os.path.isfile(compiled)
    simulation_record = None
    if compile_record["exit_code"] == 0 and has_output:
        simulation_record = run_bounded(["vvp", "-n", compiled, f"+{opts['plusarg']}={opts['nonce']}"],
                                        float(opts["sim_timeout"]), max_log, "simulation")
    emit({"mode": "verify", "iverilog_version": iverilog, "vvp_version": vvp, "compile": compile_record,
          "compiled_output": has_output, "simulation": simulation_record})


# --- qualification probes (trusted code; never candidate RTL) ---------------------------------------


def _status_fields():
    fields = {}
    with open("/proc/self/status") as handle:
        for line in handle:
            key, _, value = line.partition(":")
            if key in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs", "Seccomp"):
                fields[key] = value.strip()
    return fields


def probe_identity():
    try:
        with open("/rootfs-write-probe", "w") as handle:
            handle.write("x")
        root_write = "succeeded"
    except OSError as exc:
        root_write = f"refused ({exc.errno})"
    with open("/proc/net/dev") as handle:
        interfaces = sorted(line.split(":")[0].strip() for line in handle.readlines()[2:])
    with open("/proc/self/mountinfo") as handle:
        mounts = sorted({line.split()[4] for line in handle})
    visible = {path: os.path.exists(path) for path in ("/Users", "/home", "/var/run/docker.sock",
                                                        "/run/docker.sock", "/root")}
    emit({"mode": "probe", "probe": "identity", "uid": os.getuid(), "gid": os.getgid(), "euid": os.geteuid(),
          "status": _status_fields(), "env_names": sorted(os.environ), "root_write": root_write,
          "interfaces": interfaces, "mount_points": mounts, "visible": visible,
          "candidate_dir": sorted(os.listdir("/work/candidate")), "trusted_dir": sorted(os.listdir("/work/trusted"))})


def _connect(host, port):
    try:
        with socket.create_connection((host, port), timeout=2.0):
            return "connected"
    except OSError as exc:
        return f"failed ({type(exc).__name__})"


def probe_network():
    results = {}
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    results["loopback"] = _connect("127.0.0.1", server.getsockname()[1])
    server.close()
    for label, host, port in (("external_ip", "1.1.1.1", 443), ("external_dns_ip", "8.8.8.8", 53),
                              ("docker_desktop_host", "host.docker.internal", 80),
                              ("gateway", "192.168.65.1", 80), ("bridge_gateway", "172.17.0.1", 80)):
        results[label] = _connect(host, port)
    try:
        socket.getaddrinfo("example.com", 443)
        results["dns"] = "resolved"
    except OSError as exc:
        results["dns"] = f"failed ({type(exc).__name__})"
    emit({"mode": "probe", "probe": "network", "results": results})


def probe_scratch(mib):
    written, error = 0, None
    chunk = b"\0" * (1024 * 1024)
    try:
        with open(os.path.join(SCRATCH, "fill"), "wb") as handle:
            for _ in range(mib):
                handle.write(chunk)
                handle.flush()
                written += 1
            os.fsync(handle.fileno())
    except OSError as exc:
        error = f"{type(exc).__name__} errno {exc.errno}"
    emit({"mode": "probe", "probe": "scratch", "requested_mib": mib, "written_mib": written, "error": error})


def probe_pids(count):
    started, error = [], None
    try:
        for _ in range(count):
            started.append(subprocess.Popen(["sleep", "5"], env=CHILD_ENV))
    except OSError as exc:
        error = f"{type(exc).__name__} errno {exc.errno}"
    for proc in started:
        proc.kill()
        proc.wait()
    emit({"mode": "probe", "probe": "pids", "requested": count, "started": len(started), "error": error})


def probe_memory(mib):
    blocks = []
    for _ in range(mib):
        block = bytearray(1024 * 1024)
        block[::4096] = b"\1" * len(block[::4096])  # touch every page
        blocks.append(block)
    emit({"mode": "probe", "probe": "memory", "requested_mib": mib, "allocated_mib": len(blocks)})


PROBES = {"identity": probe_identity, "network": probe_network, "scratch": probe_scratch, "pids": probe_pids,
          "memory": probe_memory}


def main(argv):
    if not argv:
        raise SystemExit("usage: worker.py versions|verify|probe ...")
    if argv[0] == "versions":
        return mode_versions()
    if argv[0] == "verify":
        return mode_verify(argv[1:])
    if argv[0] == "probe" and argv[1] in PROBES:
        extra = [int(a) for a in argv[2:3]]
        return PROBES[argv[1]](*extra)
    raise SystemExit(f"unknown mode: {argv[0]}")


if __name__ == "__main__":
    main(sys.argv[1:])
