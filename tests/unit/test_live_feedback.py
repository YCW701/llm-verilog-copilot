"""Live demo L4a: repair feedback from isolated verification records.

The records come from the real ``verify_isolated`` under the adopted LD-D5
profile with a scripted worker envelope (``tools.isolation.launch`` replaced):
no container runtime, no Icarus, no provider.
"""

from __future__ import annotations

import dataclasses

import pytest

from verilog_copilot import live_feedback as F
from verilog_copilot import live_models as L
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.feedback import FeedbackError
from verilog_copilot.models import CandidateOrigin, FailureCategory
from verilog_copilot.repair_controller import feedback_budget_floor as offline_floor
from verilog_copilot.repair_models import FeedbackKind, check_feedback, check_repair_limits
from verilog_copilot.tools import isolated_simulation as V
from verilog_copilot.tools import isolation as I

import test_isolation as TI
from test_live_verify import CANDIDATES, DIAGNOSTICS, PROFILE, RUNTIME, worker

R = dataclasses.replace
BUNDLE = local_fixtures.get_bundle("adder4")
LIMITS = F.live_repair_limits(L.PROPOSED_LIVE_LIMITS)
SYNTAX = (CANDIDATES / "syntax_error.v").read_bytes()
WRONG = (CANDIDATES / "wrong_behavior.v").read_bytes()


def verified(monkeypatch, tmp_path, candidate, kind, *, origin=CandidateOrigin.MODEL_GENERATED):
    nonces = []

    def launch(runtime, profile, *, mounts, command, wall_deadline_s, max_stdout_bytes, work_dir):
        nonce = command[command.index("--nonce") + 1]
        nonces.append(nonce)
        return I.LaunchResult(stdout=worker(kind)(nonce), exit_code=0, oom_killed=False, enforced=TI.ENFORCED,
                              cleanup_ok=True, started=True, attach=TI._proc())
    monkeypatch.setattr(I, "launch", launch)
    out = tmp_path / f"out-{len(list(tmp_path.iterdir()))}"
    out.mkdir()
    profile = PROFILE if origin is CandidateOrigin.MODEL_GENERATED else TI.PROFILE
    result = V.verify_isolated(candidate, origin=origin, bundle=BUNDLE, profile=profile, runtime=RUNTIME,
                               limits=V.IsolatedLimits(), out_dir=out)
    logs = {p.name: p.read_bytes() for p in out.iterdir()}
    return result, logs, nonces


def build(result, logs, candidate, **kw):
    return F.build_live_feedback(result, candidate=candidate, bundle=BUNDLE,
                                 compile_stdout=logs.get("compile.stdout.log"),
                                 compile_stderr=logs.get("compile.stderr.log"), limits=kw.pop("limits", LIMITS), **kw)


def test_worker_paths_and_the_budget_floor_match_their_sources():
    assert F.WORKER_CANDIDATE_PATH == f"{I.MOUNT_TARGETS['candidate']}/{V.CANDIDATE_NAME}"
    assert (F.WORKER_TRUSTED_DIR, F.WORKER_SCRATCH_DIR) == (I.MOUNT_TARGETS["trusted"], I.SCRATCH_TARGET)
    assert F.feedback_budget_floor(LIMITS) == offline_floor(LIMITS)
    assert check_repair_limits(LIMITS) == []
    for name in ("max_feedback_entries", "max_feedback_bytes", "max_stream_bytes", "max_prompt_bytes",
                 "max_candidate_bytes", "max_response_bytes", "compile_timeout_s", "simulation_timeout_s"):
        assert getattr(LIMITS, name) == getattr(L.PROPOSED_LIVE_LIMITS, name)


def test_compile_feedback_keeps_only_safe_candidate_diagnostics(monkeypatch, tmp_path):
    result, logs, _ = verified(monkeypatch, tmp_path, SYNTAX, "compile_error")
    feedback = build(result, logs, SYNTAX)
    assert check_feedback(feedback, LIMITS) == []
    assert [(e.kind, e.file_label, e.line, e.message) for e in feedback.entries] == [
        (FeedbackKind.COMPILER_DIAGNOSTIC, "candidate.v", 8, "syntax error")]
    text = repr(feedback)
    for private in ("tb_adder4", "/work", "/scratch", "checker_nonce", str(BUNDLE.trusted_files[0].path)):
        assert private not in text
    assert "/work/trusted/tb_adder4.v" in DIAGNOSTICS  # the input did contain them (positive control)


def test_mismatch_feedback_is_aggregate_counts_only(monkeypatch, tmp_path):
    result, logs, nonces = verified(monkeypatch, tmp_path, WRONG, "mismatch")
    feedback = build(result, logs, WRONG)
    (entry,) = feedback.entries
    assert (entry.kind, entry.checks, entry.errors, entry.message) == (FeedbackKind.CHECKER_SUMMARY, 256, 5, "")
    assert nonces[0] not in repr(feedback) and nonces[0] in F.private_terms(BUNDLE, result)


def test_a_lost_or_oversized_compile_log_marks_the_feedback_truncated(monkeypatch, tmp_path):
    result, logs, _ = verified(monkeypatch, tmp_path, SYNTAX, "compile_error")
    lost = build(result, {k: v for k, v in logs.items() if k != "compile.stderr.log"}, SYNTAX)
    assert lost.truncated and lost.entries == ()
    small = R(LIMITS, max_stream_bytes=8)
    assert build(result, logs, SYNTAX, limits=small).truncated


@pytest.mark.parametrize("kind", ["pass", "inconclusive", "sim_timeout", "compile_timeout"])
def test_only_repairable_failures_produce_feedback(monkeypatch, tmp_path, kind):
    result, logs, _ = verified(monkeypatch, tmp_path, SYNTAX, kind)
    with pytest.raises(FeedbackError):
        build(result, logs, SYNTAX)


def test_feedback_needs_the_verified_bytes_a_receipt_and_model_origin(monkeypatch, tmp_path):
    result, logs, _ = verified(monkeypatch, tmp_path, SYNTAX, "compile_error")
    with pytest.raises(FeedbackError, match="not the bytes that were verified"):
        build(result, logs, WRONG)
    with pytest.raises(FeedbackError):
        build(R(result, receipt=None), logs, SYNTAX)
    with pytest.raises(FeedbackError):
        build(R(result, candidate_origin=CandidateOrigin.TEAM_AUTHORED), logs, SYNTAX)

