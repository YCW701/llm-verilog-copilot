"""Read-only, bounded views of stored runs for the demo webpage (live demo L5).

Everything under the runs directory is untrusted. A run is named by a single
safe path segment, must be a plain directory (never a symlink) directly under
the runs root, and is interpreted only through the reviewed readers:

* the manifest's record family is read first (``live_models.record_family``);
* a live run is inspected with ``live_inspection.inspect_live_run``, an offline
  repair run with ``repair_storage.inspect_repair_run``; any other family is
  shown as unsupported, with nothing interpreted;
* a verdict is shown only for a complete inspection. A complete inspection is
  consistency, not authority: nothing here grants a pass or permits execution;
* a complete **custom** run (custom_spec v1 §7, §8.4; slice C2b) gets no
  verdict at all. Its specification is rebuilt from the inspected
  ``public_task.json`` and must give the run's task id, and its stored outcome
  must be exactly one row of the §7 matrix, which names its headline:
  "Generated — not verified" or "No usable candidate". Anything else is shown
  as NO VERDICT. Custom output is never compiled, simulated or checked.
* a complete **version "2"** custom run (demo_v1 §5.3, §8.5; slice V1-D1) is
  named by its label, read from the manifest through
  ``live_inspection.manifest_custom_spec_v2`` and bound again to the run's task
  id and ``public_task.json``. A model-selected interface is re-read with
  ``rtl.read_interface`` from the hash-verified candidate bytes, never from
  stored metadata, and shown only when that reading and the stored interface
  stage are both ``ok``. It is "Ports chosen by the model", never verification.
* History rows (demo_v1 §9; ``history_rows``) are named from inspected runs
  only, within a fixed window; older rows are "Saved run" with no read at all.
  Times come from an inspected ``finished_at`` or the server's strict folder
  stamp, shown in UTC, else "time unknown"; raw stored text is never echoed.

Candidate bytes are read through the reviewed contained, bounded, no-follow
helpers and re-hashed against the inspected sha256 at the moment of reading, so
a file changed after inspection is refused. Downloads are allowlisted: each
attempt's ``candidate.v`` and a generated public summary; never logs, private
checker files or raw run archives. Rendering escapes all of it (``app.py``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from verilog_copilot import custom_spec as CS
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot import rtl
from verilog_copilot.prompts import CUSTOM_V2_PROMPT_VERSION
from verilog_copilot.live_inspection import inspect_live_run, manifest_custom_spec_v2
from verilog_copilot.repair_models import RepairResult, SanitizedFeedback, candidate_file_ref, repair_attempt_dir
from verilog_copilot.repair_storage import (MAX_INSPECT_JSON_BYTES, _contained, _read_regular, inspect_repair_run,
                                            load_record, parse_strict_json)

MAX_LISTED_RUNS = 200
MAX_SHOWN_CANDIDATE_BYTES = 64 * 1024
MAX_SHOWN_PROBLEMS = 40
# custom_spec v1 §7: the custom page's two headlines. The stored verdict and category keep their existing
# generate-only meanings and are shown only in the run details, labelled as an admission check.
CUSTOM_GENERATED = "generated"
CUSTOM_UNUSABLE = "unusable"
# Each §7 row as stored by the unchanged service: (verdict, category, stop reason, attempt outcome) -> reason.
_CUSTOM_ROWS: dict[tuple[str, str | None, str, str], str] = {
    ("unknown", "generation_only", "generated_not_verified", "completed"):
        "one module was generated from your description and saved; it was not compiled, simulated or checked",
    ("fail", "extraction_error", "non_repairable_outcome", "completed"):
        "the reply had no single usable Verilog block",
    ("unknown", "candidate_too_large", "non_repairable_outcome", "completed"):
        "the module exceeded the size limit",
    ("fail", "interface_mismatch", "non_repairable_outcome", "completed"):
        "the module does not match your declared name or ports",
    ("unknown", "unsupported_interface", "non_repairable_outcome", "completed"):
        "the module's port declarations could not be read",
    ("fail", "candidate_policy_violation", "non_repairable_outcome", "completed"):
        "the module uses a construct the demo does not allow",
    **{("unknown", category, "provider_failure", "completed"): "the provider call did not return a usable reply"
       for category in ("provider_error", "response_truncated", "response_too_large")},
    **{("unknown", None, stop, "not_invoked"):
       f"no generation request was sent (stop reason {stop}); a token-count request may already have been sent, "
       "as the operation counts in the run details show"
       for stop in ("token_count_failed", "prompt_budget_exceeded", "deadline_exceeded", "artifact_budget_exhausted")},
}
# A model-selected (version "2") interface has no declaration to mismatch: under observe-1 a mismatch is a missing or
# misnamed module or a repeated port, and "unsupported" includes ports outside the declarable form (demo_v1 §5.2).
_MODEL_SELECTED_REASONS = {
    "interface_mismatch": "the generated code does not declare the required module, or declares a port twice",
    "unsupported_interface": "the generated module's interface is outside the supported form, so its ports could "
                             "not be read",
}
CUSTOM_V2_UNBOUND = ("this run's saved name and specification no longer match its task, so nothing in it is "
                     "claimed")
MODEL_SELECTED_NOTE = ("Ports chosen by the model (read from the generated code; not a user-approved interface and "
                       "not evidence of correct behaviour)")
DECLARED_MATCH = "Matches your declared ports"
PORTS_NOT_SHOWN = "The model's ports are not shown: the generated code did not give a readable interface."
NO_CODE_KEPT = "No ports are shown: no generated code was kept for this run."
# demo_v1 §9: fixed display names for the registered example; never read from run metadata.
REGISTRY_TITLES = {"adder4": "4-bit adder (verified example)"}
MOCK_TITLES = {"adder4": "4-bit adder · offline mock"}
SAVED_RUN, INCOMPLETE_RUN, TIME_UNKNOWN = "Saved run", "Incomplete run", "time unknown"
_FOLDER_STAMP = re.compile(r"(?:live|custom|mock)-(\d{8}-\d{6})-[0-9a-f]{6}")
CUSTOM_NOT_SHOWN = ("this custom run's stored outcome is not one row of the custom outcome matrix (custom_spec v1 "
                    "§7), so nothing in it is claimed")
_ATTEMPT_FILES = ("request.json", "feedback.json", "response.json", "candidate.json", "candidate.v",
                  "isolated_verification.json", "verification")


class Source:
    LIVE = "live"
    MOCK = "mock"


@dataclass(frozen=True)
class AttemptView:
    index: int
    outcome: str
    category: str | None
    verdict: str | None
    halt_reason: str | None
    stages: tuple[tuple[str, str, str | None], ...]  # (stage, status, category)
    checker: str | None  # e.g. "256 of 256 checks, 0 errors"
    feedback: tuple[str, ...]  # sanitized feedback sent with this attempt's request
    candidate_sha256: str | None
    candidate_text: str | None
    candidate_note: str | None
    usage: str | None


@dataclass(frozen=True)
class CustomView:
    """A complete custom run's specification and §7 headline (no verdict)."""
    description: str
    top_module: str
    ports: tuple[tuple[str, bool, int, int, str], ...]  # (direction, signed, msb, lsb, name), declared order
    clock: str | None
    reset: str | None
    spec_sha256: str
    headline: str  # CUSTOM_GENERATED or CUSTOM_UNUSABLE
    reason: str
    # version "2" only (demo_v1 §8.5); version "1" keeps the defaults
    version: str = "1"
    label: str | None = None
    top_module_origin: str | None = None  # "declared" or "derived"
    interface: str = "declared"  # or "model_selected"
    interface_ok: bool = False  # the stored interface stage and the page's own reading are both ok
    observed_ports: tuple[tuple[str, bool, int | None, int | None, str], ...] | None = None  # model-selected, ok only
    prompt_version: str | None = None  # from the specification's version (the inspector binds it to the manifest)
    ports_note: str | None = None  # model-selected without shown ports: PORTS_NOT_SHOWN or NO_CODE_KEPT


def custom_outcome(verdict: str | None, category: str | None, stop: str | None,
                   attempt_outcome: str | None) -> tuple[str, str] | None:
    """The §7 headline and reason for one stored outcome, or None when it is no row of the matrix."""
    reason = _CUSTOM_ROWS.get((verdict, category, stop, attempt_outcome))  # type: ignore[arg-type]
    if reason is None:
        return None
    return (CUSTOM_GENERATED if stop == "generated_not_verified" else CUSTOM_UNUSABLE), reason


@dataclass(frozen=True)
class RunView:
    name: str
    source: str | None  # Source.LIVE / Source.MOCK, None when unsupported or unreadable
    complete: bool
    problems: tuple[str, ...]
    task_id: str | None = None
    verdict: str | None = None
    stop_reason: str | None = None
    category: str | None = None
    facts: tuple[tuple[str, str], ...] = ()
    attempts: tuple[AttemptView, ...] = ()
    profile_sha256: str | None = None
    custom: CustomView | None = None  # set only for a complete custom run (then there is no verdict to show)
    finished_at: str | None = None  # the inspected result's own text; shown only through history_time()


# --- run names and listing ------------------------------------------------------------------------------


def resolve_run(runs_root: Path, name: object) -> Path | None:
    """The run directory for ``name``, or None: a safe single segment, not hidden,
    a plain directory (not a symlink) directly under a plain runs root."""
    if not m.is_safe_id(name) or name.startswith("."):
        return None
    try:
        if not stat.S_ISDIR(os.lstat(runs_root).st_mode):
            return None
        path = runs_root / name
        return path if stat.S_ISDIR(os.lstat(path).st_mode) else None
    except OSError:
        return None


def list_runs(runs_root: Path) -> list[str]:
    """Up to ``MAX_LISTED_RUNS`` run names, newest first. Nothing is followed or read."""
    try:
        if not stat.S_ISDIR(os.lstat(runs_root).st_mode):
            return []
        found = []
        with os.scandir(runs_root) as entries:
            for entry in entries:
                if len(found) >= 4 * MAX_LISTED_RUNS:
                    break
                if entry.is_dir(follow_symlinks=False) and resolve_run(runs_root, entry.name) is not None:
                    found.append((entry.stat(follow_symlinks=False).st_mtime, entry.name))
    except OSError:
        return []
    return [name for _, name in sorted(found, reverse=True)[:MAX_LISTED_RUNS]]


# --- progress of a running job (no record is interpreted) ----------------------------------------------


def progress(run_dir: Path) -> dict:
    """Which stage files exist so far, per attempt: a bounded, no-follow scan of
    the fixed layout. Presence only; contents are never read while running."""
    out: dict[str, Any] = {"result": False, "attempts": []}
    try:
        if not stat.S_ISDIR(os.lstat(run_dir).st_mode):
            return out
        out["result"] = stat.S_ISREG(os.lstat(run_dir / "result.json").st_mode)
    except OSError:
        pass
    attempts_dirs = []  # the layout is tasks/<task>/samples/<sample>/attempts/NNN
    try:
        for task in _plain_dirs(run_dir / "tasks", 4):
            for sample in _plain_dirs(task / "samples", 4):
                attempts_dirs.extend(_plain_dirs(sample / "attempts", 8))
    except OSError:
        return out
    for attempt in sorted(attempts_dirs)[:8]:
        if not (attempt.name.isdigit() and len(attempt.name) == 3):
            continue
        present = []
        for name in _ATTEMPT_FILES:
            try:
                os.lstat(attempt / name)
                present.append(name)
            except OSError:
                pass
        out["attempts"].append({"index": int(attempt.name), "files": present})
    return out


def _plain_dirs(path: Path, limit: int) -> list[Path]:
    try:
        if not stat.S_ISDIR(os.lstat(path).st_mode):
            return []
    except OSError:
        return []
    found = []
    with os.scandir(path) as entries:
        for entry in entries:
            if len(found) >= limit:
                break
            if entry.is_dir(follow_symlinks=False) and m.is_safe_id(entry.name):
                found.append(path / entry.name)
    return found


# --- full views (after a job ends, or for a recorded run) ---------------------------------------------


def _manifest_family(run_dir: Path) -> L.RecordFamily | None:
    path = _contained(run_dir, "manifest.json")
    if path is None:
        return None
    try:
        return L.record_family(parse_strict_json(_read_regular(path, MAX_INSPECT_JSON_BYTES)))
    except (OSError, ValueError):
        return None


def load_view(runs_root: Path, name: str) -> RunView | None:
    """The bounded view of run ``name``; None when the name does not resolve."""
    run_dir = resolve_run(runs_root, name)
    if run_dir is None:
        return None
    family = _manifest_family(run_dir)
    if family is L.RecordFamily.LIVE:
        return _live_view(name, run_dir)
    if family is L.RecordFamily.REPAIR:
        return _repair_view(name, run_dir)
    what = "no readable manifest" if family is None else f"a {family.value} record"
    return RunView(name, None, False, (f"this run holds {what}; the demo shows only live and offline repair runs, "
                                       "and nothing in it was interpreted",))


def _bounded_problems(problems) -> tuple[str, ...]:
    shown = tuple(str(p)[:300] for p in list(problems)[:MAX_SHOWN_PROBLEMS])
    extra = len(problems) - len(shown)
    return shown + ((f"... and {extra} more",) if extra > 0 else ())


def _live_view(name: str, run_dir: Path) -> RunView:
    inspection = inspect_live_run(run_dir)
    result = inspection.result
    if not inspection.complete or result is None:
        return RunView(name, Source.LIVE, False, _bounded_problems(inspection.problems) or
                       ("the run is incomplete",))
    custom = None
    if L.is_custom_live_task_id(result.task_id):
        custom, problem = _custom_view(run_dir, result)
        if custom is None:
            return RunView(name, Source.LIVE, False, (problem,))
    attempts, digest = [], None
    for a in result.attempts:
        iso = a.isolated
        if iso is not None and iso.receipt is not None:
            digest = iso.receipt.profile_sha256
        attempts.append(_attempt_view(
            run_dir, a, L.live_attempt_dir(result.task_id, result.sample_id, a.attempt_index),
            checker=iso.checker if iso is not None else None,
            isolated=(None if iso is None else iso.verdict.value if iso.failure_category.value == "none"
                      else f"{iso.verdict.value} / {iso.failure_category.value}"),
            limit=result.limits.max_candidate_bytes,
            usage=(f"{a.usage.input_tokens} in / {a.usage.output_tokens} out tokens" if a.usage is not None
                   else ("usage unavailable" if a.response_id else None))))
    facts = (
        ("Mode", f"{result.mode.value} (live Claude Messages API)"),
        ("Model / effort", f"{result.profile.model} / {result.profile.effort}"),
        ("Inference calls", f"{result.inference_calls} (token counts {result.token_count_calls}, "
                            f"repairs {result.repairs_invoked}, retries {result.transport_retries})"),
        ("Usage", _usage(result.usage_input_tokens, result.usage_output_tokens)),
        ("Spend", f"reserved {_usd(result.reserved_microusd)}; estimate "
                  f"{_usd(result.estimated_microusd) if result.estimated_microusd is not None else 'unavailable'}"),
        ("Duration", f"{result.duration_s:.1f} s"),
        ("Started", result.started_at),
        ("Origin", "model_generated" if custom is not None else "model_generated (always, including after a pass)"),
    )
    return RunView(name, Source.LIVE, True, (), result.task_id, result.final_verdict.value, result.stop_reason.value,
                   result.final_category, facts, tuple(attempts), digest, custom, result.finished_at)


def _custom_view(run_dir: Path, result: L.LiveResult) -> tuple[CustomView | None, str]:
    """The specification and §7 headline of a complete custom run. The public task is
    read again here (bounded, no-follow) and must rebuild a specification whose id is
    the inspected run's, so a file swapped after inspection is refused."""
    if len(result.attempts) != 1:
        return None, CUSTOM_NOT_SHOWN
    attempt = result.attempts[0]
    row = custom_outcome(result.final_verdict.value, result.final_category, result.stop_reason.value,
                         attempt.outcome.value)
    if row is None or attempt.category != result.final_category:
        return None, CUSTOM_NOT_SHOWN
    task, _ = _load(run_dir, "public_task.json", m.TaskSpec)
    if isinstance(task, m.TaskSpec) and task.revision == m.CUSTOM_V2_TASK_REVISION:
        return _custom_v2_view(run_dir, result, task, row)
    try:
        spec = CS.from_task_spec(task)
    except CS.CustomSpecError:
        spec = None
    if spec is None or spec.task_id() != result.task_id:
        return None, "public_task.json no longer gives this custom run's specification; nothing in it is claimed"
    ports = tuple((p.direction.value, p.signed, p.msb, p.lsb, p.name) for p in spec.ports)
    return CustomView(spec.description, spec.top_module, ports, spec.clock, spec.reset, spec.spec_sha256(),
                      *row), ""


def _custom_v2_view(run_dir: Path, result: L.LiveResult, task: m.TaskSpec,
                    row: tuple[str, str]) -> tuple[CustomView | None, str]:
    """A complete version "2" custom run (demo_v1 §8.5). The label comes from the manifest's
    validated record, which must still give the inspected run's task id and exactly the
    stored public task. Observed ports are re-read from the hash-verified candidate bytes."""
    spec = manifest_custom_spec_v2(run_dir)
    if spec is None or spec.task_id() != result.task_id or spec.to_task_spec() != task:
        return None, CUSTOM_V2_UNBOUND
    headline, reason = row
    if spec.model_selected:
        reason = _MODEL_SELECTED_REASONS.get(result.final_category or "", reason)
    elif spec.top_module_origin == CS.ORIGIN_DERIVED and result.final_category == "interface_mismatch":
        reason = "the module does not match the derived module name or your declared ports"
    attempt = result.attempts[0]
    stored_ok = any(s.stage is m.GenerationStage.INTERFACE and s.status is m.StageStatus.OK for s in attempt.stages)
    interface_ok, observed = False, None
    if stored_ok and attempt.candidate_sha256 is not None:
        rel = f"{L.live_attempt_dir(result.task_id, result.sample_id, 0)}/candidate.v"
        data = read_candidate(run_dir, rel, attempt.candidate_sha256, result.limits.max_candidate_bytes)
        reading = rtl.read_interface(data, task) if data is not None else None
        if reading is not None and reading.status is m.InterfaceStatus.OK:
            interface_ok = True
            if spec.model_selected:
                observed = tuple((p.direction.value, p.signed, p.msb, p.lsb, p.name)
                                 for p in reading.observed_ports or ())
    note = None
    if spec.model_selected and observed is None:  # a not-sent or unusable reply kept no code to read ports from
        note = PORTS_NOT_SHOWN if attempt.candidate_sha256 is not None else NO_CODE_KEPT
    ports = tuple((p.direction.value, p.signed, p.msb, p.lsb, p.name) for p in spec.ports)
    return CustomView(spec.description, spec.top_module, ports, spec.clock, spec.reset, spec.spec_sha256(),
                      headline, reason, version=CS.CUSTOM_SPEC_V2_VERSION, label=spec.label,
                      top_module_origin=spec.top_module_origin, interface=spec.interface,
                      interface_ok=interface_ok, observed_ports=observed,
                      prompt_version=CUSTOM_V2_PROMPT_VERSION, ports_note=note), ""


# --- History rows (demo_v1 §9) --------------------------------------------------------------------------


@dataclass(frozen=True)
class HistoryRow:
    name: str  # the run id: the link target only
    title: str  # the readable name (escaped when rendered)
    view: RunView | None  # None beyond the inspection window: nothing was read
    labelled_incomplete: bool  # an incomplete version "2" run named by its still-binding manifest record
    time: str  # "Dec 5, 2026 10:30:59 UTC" or TIME_UNKNOWN


def history_time(finished_at: object, name: str) -> str:
    """An inspected result's ``finished_at`` (timezone-aware ISO 8601, shown in UTC), else the
    server's own folder stamp ``<kind>-YYYYmmdd-HHMMSS-<6 hex>`` (UTC), else TIME_UNKNOWN. The
    stored text is parsed, never shown as is; nothing here raises."""
    moment = None
    if isinstance(finished_at, str) and len(finished_at) <= 64:
        try:
            parsed = datetime.fromisoformat(finished_at)
            if parsed.tzinfo is not None:
                moment = parsed.astimezone(timezone.utc)
        except (ValueError, OverflowError):  # e.g. year 1 with a positive offset leaves the datetime range
            moment = None
    if moment is None:
        match = _FOLDER_STAMP.fullmatch(name) if isinstance(name, str) else None
        if match is not None:
            try:
                moment = datetime.strptime(match.group(1), "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
            except ValueError:
                moment = None
    if moment is None:
        return TIME_UNKNOWN
    return f"{moment:%b} {moment.day}, {moment.year} {moment:%H:%M:%S} UTC"  # seconds: review V1-D1 R1 N1


def _history_title(runs_root: Path, name: str, view: RunView | None) -> tuple[str, bool]:
    if view is None:
        return SAVED_RUN, False
    if view.complete and view.custom is not None:
        if view.custom.version == CS.CUSTOM_SPEC_V2_VERSION and view.custom.label:
            return view.custom.label, False
        return f"Described circuit · {view.custom.top_module}", False
    if view.complete and view.source == Source.LIVE and view.task_id in REGISTRY_TITLES:
        return REGISTRY_TITLES[view.task_id], False
    if view.complete and view.source == Source.MOCK:
        return MOCK_TITLES.get(view.task_id or "", "Offline mock run"), False
    if not view.complete and view.source == Source.LIVE:
        run_dir = resolve_run(runs_root, name)
        spec = manifest_custom_spec_v2(run_dir) if run_dir is not None else None
        if spec is not None:
            return spec.label, True
    return INCOMPLETE_RUN, False


def history_rows(runs_root: Path, inspected: int) -> list[HistoryRow]:
    """The History list, newest first (demo_v1 §9). Only the newest ``inspected`` runs are
    read (inspected, then named); every older row is "Saved run" with its folder-stamp time,
    and nothing in it is opened."""
    rows = []
    for i, name in enumerate(list_runs(runs_root)):
        view = load_view(runs_root, name) if i < inspected else None
        title, labelled = _history_title(runs_root, name, view)
        finished = view.finished_at if view is not None and view.complete else None
        rows.append(HistoryRow(name, title, view, labelled, history_time(finished, name)))
    return rows


def _repair_view(name: str, run_dir: Path) -> RunView:
    inspection = inspect_repair_run(run_dir)
    result = None
    if inspection.complete:
        result, problems = _load(run_dir, "result.json", RepairResult)
        if result is None:
            return RunView(name, Source.MOCK, False, _bounded_problems(problems))
    if result is None:
        return RunView(name, Source.MOCK, False, _bounded_problems(inspection.problems) or ("the run is incomplete",))
    attempts = []
    for a in result.attempts:
        v = a.verification
        attempts.append(_attempt_view(
            run_dir, a, repair_attempt_dir(result.task_id, result.sample_id, a.attempt_index),
            checker=v.checker if v is not None else None,
            isolated=None, limit=result.limits.max_candidate_bytes, usage=None,
            ref=candidate_file_ref(result.task_id, result.sample_id, a.attempt_index)))
    facts = (
        ("Mode", "offline mock (reviewed fixture responses; no API call)"),
        ("Provider calls", f"{result.provider_calls} (repairs {result.repairs_invoked})"),
        ("Duration", f"{result.duration_s:.1f} s"),
        ("Started", result.started_at),
    )
    return RunView(name, Source.MOCK, True, (), result.task_id, result.final_verdict.value, result.stop_reason.value,
                   result.final_category, facts, tuple(attempts), None, None, result.finished_at)


def _attempt_view(run_dir: Path, a: Any, base: str, *, checker: m.CheckerSummary | None, isolated: str | None,
                  limit: int, usage: str | None, ref: str | None = None) -> AttemptView:
    stages = tuple((s.stage.value, s.status.value, s.category) for s in a.stages)
    if isolated is not None:
        stages += (("isolated verification", isolated, None),)
    feedback: tuple[str, ...] = ()
    if a.attempt_index > 0:
        record, _ = _load(run_dir, f"{base}/feedback.json", SanitizedFeedback)
        if record is not None:
            feedback = tuple(_feedback_line(e) for e in record.entries)
            if record.truncated or record.omitted_entries:
                feedback += (f"({record.omitted_entries} further entries omitted by the sanitizer)",)
    text, note = None, None
    if a.candidate_sha256 is not None:
        data = read_candidate(run_dir, ref or f"{base}/candidate.v", a.candidate_sha256, limit)
        if data is None:
            note = "candidate.v could not be read or no longer matches the inspected hash"
        else:
            text = data[:MAX_SHOWN_CANDIDATE_BYTES].decode("utf-8", errors="replace")
            if len(data) > MAX_SHOWN_CANDIDATE_BYTES:
                note = f"showing the first {MAX_SHOWN_CANDIDATE_BYTES} of {len(data)} bytes; download for the rest"
    return AttemptView(a.attempt_index, a.outcome.value, a.category, a.verdict.value if a.verdict else None,
                       a.halt_reason.value if a.halt_reason else None, stages, _checker(checker), feedback,
                       a.candidate_sha256, text, note, usage)


def _feedback_line(entry) -> str:
    where = ""
    if entry.file_label:
        where = entry.file_label + (f":{entry.line}" if entry.line else "") + (f":{entry.column}" if entry.column
                                                                                 else "") + ": "
    counts = ""
    if entry.checks is not None:
        counts = f" ({entry.checks} checks, {entry.errors} errors)"
    return f"[{entry.kind.value}] {where}{entry.message}{counts}"[:400]


def _checker(summary: m.CheckerSummary | None) -> str | None:
    if summary is None:
        return None
    if summary.checks is None:
        return f"no complete checker summary (expected {summary.expected_checks} checks)"
    return f"{summary.checks} of {summary.expected_checks} checks, {summary.errors} errors"


def _usage(i: int | None, o: int | None) -> str:
    return "unavailable" if i is None or o is None else f"{i} input / {o} output tokens"


def _usd(micro: int | None) -> str:
    """Display only: whole cents as ``US$x.yy``; any other amount exactly, to the micro-dollar, so a real
    sub-cent charge (e.g. 3076 µUSD) never reads as zero and a remainder is never rounded up (review
    M3L6-LIVE-R2-N1). Integer arithmetic only; the ledger itself is untouched."""
    if micro is None:
        return "unavailable"
    sign, micro = ("-", -micro) if micro < 0 else ("", micro)
    dollars, rest = divmod(micro, 1_000_000)
    fraction = f"{rest:06d}".rstrip("0").ljust(2, "0")
    return f"{sign}US${dollars}.{fraction}"


def _load(run_dir: Path, rel: str, cls: type) -> tuple[Any | None, list[str]]:
    path = _contained(run_dir, rel)
    if path is None:
        return None, [f"{rel} is missing, unsafe or behind a symlink"]
    try:
        return load_record(cls, parse_strict_json(_read_regular(path, MAX_INSPECT_JSON_BYTES)))
    except (OSError, ValueError) as exc:
        return None, [f"{rel} is unreadable: {type(exc).__name__}"]


def read_candidate(run_dir: Path, rel: str, sha256: str, limit: int) -> bytes | None:
    """The candidate bytes at contained ``rel`` if they still hash to ``sha256``."""
    path = _contained(run_dir, rel)
    if path is None:
        return None
    try:
        data = _read_regular(path, limit)
    except (OSError, ValueError):
        return None
    return data if hashlib.sha256(data).hexdigest() == sha256 else None


# --- downloads ----------------------------------------------------------------------------------------


def download(runs_root: Path, name: str, key: str) -> tuple[str, bytes, str] | None:
    """(filename, bytes, content type) for an allowlisted download of a complete
    run, or None. Keys: ``summary`` and ``candidate-<attempt index>``."""
    view = load_view(runs_root, name)
    if view is None or not view.complete:
        return None
    if key == "summary":
        return f"{name}-summary.json", (json.dumps(summary(view), indent=2) + "\n").encode(), "application/json"
    if key.startswith("candidate-") and key[len("candidate-"):].isdigit() and len(key) <= len("candidate-") + 2:
        index = int(key[len("candidate-"):])
        attempt = next((a for a in view.attempts if a.index == index), None)
        if attempt is None or attempt.candidate_sha256 is None:
            return None
        run_dir = resolve_run(runs_root, name)
        data = _candidate_bytes(run_dir, view, index, attempt.candidate_sha256) if run_dir else None
        if data is None:
            return None
        return f"{name}-attempt{index}-candidate.v", data, "text/plain; charset=utf-8"
    return None


def _candidate_bytes(run_dir: Path, view: RunView, index: int, sha256: str) -> bytes | None:
    if view.source == Source.LIVE:
        inspection = inspect_live_run(run_dir)  # fresh: the result names the attempt's directory
        if not inspection.complete or inspection.result is None:
            return None
        r = inspection.result
        rel = f"{L.live_attempt_dir(r.task_id, r.sample_id, index)}/candidate.v"
        return read_candidate(run_dir, rel, sha256, r.limits.max_candidate_bytes)
    if not inspect_repair_run(run_dir).complete:
        return None
    result, _ = _load(run_dir, "result.json", RepairResult)
    if result is None:
        return None
    rel = candidate_file_ref(result.task_id, result.sample_id, index)
    return read_candidate(run_dir, rel, sha256, result.limits.max_candidate_bytes) if rel else None


def summary(view: RunView) -> dict:
    """The public summary download: the displayed facts, no logs or private files. A custom
    run keeps the same keys and adds a ``custom`` block: its stored verdict and category
    are an admission check, never a hardware result."""
    out = {
        "run": view.name,
        "source": view.source,
        "inspection_complete": view.complete,
        "task_id": view.task_id,
        "final_verdict": view.verdict,
        "stop_reason": view.stop_reason,
        "final_category": view.category,
        "execution_profile_sha256": view.profile_sha256,
        "facts": dict(view.facts),
        "attempts": [{
            "index": a.index, "outcome": a.outcome, "category": a.category, "verdict": a.verdict,
            "halt_reason": a.halt_reason, "checker": a.checker, "candidate_sha256": a.candidate_sha256,
            "stages": [list(s) for s in a.stages], "feedback": list(a.feedback), "usage": a.usage,
        } for a in view.attempts],
        "note": "Consistency of stored evidence only; this summary grants no pass and permits no execution.",
    }
    c = view.custom
    if c is not None:
        out["custom"] = {
            "task_source": "custom", "spec_sha256": c.spec_sha256, "headline": c.headline, "reason": c.reason,
            "description": c.description, "top_module": c.top_module,
            "ports": [{"direction": d, "signed": s, "msb": hi, "lsb": lo, "name": n} for d, s, hi, lo, n in c.ports],
            "clock": c.clock, "reset": c.reset,
            "note": ("Generation only: nothing was compiled, simulated or checked, and there is no trusted checker "
                     "for this design. final_verdict and final_category are the stored admission-check outcome, "
                     "not a hardware result."),
        }
        if c.version == CS.CUSTOM_SPEC_V2_VERSION:  # demo_v1: version "1" summaries keep exactly their keys
            out["custom"].update({
                "custom_spec_version": c.version, "label": c.label, "top_module_origin": c.top_module_origin,
                "interface": c.interface, "prompt_version": c.prompt_version,
                "observed_ports": None if c.observed_ports is None else [
                    {"direction": d, "signed": s, "msb": hi, "lsb": lo, "name": n}
                    for d, s, hi, lo, n in c.observed_ports],
                "interface_note": (MODEL_SELECTED_NOTE if c.interface == CS.INTERFACE_MODEL_SELECTED
                                   else DECLARED_MATCH if c.interface_ok else None),
            })
    return out
