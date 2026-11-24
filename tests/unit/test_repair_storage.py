"""M3-D repair trajectory storage, artifact budget and untrusted inspection.

``drive`` runs a reviewed M3-C sequence through ``RepairRun`` with the scripted
provider, the real M2 extraction/interface/admission helpers, registry-derived
trust and either a synthetic verifier (offline) or real Icarus. It is test
scaffolding, not the M3-E controller."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from verilog_copilot import models as m
from verilog_copilot import repair_models as r
from verilog_copilot import repair_storage as rs
from verilog_copilot import rtl
from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.benchmarks import repair_sequences as seqs
from verilog_copilot.config import GenerationConfig, GenerationLimits
from verilog_copilot.feedback import build_feedback
from verilog_copilot.models import (
    CandidateOrigin,
    CheckerSummary,
    FailureCategory,
    FileRecord,
    ProcessResult,
    StageResult,
    StageStatus,
    Verdict,
    VerificationResult,
)
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers.repair_mock import RepairMockProvider
from verilog_copilot.repair_models import AttemptOutcome, RepairStopReason as Stop
from verilog_copilot.repair_prompts import build_repair_request

TASK = local_tasks.get_task_spec("adder4")
S = m.GENERATION_STAGE_ORDER
REVISION = {"revision": None, "dirty": None, "reason": "test fixture"}
REPO = Path(__file__).resolve().parents[2]


# --- verifiers -----------------------------------------------------------------------------------


def fake_verify(candidate: Path, run_dir: Path, expected: str) -> VerificationResult:
    """Offline stand-in shaped like M1's record for the registry's reviewed outcome."""
    data = candidate.read_bytes()
    (run_dir / "candidate.v").write_bytes(data)
    stderr = run_dir / "compile.stderr.log"
    stderr.write_text("candidate.v:8: syntax error\n" if expected == "compile_error" else "")
    (run_dir / "compile.stdout.log").write_text("")
    sha = hashlib.sha256(data).hexdigest()
    proc = ProcessResult(["iverilog", "-s", "tb_adder4", "-o", "sim.vvp", "candidate.v", "/trusted/tb_adder4.v"],
                         str(run_dir), 1 if expected == "compile_error" else 0, None, 0.01, False,
                         str(run_dir / "compile.stdout.log"), str(stderr), 0, stderr.stat().st_size, False, False)
    compile_stage, sim, checker, verdict = StageResult(StageStatus.OK, process=proc), StageResult(StageStatus.OK), None, \
        Verdict.FAIL
    if expected == "compile_error":
        compile_stage, sim = StageResult(StageStatus.FAILED, process=proc), StageResult(StageStatus.NOT_RUN)
    elif expected == "test_mismatch":
        checker = CheckerSummary(Verdict.FAIL, FailureCategory.TEST_MISMATCH, 1, 256, 120, 256, "")
    elif expected == "none":
        checker, verdict = CheckerSummary(Verdict.PASS, FailureCategory.NONE, 1, 256, 0, 256, ""), Verdict.PASS
    elif expected == "simulation_timeout":
        sim, verdict = StageResult(StageStatus.TIMEOUT), Verdict.UNKNOWN
    return VerificationResult("adder4", FileRecord(str(candidate), sha), FileRecord(str(run_dir / "candidate.v"), sha),
                              [FileRecord("/trusted/tb_adder4.v", "0" * 64)], compile_stage, sim, verdict,
                              FailureCategory(expected), "", "2026-11-23T00:00:00+00:00", 0.01, checker=checker,
                              candidate_origin=CandidateOrigin.TEAM_AUTHORED)


def real_verify(candidate: Path, run_dir: Path, expected: str) -> VerificationResult:
    from verilog_copilot.benchmarks.local_fixtures import get_bundle
    from verilog_copilot.tools.icarus import find_tools
    from verilog_copilot.tools.simulation import SimulationLimits, verify
    limits = SimulationLimits(simulation_timeout_s=0.5)
    return verify(candidate, get_bundle("adder4"), limits, run_dir, find_tools(), origin=CandidateOrigin.TEAM_AUTHORED)


# --- trajectory driver -------------------------------------------------------------------------------


def stages(terminal, status, category):
    t = S.index(terminal)
    return tuple(m.StageRecord(s, StageStatus.OK if i < t else status if i == t else StageStatus.NOT_RUN,
                               category if i == t else None) for i, s in enumerate(S))


def prefix(through):
    t = S.index(through)
    return tuple(m.StageRecord(s, StageStatus.OK if i <= t else StageStatus.NOT_RUN) for i, s in enumerate(S))


def drive(out: Path, sid: str, verifier=fake_verify, *, finish=True, limits=None, stop_before=None):
    """Run sequence ``sid`` through RepairRun; returns (run, result or None)."""
    seq = seqs.SEQUENCES[sid]
    limits = limits or seq.limits
    provider = RepairMockProvider(sid)
    lim = GenerationLimits()
    first = build_generation_request(TASK, GenerationConfig("adder4", "mock", "offline-mock", m.GenerationMode.VERIFY,
                                                            Path("unused"), mock_case_id=seq.case_ids[0]))
    config = r.RepairConfig("adder4", "mock", "offline-mock", out, sid, limits=limits)
    run = rs.RepairRun.create(out, run_id=first.run_id, task_id="adder4", sample_id=first.sample_id, limits=limits)
    run.write_manifest(rs.build_repair_manifest(config, TASK, first, provider.capabilities, REVISION))
    run.write_public_task(TASK)
    summaries, seen, previous = [], {}, None
    for k in range(limits.max_repairs + 1):
        if stop_before == k:
            return run, None
        case_id = seqs.case_for_attempt(seq, k)
        attempt_dir = run.begin_attempt(k)
        if k == 0:
            request, fp, fsha, parent = first, first.fingerprint, None, None
        else:
            fb = build_feedback(previous["verification"], limits)
            request = build_repair_request(TASK, previous_candidate_text=previous["text"],
                                           parent_candidate_id=previous["cand"], attempt_index=k, feedback=fb,
                                           run_id=first.run_id, sample_id=first.sample_id,
                                           trajectory_id=first.trajectory_id, model_label=first.model_label,
                                           max_response_bytes=first.max_response_bytes, settings=first.settings,
                                           limits=limits)
            fp, fsha, parent = request.fingerprint, request.feedback_sha256, previous["cand"]
        run.write_request(request)
        response = provider.generate(first) if k == 0 else provider.generate_repair(request)
        run.write_response(response)
        common = dict(attempt_index=k, request_id=request.request_id, request_fingerprint=fp,
                      response_id=response.response_id, parent_candidate_id=parent, feedback_sha256=fsha)
        provider_category = m.classify_response(response, lim.max_response_bytes)
        if provider_category is not None:
            o = m.GENERATION_OUTCOMES[provider_category]
            summary = r.RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=None, candidate_sha256=None,
                                      origin=None, stages=stages(o[0], o[1], provider_category.value),
                                      terminal_stage=o[0], verdict=o[2], category=provider_category.value, **common)
            run.close_attempt(summary)
            summaries.append(summary)
            break
        ext = rtl.extract_rtl(response, max_response_bytes=lim.max_response_bytes,
                              max_candidate_bytes=lim.max_candidate_bytes)
        cand_id = m.new_id("cand")
        base = dict(candidate_id=cand_id, run_id=first.run_id, task_id="adder4", sample_id=first.sample_id,
                    trajectory_id=first.trajectory_id, attempt_index=k, parent_candidate_id=parent,
                    request_id=request.request_id, response_id=response.response_id)
        prov = m.Provenance(m.ProvenanceSource.MOCK_CASE, "repair-mock", case_id, None, None, "pending")
        if ext.status is not m.ExtractionStatus.OK:
            category = m.EXTRACTION_FAILURE_CATEGORIES[ext.status]
            o = m.GENERATION_OUTCOMES[category]
            run.write_candidate(r.RepairCandidate(**base, candidate_ref=None, candidate_sha256=None,
                                                  candidate_size=None, extraction=ext.status,
                                                  interface=m.InterfaceStatus.NOT_RUN, admission=StageStatus.NOT_RUN,
                                                  origin=None, provenance=prov), None)
            summary = r.RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=cand_id, candidate_sha256=None,
                                      origin=None, stages=stages(o[0], o[1], category.value), terminal_stage=o[0],
                                      verdict=o[2], category=category.value, **common)
            run.close_attempt(summary)
            summaries.append(summary)
            break
        data = rtl.extracted_bytes(response, ext)
        sha = hashlib.sha256(data).hexdigest()
        ref = r.candidate_file_ref("adder4", first.sample_id, k)
        record = dict(base, candidate_ref=ref, candidate_sha256=sha, candidate_size=len(data),
                      extraction=m.ExtractionStatus.OK)
        if sha in seen:
            run.write_candidate(r.RepairCandidate(**record, interface=m.InterfaceStatus.NOT_RUN,
                                                  admission=StageStatus.NOT_RUN, origin=None, provenance=prov), data)
            summary = r.RepairAttempt(outcome=AttemptOutcome.HALTED, candidate_id=cand_id, candidate_sha256=sha,
                                      origin=None, stages=prefix(m.GenerationStage.EXTRACTION), terminal_stage=None,
                                      verdict=None, category=None, halt_reason=Stop.REPEATED_CANDIDATE,
                                      repeat_of_candidate_id=seen[sha], **common)
            run.close_attempt(summary)
            summaries.append(summary)
            break
        seen[sha] = cand_id
        interface = rtl.validate_interface(data, TASK)
        if interface.status is not m.InterfaceStatus.OK:
            category = m.INTERFACE_FAILURE_CATEGORIES[interface.status]
            o = m.GENERATION_OUTCOMES[category]
            run.write_candidate(r.RepairCandidate(**record, interface=interface.status, admission=StageStatus.NOT_RUN,
                                                  origin=None, provenance=prov), data)
            summary = r.RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=cand_id, candidate_sha256=sha,
                                      origin=None, stages=stages(o[0], o[1], category.value), terminal_stage=o[0],
                                      verdict=o[2], category=category.value, **common)
            run.close_attempt(summary)
            summaries.append(summary)
            break
        if rtl.screen_candidate_rtl(data):
            st, ss, fc, verdict = m.ADMISSION_REJECTION_OUTCOME
            run.write_candidate(r.RepairCandidate(**record, interface=m.InterfaceStatus.OK, admission=StageStatus.FAILED,
                                                  origin=None, provenance=prov), data)
            summary = r.RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=cand_id, candidate_sha256=sha,
                                      origin=None, stages=stages(st, ss, fc.value), terminal_stage=st, verdict=verdict,
                                      category=fc.value, **common)
            run.close_attempt(summary)
            summaries.append(summary)
            break
        evidence = reg.reviewed_evidence(case_id, data)  # trust re-derived per attempt
        assert evidence is not None
        run.write_candidate(r.RepairCandidate(**record, interface=m.InterfaceStatus.OK, admission=StageStatus.OK,
                                              origin=CandidateOrigin.TEAM_AUTHORED,
                                              provenance=dataclasses.replace(prov, reviewed_fixture=evidence,
                                                                             basis="registry match")), data)
        vdir = run.create_verification_dir()
        verification = verifier(run.root / ref, vdir, reg.REGISTRY[case_id].expected_outcome)
        vrefs = run.write_verification(verification)
        category = verification.failure_category.value
        summary = r.RepairAttempt(outcome=AttemptOutcome.COMPLETED, candidate_id=cand_id, candidate_sha256=sha,
                                  origin=CandidateOrigin.TEAM_AUTHORED,
                                  stages=stages(m.GenerationStage.VERIFICATION, StageStatus.OK, category),
                                  terminal_stage=m.GenerationStage.VERIFICATION, verdict=verification.verdict,
                                  category=category, verification=verification, verification_ref=vrefs[-1].path,
                                  **common)
        run.close_attempt(summary)
        summaries.append(summary)
        if r.decide_after_attempt(summary, limits=limits, elapsed_s=0.0, artifact_bytes_used=run.bytes_used,
                                  next_stage_reserve_bytes=0) is not None:
            break
        previous = {"verification": verification, "text": data.decode(), "cand": cand_id}
    if not finish:
        return run, None
    attempts = tuple(summaries)
    stop = r.expected_stop_reason(attempts, limits)
    verdict, category, final_cand = r.final_outcome(attempts)
    trajectory = r.RepairTrajectory(first.run_id, "adder4", first.sample_id, first.trajectory_id, tuple(
        r.TrajectoryEntry(a.attempt_index, r.repair_attempt_dir("adder4", first.sample_id, a.attempt_index),
                          a.request_id, a.response_id, a.candidate_id, a.parent_candidate_id) for a in attempts), True)
    invoked = [a for a in attempts if a.outcome is not AttemptOutcome.NOT_INVOKED]
    result = r.RepairResult(first.run_id, "adder4", first.sample_id, first.trajectory_id, attempts, stop, verdict,
                            category, final_cand, len(invoked), sum(1 for a in invoked if a.attempt_index > 0), 0, 0,
                            limits, "2026-11-23T00:00:00+00:00", "2026-11-23T00:00:01+00:00", 1.0,
                            run.pending_artifacts(trajectory))
    run.finish(trajectory, result)
    return run, result


# --- complete runs ---------------------------------------------------------------------------------


@pytest.mark.parametrize("sid", seqs.sequence_ids())
def test_every_reviewed_sequence_stores_and_inspects_complete(tmp_path, sid):
    run, result = drive(tmp_path / "run", sid)
    seq = seqs.SEQUENCES[sid]
    assert (result.stop_reason, result.provider_calls) == (seq.expected_stop, seq.expected_cases_consumed)
    inspection = rs.inspect_repair_run(run.root)
    assert inspection.complete, inspection.problems
    assert run.bytes_used <= run.limits.max_artifact_bytes


def test_records_round_trip_through_the_strict_loader(tmp_path):
    run, result = drive(tmp_path / "run", "cycle-back")
    loaded, problems = rs.load_record(r.RepairResult, json.loads((run.root / "result.json").read_bytes()))
    assert problems == [] and loaded == result
    base = r.repair_attempt_dir("adder4", result.sample_id, 1)
    for rel, cls in ((f"{base}/request.json", r.RepairRequest), (f"{base}/feedback.json", r.SanitizedFeedback),
                     (f"{base}/response.json", m.GenerationResponse), (f"{base}/candidate.json", r.RepairCandidate),
                     (f"{base}/verification/verification.json", VerificationResult),
                     ("public_task.json", m.TaskSpec), (rs.trajectory_ref("adder4", result.sample_id), r.RepairTrajectory),
                     (f"{r.repair_attempt_dir('adder4', result.sample_id, 0)}/request.json", m.GenerationRequest)):
        record, problems = rs.load_record(cls, json.loads((run.root / rel).read_bytes()))
        assert problems == [], (rel, problems)
        assert rs._json_bytes(record) == (run.root / rel).read_bytes(), rel


def test_layout_and_ids(tmp_path):
    run, result = drive(tmp_path / "run", "wrong-behavior-then-correct")
    sample = result.sample_id
    files = set(rs.inspect_repair_run(run.root).files)
    for k in (0, 1):
        d = r.repair_attempt_dir("adder4", sample, k)
        assert {f"{d}/request.json", f"{d}/response.json", f"{d}/candidate.json", f"{d}/candidate.v",
                f"{d}/verification/verification.json"} <= files
    assert f"{r.repair_attempt_dir('adder4', sample, 1)}/feedback.json" in files
    assert f"{r.repair_attempt_dir('adder4', sample, 0)}/feedback.json" not in files
    assert {"manifest.json", "public_task.json", "result.json", rs.trajectory_ref("adder4", sample)} <= files
    a0, a1 = result.attempts
    assert a1.parent_candidate_id == a0.candidate_id and a0.candidate_id != a1.candidate_id


def test_existing_output_is_refused_and_untouched(tmp_path):
    out = tmp_path / "run"
    out.mkdir()
    (out / "keep.txt").write_text("keep")
    with pytest.raises(rs.OutputExistsError):
        drive(out, "pass-first")
    assert [p.name for p in out.iterdir()] == ["keep.txt"]


# --- writer ordering and binding ----------------------------------------------------------------------


def _started(tmp_path, sid="wrong-behavior-then-correct"):
    """A run whose attempt 0 is closed (test_mismatch) and attempt 1 begun."""
    run, _ = drive(tmp_path / "run", sid, finish=False, stop_before=1)
    return run


def test_attempts_must_be_closed_in_order(tmp_path):
    run, _ = drive(tmp_path / "run", "wrong-behavior-then-correct", finish=False, stop_before=1)
    with pytest.raises(rs.RepairStorageError, match="next attempt is 1"):
        run.begin_attempt(2)
    run.begin_attempt(1)
    with pytest.raises(rs.RepairStorageError, match="close the previous attempt"):
        run.begin_attempt(2)


def test_repair_request_must_carry_the_stored_previous_bytes(tmp_path):
    run = _started(tmp_path)
    run.begin_attempt(1)
    previous = run._attempts[0]
    fb = build_feedback(previous.verification)
    first = run._attempts[0].request

    def request(text, parent=previous.candidate.candidate_id):
        return build_repair_request(TASK, previous_candidate_text=text, parent_candidate_id=parent, attempt_index=1,
                                    feedback=fb, run_id=first.run_id, sample_id=first.sample_id,
                                    trajectory_id=first.trajectory_id, model_label=first.model_label,
                                    max_response_bytes=first.max_response_bytes)
    stored = previous.candidate_bytes.decode()
    with pytest.raises(rs.RepairStorageError, match="previous attempt's stored candidate"):
        run.write_request(request(stored.replace("\n", "\r\n")))
    with pytest.raises(rs.RepairStorageError, match="previous attempt's stored candidate"):
        run.write_request(request(stored, parent="cand-other"))
    run.write_request(request(stored))


def test_repeated_bytes_cannot_be_verified_again(tmp_path):
    run, _ = drive(tmp_path / "run", "repeat-wrong-behavior", finish=False)
    # The driver halted attempt 1; simulate a controller that tries to verify anyway.
    attempt = run._attempts[1]
    attempt.summary = None
    with pytest.raises(rs.RepairStorageError, match="repeat an earlier attempt"):
        run.create_verification_dir()


def test_close_attempt_rejects_a_summary_that_contradicts_stored_records(tmp_path):
    run, _ = drive(tmp_path / "run", "pass-first", finish=False, stop_before=None)
    attempt = run._attempts[0]
    summary, attempt.summary = attempt.summary, None
    for change, needle in ((dict(candidate_sha256="0" * 64), "refusing|candidate_sha256"),
                           (dict(response_id="rsp-other"), "response_id"),
                           (dict(request_fingerprint="1" * 64), "request_fingerprint")):
        with pytest.raises(rs.RepairStorageError, match=needle):
            run.close_attempt(dataclasses.replace(summary, **change))
    bad_verification = dataclasses.replace(summary.verification, duration_s=99.0)
    with pytest.raises(rs.RepairStorageError, match="differs from the stored verification"):
        run.close_attempt(dataclasses.replace(summary, verification=bad_verification))
    run.close_attempt(summary)


def test_finish_refuses_inconsistent_results(tmp_path):
    run, _ = drive(tmp_path / "run", "wrong-behavior-then-correct", finish=False)
    attempts = tuple(a.summary for a in run._attempts)
    first = run._attempts[0].request
    traj = r.RepairTrajectory(first.run_id, "adder4", first.sample_id, first.trajectory_id, tuple(
        r.TrajectoryEntry(a.attempt_index, r.repair_attempt_dir("adder4", first.sample_id, a.attempt_index),
                          a.request_id, a.response_id, a.candidate_id, a.parent_candidate_id) for a in attempts), True)

    def result(**kw):
        values = dict(run_id=first.run_id, task_id="adder4", sample_id=first.sample_id,
                      trajectory_id=first.trajectory_id, attempts=attempts, stop_reason=Stop.PASSED,
                      final_verdict=Verdict.PASS, final_category="none", final_candidate_id=attempts[-1].candidate_id,
                      provider_calls=2, repairs_invoked=1, prepared_not_invoked=0, transport_retries=0,
                      limits=run.limits, started_at="t0", finished_at="t1", duration_s=1.0,
                      artifacts=run.pending_artifacts(traj))
        values.update(kw)
        return r.RepairResult(**values)
    with pytest.raises(rs.RepairStorageError, match="exactly the stored files"):
        run.finish(traj, result(artifacts=run.pending_artifacts(traj)[:-2]))
    with pytest.raises(rs.RepairStorageError, match="stop reason"):
        run.finish(traj, result(stop_reason=Stop.DEADLINE_EXCEEDED, final_verdict=Verdict.PASS))
    with pytest.raises(rs.RepairStorageError, match="trajectory"):
        run.finish(dataclasses.replace(traj, sealed=False), result())
    (run.root / "stray.txt").write_text("x")
    with pytest.raises(rs.RepairStorageError, match="files not written by this run"):
        run.finish(traj, result())
    (run.root / "stray.txt").unlink()
    run.finish(traj, result())
    assert rs.inspect_repair_run(run.root).complete


# --- artifact budget ------------------------------------------------------------------------------------


BUDGET = r.RepairLimits(max_repairs=2, max_provider_calls=3, max_stream_bytes=1024, max_artifact_bytes=8192,
                       terminal_reserve_bytes=2048)


def _bare_run(tmp_path, limits=BUDGET):
    return rs.RepairRun.create(tmp_path / "bare", run_id="run-b", task_id="adder4", sample_id="smp-b", limits=limits)


def test_stage_budget_boundary_is_exact(tmp_path):
    run = _bare_run(tmp_path)
    capacity = BUDGET.max_artifact_bytes - BUDGET.terminal_reserve_bytes
    run._publish("x", "a.bin", data=b"a" * (capacity - 10))
    assert run.remaining_stage_bytes == 10
    with pytest.raises(rs.ArtifactBudgetError):
        run._publish("x", "b.bin", data=b"b" * 11)
    assert not (run.root / "b.bin").exists()
    run._publish("x", "c.bin", data=b"c" * 10)
    assert run.remaining_stage_bytes == 0 and run.bytes_used == capacity


def test_terminal_records_may_use_only_the_reserve(tmp_path):
    run = _bare_run(tmp_path)
    capacity = BUDGET.max_artifact_bytes - BUDGET.terminal_reserve_bytes
    run._publish("x", "stage.bin", data=b"s" * capacity)
    with pytest.raises(rs.ArtifactBudgetError):
        run._publish("x", "more.bin", data=b"m")  # a stage file cannot use the reserve
    run._publish("trajectory", "t.json", data=b"t" * (BUDGET.terminal_reserve_bytes - 5), terminal=True)
    with pytest.raises(rs.ArtifactBudgetError):
        run._publish("result", "r.json", data=b"r" * 6, terminal=True)  # nor exceed the total
    assert run.bytes_used == BUDGET.max_artifact_bytes - 5


def test_an_undersized_budget_stops_a_real_run_incomplete(tmp_path):
    tiny = r.RepairLimits(max_repairs=2, max_provider_calls=3, max_stream_bytes=1024, max_artifact_bytes=4096,
                          terminal_reserve_bytes=1024)
    with pytest.raises(rs.ArtifactBudgetError):
        drive(tmp_path / "tiny", "wrong-behavior-then-correct", limits=tiny)
    inspection = rs.inspect_repair_run(tmp_path / "tiny")
    assert not inspection.complete and "result.json" not in inspection.files
    assert sum((tmp_path / "tiny" / f).stat().st_size for f in inspection.files) <= tiny.max_artifact_bytes - \
        tiny.terminal_reserve_bytes


def test_verification_evidence_counts_against_the_budget(tmp_path):
    run, _ = drive(tmp_path / "run", "pass-first")
    evidence = sum(size for rel, size in run._sizes.items() if "/verification/" in rel)
    assert evidence > 0 and run.bytes_used == sum(run._sizes.values())
    on_disk = sum(p.stat().st_size for p in run.root.rglob("*") if p.is_file())
    assert on_disk == run.bytes_used


def test_default_reserve_holds_a_worst_case_terminal_record(tmp_path):
    """Three attempts with full M1 records, maximal artifact lists and long paths:
    trajectory + result stay inside the 256 KiB reserve (M3-P6)."""
    run, result = drive(tmp_path / "run", "cycle-back")
    long_path = "tasks/adder4/samples/" + "s" * 120 + "/attempts/000/verification/" + "e" * 100
    refs = tuple(m.ArtifactRef("verification-evidence", f"{long_path}{i}", "f" * 64) for i in range(3 * 40))
    big_verification = dataclasses.replace(
        result.attempts[0].verification,
        candidate_source=FileRecord("/" + "p" * 4000, "a" * 64), candidate_copy=FileRecord("/" + "q" * 4000, "a" * 64),
        message="m" * 2000, policy_violations=["v" * 200] * 21, integrity_errors=["i" * 200] * 21)
    attempts = tuple(dataclasses.replace(a, verification=big_verification) if a.verification else a
                     for a in result.attempts)
    worst = dataclasses.replace(result, attempts=attempts, artifacts=result.artifacts + refs)
    traj_bytes = len((run.root / rs.trajectory_ref("adder4", result.sample_id)).read_bytes())
    assert len(rs._json_bytes(worst)) + traj_bytes < r.DEFAULT_REPAIR_LIMITS.terminal_reserve_bytes


# --- inspection of untrusted runs -------------------------------------------------------------------------


@pytest.fixture
def complete_run(tmp_path):
    run, result = drive(tmp_path / "run", "wrong-behavior-then-correct")
    assert rs.inspect_repair_run(run.root).complete
    return run.root, result


def _rewrite(root: Path, rel: str, mutate) -> None:
    """Edit one stored JSON record and re-hash it consistently in result.json."""
    path = root / rel
    doc = json.loads(path.read_bytes())
    mutate(doc)
    data = json.dumps(doc, indent=2).encode() + b"\n"
    path.write_bytes(data)
    result = json.loads((root / "result.json").read_bytes())
    for ref in result["artifacts"]:
        if ref["path"] == rel:
            ref["sha256"] = hashlib.sha256(data).hexdigest()
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")


def test_changed_extra_and_missing_files_are_reported(complete_run):
    root, result = complete_run
    cand = root / r.candidate_file_ref("adder4", result.sample_id, 0)
    cand.write_bytes(cand.read_bytes() + b"\n")
    assert any("changed" in p for p in rs.inspect_repair_run(root).problems)


def test_extra_file_is_reported(complete_run):
    root, _ = complete_run
    (root / "extra.json").write_text("{}")
    assert any("not referenced" in p for p in rs.inspect_repair_run(root).problems)


def test_missing_file_is_reported(complete_run):
    root, result = complete_run
    (root / rs.trajectory_ref("adder4", result.sample_id)).unlink()
    assert not rs.inspect_repair_run(root).complete


@pytest.mark.parametrize("component", ["tasks", "attempt", "leaf"])
def test_symlink_at_any_component_is_reported(complete_run, component):
    root, result = complete_run
    attempt = root / r.repair_attempt_dir("adder4", result.sample_id, 1)
    target = {"tasks": root / "tasks", "attempt": attempt, "leaf": attempt / "request.json"}[component]
    moved = target.with_name(target.name + ".real")
    target.rename(moved)
    target.symlink_to(moved)
    assert not rs.inspect_repair_run(root).complete


_FIFO_PROBE = """
import os, sys
from pathlib import Path
from verilog_copilot.repair_storage import inspect_repair_run
root, rel = Path(sys.argv[1]), sys.argv[2]
(root / rel).unlink()
os.mkfifo(root / rel)
print(inspect_repair_run(root).complete)
"""


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFOs unavailable on this platform")
@pytest.mark.parametrize("which", ["result", "record"])
def test_fifo_in_place_of_a_record_does_not_block_inspection(complete_run, which):
    root, result = complete_run
    rel = "result.json" if which == "result" else f"{r.repair_attempt_dir('adder4', result.sample_id, 1)}/request.json"
    try:
        done = subprocess.run([sys.executable, "-B", "-c", _FIFO_PROBE, str(root), rel], capture_output=True,
                              text=True, timeout=20)
    except subprocess.TimeoutExpired:
        pytest.fail("inspection blocked on a FIFO")
    assert done.returncode == 0 and done.stdout.strip() == "False", done.stderr


@pytest.mark.parametrize("rel_fn,mutate,needle", [
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/candidate.json",
     lambda d: d.update(run_id="run-other"), "lineage"),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/candidate.json",
     lambda d: d.update(parent_candidate_id="cand-elsewhere"), ""),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/request.json",
     lambda d: d.update(prompt_text=d["prompt_text"] + "x"), "prompt_sha256"),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/feedback.json",
     lambda d: d["entries"][0].update(errors=3), "feedback.json differs"),
    (lambda s: "public_task.json", lambda d: d.update(description="changed"), "differs"),
    (lambda s: rs.trajectory_ref("adder4", s), lambda d: d.update(sealed=False), "trajectory"),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 0)}/verification/verification.json",
     lambda d: d.update(duration_s=42.0), "verification.json differs"),
    (lambda s: "manifest.json", lambda d: d.update(run_id="run-other"), "manifest"),
])
def test_consistently_rehashed_tampering_is_caught_by_record_validation(complete_run, rel_fn, mutate, needle):
    root, result = complete_run
    _rewrite(root, rel_fn(result.sample_id), mutate)
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and any(needle in p for p in inspection.problems), inspection.problems


def test_result_level_contradictions_are_caught(complete_run):
    root, _ = complete_run
    path = root / "result.json"
    doc = json.loads(path.read_bytes())
    doc["stop_reason"] = "deadline_exceeded"
    path.write_text(json.dumps(doc))
    assert any("stop reason" in p for p in rs.inspect_repair_run(root).problems)
    doc["stop_reason"] = "passed"
    doc["attempts"][1]["attempt_index"] = 2
    path.write_text(json.dumps(doc))
    assert not rs.inspect_repair_run(root).complete


def test_interrupted_run_is_incomplete_with_evidence_kept(tmp_path):
    run, _ = drive(tmp_path / "run", "wrong-behavior-then-correct", finish=False)
    inspection = rs.inspect_repair_run(run.root)
    assert not inspection.complete and "interrupted" in inspection.problems[-1]
    assert any(f.endswith("candidate.v") for f in inspection.files)


def test_cancellation_during_publication_leaves_no_temp_file(tmp_path, monkeypatch):
    import verilog_copilot.generation_storage as gs
    real_link = os.link

    def interrupted(src, dst, *a, **k):
        if str(dst).endswith("candidate.json"):
            raise KeyboardInterrupt
        return real_link(src, dst, *a, **k)
    monkeypatch.setattr(gs.os, "link", interrupted)
    with pytest.raises(KeyboardInterrupt):
        drive(tmp_path / "run", "pass-first")
    files = [str(p) for p in (tmp_path / "run").rglob("*") if p.is_file()]
    assert not [f for f in files if f.endswith(".tmp")] and not any(f.endswith("candidate.json") for f in files)
    assert not rs.inspect_repair_run(tmp_path / "run").complete


# --- strict loader (review M3A-R2-N1) -----------------------------------------------------------------------


def _paths(doc, prefix=()):
    """Every JSON path to a value inside ``doc``."""
    yield prefix
    if isinstance(doc, dict):
        for key, value in doc.items():
            yield from _paths(value, prefix + (key,))
    elif isinstance(doc, list):
        for i, value in enumerate(doc):
            yield from _paths(value, prefix + (i,))


def _replace_at(doc, path, value):
    import copy
    out = copy.deepcopy(doc)
    if not path:
        return value
    holder = out
    for key in path[:-1]:
        holder = holder[key]
    holder[path[-1]] = value
    return out


@pytest.mark.parametrize("cls,rel_fn", [
    (r.RepairResult, lambda s: "result.json"),
    (r.RepairRequest, lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/request.json"),
    (r.RepairCandidate, lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/candidate.json"),
    (VerificationResult, lambda s: f"{r.repair_attempt_dir('adder4', s, 0)}/verification/verification.json"),
])
def test_type_swap_fuzz_never_escapes_the_loader(complete_run, cls, rel_fn):
    root, result = complete_run
    doc = json.loads((root / rel_fn(result.sample_id)).read_bytes())
    swaps = ["x", 7, True, None, [], {}, 1.5]
    count = 0
    for path in _paths(doc):
        for value in swaps:
            mutated = _replace_at(doc, path, value)
            record, problems = rs.load_record(cls, mutated)
            count += 1
            assert (record is None) == bool(problems)
            if record is not None:  # a legal value for that field: must round-trip exactly
                assert rs._json_bytes(record) == rs._json_bytes(rs.load_record(cls, mutated)[0])
    assert count > 100


@pytest.mark.parametrize("data", [
    b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": Infinity}', b'{"a": ' + b"9" * 25 + b"}", b"\xff\xfe",
    b"[" * 50000, b"not json"])
def test_strict_json_rejects_hostile_input(data):
    with pytest.raises(rs.RecordLoadError):
        rs.parse_strict_json(data)


def test_loader_rejects_wrong_shapes():
    good = m.to_jsonable(m.ArtifactRef("a", "b", None))
    assert rs.load_record(m.ArtifactRef, good) == (m.ArtifactRef("a", "b", None), [])
    for bad in ({"name": "a", "path": "b"}, {**good, "extra": 1}, {**good, "name": 1}, [], None):
        record, problems = rs.load_record(m.ArtifactRef, bad)
        assert record is None and problems
    proc = m.to_jsonable(ProcessResult(["a"], "c", 0, None, 0.1, False, "o", "e", 0, 0, False, False))
    assert rs.load_record(ProcessResult, {**proc, "exit_code": True})[0] is None
    assert rs.load_record(ProcessResult, {**proc, "duration_s": 1})[0].duration_s == 1.0
    assert rs.load_record(ProcessResult, {**proc, "duration_s": "1"})[0] is None
    settings_doc = m.to_jsonable(initial_request_for_loader())
    assert rs.load_record(m.GenerationRequest, {**settings_doc, "settings": [["a", [1]]]})[0] is None
    assert rs.load_record(m.GenerationRequest, {**settings_doc, "settings": [["a", 1, 2]]})[0] is None


def initial_request_for_loader():
    return build_generation_request(TASK, GenerationConfig("adder4", "mock", "offline-mock", m.GenerationMode.VERIFY,
                                                           Path("u"), mock_case_id="raw-correct"))


def test_generation_storage_primitives_are_the_approved_version():
    source = (REPO / "src/verilog_copilot/generation_storage.py").read_bytes()
    assert hashlib.sha256(source).hexdigest().startswith("693bca88")


def test_import_boundary():
    code = ("import sys, verilog_copilot.repair_storage; "
            "print(sorted(k for k in sys.modules if k.startswith('verilog_copilot.')))")
    loaded = set(eval(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout))
    assert not {"verilog_copilot.controller", "verilog_copilot.benchmarks.local_fixtures", "verilog_copilot.cli"} & loaded
    assert not any(k.startswith("verilog_copilot.providers") for k in loaded)


# --- real Icarus ----------------------------------------------------------------------------------------------


@pytest.mark.skipif(not (shutil.which("iverilog") and shutil.which("vvp")),
                    reason="iverilog and/or vvp not found on PATH")
@pytest.mark.parametrize("sid", ["wrong-behavior-then-correct", "syntax-error-then-correct", "cycle-back",
                                 "timeout-not-repaired"])
def test_real_icarus_runs_store_and_inspect_complete(tmp_path, sid):
    run, result = drive(tmp_path / "run", sid, real_verify)
    assert result.stop_reason is seqs.SEQUENCES[sid].expected_stop
    inspection = rs.inspect_repair_run(run.root)
    assert inspection.complete, inspection.problems


def test_oversized_verification_evidence_is_refused_and_not_recorded(tmp_path):
    def bloated_verify(candidate, run_dir, expected):
        record = fake_verify(candidate, run_dir, expected)
        (run_dir / "sim.vvp").write_bytes(b"v" * 40 * 1024)  # M1 does not bound sim.vvp itself
        return record
    limits = r.RepairLimits(max_repairs=2, max_provider_calls=3, max_stream_bytes=1024,
                            max_artifact_bytes=64 * 1024, terminal_reserve_bytes=16 * 1024)
    run, _ = drive(tmp_path / "ok", "pass-first", limits=limits)  # the same run without the bloat fits
    assert rs.inspect_repair_run(run.root).complete
    with pytest.raises(rs.ArtifactBudgetError, match="M1 evidence"):
        drive(tmp_path / "bloat", "pass-first", bloated_verify, limits=limits)
    assert not rs.inspect_repair_run(tmp_path / "bloat").complete


# --- review M3D-R1 regressions ---------------------------------------------------------------------------


def _attempt_rel(result, k, name):
    return f"{r.repair_attempt_dir('adder4', result.sample_id, k)}/{name}"


@pytest.mark.parametrize("index", [-1, 999, 3, True])
def test_m3d_r1_i1_invalid_attempt_index_is_reported_not_raised(complete_run, index):
    root, _ = complete_run
    _rewrite(root, "result.json", lambda d: d["attempts"][0].update(attempt_index=index))
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and inspection.problems


def test_m3d_r1_i1_unsafe_derived_paths_are_reported_not_raised(complete_run):
    root, _ = complete_run
    _rewrite(root, "result.json", lambda d: d["attempts"][0].update(verification_ref="../../outside.json"))
    _rewrite(root, "result.json", lambda d: d.update(sample_id="../x"))
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and inspection.problems


@pytest.mark.parametrize("field,value", [
    ("layout_version", "unsupported-v999"), ("model_label", "different-model"), ("provider", None),
    ("code_revision", {"revision": "bad"}),
    ("initial_request", {"prompt_version": "wrong", "prompt_sha256": "0" * 64, "fingerprint_version": "1",
                         "fingerprint": "0" * 64}),
    ("task", {"task_id": "other", "revision": "other", "sha256": "0" * 64}),
    ("settings", [["temperature", 0.5]]),
    ("source_sha256", {"../escape.py": "0" * 64}),
    ("repair_schema_version", "2"),
])
def test_m3d_r1_i2_rehashed_manifest_must_be_valid_and_match_the_records(complete_run, field, value):
    root, _ = complete_run
    _rewrite(root, "manifest.json", lambda d: d.update({field: value}))
    assert not rs.inspect_repair_run(root).complete


def test_m3d_r1_i2_provider_identity_is_bound_to_every_response(complete_run):
    root, _ = complete_run
    _rewrite(root, "manifest.json", lambda d: d["provider"].update(adapter_version="9"))
    assert any("not produced by the manifest's provider" in p for p in rs.inspect_repair_run(root).problems)


def test_m3d_r1_i2_writer_refuses_an_invalid_manifest(tmp_path):
    run = _bare_run(tmp_path, r.DEFAULT_REPAIR_LIMITS)
    first = initial_request_for_loader()
    manifest = rs.build_repair_manifest(r.RepairConfig("adder4", "mock", "offline-mock", tmp_path, "pass-first"),
                                        TASK, first, RepairMockProvider("pass-first").capabilities, REVISION)
    manifest["run_id"] = run.run_id
    for change in ({"layout_version": "9"}, {"provider": None}, {"model_label": "bad label"}):
        with pytest.raises(rs.RepairStorageError):
            run.write_manifest({**manifest, **change})
    run.write_manifest(manifest)


def test_m3d_r1_i3_provider_error_cannot_back_a_completed_success(complete_run):
    root, result = complete_run

    def to_error(d):
        d.update(status="error", finish_reason="error", raw_text=None, raw_sha256=None, raw_bytes=None,
                 error={"code": "service_unavailable", "message": "service unavailable"})
    _rewrite(root, _attempt_rel(result, 1, "response.json"), to_error)
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete
    assert any("classif" in p or "provider stage" in p for p in inspection.problems), inspection.problems


def test_m3d_r1_i3_initial_response_model_label_is_bound(complete_run):
    root, result = complete_run
    _rewrite(root, _attempt_rel(result, 0, "response.json"), lambda d: d.update(model_label="wrong-model"))
    assert not rs.inspect_repair_run(root).complete


def test_m3d_r1_i3_writer_refuses_an_initial_response_for_another_model(tmp_path, monkeypatch):
    original = rs.RepairRun.write_response
    monkeypatch.setattr(rs.RepairRun, "write_response",
                        lambda self, response: original(self, dataclasses.replace(response, model_label="wrong-model")))
    with pytest.raises(rs.RepairStorageError, match="model label"):
        drive(tmp_path / "run", "pass-first")


def test_m3d_r1_i3_close_attempt_binds_the_response_outcome(tmp_path):
    run, _ = drive(tmp_path / "run", "provider-failure-on-repair", finish=False)
    attempt = run._attempts[1]
    summary, attempt.summary = attempt.summary, None
    lying = dataclasses.replace(summary, stages=stages(m.GenerationStage.EXTRACTION, StageStatus.FAILED,
                                                       "extraction_error"),
                                terminal_stage=m.GenerationStage.EXTRACTION, verdict=Verdict.FAIL,
                                category="extraction_error")
    with pytest.raises(rs.RepairStorageError):
        run.close_attempt(lying)
    run.close_attempt(summary)


def _set_limits(root: Path, **limits) -> None:
    """Set the recorded limits consistently in manifest.json and result.json."""
    result = json.loads((root / "result.json").read_bytes())
    result["limits"].update(limits)
    manifest = json.loads((root / "manifest.json").read_bytes())
    manifest["limits"] = result["limits"]
    raw = rs._json_bytes(manifest)
    (root / "manifest.json").write_bytes(raw)
    for ref in result["artifacts"]:
        if ref["path"] == "manifest.json":
            ref["sha256"] = hashlib.sha256(raw).hexdigest()
    (root / "result.json").write_bytes(rs._json_bytes(result))


def _byte_totals(root: Path, sample_id: str) -> tuple[int, int]:
    terminal = {"result.json", rs.trajectory_ref("adder4", sample_id)}
    total = stage = 0
    for path in root.rglob("*"):
        if path.is_file():
            size = path.stat().st_size
            total += size
            stage += 0 if str(path.relative_to(root)) in terminal else size
    return total, stage


def _converge(root, sample_id, make_limits):
    """Rewrite limits until the stored byte totals stop changing (the limits are
    themselves stored)."""
    for _ in range(6):
        total, stage = _byte_totals(root, sample_id)
        _set_limits(root, **make_limits(total, stage))
        if _byte_totals(root, sample_id) == (total, stage):
            return total, stage
    raise AssertionError("byte totals did not converge")


def test_m3d_r1_i4_total_budget_boundary_is_exact(complete_run, tmp_path):
    root, result = complete_run
    exact = tmp_path / "exact"
    shutil.copytree(root, exact)
    _converge(exact, result.sample_id, lambda total, stage: dict(max_artifact_bytes=total, max_stream_bytes=1024,
                                                                 terminal_reserve_bytes=1024))
    assert rs.inspect_repair_run(exact).complete
    over = tmp_path / "over"
    shutil.copytree(root, over)
    _converge(over, result.sample_id, lambda total, stage: dict(max_artifact_bytes=total - 1, max_stream_bytes=1024,
                                                                terminal_reserve_bytes=1024))
    assert any("max_artifact_bytes" in p for p in rs.inspect_repair_run(over).problems)


def test_m3d_r1_i4_stage_evidence_may_not_use_the_terminal_reserve(complete_run, tmp_path):
    root, result = complete_run
    fits = tmp_path / "fits"
    shutil.copytree(root, fits)
    reserve = 200_000  # below the 256 KiB ceiling; the cap leaves exactly the stage bytes before it
    _converge(fits, result.sample_id, lambda total, stage: dict(max_artifact_bytes=stage + reserve,
                                                                max_stream_bytes=1024, terminal_reserve_bytes=reserve))
    assert rs.inspect_repair_run(fits).complete
    over = tmp_path / "over"
    shutil.copytree(root, over)
    _converge(over, result.sample_id, lambda total, stage: dict(max_artifact_bytes=stage + reserve - 1,
                                                                max_stream_bytes=1024, terminal_reserve_bytes=reserve))
    assert any("terminal reserve" in p for p in rs.inspect_repair_run(over).problems)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFOs unavailable on this platform")
def test_m3d_r1_n1_extra_fifo_makes_the_run_incomplete(complete_run):
    root, _ = complete_run
    os.mkfifo(root / "extra.pipe")
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and any("non-regular" in p for p in inspection.problems)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFOs unavailable on this platform")
def test_m3d_r1_n1_writer_refuses_to_finish_with_an_extra_fifo(tmp_path, monkeypatch):
    original = rs.RepairRun.finish

    def with_fifo(self, trajectory, result):
        os.mkfifo(self.root / "extra.pipe")
        return original(self, trajectory, result)
    monkeypatch.setattr(rs.RepairRun, "finish", with_fifo)
    with pytest.raises(rs.RepairStorageError, match="non-regular"):
        drive(tmp_path / "run", "pass-first")
    assert not (tmp_path / "run" / "result.json").exists()


def test_interruption_between_trajectory_and_result_leaves_an_incomplete_run(tmp_path, monkeypatch):
    """finish() publishes trajectory.json, then result.json. result.json is the
    completion marker: a sealed trajectory without it is incomplete."""
    original = rs.RepairRun._publish

    def interrupted(self, name, rel, **kw):
        if name == "result":
            raise KeyboardInterrupt
        return original(self, name, rel, **kw)
    monkeypatch.setattr(rs.RepairRun, "_publish", interrupted)
    with pytest.raises(KeyboardInterrupt):
        drive(tmp_path / "run", "pass-first")
    inspection = rs.inspect_repair_run(tmp_path / "run")
    assert any(f.endswith("trajectory.json") for f in inspection.files) and not inspection.complete


def test_m3d_r1_i1_an_invalid_result_is_not_traversed(complete_run):
    root, _ = complete_run
    _rewrite(root, "result.json", lambda d: d["attempts"][0].update(attempt_index=-1))
    assert any("were not inspected" in p for p in rs.inspect_repair_run(root).problems)


def test_m3d_r1_i3_write_response_itself_refuses_another_model(tmp_path):
    seq = seqs.SEQUENCES["pass-first"]
    provider = RepairMockProvider("pass-first")
    first = initial_request_for_loader()
    run = rs.RepairRun.create(tmp_path / "run", run_id=first.run_id, task_id="adder4", sample_id=first.sample_id,
                              limits=seq.limits)
    config = r.RepairConfig("adder4", "mock", "offline-mock", tmp_path, "pass-first", limits=seq.limits)
    run.write_manifest(rs.build_repair_manifest(config, TASK, first, provider.capabilities, REVISION))
    run.write_public_task(TASK)
    run.begin_attempt(0)
    run.write_request(first)
    response = provider.generate(first)
    with pytest.raises(rs.RepairStorageError, match="model label"):
        run.write_response(dataclasses.replace(response, model_label="wrong-model"))
    assert run.write_response(response).path.endswith("response.json")


# --- review M3D-R2 regressions -------------------------------------------------------------------------------


@pytest.mark.parametrize("field,value", [("description", "\ud800"), ("revision", "\ud800"),
                                         ("constraints", ["\ud800"])])
def test_m3d_r2_i1_unencodable_public_task_is_reported_not_raised(complete_run, field, value):
    root, _ = complete_run
    _rewrite(root, "public_task.json", lambda d: d.update({field: value}))
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete
    assert any("cannot be encoded as UTF-8" in p for p in inspection.problems), inspection.problems


@pytest.mark.parametrize("rel_fn,mutate", [
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/request.json", lambda d: d.update(prompt_text="\udfff")),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 1)}/feedback.json", lambda d: d.update(category="\ud800")),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 0)}/response.json", lambda d: d.update(created_at="\ud800")),
    (lambda s: f"{r.repair_attempt_dir('adder4', s, 0)}/candidate.json",
     lambda d: d["provenance"].update(basis="\ud800")),
    (lambda s: "manifest.json", lambda d: d.update(platform="\ud800")),
    (lambda s: rs.trajectory_ref("adder4", s), lambda d: d.update(run_id="\ud800")),
])
def test_m3d_r2_i1_unencodable_text_in_any_record_is_reported_not_raised(complete_run, rel_fn, mutate):
    root, result = complete_run
    _rewrite(root, rel_fn(result.sample_id), mutate)
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and any("UTF-8" in p for p in inspection.problems), inspection.problems


def test_m3d_r2_i1_unencodable_result_text_is_reported_not_raised(complete_run):
    root, _ = complete_run
    path = root / "result.json"
    doc = json.loads(path.read_bytes())
    doc["started_at"] = "\ud800"
    path.write_text(json.dumps(doc))
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and any("UTF-8" in p for p in inspection.problems)


def test_m3d_r2_i1_writer_refuses_an_unencodable_public_task(tmp_path):
    seq = seqs.SEQUENCES["pass-first"]
    first = initial_request_for_loader()
    run = rs.RepairRun.create(tmp_path / "run", run_id=first.run_id, task_id="adder4", sample_id=first.sample_id,
                              limits=seq.limits)
    config = r.RepairConfig("adder4", "mock", "offline-mock", tmp_path, "pass-first", limits=seq.limits)
    run.write_manifest(rs.build_repair_manifest(config, TASK, first, RepairMockProvider("pass-first").capabilities,
                                                REVISION))
    with pytest.raises(rs.RepairStorageError, match="UTF-8"):
        run.write_public_task(dataclasses.replace(TASK, description="bad \ud800 text"))


@pytest.mark.parametrize("field,value", [("task", None), ("initial_request", []), ("limits", None),
                                         ("provider", {"name": []}), ("source_sha256", None)])
def test_m3d_r2_malformed_manifest_types_are_reported_not_raised(complete_run, field, value):
    root, _ = complete_run
    _rewrite(root, "manifest.json", lambda d: d.update({field: value}))
    assert not rs.inspect_repair_run(root).complete


def test_m3d_r2_valid_non_ascii_task_text_remains_supported(tmp_path, monkeypatch):
    task = dataclasses.replace(TASK, description=TASK.description + " 四位元加法器。 Größe ≤ 5 bits.")
    monkeypatch.setitem(drive.__globals__, "TASK", task)
    run, result = drive(tmp_path / "unicode", "wrong-behavior-then-correct")
    assert result.stop_reason is Stop.PASSED
    inspection = rs.inspect_repair_run(run.root)
    assert inspection.complete, inspection.problems
    stored, problems = rs.load_record(m.TaskSpec, json.loads((run.root / "public_task.json").read_bytes()))
    assert problems == [] and stored.description == task.description


def test_m3d_r2_invalid_loaded_task_skips_dependent_bindings(complete_run):
    root, _ = complete_run
    _rewrite(root, "public_task.json", lambda d: d.update(task_id="../escape"))
    inspection = rs.inspect_repair_run(root)
    assert not inspection.complete and any("public_task.json" in p for p in inspection.problems)
