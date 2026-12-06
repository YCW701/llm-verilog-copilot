"""Read-only inspection of one stored live run (live demo L4b).

``inspect_live_run(root) -> LiveInspection`` reports whether ``root`` is a
complete, internally consistent live run in the layout frozen by L1 and written
by ``live_storage.LiveRun``. Everything on disk is untrusted:

* **Family first.** ``manifest.json`` must carry the live tag
  (``live_models.record_family``); an offline generation or repair run, an
  untagged or ambiguous manifest is refused before anything else is read, so a
  live reader never reinterprets offline evidence (and the offline readers
  refuse live runs; see the tests).
* **Bounded, contained reads.** No symlink or non-regular object anywhere in the
  run; every JSON record is read as a bounded regular file without following a
  final symlink, parsed as strict JSON and constructed only if every field has
  exactly its declared type (``repair_storage.load_record``).
* **Inventory and hashes.** ``result.json`` must list every other file exactly
  once with its sha256, within the recorded artifact budget; a leftover
  temporary file or an unlisted file makes the run incomplete. A run without
  ``result.json`` is reported as incomplete (interrupted or failed), never
  repaired or completed.
* **Validators and cross-bindings.** The result passes ``check_live_result``
  under the historical spend bounds (stored US$25 records stay readable).
  The manifest names the same run, task, sample, trajectory, mode, model
  profile, limits and spend policy, and the attempt-0 prompt and fingerprint;
  in ``verify_isolated`` runs its execution section names the profile digest,
  trusted files and checker count every receipt carries. Per attempt: the
  request type and live identity, its ID and fingerprint, parent and feedback
  hash; ``feedback.json`` equals the request's feedback; the call records belong
  to the request; the response and candidate records match the attempt;
  ``candidate.v`` has the recorded hash; a repair's previous candidate is its
  parent's bytes; the stored isolated record equals the result's, and the
  ``isolated/`` logs are exactly the receipt's, each with the receipt's hash.

**Task source** (custom_spec v1 §6.2–§6.4, L7 slice C1b). The manifest may
carry ``task_source``: ``{"kind": "registry"}``, or ``{"kind": "custom",
"custom_spec_version": "1", "spec_sha256": …}``. Without it the run is a legacy
**registry** run and can never hold a custom task id. A registry run's public
task must equal the registry task and its attempt-0 prompt must be
``rtl-oneshot-v1`` rendered from it (repair attempts keep their own checks). A
custom run must rebuild, from ``public_task.json``, a valid specification whose
derived task is exactly the stored one and whose hash is the manifest's; it is
generate_only with one attempt, no isolated record and never a pass, and its
prompt is ``rtl-custom-v1`` re-rendered from the stored task. Its artifact layout is
closed: ``result.json`` may list only the run records and attempt 000's request,
response, candidate and call records, so a hash-listed feedback, repair attempt
or isolated file makes the run incomplete (review M3L7-C1B-R1-I1).

**Version "2" sources** (demo_v1 §5.4, §6, slice V1-C2): ``{"kind": "custom",
"custom_spec_version": "2", "spec_sha256", "record"}``, exactly those keys. The
stored record must pass ``custom_spec.validate_v2`` (``derive-1`` recomputed for
a derived module name), be exactly its validated form, hash to ``spec_sha256``,
give the run's task id, and derive a public task equal to ``public_task.json``
in every field. The custom generate-only and layout rules above apply unchanged;
the attempt-0 prompt is ``rtl-custom-v2`` re-rendered from that task. The
interface is re-read with ``rtl.read_interface`` (``observe-1`` for a
model-selected task), and for every revision ``u2`` task the stored interface
stage message must equal the re-derived diagnostics: an OK reading's message
lists every observed port, so a different port list with an unchanged ``ok``
status is still caught (review M3-V1A-R1-N1). This is a consistency check with
the same frozen checker, not an independent parser. A version "1" source with a
``record`` key, any other version or key set, and a version "2" source on a
registry or another custom id are refused with no fallback.
``manifest_custom_spec_v2(root)`` gives History a run's validated, bound record
from its manifest alone (demo_v1 §9), or None.

**Inspection is never authority.** A complete inspection says the stored
evidence is consistent with itself, nothing more: it grants no pass, no
repairability and no permission to execute anything. A replayed or displayed
result stays ``model_generated``; any new execution claim needs a fresh isolated
verification under the host's own context (``live_models.is_live_repairable``
and ``isolated_authority_problems`` take that context from the host, never from
these records). Hostile content yields problems, never an exception.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from verilog_copilot import custom_spec as CS
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot import rtl
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.live_feedback import live_repair_limits
from verilog_copilot.models import GenerationRequest, GenerationResponse, TaskSpec
from verilog_copilot.prompts import (CUSTOM_PROMPT_VERSION, CUSTOM_V2_PROMPT_VERSION, PROMPT_VERSION, PromptError,
                                     render_custom_prompt, render_custom_v2_prompt, render_prompt)
from verilog_copilot.repair_models import (AttemptOutcome, RepairCandidate, RepairRequest, SanitizedFeedback, check_repair_candidate,
                                           check_repair_request)
from verilog_copilot.providers.anthropic import LiveCallRecord, LiveFailureKind, error_code_for
from verilog_copilot.repair_storage import (MAX_INSPECT_JSON_BYTES, _contained, _hash_regular, _inventory,
                                            _load_file, _read_regular, load_record)

_RESULT = "result.json"
_MANIFEST = "manifest.json"


@dataclass(frozen=True)
class LiveInspection:
    """``complete``: the stored live run is internally consistent (see the
    module docstring). ``result`` is the loaded ``LiveResult`` when it loaded
    and validated, for display only; it is never a grant of trust."""

    complete: bool
    files: tuple[str, ...]
    problems: tuple[str, ...]
    result: L.LiveResult | None = None


def inspect_live_run(root: Path) -> LiveInspection:
    """Inspect the live run at ``root``. Never raises for hostile content."""
    root = Path(root)
    try:
        if root.is_symlink() or not root.is_dir():
            return LiveInspection(False, (), ("run directory is missing",))
        file_list, problems = _inventory(root)
        files = tuple(file_list)
        problems += [f"leftover temporary file {f}" for f in files if Path(f).name.endswith(".tmp")]
        if _MANIFEST not in files:
            return LiveInspection(False, files, tuple(problems + ["manifest.json is missing: not a live run"]))
        manifest = _load_file(root, _MANIFEST, None, problems)
        family = _family(manifest)
        if family is not L.RecordFamily.LIVE:
            return LiveInspection(False, files, tuple(problems + [
                f"not a live run: the manifest's record family is {family}; use the reader for that family"]))
        if _RESULT not in files:
            return LiveInspection(False, files, tuple(problems + [
                "result.json is missing: the live run is incomplete (interrupted or stopped before completion)"]))
        result = _load_file(root, _RESULT, L.LiveResult, problems)
        if result is None:
            return LiveInspection(False, files, tuple(problems))
        # A stored result is read under the historical bounds: runs recorded under LD-D4's US$25 total stay
        # inspectable. That never authorizes new spending (new runs are checked against the current policy).
        result_problems = L.check_live_result(result, spend_bounds=L.HISTORICAL_SPEND_BOUNDS)
        problems += [f"result: {p}" for p in result_problems]
        if result_problems:
            # Paths and records derive from the result; an invalid result is not traversed.
            problems.append("stored records were not inspected because result.json is invalid")
            return LiveInspection(False, files, tuple(problems))
        refs: dict[str, str] = {}
        for ref in result.artifacts:
            if not m.is_safe_relative_ref(ref.path):
                problems.append(f"unsafe artifact reference {ref.path!r}"[:300])
            elif ref.path in refs:
                problems.append(f"result lists {ref.path} more than once")
            else:
                refs[ref.path] = ref.sha256
        problems += [f"file {f} is not referenced by result.json" for f in sorted(set(files) - {_RESULT} - set(refs))]
        hash_problems, sizes = _hash_and_budget_problems(root, result, refs)
        problems += hash_problems
        problems += _record_problems(root, result, refs, sizes, manifest)
    except OSError as exc:
        return LiveInspection(False, (), (f"run could not be inspected: {type(exc).__name__}: {exc}",))
    return LiveInspection(not problems, files, tuple(problems), result if not problems else None)


def _family(manifest: Any) -> str | L.RecordFamily:
    try:
        return L.record_family(manifest)
    except L.RecordFamilyError as exc:
        return f"not determined ({exc})"


def _hash_and_budget_problems(root: Path, result: L.LiveResult,
                              refs: dict[str, str]) -> tuple[list[str], dict[str, int]]:
    """Each referenced file unchanged and present, and the stored bytes within
    the recorded artifact budget (terminal reserve kept for result.json).
    Returns the problems and the size of every file that was hashed."""
    problems, sizes = [], {}
    cap = result.limits.max_artifact_bytes
    try:
        total = _hash_regular(root / _RESULT, MAX_INSPECT_JSON_BYTES)[1]
    except (OSError, ValueError) as exc:
        return [f"result.json is unreadable: {exc}"], sizes
    stage = 0
    for rel, sha in refs.items():
        path = _contained(root, rel)
        if path is None:
            problems.append(f"artifact {rel} is missing, unsafe or behind a symlink")
            continue
        try:
            digest, size = _hash_regular(path, cap)
        except (OSError, ValueError) as exc:
            problems.append(f"artifact {rel} is unreadable: {exc}")
            continue
        if digest != sha:
            problems.append(f"artifact {rel} changed: it does not match its recorded sha256")
        sizes[rel] = size
        stage += size
        if stage + total > cap:
            return problems + [f"stored bytes exceed the recorded max_artifact_bytes ({cap})"], sizes
    if stage > cap - result.limits.terminal_reserve_bytes:
        problems.append(f"stage evidence ({stage} bytes) uses the terminal reserve")
    return problems, sizes


# --- helpers ----------------------------------------------------------------------------------------


def _same(a: Any, b: Any) -> bool:
    """Equal as canonical JSON: types count, so 2.0 is not 2 and true is not 1
    (review M3L4B-R1-I2)."""
    try:
        return m.canonical_json_bytes(a) == m.canonical_json_bytes(b)
    except (TypeError, ValueError):
        return False


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def _is_count(value: Any) -> bool:
    return type(value) is int and value >= 0


def _keys(doc: Any, keys: frozenset[str]) -> bool:
    return isinstance(doc, dict) and set(doc) == keys


# --- manifest (review M3L4B-R1-I2) ------------------------------------------------------------------

_MANIFEST_KEYS = frozenset({"live_schema_version", "layout_version", "created_at", "run_id", "task_id", "sample_id",
                            "trajectory_id", "package_version", "python", "platform", "code_revision", "config",
                            "adapter", "prompt", "request_fingerprint", "spend", "timing", "execution"})
_CONFIG_KEYS = frozenset({"task_id", "mode", "output_dir", "execution_profile_id", "profile", "limits", "spend"})
_SPEND_KEYS = frozenset({"session_id", "ledger_entry_id", "ledger_dir", "reserved_microusd", "pricing_checked_on"})
_IDENTITY = ("profile_id", "policy_version", "runtime", "runtime_version", "image_digest", "iverilog_version",
             "vvp_version")
_EXECUTION_KEYS = frozenset({"hdl_tools", "profile_sha256", "trusted_files", "expected_checks",
                             "verification_reserve_s", *_IDENTITY})
_GENERATE_ONLY_EXECUTION = {"hdl_tools": "never launched (generate_only)"}


def _recorded_profile(execution: dict) -> tuple[L.ExecutionProfile | None, list[str]]:
    """The execution profile the manifest's recorded identity describes, with the
    policy's fixed controls, or why it cannot be rebuilt. Stored-consistency only:
    the registries and today's runtime are not consulted, so a historical or
    copied run is judged by its own record."""
    if not all(isinstance(execution.get(k), str) for k in _IDENTITY):
        return None, ["the manifest's execution identity fields must be text"]
    profile = L.ExecutionProfile(**{k: execution[k] for k in _IDENTITY})
    problems = [f"the recorded execution profile: {p}" for p in L.check_execution_profile(profile)]
    if not problems and L.execution_profile_sha256(profile) != execution.get("profile_sha256"):
        problems.append("the manifest's recorded runtime, engine, image, policy and tool versions do not reproduce "
                        "its profile digest")
    return (None if problems else profile), problems


def _execution_problems(execution: Any, config: dict, result: L.LiveResult) -> list[str]:
    if result.mode is L.LiveMode.GENERATE_ONLY:
        problems = []
        if not _same(execution, _GENERATE_ONLY_EXECUTION):
            problems.append("a generate_only manifest records that no HDL tool was launched, and nothing else")
        if config.get("execution_profile_id") is not None:
            problems.append("a generate_only configuration names no execution profile")
        return problems
    if not _keys(execution, _EXECUTION_KEYS):
        return ["a verify_isolated manifest records exactly its execution context fields"]
    problems = []
    profile, profile_problems = _recorded_profile(execution)
    problems += profile_problems
    if config.get("execution_profile_id") != execution.get("profile_id"):
        problems.append("the configuration names another execution profile than the manifest records")
    checks = execution.get("expected_checks")
    if type(checks) is not int or checks < 1:
        problems.append("the manifest's expected_checks must be a positive integer")
    trusted = execution.get("trusted_files")
    reserve = execution.get("verification_reserve_s")
    if isinstance(reserve, bool) or not isinstance(reserve, (int, float)) or reserve <= 0:
        problems.append("the manifest's verification_reserve_s must be a positive number")
    for attempt in result.attempts:
        isolated, say = attempt.isolated, f"attempt {attempt.attempt_index}"
        if isolated is None:
            continue
        if isolated.checker is not None and isolated.checker.expected_checks != checks:
            problems.append(f"{say}: the checker count differs from the manifest")
        receipt = isolated.receipt
        if receipt is None:
            continue
        recorded = {k: execution.get(k) for k in ("profile_id", "profile_sha256", "policy_version", "image_digest",
                                                  "iverilog_version", "vvp_version")}
        stored = {k: getattr(receipt, k) for k in recorded}
        if not _same(stored, recorded) or not _same(receipt.trusted_files, trusted):
            problems.append(f"{say}: the receipt's profile, policy, image, tool versions or trusted files differ "
                            "from the manifest's execution context")
        if profile is not None and any(getattr(receipt.enforced, k) != getattr(profile, k) for k in (
                "cpus", "memory_bytes", "swap_bytes", "pids_limit", "scratch_bytes")):
            problems.append(f"{say}: the receipt's enforced limits differ from the recorded profile")
    return problems


# --- task source (custom_spec v1 §6.2-§6.4) ---------------------------------------------------------

_REGISTRY_SOURCE = {"kind": "registry"}
_CUSTOM_SOURCE_KEYS = frozenset({"kind", "custom_spec_version", "spec_sha256"})
_CUSTOM_V2_SOURCE_KEYS = _CUSTOM_SOURCE_KEYS | {"record"}
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_UNSUPPORTED_SOURCE = "manifest task_source is not a supported registry or custom (version 1 or 2) source"
_WRONG_TASK_ID = "the custom task_source's spec_sha256 does not give the run's task id"


def _source_problems(manifest: Any, result: L.LiveResult, task: TaskSpec | None,
                     initial: GenerationRequest | None, refs: dict[str, str] | None = None) -> list[str]:
    """The reader table of contract §6.2. ``task`` and ``initial`` are None when
    they did not load or validate; that is already reported."""
    if not isinstance(manifest, dict):
        return []
    custom_id = L.is_custom_live_task_id(result.task_id)
    if "task_source" not in manifest:
        if custom_id:
            return ["a manifest without task_source is a legacy registry run and cannot hold a custom task"]
        return _registry_problems(result, task, initial)
    source = manifest["task_source"]
    if _same(source, _REGISTRY_SOURCE):
        if custom_id:
            return ["a registry task_source cannot hold a custom task"]
        return _registry_problems(result, task, initial)
    if isinstance(source, dict) and source.get("custom_spec_version") == CS.CUSTOM_SPEC_V2_VERSION:
        spec, problems = _v2_source_spec(source, result.task_id)
        if spec is None:
            return problems
        return _custom_v2_problems(spec, result, task, initial) + _custom_layout_problems(result, refs or {})
    if not (_keys(source, _CUSTOM_SOURCE_KEYS) and source.get("kind") == "custom"
            and source.get("custom_spec_version") == CS.CUSTOM_SPEC_VERSION
            and isinstance(source.get("spec_sha256"), str) and _SHA256_RE.fullmatch(source["spec_sha256"])):
        return [_UNSUPPORTED_SOURCE]
    if result.task_id != CS.CUSTOM_TASK_PREFIX + source["spec_sha256"][:16]:
        return [_WRONG_TASK_ID]
    return _custom_problems(source["spec_sha256"], result, task, initial) + _custom_layout_problems(result, refs or {})


def _v2_source_spec(source: Any, task_id: Any) -> tuple[CS.CustomSpecV2 | None, list[str]]:
    """demo_v1 §6.2-§6.3: an exactly four-key version "2" source whose record is a valid,
    canonical specification hashing to ``spec_sha256``, and whose hash gives ``task_id``.
    Messages are fixed text; the record's label and description are never repeated."""
    if not (_keys(source, _CUSTOM_V2_SOURCE_KEYS) and source.get("kind") == "custom"
            and source.get("custom_spec_version") == CS.CUSTOM_SPEC_V2_VERSION
            and isinstance(source.get("spec_sha256"), str) and _SHA256_RE.fullmatch(source["spec_sha256"])):
        return None, [_UNSUPPORTED_SOURCE]
    digest = source["spec_sha256"]
    if task_id != CS.CUSTOM_TASK_PREFIX + digest[:16]:
        return None, [_WRONG_TASK_ID]
    try:
        spec = CS.validate_v2(source["record"])
    except CS.CustomSpecError as exc:
        return None, [f"the manifest's version 2 record is not a valid specification: {p.message}"
                      for p in exc.problems[:8]]
    except (AttributeError, TypeError, ValueError, RecursionError):
        return None, ["the manifest's version 2 record is not a valid specification"]
    if not _same(source["record"], spec.to_record()):
        return None, ["the manifest's version 2 record is not exactly its validated form"]
    if spec.spec_sha256() != digest:
        return None, ["the manifest's version 2 record does not have the manifest's spec_sha256"]
    return spec, []


def manifest_custom_spec_v2(root: Path) -> CS.CustomSpecV2 | None:
    """The validated version "2" record of the live run at ``root``, read from its
    manifest alone, or None (demo_v1 §9). It applies the source, record, hash and task-id
    rules of ``inspect_live_run`` so History can name an incomplete run by its label, but
    it is not an inspection: it says nothing about the rest of the run. One bounded,
    contained, no-follow read of ``manifest.json``; never raises for hostile content."""
    try:
        root = Path(root)
        if root.is_symlink() or not root.is_dir():
            return None
        problems: list[str] = []
        manifest = _load_file(root, _MANIFEST, None, problems)
        if problems or not isinstance(manifest, dict) or _family(manifest) is not L.RecordFamily.LIVE:
            return None
        spec, found = _v2_source_spec(manifest.get("task_source"), manifest.get("task_id"))
        return spec if not found else None
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return None


def _registry_problems(result: L.LiveResult, task: TaskSpec | None, initial: GenerationRequest | None) -> list[str]:
    """§6.3: the public task is the registry's, and attempt 0 is its one-shot
    prompt. Repair attempts keep their own version and lineage checks."""
    try:
        expected = local_tasks.get_task_spec(result.task_id)
    except KeyError:
        return ["the run's task is not in the task registry"]
    problems = []
    if task is not None and not _same(task, expected):
        problems.append("public_task.json differs from the registry task")
    if initial is not None:
        if initial.prompt_version != PROMPT_VERSION:
            problems.append(f"attempt 0 of a registry run must use prompt version {PROMPT_VERSION}")
        elif initial.prompt_text != render_prompt(expected):
            problems.append("attempt 0's prompt is not the one-shot prompt of the registry task")
    return problems


def _custom_v2_problems(spec: CS.CustomSpecV2, result: L.LiveResult, task: TaskSpec | None,
                        initial: GenerationRequest | None) -> list[str]:
    """demo_v1 §6.3: the custom generate-only rules, the record's task equal to
    ``public_task.json`` in every field, and the ``rtl-custom-v2`` prompt of that task."""
    problems = _generate_only_problems(result)
    expected_task = spec.to_task_spec()
    if task is not None and not _same(task, expected_task):
        problems.append("public_task.json is not the task derived from the manifest's version 2 record")
    if initial is not None:
        if initial.prompt_version != CUSTOM_V2_PROMPT_VERSION:
            problems.append(f"attempt 0 of a version 2 custom run must use prompt version {CUSTOM_V2_PROMPT_VERSION}")
        elif initial.prompt_text != render_custom_v2_prompt(expected_task):
            problems.append("attempt 0's prompt is not the rtl-custom-v2 prompt of the manifest's record")
    return problems


def _custom_problems(spec_sha256: str, result: L.LiveResult, task: TaskSpec | None,
                     initial: GenerationRequest | None) -> list[str]:
    """§6.4: generate_only, one attempt, nothing executed, never a pass; the
    stored task is exactly the one its rebuilt specification derives."""
    problems = _generate_only_problems(result)
    if task is None:
        return problems
    try:
        spec = CS.from_task_spec(task)
    except CS.CustomSpecError as exc:
        return problems + [f"public_task.json is not the task of a valid custom specification: {p.message}"
                           for p in exc.problems[:8]]
    if spec.spec_sha256() != spec_sha256:
        problems.append("the specification rebuilt from public_task.json does not have the manifest's spec_sha256")
    if initial is not None:
        if initial.prompt_version != CUSTOM_PROMPT_VERSION:
            problems.append(f"attempt 0 of a custom run must use prompt version {CUSTOM_PROMPT_VERSION}")
        else:
            try:
                expected = render_custom_prompt(task)
            except PromptError:
                expected = None
            if initial.prompt_text != expected:
                problems.append("attempt 0's prompt is not the custom prompt rendered from public_task.json")
    return problems


def _generate_only_problems(result: L.LiveResult) -> list[str]:
    """The custom run rules shared by versions "1" and "2" (custom_spec v1 §6.4)."""
    problems = []
    if result.mode is not L.LiveMode.GENERATE_ONLY:
        problems.append("a custom run must be generate_only")
    if result.final_verdict is m.Verdict.PASS:
        problems.append("a custom run cannot record a pass: no trusted checker exists for it")
    if len(result.attempts) != 1 or result.attempts[0].attempt_index != 0:
        problems.append("a custom run has exactly one attempt")
    if any(a.isolated is not None for a in result.attempts):
        problems.append("a custom run has no isolated verification record")
    return problems


# The only files a custom generate-only run may hold (§6.4; review M3L7-C1B-R1-I1): the run
# records and attempt 000's request, response, candidate and call records. Which of these
# must be present is checked elsewhere; this closes the layout against everything else.
_CUSTOM_RUN_FILES = frozenset({"manifest.json", "public_task.json"})
_CUSTOM_ATTEMPT_FILES = frozenset(L.LIVE_ATTEMPT_FILES[k] for k in (
    "request", "response", "candidate_record", "candidate", "calls"))
_MAX_LAYOUT_PROBLEMS = 8


def _custom_layout_problems(result: L.LiveResult, refs: dict[str, str]) -> list[str]:
    """Every artifact ``result.json`` lists must be in the custom layout, whatever
    its hash: no feedback, isolated record or log, and no attempt other than 000.
    Paths and names only; a forbidden file's contents are never read."""
    try:
        base = L.live_attempt_dir(result.task_id, result.sample_id, 0)
    except ValueError:
        return ["a custom run's task or sample ID cannot name its attempt directory"]
    allowed = _CUSTOM_RUN_FILES | {f"{base}/{name}" for name in _CUSTOM_ATTEMPT_FILES}
    extra = sorted(path for path in refs if path not in allowed)
    problems = [f"a custom generate-only run cannot hold {path[:200]}: only attempt 000's request, response, "
                "candidate and call records are allowed (no feedback, repair attempt or isolated evidence)"
                for path in extra[:_MAX_LAYOUT_PROBLEMS]]
    if len(extra) > _MAX_LAYOUT_PROBLEMS:
        problems.append(f"{len(extra) - _MAX_LAYOUT_PROBLEMS} more artifacts are outside the custom layout")
    return problems


def _manifest_problems(manifest: Any, result: L.LiveResult, initial: GenerationRequest | None,
                       responses: list[GenerationResponse]) -> list[str]:
    if not (_keys(manifest, _MANIFEST_KEYS) or _keys(manifest, _MANIFEST_KEYS | {"task_source"})):
        return ["manifest.json does not have exactly the live manifest fields"]
    problems = []
    if manifest.get("layout_version") != L.LIVE_LAYOUT_VERSION:
        problems.append(f"unsupported live layout_version {manifest.get('layout_version')!r} "
                        f"(supported: {L.LIVE_LAYOUT_VERSION!r})")
    for name in ("run_id", "task_id", "sample_id", "trajectory_id"):
        if manifest.get(name) != getattr(result, name):
            problems.append(f"manifest {name} differs from the result")
    for name in ("created_at", "package_version", "python", "platform"):
        if not _is_text(manifest.get(name)):
            problems.append(f"manifest {name} must be text")
    config = manifest.get("config")
    if not _keys(config, _CONFIG_KEYS) or not _is_text(config.get("output_dir")) or not _same(
            {k: config.get(k) for k in ("task_id", "mode", "profile", "limits", "spend")},
            {"task_id": result.task_id, "mode": result.mode.value, "profile": result.profile,
             "limits": result.limits, "spend": result.spend}):
        problems.append("manifest config does not record exactly the result's task, mode, model profile, limits "
                        "and spend")
        config = config if isinstance(config, dict) else {}
    spend = manifest.get("spend")
    if not _keys(spend, _SPEND_KEYS) or not m.is_safe_id(spend.get("session_id")) \
            or not all(_is_text(spend.get(k)) for k in ("ledger_entry_id", "ledger_dir")) \
            or not _same(spend.get("reserved_microusd"), result.reserved_microusd) \
            or spend.get("pricing_checked_on") != result.spend.pricing.checked_on:
        problems.append("manifest spend does not record the result's reservation and pricing date")
    timing = manifest.get("timing")
    if not isinstance(timing, dict) or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
                                               for v in timing.values()):
        problems.append("manifest timing must hold positive numbers")
    elif result.mode is L.LiveMode.VERIFY_ISOLATED and isinstance(manifest.get("execution"), dict) and not _same(
            timing.get("verification_reserve_s"), manifest["execution"].get("verification_reserve_s")):
        problems.append("manifest timing and execution record different verification reserves")
    adapter = manifest.get("adapter")
    if not _keys(adapter, frozenset({"adapter_id", "adapter_version"})) \
            or not all(_is_text(v) for v in adapter.values()):
        problems.append("manifest adapter must name the adapter ID and version")
    elif any((r.adapter_id, r.adapter_version) != (adapter["adapter_id"], adapter["adapter_version"])
             for r in responses):
        problems.append("a stored response names another adapter than the manifest")
    if initial is not None and (not _same(manifest.get("prompt"),
                                          {"version": initial.prompt_version, "sha256": initial.prompt_sha256})
                                or manifest.get("request_fingerprint") != initial.fingerprint):
        problems.append("manifest prompt or request fingerprint differs from the attempt-0 request")
    problems += _execution_problems(manifest.get("execution"), config, result)
    return problems


# --- records ----------------------------------------------------------------------------------------


def _record_problems(root: Path, result: L.LiveResult, refs: dict[str, str], sizes: dict[str, int],
                     manifest: Any) -> list[str]:
    """Load every stored record by its layout position and bind it to the
    validated result. Called only for a valid result; derived paths are guarded."""
    problems: list[str] = []
    limits, repair_limits = result.limits, live_repair_limits(result.limits)
    adapter = manifest.get("adapter") if isinstance(manifest, dict) else None
    adapter_id = adapter.get("adapter_id") if isinstance(adapter, dict) else None
    required = [_MANIFEST, "public_task.json"]
    task = _load_file(root, "public_task.json", TaskSpec, problems)
    if task is not None:
        task_problems = m.check_task_spec(task)
        problems += [f"public_task.json: {p}" for p in task_problems]
        task = None if task_problems else task
    initial: GenerationRequest | None = None
    responses: list[GenerationResponse] = []
    candidates: dict[str, tuple[RepairCandidate, int]] = {}
    for attempt in result.attempts:
        index = attempt.attempt_index
        base = L.live_attempt_dir(result.task_id, result.sample_id, index)
        say = f"attempt {index}"
        required += [f"{base}/request.json", f"{base}/provider_calls.json"]
        if index == 0:
            request = _load_file(root, f"{base}/request.json", GenerationRequest, problems)
            initial = request
            checks = m.check_request(request) if request is not None else []
        else:
            required.append(f"{base}/feedback.json")
            request = _load_file(root, f"{base}/request.json", RepairRequest, problems)
            checks = check_repair_request(request, repair_limits) if request is not None else []
            feedback = _load_file(root, f"{base}/feedback.json", SanitizedFeedback, problems)
            if request is not None and feedback is not None and feedback != request.feedback:
                problems.append(f"{say}: feedback.json differs from the request's feedback")
        if request is None:
            continue
        problems += [f"{say} request: {p}" for p in checks]
        problems += [f"{say} request: {p}" for p in L.check_live_request_identity(
            request.model_label, request.settings, request.max_response_bytes, limits)]
        if (request.request_id, request.fingerprint, request.run_id, request.sample_id, request.trajectory_id,
                request.attempt_index, request.task.task_id) != (
                attempt.request_id, attempt.request_fingerprint, result.run_id, result.sample_id,
                result.trajectory_id, index, result.task_id):
            problems.append(f"{say}: request.json is not this attempt's request")
        if task is not None and not _same(request.task, task):  # every request, not only attempt 0 (I1)
            problems.append(f"{say}: the request's task differs from public_task.json")
        if isinstance(request, RepairRequest):
            parent = candidates.get(request.parent_candidate_id)
            if (request.parent_candidate_id, request.feedback_sha256) != (
                    attempt.parent_candidate_id, attempt.feedback_sha256):
                problems.append(f"{say}: the request's parent or feedback hash differs from the attempt")
            if parent is None or parent[1] != index - 1 or \
                    parent[0].candidate_sha256 != request.previous_candidate_sha256:
                problems.append(f"{say}: the previous candidate is not the parent attempt's stored bytes")
        response = None
        if attempt.response_id is not None:
            required.append(f"{base}/response.json")
            response = _load_file(root, f"{base}/response.json", GenerationResponse, problems)
            if response is not None:
                responses.append(response)
                problems += [f"{say} response: {p}" for p in L.check_live_response(response, limits)]
                if (response.response_id, response.request_id) != (attempt.response_id, attempt.request_id) \
                        or response.usage != attempt.usage:
                    problems.append(f"{say}: response.json is not this attempt's response")
        problems += _calls_problems(root, f"{base}/provider_calls.json", attempt, response, problems)
        candidate = None
        if attempt.candidate_id is not None:
            required.append(f"{base}/candidate.json")
            candidate = _load_file(root, f"{base}/candidate.json", RepairCandidate, problems)
            if candidate is not None:
                problems += [f"{say} candidate: {p}" for p in check_repair_candidate(candidate)]
                if (candidate.candidate_id, candidate.candidate_sha256, candidate.origin, candidate.attempt_index,
                        candidate.parent_candidate_id, candidate.request_id, candidate.response_id,
                        candidate.run_id, candidate.sample_id, candidate.trajectory_id, candidate.task_id) != (
                        attempt.candidate_id, attempt.candidate_sha256, attempt.origin, index,
                        attempt.parent_candidate_id, attempt.request_id, attempt.response_id, result.run_id,
                        result.sample_id, result.trajectory_id, result.task_id):
                    problems.append(f"{say}: candidate.json is not this attempt's candidate")
                if candidate.provenance != m.Provenance(m.ProvenanceSource.LIVE_RESPONSE, adapter_id, None, None,
                                                        None, "live model output; always model_generated"):
                    problems.append(f"{say}: the candidate's provenance is not the manifest adapter's live response")
                if candidate.candidate_ref is not None:
                    required.append(candidate.candidate_ref)
                    if refs.get(candidate.candidate_ref) != candidate.candidate_sha256 \
                            or sizes.get(candidate.candidate_ref, candidate.candidate_size) != candidate.candidate_size:
                        problems.append(f"{say}: candidate.v does not have the recorded hash and size")
                candidates[candidate.candidate_id] = (candidate, index)
        if response is not None:
            problems += _derivation_problems(root, attempt, request, response, candidate, limits,
                                             f"{base}/{L.LIVE_ATTEMPT_FILES['candidate']}")
        problems += _isolated_problems(root, result, attempt, base, refs, required)
    if task is not None and initial is not None and initial.task != task:
        problems.append("public_task.json differs from the attempt-0 request's task")
    problems += _manifest_problems(manifest, result, initial, responses)
    problems += _source_problems(manifest, result, task, initial, refs)
    problems += [f"result does not reference required evidence {p}" for p in required if p not in refs]
    return problems


def _derivation_problems(root: Path, attempt: L.LiveAttempt, request: GenerationRequest | RepairRequest,
                         response: GenerationResponse, candidate: RepairCandidate | None,
                         limits: L.LiveLimits, expected_ref: str) -> list[str]:
    """Re-derive the candidate from the stored response with the reviewed, pure
    extraction, interface and admission helpers (no model, no HDL tool), and
    require the stored candidate to be exactly that (review M3L4B-R1-I1).
    ``expected_ref`` is the attempt's ``candidate.v`` layout path; nothing else
    is read."""
    say = f"attempt {attempt.attempt_index}"
    category = m.classify_response(response, request.max_response_bytes)
    if category is not None:
        if candidate is not None or attempt.category != category.value:
            return [f"{say}: the stored response is a {category.value} outcome, not the recorded one"]
        return []
    if candidate is None:
        return [f"{say}: the stored response yields a candidate, but none is recorded"]
    extraction = rtl.extract_rtl(response, max_response_bytes=limits.max_response_bytes,
                                 max_candidate_bytes=limits.max_candidate_bytes)
    if (extraction.status, extraction.candidate_sha256, extraction.candidate_size) != (
            candidate.extraction, candidate.candidate_sha256, candidate.candidate_size):
        return [f"{say}: the candidate is not what the stored response extracts to"]
    interface = admission = m.StageStatus.NOT_RUN
    if extraction.status is m.ExtractionStatus.OK:
        data = rtl.extracted_bytes(response, extraction)
        if candidate.candidate_ref is not None:
            # Contain before reading (review M3L4B-R2-I1): only this attempt's own
            # layout path, with no symlinked component, is ever opened; an earlier
            # recorded problem is not a guard.
            path = _contained(root, candidate.candidate_ref) if candidate.candidate_ref == expected_ref else None
            if path is None:
                return [f"{say}: candidate.v was not read: its reference is not this attempt's contained layout path"]
            try:
                stored = _read_regular(path, limits.max_candidate_bytes)
            except (OSError, ValueError):
                stored = None
            if stored != data:
                return [f"{say}: candidate.v is not the bytes the stored response extracts to"]
        reading = rtl.read_interface(data, request.task)  # observe-1 for a model-selected task (demo_v1 §5.4)
        interface = reading.status
        message_problems = _interface_message_problems(attempt, request.task, reading)
        if message_problems:
            return message_problems
        if interface is m.InterfaceStatus.OK:
            admission = m.StageStatus.FAILED if rtl.screen_candidate_rtl(data) else m.StageStatus.OK
    expected_origin = m.CandidateOrigin.MODEL_GENERATED if admission is m.StageStatus.OK else None
    if (candidate.interface, candidate.admission, candidate.origin) != (
            (interface if extraction.status is m.ExtractionStatus.OK else m.InterfaceStatus.NOT_RUN),
            admission, expected_origin):
        return [f"{say}: the candidate's interface, admission or origin is not what its bytes give"]
    return []


def _interface_message_problems(attempt: L.LiveAttempt, task: TaskSpec, reading: m.InterfaceCheck) -> list[str]:
    """demo_v1 §5.4 (review M3-V1A-R1-N1): for a revision ``u2`` custom task the stored
    interface stage message must be exactly the re-derived diagnostics. The service
    stores them as that message for every reading, so this applies to every status and
    to declared as well as model-selected tasks. Registry and version "1" tasks are
    never revision ``u2`` and keep their existing checks. The rule is needed because an
    ``ok`` status alone cannot show which ports were observed; the message lists them."""
    if task.revision != m.CUSTOM_V2_TASK_REVISION or not L.is_custom_live_task_id(task.task_id):
        return []
    stored = [s for s in attempt.stages if s.stage is m.GenerationStage.INTERFACE]
    if len(stored) != 1 or stored[0].message != " | ".join(reading.diagnostics):
        return [f"attempt {attempt.attempt_index}: the stored interface stage message is not the reading "
                "the candidate bytes give"]
    return []


# --- provider call records (review M3L4B-R1-I3) ------------------------------------------------------

_OUTCOMES = frozenset({"ok", *(kind.value for kind in LiveFailureKind)})


def _calls_problems(root: Path, rel: str, attempt: L.LiveAttempt, response: GenerationResponse | None,
                    problems: list[str]) -> list[str]:
    """``response`` is the attempt's loaded response (None when not invoked or
    unloadable); the inference record's outcome is bound to it."""
    say = f"attempt {attempt.attempt_index}"
    doc = _load_file(root, rel, None, problems)
    if doc is None:
        return []
    if not _keys(doc, frozenset({"request_id", "calls"})) or doc["request_id"] != attempt.request_id \
            or not isinstance(doc["calls"], list):
        return [f"{say}: provider_calls.json does not belong to this attempt's request"]
    records, out = [], []
    for i, raw in enumerate(doc["calls"]):
        record, load_problems = load_record(LiveCallRecord, raw)
        if record is None:
            out += [f"{say}: call record {i}: {p}" for p in load_problems]
        else:
            records.append(record)
    if out:
        return out
    inference = "generate" if attempt.attempt_index == 0 else "generate_repair"
    expected = ["count_tokens"] * attempt.token_count_calls
    if attempt.outcome is not AttemptOutcome.NOT_INVOKED:
        expected.append(inference)
    if [r.operation for r in records] != expected:
        return [f"{say}: provider_calls.json must hold exactly {expected or 'no calls'} (one count per preflight, "
                f"then one {inference} per invoked request), not {[r.operation for r in records]}"]
    for record in records:
        what = f"{say} {record.operation} record"
        if record.request_id != attempt.request_id:
            out.append(f"{what} belongs to another request")
        if record.sdk_calls not in (0, 1):
            out.append(f"{what}: sdk_calls must be 0 or 1 (no retries)")
        if record.outcome not in _OUTCOMES or (record.outcome == "ok") != (record.failure_kind is None) or (
                record.failure_kind is not None and record.outcome != record.failure_kind.value):
            out.append(f"{what}: its outcome and failure kind disagree")
        if record.outcome == "ok" and record.sdk_calls != 1:
            out.append(f"{what}: a successful operation made exactly one SDK request")
        for name in ("input_tokens", "output_tokens"):
            value = getattr(record, name)
            if value is not None and not _is_count(value):
                out.append(f"{what}: {name} must be a non-negative integer or null")
        if record.operation == "count_tokens":
            if record.output_tokens is not None or record.input_tokens != attempt.counted_input_tokens \
                    or (record.outcome == "ok") != (attempt.counted_input_tokens is not None):
                out.append(f"{what} does not match the attempt's recorded preflight count")
        else:
            if attempt.usage is not None and (record.input_tokens, record.output_tokens) != (
                    attempt.usage.input_tokens, attempt.usage.output_tokens):
                out.append(f"{what}: its usage differs from the attempt's and response's usage")
            if response is not None:
                out += _outcome_problems(what, record, response)
    return out


def _outcome_problems(what: str, record: LiveCallRecord, response: GenerationResponse) -> list[str]:
    """Bind the inference record's outcome to the stored response (residual
    M3L4B-R1-I3). The adapter returns a successful response exactly when it
    records ``ok``, and records each failure with the error response carrying
    ``error_code_for(kind)``. The service may replace a provider response it
    finds inconsistent with its own ``internal_error`` response, so ``internal_error``
    is the one error code allowed whatever the record says."""
    if response.status is m.ResponseStatus.OK:
        if record.outcome != "ok":
            return [f"{what}: a {record.outcome} inference cannot back a successful response"]
        return []
    code = response.error.code if response.error is not None else None
    if code is m.ProviderErrorCode.INTERNAL_ERROR:
        return []
    if record.failure_kind is None or code is not error_code_for(record.failure_kind):
        return [f"{what}: its outcome {record.outcome} does not match the response's error {getattr(code, 'value', code)}"]
    return []


def _isolated_problems(root: Path, result: L.LiveResult, attempt: L.LiveAttempt, base: str,
                       refs: dict[str, str], required: list[str]) -> list[str]:
    problems: list[str] = []
    say = f"attempt {attempt.attempt_index}"
    logs_dir = f"{base}/{L.LIVE_ISOLATED_DIR}/"
    stored_logs = {p[len(logs_dir):]: sha for p, sha in refs.items() if p.startswith(logs_dir)}
    isolated = attempt.isolated
    if isolated is None:
        if stored_logs or f"{base}/{L.LIVE_ATTEMPT_FILES['isolated']}" in refs:
            problems.append(f"{say}: isolated evidence is stored for an attempt that has no isolated record")
        return problems
    required.append(attempt.isolated_ref)
    stored = _load_file(root, attempt.isolated_ref, L.IsolatedVerificationResult, problems)
    if stored is not None and m.to_jsonable(stored) != m.to_jsonable(isolated):
        problems.append(f"{say}: isolated_verification.json differs from the result")
    listed = {} if isolated.receipt is None else {r.path: r.sha256 for r in isolated.receipt.imported_files}
    if stored_logs != listed:
        problems.append(f"{say}: the isolated/ logs are not exactly the receipt's logs with the receipt's hashes")
    required += [f"{logs_dir}{name}" for name in listed]
    return problems


__all__ = ["LiveInspection", "inspect_live_run"]
