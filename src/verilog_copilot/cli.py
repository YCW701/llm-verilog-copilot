"""Command-line interface for trusted verification, offline one-shot generation
and offline bounded repair.

Commands: ``verify`` (team-authored RTL against a registered checker),
``generate`` (one offline mock or replayed candidate), ``live-generate`` (below)
and ``repair`` (one bounded
repair trajectory scripted by a reviewed fixture sequence, M3-E2). For
``repair`` the exit code follows the trajectory's final verdict: a repair that
reaches a verified pass exits 0; a budget, repeat or non-repairable stop after a
definite failure exits 1; an unknown final outcome (timeout, missing tool,
provider failure, blocked provenance) exits 3. An interrupted ``repair`` still
exits 130/143/129, and its message reports what the output directory actually
holds: no run directory, partial artifacts with no result, a published result
that inspects complete (the signal arrived after completion), or a result that
does not inspect complete.

Exit codes:
  0  functional pass confirmed by the trusted checker
  1  definite failure (generation, interface, policy, compile or checker outcome)
  2  usage/configuration error (bad arguments, unknown task, existing output)
  3  verdict unknown (timeout, inconclusive checker, missing tool, infrastructure)
  130 interrupted by Ctrl-C (SIGINT); 143 SIGTERM; 129 SIGHUP. Child process
      groups are killed before exiting and no verdict is written. (SIGKILL to the
      harness cannot be intercepted; its children would then need manual cleanup.)

``live-generate`` (live demo L2b) makes one paid generate-only request with the
fixed live profile after reserving its spend in the local ledger; it requires
``--allow-paid-call``, saves the candidate as model_generated and never runs an
HDL tool. It exits 3 when a candidate was saved (verdict unknown, like offline
generate-only), 1 for a definite rejection (extraction, interface, admission),
3 for a provider failure, 2 when the run is refused before any request (flag,
configuration, existing output, busy ledger, unavailable budget), and 130/143/129
when interrupted, in which case the reservation stays open. With ``--spec FILE``
(custom_spec v1 §4.1) it generates for a user-described circuit instead: the
file is read as a bounded regular file and validated before the configuration
is used, and the configuration must name the specification's custom task ID.
The file may hold a version "1" record or a version "2" record (demo_v1 §2.6:
a name, and optionally a model-selected interface); any other version is
refused with exit 2 before anything is reserved.
A custom run is generation only and is never verified, so it never exits 0.

``live-verify`` (live demo L4b) runs one ``verify_isolated`` trajectory through
the same service: the generated candidate is verified in the isolated worker
and a compile error or checker mismatch may be repaired live, up to the
configured repair limit. Before anything is reserved it measures this host's
execution profile from its own container runtime (``tools.isolation``); if the
isolation gate is closed for that profile (any host but the LD-D5 Mac, a
changed Docker installation or image, or no runtime), it refuses with exit 2 and
makes no paid call. Exit codes follow ``repair``: 0 for a verified pass, 1 when
the final outcome is a definite failure (including exhausted repairs or a
repeated candidate after one), 3 when it is unknown, 2 when refused before any
request, 130/143/129 when interrupted (the reservation then stays open).

``verify`` executes only team-authored RTL on the host (M1's gate). Model-
generated RTL runs only through ``live-verify``, in the isolated worker under
the adopted policy and a qualified profile; there is no host fallback.
"""

from __future__ import annotations

import argparse
import hashlib
import platform
import signal
import sys
import tempfile
import threading
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from verilog_copilot import __version__
from verilog_copilot.benchmarks import generation_registry, local_fixtures, local_tasks, repair_sequences
from verilog_copilot.config import ConfigError, GenerationConfig, validate_generation_config
from verilog_copilot.controller import VerificationContext, run_one_shot
from verilog_copilot.generation_storage import OutputDirectoryError
from verilog_copilot.models import SCHEMA_VERSION, CandidateOrigin, GenerationMode, Verdict, VerificationResult, to_jsonable
from verilog_copilot.prompts import PromptError
from verilog_copilot.providers.mock import MockProvider
from verilog_copilot.providers.replay import ReplayProvider
from verilog_copilot.repair_controller import RepairContext, run_repair
from verilog_copilot.repair_models import RepairConfig
from verilog_copilot.repair_storage import inspect_repair_run
from verilog_copilot.storage import OutputExistsError, create_run_dir, write_json_exclusive
from verilog_copilot.tools.icarus import find_tools
from verilog_copilot.tools.simulation import SimulationLimits, verify

EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_UNKNOWN, EXIT_INTERRUPTED = 0, 1, 2, 3, 130
_TERMINATION_SIGNALS = tuple(getattr(signal, n) for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n))
_MAX_TIMEOUT_S = 3600.0
_MIN_LOG_BYTES, _MAX_LOG_BYTES = 1024, 256 * 1024 * 1024


class _TerminationRequested(BaseException):
    """Raised from a SIGTERM/SIGHUP handler so ``finally`` cleanup (killing the
    child process group) runs instead of Python exiting immediately. Deliberately
    not an ``Exception`` so the internal-error handler cannot turn it into exit 3."""

    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def _raise_termination(signum: int, _frame) -> None:
    raise _TerminationRequested(signum)


def _timeout(value: str) -> float:
    try:
        t = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {value!r}") from None
    if not 0 < t <= _MAX_TIMEOUT_S:
        raise argparse.ArgumentTypeError(f"timeout must be in (0, {_MAX_TIMEOUT_S:g}] seconds")
    return t


def _log_bytes(value: str) -> int:
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an integer: {value!r}") from None
    if not _MIN_LOG_BYTES <= n <= _MAX_LOG_BYTES:
        raise argparse.ArgumentTypeError(f"must be in [{_MIN_LOG_BYTES}, {_MAX_LOG_BYTES}] bytes")
    return n


def build_parser() -> argparse.ArgumentParser:
    defaults = SimulationLimits()
    parser = argparse.ArgumentParser(
        prog="verilog-copilot",
        description="LLM Copilot for Verilog Design -- offline verification, mock generation and replay.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    v = sub.add_parser(
        "verify",
        help="Compile and simulate a team-authored RTL file against a trusted fixture checker.",
        description="Only team-authored RTL may be verified. Candidates are screened for "
                    "checker-interfering constructs (system tasks, hierarchical references, "
                    "force/release/defparam, compiler directives other than `timescale) before compilation.",
    )
    v.add_argument("--rtl", required=True, type=Path,
                   help="Team-authored candidate Verilog file (read only; a copy is verified).")
    v.add_argument("--task", required=True, choices=local_fixtures.task_ids(), help="Registered fixture task ID.")
    v.add_argument("--output", required=True, type=Path, help="New run directory to create (must not exist).")
    v.add_argument("--compile-timeout", type=_timeout, default=defaults.compile_timeout_s, metavar="SECONDS",
                   help=f"iverilog wall-clock limit (default {defaults.compile_timeout_s:g})")
    v.add_argument("--sim-timeout", type=_timeout, default=defaults.simulation_timeout_s, metavar="SECONDS",
                   help=f"vvp wall-clock limit (default {defaults.simulation_timeout_s:g})")
    v.add_argument("--max-log-bytes", type=_log_bytes, default=defaults.max_log_bytes, metavar="BYTES",
                   help=f"cap per captured stream (default {defaults.max_log_bytes})")
    v.add_argument("--iverilog", default=None, metavar="PATH", help="Explicit iverilog executable (default: PATH lookup).")
    v.add_argument("--vvp", default=None, metavar="PATH", help="Explicit vvp executable (default: PATH lookup).")
    g = sub.add_parser("generate", help="Generate one candidate using an offline mock or recorded response.")
    g.add_argument("--task", required=True, choices=local_tasks.task_ids(), help="Registered public task ID.")
    g.add_argument("--provider", required=True, choices=("mock", "replay"), help="Offline provider.")
    source = g.add_mutually_exclusive_group(required=True)
    source.add_argument("--case", choices=generation_registry.case_ids(),
                        help="Reviewed mock response case ID for --provider mock.")
    source.add_argument("--record", type=Path, help="Original response.json in a completed run for --provider replay.")
    g.add_argument("--model-label", default="offline-mock", help="Original request model label (default: offline-mock).")
    g.add_argument("--mode", required=True, choices=("verify", "generate-only"),
                   help="Verify reviewed RTL or save the generated candidate for inspection.")
    g.add_argument("--output", required=True, type=Path, help="New run directory (must not exist).")
    g.add_argument("--compile-timeout", type=_timeout, default=defaults.compile_timeout_s, metavar="SECONDS")
    g.add_argument("--sim-timeout", type=_timeout, default=defaults.simulation_timeout_s, metavar="SECONDS")
    g.add_argument("--max-log-bytes", type=_log_bytes, default=defaults.max_log_bytes, metavar="BYTES")
    rp = sub.add_parser("repair", help="Run one bounded offline repair trajectory for a reviewed fixture sequence.")
    rp.add_argument("--task", required=True, choices=local_tasks.task_ids(), help="Registered public task ID.")
    rp.add_argument("--sequence", required=True, choices=repair_sequences.sequence_ids(),
                    help="Reviewed repair fixture sequence; its repair limits are used unchanged.")
    rp.add_argument("--output", required=True, type=Path, help="New run directory (must not exist).")
    lv = sub.add_parser(
        "live-generate",
        help="Generate one candidate with the live Claude Messages API (paid; generate-only, no HDL tool is run).",
        description="Makes up to one input-token count and one paid inference request with the fixed live "
                    "profile, after durably reserving the trajectory's spend in the local ledger. The API key is "
                    "read only from the ANTHROPIC_API_KEY environment variable. Model output is stored as "
                    "model_generated and never compiled or simulated. Exits 3 (verdict unknown) when a candidate "
                    "was saved, like offline generate-only.",
    )
    lv.add_argument("--config", required=True, type=Path,
                    help="Live run configuration JSON (LiveRunConfig, generate_only mode).")
    lv.add_argument("--session", required=True, help="Rehearsal/demo session ID for the per-session spend ceiling.")
    lv.add_argument("--ledger-dir", type=Path, default=None, metavar="DIR",
                    help="Spend ledger directory (default: ~/.verilog-copilot/live).")
    lv.add_argument("--allow-paid-call", action="store_true",
                    help="Required: confirms this run is authorized to make paid API requests.")
    lv.add_argument("--spec", type=Path, default=None, metavar="FILE",
                    help="Custom specification JSON (custom_spec v1, or demo_v1 version \"2\") for a custom task ID; "
                         "generation only, never verified.")
    vv = sub.add_parser(
        "live-verify",
        help="Generate with the live Claude Messages API, verify in the isolated worker and repair (paid).",
        description="Runs one verify_isolated trajectory: up to one initial and the configured number of repair "
                    "requests with the fixed live profile, each candidate verified in the isolated Icarus worker. "
                    "This host's execution profile is measured first; unless the adopted isolation policy qualifies "
                    "it, the run is refused before any spend is reserved. The API key is read only from the "
                    "ANTHROPIC_API_KEY environment variable and never reaches the worker.",
    )
    vv.add_argument("--config", required=True, type=Path,
                    help="Live run configuration JSON (LiveRunConfig, verify_isolated mode).")
    vv.add_argument("--session", required=True, help="Rehearsal/demo session ID for the per-session spend ceiling.")
    vv.add_argument("--ledger-dir", type=Path, default=None, metavar="DIR",
                    help="Spend ledger directory (default: ~/.verilog-copilot/live).")
    vv.add_argument("--allow-paid-call", action="store_true",
                    help="Required: confirms this run is authorized to make paid API requests.")
    return parser


def _code_hashes() -> dict[str, str]:
    pkg = Path(__file__).resolve().parent
    return {
        str(p.relative_to(pkg)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(pkg.rglob("*.py"))
    }


def _manifest(argv: Sequence[str], args: argparse.Namespace, limits: SimulationLimits,
              result: VerificationResult, tools) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "package_version": __version__,
        "command": ["verilog-copilot", *argv],
        "python": sys.version,
        "platform": platform.platform(),
        "task_id": args.task,
        "limits": asdict(limits),
        "tools": {
            "iverilog": {"path": tools.iverilog, "version": result.compile.tool_version},
            "vvp": {"path": tools.vvp, "version": result.simulation.tool_version},
        },
        "trusted_files": to_jsonable(result.trusted_files),
        "candidate_source": to_jsonable(result.candidate_source),
        "code_sha256": _code_hashes(),
        "code_revision": None,  # repository is not under version control yet
    }


def _cmd_verify(args: argparse.Namespace, argv: Sequence[str]) -> int:
    bundle = local_fixtures.get_bundle(args.task)
    if not args.rtl.is_file():
        print(f"error: RTL file not found: {args.rtl}", file=sys.stderr)
        return EXIT_USAGE
    try:
        run_dir = create_run_dir(args.output)
    except OutputExistsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except OSError as exc:
        print(f"error: cannot create output directory {args.output}: {exc}", file=sys.stderr)
        return EXIT_USAGE

    limits = SimulationLimits(
        compile_timeout_s=args.compile_timeout,
        simulation_timeout_s=args.sim_timeout,
        max_log_bytes=args.max_log_bytes,
    )
    tools = find_tools(args.iverilog, args.vvp)
    try:
        result = verify(args.rtl, bundle, limits, run_dir, tools, origin=CandidateOrigin.TEAM_AUTHORED)
    except KeyboardInterrupt:
        print(f"interrupted: run incomplete, no verdict written; partial artifacts in {run_dir}", file=sys.stderr)
        return EXIT_INTERRUPTED
    except _TerminationRequested as exc:
        print(f"terminated by signal {exc.signum}: run incomplete, no verdict written; "
              f"partial artifacts in {run_dir}", file=sys.stderr)
        return 128 + exc.signum
    write_json_exclusive(run_dir / "verification.json", to_jsonable(result))
    write_json_exclusive(run_dir / "manifest.json", _manifest(argv, args, limits, result, tools))

    print(f"task:      {result.task_id}")
    print(f"verdict:   {result.verdict.value}")
    print(f"category:  {result.failure_category.value}")
    print(f"screen:    {result.rtl_screen.value}")
    print(f"compile:   {result.compile.status.value}")
    print(f"simulate:  {result.simulation.status.value}")
    print(f"message:   {result.message}")
    for violation in result.policy_violations:
        print(f"  policy:  {violation}")
    print(f"artifacts: {run_dir}")
    if result.verdict is Verdict.PASS:
        return EXIT_PASS
    if result.verdict is Verdict.FAIL:
        return EXIT_FAIL
    return EXIT_UNKNOWN


def _cmd_generate(args: argparse.Namespace) -> int:
    mode = GenerationMode.GENERATE_ONLY if args.mode == "generate-only" else GenerationMode.VERIFY
    config = GenerationConfig(task_id=args.task, provider=args.provider, model_label=args.model_label, mode=mode,
                              output_dir=args.output, mock_case_id=args.case, replay_source=args.record,
                              simulation=SimulationLimits(compile_timeout_s=args.compile_timeout,
                                                          simulation_timeout_s=args.sim_timeout,
                                                          max_log_bytes=args.max_log_bytes))
    task = local_tasks.get_task_spec(args.task)
    context = None if mode is GenerationMode.GENERATE_ONLY else VerificationContext(
        local_fixtures.get_bundle(args.task), find_tools())
    try:
        validate_generation_config(config)
        provider = MockProvider(config.mock_case_id) if config.provider == "mock" else ReplayProvider(config.replay_source)
        result = run_one_shot(task, provider, config, context)
    except (ConfigError, PromptError, OutputExistsError, OutputDirectoryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    print(f"task:      {result.task_id}")
    print(f"verdict:   {result.verdict.value}")
    print(f"category:  {result.category}")
    for stage in result.stages:
        print(f"{stage.stage.value:12} {stage.status.value}")
    print(f"artifacts: {args.output.resolve()}")
    return {Verdict.PASS: EXIT_PASS, Verdict.FAIL: EXIT_FAIL, Verdict.UNKNOWN: EXIT_UNKNOWN}[result.verdict]


def _report_repair_interruption(output: Path, what: str) -> None:
    """Describe an interrupted ``repair`` by what was actually saved, not by
    where the signal landed (review M3E2-R1-N2): a signal may arrive after
    ``result.json`` was published. Read-only; a further signal during the check
    falls back to a neutral message."""
    try:
        inspection = inspect_repair_run(output)
        if inspection.complete:
            state = ("the repair run had already completed: result.json was written and inspects complete; "
                     f"artifacts in {output}")
        elif "result.json" in inspection.files:
            state = ("result.json is present but the run does not inspect complete; check the artifacts in "
                     f"{output} before use")
        elif not inspection.files and not Path(output).is_dir():
            state = f"repair run incomplete, no result written; no run directory at {output}"
        else:
            state = f"repair run incomplete, no result written; partial artifacts in {output}"
    except (KeyboardInterrupt, _TerminationRequested):
        state = f"saved state not determined; inspect {output} before use"
    print(f"{what}: {state}", file=sys.stderr)


def _cmd_repair(args: argparse.Namespace) -> int:
    sequence = repair_sequences.get_sequence(args.sequence)
    task = local_tasks.get_task_spec(args.task)
    config = RepairConfig(task_id=args.task, provider="mock", model_label="offline-mock", output_dir=args.output,
                          fixture_sequence_id=args.sequence, limits=sequence.limits)
    try:
        context = RepairContext(local_fixtures.get_bundle(args.task), find_tools())
        outcome = run_repair(task, config, context)
        result = outcome.result
        print(f"task:      {result.task_id}")
        print(f"sequence:  {args.sequence}")
        print(f"stop:      {result.stop_reason.value}")
        print(f"verdict:   {result.final_verdict.value}")
        print(f"category:  {result.final_category}")
        print(f"calls:     {result.provider_calls} (repairs {result.repairs_invoked}, "
              f"prepared but not sent {result.prepared_not_invoked})")
        for attempt in result.attempts:
            detail = attempt.category if attempt.category is not None else getattr(attempt.halt_reason, "value", "-")
            print(f"attempt {attempt.attempt_index}: {attempt.outcome.value:11} {detail}")
        print(f"artifacts: {outcome.run_root}")
        return {Verdict.PASS: EXIT_PASS, Verdict.FAIL: EXIT_FAIL, Verdict.UNKNOWN: EXIT_UNKNOWN}[result.final_verdict]
    except (ConfigError, OutputExistsError, OutputDirectoryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:
        _report_repair_interruption(args.output, "interrupted")
        return EXIT_INTERRUPTED
    except _TerminationRequested as exc:
        _report_repair_interruption(args.output, f"terminated by signal {exc.signum}")
        return 128 + exc.signum


_MAX_LIVE_CONFIG_BYTES = 64 * 1024


def default_ledger_dir() -> Path:
    """The ledger directory shared by every live run of this user on this machine."""
    return Path.home() / ".verilog-copilot" / "live"


def _live_provider(limits):
    """The live adapter. A function so tests can replace it; the SDK is imported
    only when a call is made."""
    from verilog_copilot.providers.anthropic import AnthropicProvider
    return AnthropicProvider(limits=limits)


def _host_verifier(task_id: str):
    """Measure this host's isolated execution context: the Docker runtime and the
    profile it actually reports (daemon, engine, image, tool versions), with the
    trusted bundle. Returns the verifier and a note when nothing usable was
    found; the service's gate decides. A function so tests can replace it."""
    from verilog_copilot.live_service import HostVerifier
    from verilog_copilot.tools import isolation
    bundle = local_fixtures.get_bundle(task_id)
    runtime = isolation.find_docker()
    if runtime is None:
        return HostVerifier(None, None, bundle), "no Docker CLI or daemon socket was found"
    with tempfile.TemporaryDirectory(prefix="vc-live-measure-") as work:
        try:
            profile = isolation.proposed_profile(runtime, Path(work))
        except isolation.IsolationError as exc:
            return HostVerifier(None, runtime, bundle), f"the isolated worker could not be measured: {exc}"
    return HostVerifier(profile, runtime, bundle), None


def _load_live_config(path: Path):
    """Read the configuration as a regular file: opened non-blocking and without
    following a final symlink, so a FIFO, device or symlink is refused at once
    (review M3L2B-R1-I1); bounded to 64 KiB; strict JSON."""
    from verilog_copilot import live_models
    from verilog_copilot.repair_storage import RecordLoadError, _read_regular, parse_strict_json
    try:
        data = _read_regular(Path(path), _MAX_LIVE_CONFIG_BYTES)
    except ValueError:
        raise live_models.LiveConfigError([f"the configuration must be a regular file of at most "
                                           f"{_MAX_LIVE_CONFIG_BYTES} bytes (not a symlink)"]) from None
    except OSError as exc:
        raise live_models.LiveConfigError([f"cannot read the configuration ({type(exc).__name__}); "
                                           "it must be a regular file, not a symlink"]) from None
    try:
        mapping = parse_strict_json(data)
    except RecordLoadError as exc:
        raise live_models.LiveConfigError([str(exc)]) from None
    if not isinstance(mapping, dict):
        raise live_models.LiveConfigError(["the configuration must be a JSON object"])
    return live_models.load_live_config(mapping)


def _load_custom_spec(path: Path):
    """Read ``--spec`` (custom_spec v1 §4.1): a regular file opened non-blocking
    without following a final symlink, at most 32 KiB, then the strict spec-file
    adapter. Every message is fixed and never repeats the file's contents."""
    from verilog_copilot import custom_spec
    from verilog_copilot.repair_storage import _read_regular
    try:
        data = _read_regular(Path(path), custom_spec.MAX_SPEC_FILE_BYTES)
    except ValueError:
        raise custom_spec.CustomSpecError([custom_spec.SpecProblem(
            "record", custom_spec.INVALID, f"the specification must be a regular file of at most "
            f"{custom_spec.MAX_SPEC_FILE_BYTES} bytes (not a symlink)")]) from None
    except OSError as exc:
        raise custom_spec.CustomSpecError([custom_spec.SpecProblem(
            "record", custom_spec.INVALID, f"cannot read the specification ({type(exc).__name__}); it must be a "
            "regular file, not a symlink")]) from None
    return custom_spec.from_record_json(data)


def _report_live_interruption(output: Path, what: str) -> None:
    """Describe an interrupted live run by what was saved (review M3L2B-R1-N1): the
    signal may arrive after ``result.json`` was published, while the reservation
    was being closed. Only file metadata is checked; nothing is read."""
    try:
        root = Path(output)
        if (root / "result.json").is_file():
            state = (f"the live run had already completed: result.json was written in {output}; its spend "
                     "reservation may still be open and counts in full until it is resolved")
        elif root.exists():
            state = (f"live run incomplete, no result written; partial artifacts in {output}; the spend "
                     "reservation stays open and counts in full until it is resolved")
        else:
            state = (f"live run incomplete, no result written; no run directory at {output}; the spend "
                     "reservation, if it was made, stays open and counts in full until it is resolved")
    except (KeyboardInterrupt, _TerminationRequested, OSError):
        state = f"saved state not determined; inspect {output} and the ledger before use"
    print(f"{what}: {state}", file=sys.stderr)


def _cmd_live(args: argparse.Namespace, command: str) -> int:
    """``live-generate`` (generate_only) and ``live-verify`` (verify_isolated):
    one shared path into ``live_service.run_live_demo``; no repair logic here."""
    from verilog_copilot import live_models
    from verilog_copilot.live_ledger import LedgerError
    from verilog_copilot.live_service import run_live_demo
    from verilog_copilot.live_storage import LiveStorageError
    from verilog_copilot.tools.isolation import IsolationError
    mode = live_models.LiveMode.GENERATE_ONLY if command == "live-generate" else live_models.LiveMode.VERIFY_ISOLATED
    if not args.allow_paid_call:
        print(f"error: {command} makes paid API requests; pass --allow-paid-call only for an authorized run",
              file=sys.stderr)
        return EXIT_USAGE
    spec = None
    if getattr(args, "spec", None) is not None:  # only live-generate has --spec; read before the config is used
        from verilog_copilot.custom_spec import CustomSpecError
        try:
            spec = _load_custom_spec(args.spec)
        except CustomSpecError as exc:
            print(f"error: invalid custom specification: {exc}", file=sys.stderr)
            return EXIT_USAGE
    try:
        config = _load_live_config(args.config)
    except live_models.LiveConfigError as exc:
        print(f"error: invalid live configuration: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if config.mode is not mode:
        print(f"error: {command} runs {mode.value} configurations; this one is {config.mode.value}",
              file=sys.stderr)
        return EXIT_USAGE
    verifier, note = None, None
    if mode is live_models.LiveMode.VERIFY_ISOLATED:
        verifier, note = _host_verifier(config.task_id)  # before any reservation; no paid call yet
    ledger_dir = args.ledger_dir if args.ledger_dir is not None else default_ledger_dir()
    try:
        outcome = run_live_demo(config, session_id=args.session, provider=_live_provider(config.limits),
                                ledger_dir=ledger_dir, verifier=verifier, custom_spec=spec)
    except (live_models.LiveConfigError, OutputExistsError, LedgerError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        if note:
            print(f"note: {note}", file=sys.stderr)
        return EXIT_USAGE
    except LiveStorageError as exc:
        print(f"error: the live run could not be stored: {exc}; inspect {config.output_dir} and the ledger",
              file=sys.stderr)
        return EXIT_UNKNOWN
    except IsolationError as exc:  # a host-side inconsistency in the isolated backend, never a design outcome
        print(f"error: the isolated verification failed on the host: {exc}; inspect {config.output_dir} and the "
              "ledger", file=sys.stderr)
        return EXIT_UNKNOWN
    except KeyboardInterrupt:
        _report_live_interruption(config.output_dir, "interrupted")
        return EXIT_INTERRUPTED
    except _TerminationRequested as exc:
        _report_live_interruption(config.output_dir, f"terminated by signal {exc.signum}")
        return 128 + exc.signum
    result, entry = outcome.result, outcome.ledger_entry
    attempt = result.attempts[0]
    print(f"task:      {result.task_id}")
    if spec is not None:
        print(f"source:    custom specification {spec.spec_sha256()} (generation only; nothing is verified)")
    print(f"mode:      {result.mode.value}")
    print(f"stop:      {result.stop_reason.value}")
    print(f"verdict:   {result.final_verdict.value}")
    print(f"category:  {result.final_category}")
    print(f"calls:     {result.inference_calls} inference, {result.token_count_calls} token count"
          + (f", {result.repairs_invoked} repair" if mode is live_models.LiveMode.VERIFY_ISOLATED else ""))
    print(f"origin:    {attempt.origin.value if attempt.origin else '-'}")
    if mode is live_models.LiveMode.VERIFY_ISOLATED:
        for a in result.attempts:
            isolated = f"{a.isolated.verdict.value}/{a.isolated.failure_category.value}" if a.isolated else "-"
            print(f"attempt {a.attempt_index}: {a.outcome.value}, category {a.category or '-'}, "
                  f"isolated {isolated}" + (f", halted {a.halt_reason.value}" if a.halt_reason else ""))
        print(f"profile:   {verifier.profile.profile_id} ({live_models.execution_profile_sha256(verifier.profile)})")
    print(f"spend:     reserved {result.reserved_microusd} µUSD; ledger {entry.status.value}"
          + (f", estimate {entry.charged_microusd} µUSD" if entry.charged_microusd is not None else ""))
    print(f"artifacts: {outcome.run_root}")
    for warning in (outcome.ledger_warning, outcome.storage_warning):
        if warning:
            print(f"warning: {warning}", file=sys.stderr)
    return {Verdict.PASS: EXIT_PASS, Verdict.FAIL: EXIT_FAIL, Verdict.UNKNOWN: EXIT_UNKNOWN}[result.final_verdict]


def _cmd_live_generate(args: argparse.Namespace) -> int:
    return _cmd_live(args, "live-generate")


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    previous = {}
    if threading.current_thread() is threading.main_thread():
        for signum in _TERMINATION_SIGNALS:
            previous[signum] = signal.signal(signum, _raise_termination)
    try:
        if args.command == "verify":
            return _cmd_verify(args, argv)
        if args.command == "generate":
            return _cmd_generate(args)
        if args.command == "repair":
            return _cmd_repair(args)
        if args.command == "live-generate":
            return _cmd_live_generate(args)
        if args.command == "live-verify":
            return _cmd_live(args, "live-verify")
    except KeyboardInterrupt:
        print("interrupted: run incomplete, no verdict written", file=sys.stderr)
        return EXIT_INTERRUPTED
    except _TerminationRequested as exc:
        print(f"terminated by signal {exc.signum}: run incomplete", file=sys.stderr)
        return 128 + exc.signum
    except Exception as exc:  # never let a crash look like exit 1 (design failure)
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
    return EXIT_USAGE  # pragma: no cover - argparse enforces a command
