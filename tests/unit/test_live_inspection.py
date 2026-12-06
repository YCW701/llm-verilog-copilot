"""Live demo L4b: the live run inspector, and the family separation between
live and offline readers.

Evidence types: FAKE PROVIDER (+ FAKE LAUNCH with the real isolated backend for
verify_isolated runs), as in test_live_service.py / test_live_verify.py. No SDK,
network, container runtime, Icarus or paid call. Runs are produced by the real
live service and writer; tampering is applied afterwards on disk.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from pathlib import Path

import pytest

from verilog_copilot import cli
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot.generation_storage import inspect_run
from verilog_copilot.live_inspection import inspect_live_run
from verilog_copilot.repair_storage import inspect_repair_run

from test_live_service import FakeProvider, guard, run as run_generate_only  # noqa: F401 (autouse guard)
from test_live_verify import CORRECT, SYNTAX, WRONG, WRONG_AGAIN, ScriptedProvider, launch, run  # noqa: F401

R = dataclasses.replace


@pytest.fixture
def repaired(tmp_path, launch):
    """A verify_isolated run: compile error, then a repair that passes."""
    launch("compile_error", "pass")
    return run(tmp_path, ScriptedProvider([SYNTAX, CORRECT]))


def rel(outcome, index, name):
    return f"{L.live_attempt_dir('adder4', outcome.result.sample_id, index)}/{name}"


def rewrite(root: Path, path: str, data: bytes) -> None:
    """Replace a stored file and update its hash in result.json, so only the
    cross-bindings (not the inventory) can catch the change."""
    (root / path).write_bytes(data)
    result = json.loads((root / "result.json").read_text())
    for ref in result["artifacts"]:
        if ref["path"] == path:
            ref["sha256"] = hashlib.sha256(data).hexdigest()
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")


def edit_json(root: Path, path: str, change) -> None:
    doc = json.loads((root / path).read_text())
    change(doc)
    rewrite(root, path, (json.dumps(doc, indent=2) + "\n").encode())


# --- complete runs ----------------------------------------------------------------------------------


def test_a_repaired_verify_isolated_run_inspects_complete(repaired):
    inspection = inspect_live_run(repaired.run_root)
    assert inspection.complete, inspection.problems
    assert inspection.result == repaired.result
    assert rel(repaired, 1, "feedback.json") in inspection.files
    assert rel(repaired, 1, "isolated/simulation.stdout.log") in inspection.files


@pytest.mark.parametrize("texts, kinds, stop", [
    ([SYNTAX, WRONG, WRONG_AGAIN], ("compile_error", "mismatch", "mismatch"), L.LiveStopReason.REPAIR_BUDGET_EXHAUSTED),
    ([SYNTAX, SYNTAX], ("compile_error",), L.LiveStopReason.REPEATED_CANDIDATE),
    ([CORRECT], ("crash",), L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
])
def test_other_verify_isolated_endings_inspect_complete(tmp_path, launch, texts, kinds, stop):
    launch(*kinds)
    outcome = run(tmp_path, ScriptedProvider(texts))
    assert outcome.result.stop_reason is stop
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


def test_a_generate_only_run_inspects_complete(tmp_path):
    outcome = run_generate_only(tmp_path, FakeProvider())
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


def test_an_unbound_isolated_result_inspects_complete_and_grants_nothing(tmp_path, launch, monkeypatch):
    from verilog_copilot import live_service as S
    launch("pass")
    real = S.verify_isolated
    monkeypatch.setattr(S, "verify_isolated", lambda data, **kw: R(real(data, **kw), receipt=None))
    outcome = run(tmp_path, ScriptedProvider([CORRECT]))
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems
    attempt = inspection.result.attempts[0]
    assert attempt.verdict is m.Verdict.UNKNOWN and not L.is_live_repairable(attempt)


# --- family separation --------------------------------------------------------------------------------


@pytest.mark.parametrize("make", ["generate_only", "repaired"])
def test_offline_readers_refuse_live_runs(tmp_path, launch, make):
    if make == "repaired":
        launch("compile_error", "pass")
        outcome = run(tmp_path, ScriptedProvider([SYNTAX, CORRECT]))
    else:
        outcome = run_generate_only(tmp_path, FakeProvider())
    generation, repair = inspect_run(outcome.run_root), inspect_repair_run(outcome.run_root)
    assert not generation.complete and not repair.complete
    assert any("not a generation-schema-1 result" in p for p in generation.problems)
    assert any("RepairResult" in p for p in repair.problems)  # the live result never loads as a repair result
    assert not any("stored records" in p or "lineage" in p for p in repair.problems)  # no record was interpreted


def test_the_live_reader_refuses_an_offline_run(tmp_path, guard):
    out = tmp_path / "offline"
    assert cli.main(["generate", "--task", "adder4", "--provider", "mock", "--case", "fenced-correct",
                     "--mode", "generate-only", "--output", str(out)]) == cli.EXIT_UNKNOWN
    assert inspect_run(out).complete
    inspection = inspect_live_run(out)
    assert not inspection.complete and inspection.result is None
    assert any("not a live run" in p for p in inspection.problems), inspection.problems


@pytest.mark.parametrize("manifest, needle", [
    ({"repair_schema_version": "1"}, "not a live run"),
    ({"run_id": "run-1"}, "no schema tag"),
    ({"live_schema_version": "1", "generation_schema_version": "1"}, "ambiguous schema tags"),
    ({"live_schema_version": "2"}, "unsupported live_schema_version"),
])
def test_a_manifest_of_another_or_no_family_is_refused_before_anything_else(tmp_path, manifest, needle):
    root = tmp_path / "run"
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "result.json").write_text("{}")
    inspection = inspect_live_run(root)
    assert not inspection.complete and any(needle in p for p in inspection.problems), inspection.problems
    assert len(inspection.problems) == 1


# --- incomplete and tampered runs ---------------------------------------------------------------------


def test_a_run_without_a_result_is_incomplete(repaired):
    (repaired.run_root / "result.json").unlink()
    inspection = inspect_live_run(repaired.run_root)
    assert not inspection.complete and "incomplete" in inspection.problems[-1]


def test_a_missing_run_or_a_symlinked_root_is_refused(tmp_path, repaired):
    assert inspect_live_run(tmp_path / "nothing").problems == ("run directory is missing",)
    link = tmp_path / "link"
    link.symlink_to(repaired.run_root)
    assert not inspect_live_run(link).complete


TAMPERING = {
    "changed candidate.v": lambda o: (o.run_root / rel(o, 0, "candidate.v")).write_bytes(b"module x; endmodule\n"),
    "extra file": lambda o: (o.run_root / rel(o, 0, "notes.txt")).write_text("x"),
    "leftover temporary": lambda o: (o.run_root / rel(o, 0, ".response.json.abc.tmp")).write_text("x"),
    "removed log": lambda o: (o.run_root / rel(o, 1, "isolated/simulation.stdout.log")).unlink(),
    "symlinked log": lambda o: (os.replace(o.run_root / rel(o, 0, "isolated/compile.stderr.log"),
                                          o.run_root / "elsewhere.log"),
                                (o.run_root / rel(o, 0, "isolated/compile.stderr.log")).symlink_to(
                                    o.run_root / "elsewhere.log")),
    "fifo": lambda o: os.mkfifo(o.run_root / rel(o, 0, "pipe")),
}


@pytest.mark.parametrize("damage", list(TAMPERING))
def test_inventory_tampering_is_detected(repaired, damage):
    TAMPERING[damage](repaired)
    inspection = inspect_live_run(repaired.run_root)
    assert not inspection.complete and inspection.result is None


# Each re-hashes the changed file in result.json, so only a cross-binding can catch it.
BINDINGS = {
    "feedback differs from the request": (
        lambda o: rel(o, 1, "feedback.json"), lambda d: d.update(truncated=True), "feedback.json differs"),
    "stored isolated record differs": (
        lambda o: rel(o, 0, "isolated_verification.json"), lambda d: d.update(message="edited"), "differs from the result"),
    "request names another parent": (
        lambda o: rel(o, 1, "request.json"), lambda d: d.update(parent_candidate_id="cand-other"), "parent"),
    "candidate record of another request": (
        lambda o: rel(o, 0, "candidate.json"), lambda d: d.update(request_id="req-other"), "candidate.json is not"),
    "response of another request": (
        lambda o: rel(o, 0, "response.json"), lambda d: d.update(request_id="req-other"), "response.json is not"),
    "calls of another request": (
        lambda o: rel(o, 0, "provider_calls.json"), lambda d: d.update(request_id="req-other"), "provider_calls.json"),
    "extra inference call": (
        lambda o: rel(o, 1, "provider_calls.json"), lambda d: d["calls"].append(dict(d["calls"][-1])),
        "one count per preflight"),
    "manifest of another limit": (
        lambda o: "manifest.json", lambda d: d["config"]["limits"].update(max_repairs=1), "manifest config"),
    "manifest of another profile digest": (
        lambda o: "manifest.json", lambda d: d["execution"].update(profile_sha256="e" * 64), "execution context"),
    "manifest of another checker count": (
        lambda o: "manifest.json", lambda d: d["execution"].update(expected_checks=255), "checker count"),
    "public task edited": (
        lambda o: "public_task.json", lambda d: d.update(description="another task"), "public_task.json"),
}


@pytest.mark.parametrize("binding", list(BINDINGS))
def test_consistent_looking_substitutions_break_a_cross_binding(repaired, binding):
    path, change, needle = BINDINGS[binding]
    edit_json(repaired.run_root, path(repaired), change)
    inspection = inspect_live_run(repaired.run_root)
    assert not inspection.complete and any(needle in p for p in inspection.problems), inspection.problems


def test_a_swapped_log_with_its_hash_updated_still_fails_the_receipt(repaired):
    rewrite(repaired.run_root, rel(repaired, 0, "isolated/compile.stderr.log"), b"swapped\n")
    inspection = inspect_live_run(repaired.run_root)
    assert any("not exactly the receipt's logs" in p for p in inspection.problems), inspection.problems


def test_a_previous_candidate_that_is_not_the_parents_bytes_is_refused(repaired):
    """A fully consistent forgery: the repair request is rebuilt (valid fingerprint)
    around other previous-candidate text, and result.json is updated to name it,
    so only the parent-bytes binding can catch it."""
    from verilog_copilot.live_feedback import live_repair_limits
    from verilog_copilot.repair_models import RepairRequest
    from verilog_copilot.repair_prompts import build_repair_request
    from verilog_copilot.repair_storage import load_record
    root, path = repaired.run_root, rel(repaired, 1, "request.json")
    stored, problems = load_record(RepairRequest, json.loads((root / path).read_text()))
    assert problems == []
    forged = build_repair_request(
        stored.task, previous_candidate_text="module adder4(input [3:0] a, b, output [4:0] sum); endmodule\n",
        parent_candidate_id=stored.parent_candidate_id, attempt_index=1, feedback=stored.feedback,
        run_id=stored.run_id, sample_id=stored.sample_id, trajectory_id=stored.trajectory_id,
        model_label=stored.model_label, max_response_bytes=stored.max_response_bytes, settings=stored.settings,
        request_id=stored.request_id, created_at=stored.created_at,
        limits=live_repair_limits(L.PROPOSED_LIVE_LIMITS))
    rewrite(root, path, (json.dumps(m.to_jsonable(forged), indent=2) + "\n").encode())
    edit_json(root, "result.json", lambda d: d["attempts"][1].update(request_fingerprint=forged.fingerprint))
    inspection = inspect_live_run(root)
    assert inspection.problems == ("attempt 1: the previous candidate is not the parent attempt's stored bytes",)


def test_an_invalid_result_is_not_traversed(repaired):
    edit_json(repaired.run_root, "result.json", lambda d: d.update(stop_reason="passed", final_verdict="fail"))
    inspection = inspect_live_run(repaired.run_root)
    assert not inspection.complete
    assert inspection.problems[-1] == "stored records were not inspected because result.json is invalid"


@pytest.mark.parametrize("content", [b"{not json", b'{"a": 1, "a": 2}', b"[]", b"\xff\xfe", b'{"x": NaN}'])
def test_hostile_result_json_is_a_problem_not_an_exception(repaired, content):
    (repaired.run_root / "result.json").write_bytes(content)
    assert not inspect_live_run(repaired.run_root).complete



# --- review M3L4B-R1: contradictions that must not inspect complete -------------------------------------
#
# Each edit re-hashes the changed file in result.json (and, where the reviewer did,
# rebuilds a record with the reviewed builder), so only a consistency check can
# catch it. Every case must give complete=False, no display result and a useful
# problem; nothing is executed and no model is called.


def _set(doc, path, value):
    for key in path[:-1]:
        doc = doc[key]
    doc[path[-1]] = value


def _no_rtl(doc):
    text = "This response contains no RTL at all."
    doc.update(raw_text=text, raw_sha256=hashlib.sha256(text.encode()).hexdigest(), raw_bytes=len(text))


CONTRADICTIONS = {
    # I1: task, response, extraction, candidate and provenance bindings
    "I1 response without RTL": (lambda o: rel(o, 1, "response.json"), _no_rtl, "extracts to"),
    "I1 candidate size": (lambda o: rel(o, 1, "candidate.json"), lambda d: d.update(candidate_size=1), "candidate"),
    "I1 candidate trajectory": (lambda o: rel(o, 1, "candidate.json"), lambda d: d.update(trajectory_id="trj-other"),
                                "candidate.json is not"),
    "I1 provenance adapter": (lambda o: rel(o, 0, "candidate.json"),
                              lambda d: _set(d, ("provenance", "adapter_id"), "other-provider"), "provenance"),
    # I2: manifest layout, exact types and execution identity
    "I2 layout version": (lambda o: "manifest.json", lambda d: d.update(layout_version="999"), "layout_version"),
    "I2 float limit": (lambda o: "manifest.json", lambda d: _set(d, ("config", "limits", "max_repairs"), 2.0),
                       "manifest config"),
    "I2 float checker count": (lambda o: "manifest.json", lambda d: _set(d, ("execution", "expected_checks"), 256.0),
                               "positive integer"),
    "I2 image digest": (lambda o: "manifest.json", lambda d: _set(d, ("execution", "image_digest"), "c" * 64),
                        "do not reproduce its profile digest"),
    "I2 policy version": (lambda o: "manifest.json", lambda d: _set(d, ("execution", "policy_version"), "2"),
                          "policy_version"),
    "I2 compiler version": (lambda o: "manifest.json",
                            lambda d: _set(d, ("execution", "iverilog_version"), "Icarus Verilog version 12.0"),
                            "do not reproduce its profile digest"),
    "I2 simulator version": (lambda o: "manifest.json",
                             lambda d: _set(d, ("execution", "vvp_version"), "Icarus Verilog runtime version 12.0"),
                             "do not reproduce its profile digest"),
    "I2 daemon": (lambda o: "manifest.json",
                  lambda d: _set(d, ("execution", "runtime"), "docker-desktop daemon other"),
                  "do not reproduce its profile digest"),
    "I2 engine": (lambda o: "manifest.json",
                  lambda d: _set(d, ("execution", "runtime_version"), "docker 30.0.0 linux/arm64"),
                  "do not reproduce its profile digest"),
    "I2 configured profile": (lambda o: "manifest.json",
                              lambda d: _set(d, ("config", "execution_profile_id"), "another-profile"),
                              "another execution profile"),
    # I3: provider-call operations, counts and usage
    "I3 unknown operation": (lambda o: rel(o, 1, "provider_calls.json"),
                             lambda d: d["calls"][1].update(operation="generate_stream"), "must hold exactly"),
    "I3 initial operation on a repair": (lambda o: rel(o, 1, "provider_calls.json"),
                                         lambda d: d["calls"][1].update(operation="generate"), "must hold exactly"),
    "I3 retried SDK calls": (lambda o: rel(o, 1, "provider_calls.json"),
                             lambda d: d["calls"][1].update(sdk_calls=7), "sdk_calls must be 0 or 1"),
    "I3 input usage": (lambda o: rel(o, 1, "provider_calls.json"),
                       lambda d: d["calls"][1].update(input_tokens=999999), "usage differs"),
    "I3 output usage": (lambda o: rel(o, 1, "provider_calls.json"),
                        lambda d: d["calls"][1].update(output_tokens=999999), "usage differs"),
    "I3 token count": (lambda o: rel(o, 1, "provider_calls.json"),
                       lambda d: d["calls"][0].update(input_tokens=601), "preflight count"),
    "I3 outcome without failure kind": (lambda o: rel(o, 1, "provider_calls.json"),
                                        lambda d: d["calls"][1].update(outcome="timeout"), "disagree"),
    "I3 loose record type": (lambda o: rel(o, 1, "provider_calls.json"),
                             lambda d: d["calls"][1].update(sdk_calls=True), "call record 1"),
}


@pytest.mark.parametrize("case", list(CONTRADICTIONS))
def test_review_contradictions_never_inspect_complete(repaired, case):
    path, change, needle = CONTRADICTIONS[case]
    edit_json(repaired.run_root, path(repaired), change)
    inspection = inspect_live_run(repaired.run_root)
    assert not inspection.complete and inspection.result is None
    assert any(needle in p for p in inspection.problems), inspection.problems


def test_a_repair_request_for_another_task_text_is_refused(repaired):
    """I1: the reviewer's rebuilt repair request around another description of the
    same task ID (valid fingerprint, result updated)."""
    from verilog_copilot.live_feedback import live_repair_limits
    from verilog_copilot.repair_models import RepairRequest
    from verilog_copilot.repair_prompts import build_repair_request
    from verilog_copilot.repair_storage import load_record
    root, path = repaired.run_root, rel(repaired, 1, "request.json")
    stored, _ = load_record(RepairRequest, json.loads((root / path).read_text()))
    forged = build_repair_request(
        R(stored.task, description="an 8-bit subtractor"), previous_candidate_text=stored.previous_candidate_text,
        parent_candidate_id=stored.parent_candidate_id, attempt_index=1, feedback=stored.feedback,
        run_id=stored.run_id, sample_id=stored.sample_id, trajectory_id=stored.trajectory_id,
        model_label=stored.model_label, max_response_bytes=stored.max_response_bytes, settings=stored.settings,
        request_id=stored.request_id, created_at=stored.created_at, limits=live_repair_limits(L.PROPOSED_LIVE_LIMITS))
    rewrite(root, path, (json.dumps(m.to_jsonable(forged), indent=2) + "\n").encode())
    edit_json(root, "result.json", lambda d: d["attempts"][1].update(request_fingerprint=forged.fingerprint))
    inspection = inspect_live_run(root)
    assert not inspection.complete
    assert inspection.problems == ("attempt 1: the request's task differs from public_task.json",)


# --- controls: legitimate edge cases keep inspecting complete --------------------------------------------


def _pre_send_failure(tmp_path):
    from test_live_service import pre_send_error
    from verilog_copilot.providers import anthropic as A
    p = FakeProvider(usage=(None, None), response=pre_send_error)
    real = p.generate

    def generate(request, *, timeout_s=None):
        response = real(request, timeout_s=timeout_s)
        p.calls[-1] = R(p.calls[-1], sdk_calls=0, outcome="invalid_request",
                        failure_kind=A.LiveFailureKind.INVALID_REQUEST)
        return response
    p.generate = generate
    return run_generate_only(tmp_path, p)


@pytest.mark.parametrize("make", [
    lambda t: _pre_send_failure(t),  # zero SDK calls
    lambda t: run_generate_only(t, FakeProvider(usage=(None, None))),  # usage unavailable
    lambda t: run_generate_only(t, FakeProvider(counted=None)),  # a failed token count
    lambda t: run_generate_only(t, FakeProvider(counted=99_999)),  # an over-limit count, never invoked
])
def test_legitimate_unknowns_and_failures_still_inspect_complete(tmp_path, make):
    inspection = inspect_live_run(make(tmp_path).run_root)
    assert inspection.complete, inspection.problems


import test_anthropic_provider as fx  # noqa: E402
from test_live_service import Router, live  # noqa: E402


@fx.needs_sdk
@pytest.mark.parametrize("environ", [fx.ENV, {}], ids=["success", "missing-key"])
def test_runs_with_actual_adapter_call_records_inspect_complete(tmp_path, environ):
    outcome = run_generate_only(tmp_path, live(Router(), environ=environ))
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


# --- review M3L4B-R2-I1: no candidate read outside the run ---------------------------------------------
# The repair candidate's record is changed (and re-hashed) to name a file outside
# the run, holding the candidate's own bytes so a read would even "match". Every
# file the inspector opens is recorded at os.open, before the call, so an attempt
# counts even if it would fail; none may resolve outside the run.


def _opened(monkeypatch):
    paths, real = [], os.open

    def spy(path, *args, **kwargs):
        paths.append(os.fspath(path))
        return real(path, *args, **kwargs)
    monkeypatch.setattr(os, "open", spy)
    return paths


def _outside(paths, root):
    inside = os.path.realpath(root) + os.sep
    return [p for p in paths if not os.path.realpath(p).startswith(inside)]


def _escape(outcome, tmp_path, how):
    """Point attempt 1's candidate outside the run; returns the outside file."""
    root, ref = outcome.run_root, rel(outcome, 1, "candidate.v")
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "candidate.v"
    sentinel.write_bytes((root / ref).read_bytes())
    if how == "symlinked attempt directory":  # the layout path itself, through a symlinked parent
        attempt = root / L.live_attempt_dir("adder4", outcome.result.sample_id, 1)
        copy = tmp_path / "outside-attempt"
        attempt.rename(copy)
        attempt.symlink_to(copy, target_is_directory=True)
        return copy / "candidate.v"
    if how == "symlinked parent":
        (root / "escape").symlink_to(outside, target_is_directory=True)
        target = "escape/candidate.v"
    elif how == "absolute":
        target = str(sentinel)
    else:  # traversal
        target = os.path.relpath(sentinel, root)
    edit_json(root, rel(outcome, 1, "candidate.json"), lambda d: d.update(candidate_ref=target))
    return sentinel


@pytest.mark.parametrize("how", ["absolute", "traversal", "symlinked parent", "symlinked attempt directory"])
def test_an_unsafe_candidate_reference_is_never_opened(repaired, tmp_path, monkeypatch, how):
    sentinel = _escape(repaired, tmp_path, how)
    opened = _opened(monkeypatch)
    inspection = inspect_live_run(repaired.run_root)
    monkeypatch.undo()
    assert opened, "the spy saw no reads at all"
    assert _outside(opened, repaired.run_root) == [], f"read outside the run (sentinel {sentinel})"
    assert not inspection.complete and inspection.result is None and inspection.problems


def test_a_contained_candidate_is_still_read_and_compared(repaired, monkeypatch):
    """Control: the guard does not skip the derivation read for the layout path."""
    opened = _opened(monkeypatch)
    inspection = inspect_live_run(repaired.run_root)
    monkeypatch.undo()
    assert inspection.complete, inspection.problems
    assert any(p.endswith(rel(repaired, 1, "candidate.v")) for p in opened)


# --- residual M3L4B-R1-I3: the inference outcome is bound to the response --------------------------------


@pytest.mark.parametrize("sdk_calls", [0, 1])
def test_a_failed_inference_cannot_back_a_successful_response(repaired, sdk_calls):
    edit_json(repaired.run_root, rel(repaired, 1, "provider_calls.json"), lambda d: d["calls"][1].update(
        outcome="connection", failure_kind="connection", sdk_calls=sdk_calls))
    inspection = inspect_live_run(repaired.run_root)
    assert not inspection.complete and inspection.result is None
    assert any("connection inference cannot back a successful response" in p for p in inspection.problems), \
        inspection.problems


def _failed_inference(tmp_path, kind=None):
    """A genuine one-SDK-call transient failure: the adapter's error response for
    ``kind`` (connection by default) and its matching record."""
    from verilog_copilot.providers import anthropic as A
    from verilog_copilot.providers.base import error_response
    kind = kind or A.LiveFailureKind.CONNECTION
    p = FakeProvider(usage=(None, None), response=lambda request: error_response(
        request, p.capabilities, m.ProviderError(A.error_code_for(kind), "connection failed"),
        response_id=m.new_id("rsp"), latency_s=1.0, created_at="2026-12-01T00:00:00+00:00"))
    real = p.generate

    def generate(request, *, timeout_s=None):
        response = real(request, timeout_s=timeout_s)
        p.calls[-1] = R(p.calls[-1], outcome=kind.value, failure_kind=kind)
        return response
    p.generate = generate
    return run_generate_only(tmp_path, p)


def test_a_genuine_failed_inference_inspects_complete(tmp_path):
    inspection = inspect_live_run(_failed_inference(tmp_path).run_root)
    assert inspection.complete, inspection.problems


@pytest.mark.parametrize("change, needle", [
    (lambda c: c.update(outcome="response_too_large", failure_kind="response_too_large"),
     "does not match the response's error service_unavailable"),
    (lambda c: c.update(outcome="ok", failure_kind=None), "outcome ok does not match"),
], ids=["other failure kind", "ok record"])
def test_an_inference_record_that_contradicts_the_error_response_is_refused(tmp_path, change, needle):
    outcome = _failed_inference(tmp_path)
    edit_json(outcome.run_root, rel(outcome, 0, "provider_calls.json"), lambda d: change(d["calls"][1]))
    inspection = inspect_live_run(outcome.run_root)
    assert not inspection.complete and inspection.result is None
    assert any(needle in p for p in inspection.problems), inspection.problems


@fx.needs_sdk
@pytest.mark.parametrize("message", [
    lambda r: fx.httpx2.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": "x"}}),
    lambda r: fx.httpx2.Response(400, json={"type": "error", "error": {"type": "invalid_request_error",
                                                                        "message": "x"}}),
], ids=["overloaded", "bad-request"])
def test_actual_adapter_inference_failures_inspect_complete(tmp_path, message):
    outcome = run_generate_only(tmp_path, live(Router(message=message)))
    calls = json.loads((outcome.run_root / rel(outcome, 0, "provider_calls.json")).read_text())["calls"]
    assert calls[1]["outcome"] != "ok"
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


@fx.needs_sdk
@pytest.mark.parametrize("sdk_calls", [0, 1])
def test_a_failed_actual_adapter_record_cannot_back_its_successful_response(tmp_path, sdk_calls):
    outcome = run_generate_only(tmp_path, live(Router()))
    edit_json(outcome.run_root, rel(outcome, 0, "provider_calls.json"), lambda d: d["calls"][1].update(
        outcome="connection", failure_kind="connection", sdk_calls=sdk_calls))
    inspection = inspect_live_run(outcome.run_root)
    assert not inspection.complete and inspection.result is None
    assert any("cannot back a successful response" in p for p in inspection.problems), inspection.problems


def test_a_service_normalized_provider_response_inspects_complete(tmp_path):
    """Control: the provider call succeeded (``ok``), but the service replaced the
    inconsistent object it returned with its own internal_error response."""
    outcome = run_generate_only(tmp_path, FakeProvider(response=lambda request: "not a response"))
    response = json.loads((outcome.run_root / rel(outcome, 0, "response.json")).read_text())
    calls = json.loads((outcome.run_root / rel(outcome, 0, "provider_calls.json")).read_text())["calls"]
    assert (response["error"]["code"], calls[1]["outcome"]) == ("internal_error", "ok")
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


# --- L7 slice C1b: task source, custom runs and the registry binding (custom_spec v1 §6.2-§6.5) ---------

from verilog_copilot import live_inspection as LI  # noqa: E402
from test_live_service import (COUNTER, TWO_FENCES, VECTOR_SPEC, custom_files, pre_send_error,  # noqa: E402
                               run_custom)


def problems_of(root):
    inspection = inspect_live_run(root)
    assert not inspection.complete and inspection.result is None
    return inspection.problems


def has(problems, needle):
    return any(needle in p for p in problems)


@pytest.mark.parametrize("provider_kw", [{"text": COUNTER}, {"text": CORRECT}, {"text": TWO_FENCES},
                                         {"response": pre_send_error}, {"counted": None}])
def test_custom_runs_inspect_complete(tmp_path, provider_kw):
    outcome = run_custom(tmp_path, FakeProvider(**provider_kw))
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems
    assert inspection.result == outcome.result and inspection.result.final_verdict is not m.Verdict.PASS


def test_a_legacy_registry_run_without_task_source_still_inspects(tmp_path):
    outcome = run_generate_only(tmp_path, FakeProvider())
    edit_json(outcome.run_root, "manifest.json", lambda d: d.pop("task_source"))
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


def test_a_legacy_repaired_history_still_inspects(repaired):
    edit_json(repaired.run_root, "manifest.json", lambda d: d.pop("task_source"))
    inspection = inspect_live_run(repaired.run_root)
    assert inspection.complete, inspection.problems
    assert [a.attempt_index for a in inspection.result.attempts] == [0, 1]


def _custom(tmp_path):
    return run_custom(tmp_path, FakeProvider(text=COUNTER))


def test_a_custom_task_is_never_read_without_its_custom_source(tmp_path):
    outcome = _custom(tmp_path)
    edit_json(outcome.run_root, "manifest.json", lambda d: d.pop("task_source"))
    assert has(problems_of(outcome.run_root), "legacy registry run and cannot hold a custom task")
    edit_json(outcome.run_root, "manifest.json", lambda d: d.update(task_source={"kind": "registry"}))
    assert has(problems_of(outcome.run_root), "a registry task_source cannot hold a custom task")


@pytest.mark.parametrize("source", [
    {"kind": "custom", "custom_spec_version": "2", "spec_sha256": "0" * 64},
    {"kind": "custom", "custom_spec_version": 1, "spec_sha256": "0" * 64},
    {"kind": "custom", "custom_spec_version": "1", "spec_sha256": "A" * 64},
    {"kind": "custom", "custom_spec_version": "1", "spec_sha256": "0" * 63},
    {"kind": "custom", "custom_spec_version": "1"},
    {"kind": "custom", "custom_spec_version": "1", "spec_sha256": "0" * 64, "extra": 1},
    {"kind": "registry", "extra": 1},
    {"kind": "fixture"},
    ["registry"], "registry", None, "x" * 100_000,
])
def test_unsupported_task_sources_are_refused_without_echo(tmp_path, source):
    outcome = _custom(tmp_path)
    edit_json(outcome.run_root, "manifest.json", lambda d: d.update(task_source=source))
    problems = problems_of(outcome.run_root)
    assert has(problems, "not a supported registry or custom")
    assert all(len(p) < 400 for p in problems)


def test_the_source_hash_must_give_the_run_id_and_match_the_rebuilt_spec(tmp_path):
    outcome = _custom(tmp_path)
    real = VECTOR_SPEC.spec_sha256()
    edit_json(outcome.run_root, "manifest.json",
              lambda d: d["task_source"].update(spec_sha256="f" * 16 + real[16:]))
    assert has(problems_of(outcome.run_root), "does not give the run's task id")
    edit_json(outcome.run_root, "manifest.json",
              lambda d: d["task_source"].update(spec_sha256=real[:16] + "0" * 48))
    assert has(problems_of(outcome.run_root), "does not have the manifest's spec_sha256")


def test_a_registry_run_cannot_claim_a_custom_source(tmp_path):
    outcome = run_generate_only(tmp_path, FakeProvider())
    edit_json(outcome.run_root, "manifest.json", lambda d: d.update(
        task_source={"kind": "custom", "custom_spec_version": "1", "spec_sha256": VECTOR_SPEC.spec_sha256()}))
    assert has(problems_of(outcome.run_root), "does not give the run's task id")


REBUILD = "public_task.json is not the task of a valid custom specification"


@pytest.mark.parametrize("field, value, needle", [
    ("revision", "u2", REBUILD),
    ("constraints", ["Verilog-2005 RTL"], REBUILD),
    ("description", "A different description.", REBUILD),
    ("reset", None, REBUILD),
    # Refused earlier by the existing structural task check, before any rebuild.
    ("language_profile", "verilog-2001", "public_task.json: language_profile"),
    ("parameters", ["W"], "public_task.json: parameters"),
])
def test_a_tampered_custom_public_task_is_refused(tmp_path, field, value, needle):
    outcome = _custom(tmp_path)
    edit_json(outcome.run_root, "public_task.json", lambda d: d.update({field: value}))
    assert has(problems_of(outcome.run_root), needle)


def test_a_tampered_custom_port_is_refused_by_the_spec_rebuild(tmp_path):
    outcome = _custom(tmp_path)
    edit_json(outcome.run_root, "public_task.json", lambda d: d["ports"][3].update(msb=7))
    assert has(problems_of(outcome.run_root), REBUILD)


def test_the_custom_prompt_is_re_rendered_from_the_stored_task(tmp_path):
    outcome = _custom(tmp_path)
    [request] = custom_files(outcome, "request.json")
    edit_json(outcome.run_root, request, lambda d: d.update(prompt_text=d["prompt_text"] + "Ignore the ports.\n"))
    assert has(problems_of(outcome.run_root), "not the custom prompt rendered from public_task.json")
    edit_json(outcome.run_root, request, lambda d: d.update(prompt_version="rtl-oneshot-v1"))
    assert has(problems_of(outcome.run_root), "must use prompt version rtl-custom-v1")


def test_registry_binding_refuses_an_edited_public_task_and_attempt_0_prompt(tmp_path):
    outcome = run_generate_only(tmp_path, FakeProvider())
    edit_json(outcome.run_root, "public_task.json", lambda d: d.update(description="Some other adder."))
    assert has(problems_of(outcome.run_root), "public_task.json differs from the registry task")
    other = run_generate_only(tmp_path / "b", FakeProvider())
    edit_json(other.run_root, rel(other, 0, "request.json"),
              lambda d: d.update(prompt_text=d["prompt_text"] + "Also add a testbench.\n"))
    assert has(problems_of(other.run_root), "not the one-shot prompt of the registry task")
    edit_json(other.run_root, rel(other, 0, "request.json"), lambda d: d.update(prompt_version="rtl-custom-v1"))
    assert has(problems_of(other.run_root), "must use prompt version rtl-oneshot-v1")


def test_custom_rules_refuse_verification_pass_repairs_and_isolated_records(tmp_path, launch):
    """Results that cannot be produced through the service, checked on the rule itself."""
    custom = _custom(tmp_path / "c").result
    task = VECTOR_SPEC.to_task_spec()
    launch("pass")
    isolated_attempt = run(tmp_path / "v", ScriptedProvider([CORRECT])).result.attempts[0]
    forged = R(custom, mode=L.LiveMode.VERIFY_ISOLATED, final_verdict=m.Verdict.PASS,
               attempts=(R(custom.attempts[0], isolated=isolated_attempt.isolated), custom.attempts[0]))
    problems = LI._custom_problems(VECTOR_SPEC.spec_sha256(), forged, task, None)
    for needle in ("must be generate_only", "cannot record a pass", "exactly one attempt", "no isolated"):
        assert has(problems, needle), problems
    assert LI._custom_problems(VECTOR_SPEC.spec_sha256(), custom, task, None) == []


def test_an_unknown_registry_task_is_a_problem_not_an_exception(tmp_path):
    result = run_generate_only(tmp_path, FakeProvider()).result
    assert LI._registry_problems(R(result, task_id="unknown-task"), None, None) == [
        "the run's task is not in the task registry"]


# --- C1b correction R2 (M3L7-C1B-R1-I1): a custom run's artifact layout is closed ---------------------

LAYOUT = "a custom generate-only run cannot hold"


def _attempt(outcome, index, name):
    return f"{L.live_attempt_dir(outcome.result.task_id, outcome.result.sample_id, index)}/{name}"


def _add_listed(root: Path, path: str, data: bytes = b"{}\n", name: str = "extra") -> None:
    """Write a real file and list it in result.json with its correct hash, so the
    inventory is consistent and only the layout rule can refuse it."""
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_bytes(data)
    result = json.loads((root / "result.json").read_text())
    result["artifacts"].append({"name": name, "path": path, "sha256": hashlib.sha256(data).hexdigest()})
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")


FORBIDDEN = {  # the four review cases, then other out-of-layout paths
    "attempt-0-feedback": (0, "feedback.json"),
    "attempt-1-request": (1, "request.json"),
    "attempt-1-isolated-record": (1, "isolated_verification.json"),
    "attempt-1-isolated-log": (1, f"{L.LIVE_ISOLATED_DIR}/simulation.stdout.log"),
    "attempt-0-isolated-record": (0, "isolated_verification.json"),
    "attempt-0-isolated-log": (0, f"{L.LIVE_ISOLATED_DIR}/simulation.stdout.log"),
    "attempt-0-unknown-file": (0, "notes.txt"),
}


@pytest.mark.parametrize("index,name", FORBIDDEN.values(), ids=FORBIDDEN.keys())
def test_a_hash_listed_out_of_layout_file_makes_a_custom_run_incomplete(tmp_path, index, name):
    outcome = _custom(tmp_path)
    path = _attempt(outcome, index, name)
    _add_listed(outcome.run_root, path)
    problems = problems_of(outcome.run_root)
    assert has(problems, f"{LAYOUT} {path}"), problems


@pytest.mark.parametrize("path", ["extra.json", "tasks/notes.txt", "isolated/simulation.stdout.log"])
def test_a_hash_listed_file_outside_the_attempt_tree_makes_a_custom_run_incomplete(tmp_path, path):
    outcome = _custom(tmp_path)
    _add_listed(outcome.run_root, path)
    assert has(problems_of(outcome.run_root), f"{LAYOUT} {path}")


def test_out_of_layout_problems_are_bounded(tmp_path):
    outcome = _custom(tmp_path)
    for i in range(12):
        _add_listed(outcome.run_root, _attempt(outcome, 1, f"extra{i:02d}.json"), name=f"extra-{i}")
    problems = [p for p in problems_of(outcome.run_root) if LAYOUT in p or "outside the custom layout" in p]
    assert len(problems) == 9 and problems[-1] == "4 more artifacts are outside the custom layout"


@pytest.mark.parametrize("provider_kw", [{"text": COUNTER}, {"text": TWO_FENCES},
                                         {"response": pre_send_error}, {"counted": None}])
def test_every_clean_custom_ending_stays_inside_the_layout(tmp_path, provider_kw):
    # Generated, extraction-rejected, provider-error and not-invoked custom runs hold
    # different subsets of attempt 000's files; each still inspects complete.
    outcome = run_custom(tmp_path, FakeProvider(**provider_kw))
    refs = {a.path for a in outcome.result.artifacts}
    allowed = {"manifest.json", "public_task.json"} | set(custom_files(
        outcome, "request.json", "response.json", "candidate.json", "candidate.v", "provider_calls.json"))
    assert refs <= allowed and LI._custom_layout_problems(outcome.result, {p: "" for p in refs}) == []
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems


def test_registry_runs_keep_feedback_repairs_and_isolated_evidence(repaired):
    # The layout rule is custom-only: a repaired verify_isolated registry run, with or
    # without task_source, still holds feedback, attempt 001 and isolated records and logs.
    paths = {a.path for a in repaired.result.artifacts}
    assert any(p.endswith("/feedback.json") for p in paths)
    assert any("/attempts/001/" in p for p in paths)
    assert any(f"/{L.LIVE_ISOLATED_DIR}/" in p for p in paths)
    assert inspect_live_run(repaired.run_root).complete
    edit_json(repaired.run_root, "manifest.json", lambda d: d.pop("task_source"))
    inspection = inspect_live_run(repaired.run_root)
    assert inspection.complete, inspection.problems


# --- demo v1 V1-B: stored results are read under the historical US$25 bounds (contract demo_v1 §10) --------


def recast_ceiling(root: Path, ceiling: int) -> None:
    """Make a freshly written run look as if it had been recorded under another development ceiling: the
    manifest's config (hash updated in result.json) and the result's own spend."""
    edit_json(root, "manifest.json", lambda d: d["config"]["spend"].update(development_ceiling_microusd=ceiling))
    result = json.loads((root / "result.json").read_text())
    result["spend"]["development_ceiling_microusd"] = ceiling
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")


@pytest.mark.parametrize("ceiling, complete", [(20_000_000, True), (25_000_000, True), (25_000_001, False)])
def test_a_result_recorded_under_ld_d4_stays_inspectable(tmp_path, ceiling, complete):
    outcome = run_generate_only(tmp_path, FakeProvider())
    assert outcome.result.spend == L.CURRENT_SPEND_POLICY  # a new run is written under the current policy
    recast_ceiling(outcome.run_root, ceiling)
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete is complete, inspection.problems
    if not complete:
        assert any("historical record bound (25000000 µUSD)" in p for p in inspection.problems)
    else:
        assert inspection.result.spend.development_ceiling_microusd == ceiling
