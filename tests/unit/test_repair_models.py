"""M3-A repair records and policy (repair schema "1"). Offline; no tools run.

The adopted offline defaults are DECISIONS section 8; the record-extension
proposal is DECISIONS section 9. These tests pin the limits, the repairability
table, feedback bounds, request/candidate/attempt/result contracts, lineage and
the stop policy, and that M2 generation-schema-1 behavior is unchanged.
"""

from __future__ import annotations

import ast
import dataclasses
import math
import subprocess
import sys
from pathlib import Path

import pytest

from verilog_copilot import models as m
from verilog_copilot import repair_models as r
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.config import GenerationConfig
from verilog_copilot.models import (
    CandidateOrigin,
    CheckerSummary,
    ExtractionStatus,
    FailureCategory,
    FileRecord,
    GenerationCategory,
    GenerationMode,
    GenerationStage,
    InterfaceStatus,
    Provenance,
    ProvenanceSource,
    ReviewedFixtureEvidence,
    StageRecord,
    StageResult,
    StageStatus,
    Verdict,
    VerificationResult,
)
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.repair_models import (
    AttemptOutcome,
    FeedbackEntry,
    FeedbackKind,
    RepairAttempt,
    RepairCandidate,
    RepairLimits,
    RepairRequest,
    RepairResult,
    RepairStopReason as Stop,
    SanitizedFeedback,
)

TASK = local_tasks.get_task_spec("adder4")
RUN, SMP, TRJ = "run-m3a", "smp-m3a", "trj-m3a"
LIMITS = r.DEFAULT_REPAIR_LIMITS
RTL = {k: f"module adder4(input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum); // {k}\n"
       for k in "ABCD"}
SHA = {k: m.sha256_text(v) for k, v in RTL.items()}


# --- builders ---------------------------------------------------------------------


def initial_request():
    cfg = GenerationConfig("adder4", "mock", "offline-mock", GenerationMode.VERIFY, Path("unused"),
                           mock_case_id="raw-correct")
    request = build_generation_request(TASK, cfg, created_at="2026-11-22T00:00:00+00:00")
    return dataclasses.replace(request, run_id=RUN, sample_id=SMP, trajectory_id=TRJ, request_id="req-0")


def verification(category: str, key: str = "A", *, origin=CandidateOrigin.TEAM_AUTHORED, task_id="adder4",
                 checks=256, errors=12):
    compile_ok, sim = StageResult(StageStatus.OK), StageResult(StageStatus.OK)
    checker = None
    verdict = Verdict.FAIL
    if category == "compile_error":
        compile_ok, sim = StageResult(StageStatus.FAILED), StageResult(StageStatus.NOT_RUN)
    elif category == "test_mismatch":
        checker = CheckerSummary(Verdict.FAIL, FailureCategory.TEST_MISMATCH, 1, checks, errors, 256, "")
    elif category == "none":
        verdict = Verdict.PASS
        checker = CheckerSummary(Verdict.PASS, FailureCategory.NONE, 1, 256, 0, 256, "")
    elif category == "simulation_timeout":
        verdict, sim = Verdict.UNKNOWN, StageResult(StageStatus.TIMEOUT)
    elif category == "execution_policy_blocked":
        verdict, compile_ok, sim = Verdict.UNKNOWN, StageResult(), StageResult()
    return VerificationResult(
        task_id=task_id, candidate_source=FileRecord("candidate.v", SHA[key]),
        candidate_copy=FileRecord("verification/candidate.v", SHA[key]), trusted_files=[],
        compile=compile_ok, simulation=sim, verdict=verdict, failure_category=FailureCategory(category),
        message="", started_at="2026-11-22T00:00:00+00:00", duration_s=0.1, checker=checker,
        candidate_origin=origin)


def stages(terminal: GenerationStage, status: StageStatus, category: str | None):
    t = m.GENERATION_STAGE_ORDER.index(terminal)
    return tuple(StageRecord(s, StageStatus.OK if i < t else status if i == t else StageStatus.NOT_RUN,
                             category if i == t else None)
                 for i, s in enumerate(m.GENERATION_STAGE_ORDER))


def verified(i: int, category: str, key: str, *, parent: str | None = None, origin=CandidateOrigin.TEAM_AUTHORED,
             **kw) -> RepairAttempt:
    v = kw.pop("verification", None) or verification(category, key, origin=origin)
    return RepairAttempt(
        attempt_index=i, outcome=AttemptOutcome.COMPLETED, request_id=f"req-{i}", request_fingerprint="f" * 64,
        response_id=f"rsp-{i}", candidate_id=f"cand-{i}", parent_candidate_id=parent, candidate_sha256=SHA[key],
        origin=origin, stages=stages(GenerationStage.VERIFICATION, StageStatus.OK, category),
        terminal_stage=GenerationStage.VERIFICATION, verdict=v.verdict, category=category, verification=v,
        verification_ref=f"tasks/adder4/samples/{SMP}/attempts/{i:03d}/verification/verification.json",
        feedback_sha256=None if i == 0 else "e" * 64, **kw)


def before_verify(i: int, category: str, *, parent=None, candidate_key: str | None = None) -> RepairAttempt:
    """A completed attempt that ended before verification (M2 terminal tables)."""
    if category == FailureCategory.CANDIDATE_POLICY_VIOLATION.value:
        terminal, status, verdict = m.ADMISSION_REJECTION_OUTCOME[0], m.ADMISSION_REJECTION_OUTCOME[1], Verdict.FAIL
    else:
        terminal, status, verdict = m.GENERATION_OUTCOMES[GenerationCategory(category)]
    # As M2 writes them: a candidate record exists once the provider stage succeeded;
    # it has a byte hash only when extraction succeeded.
    index = m.GENERATION_STAGE_ORDER.index(terminal)
    has_candidate = index > m.GENERATION_STAGE_ORDER.index(GenerationStage.PROVIDER)
    has_bytes = index > m.GENERATION_STAGE_ORDER.index(GenerationStage.EXTRACTION)
    key = candidate_key or "D"
    return RepairAttempt(
        attempt_index=i, outcome=AttemptOutcome.COMPLETED, request_id=f"req-{i}", request_fingerprint="f" * 64,
        response_id=f"rsp-{i}", candidate_id=f"cand-{i}" if has_candidate else None, parent_candidate_id=parent,
        candidate_sha256=SHA[key] if has_bytes else None, origin=None, stages=stages(terminal, status, category),
        terminal_stage=terminal, verdict=verdict, category=category,
        feedback_sha256=None if i == 0 else "e" * 64)


def halted(i: int, reason: Stop, *, parent: str, key: str, through=GenerationStage.EXTRACTION,
           repeat_of: str | None = None) -> RepairAttempt:
    t = m.GENERATION_STAGE_ORDER.index(through)
    st = tuple(StageRecord(s, StageStatus.OK if j <= t else StageStatus.NOT_RUN)
               for j, s in enumerate(m.GENERATION_STAGE_ORDER))
    has_candidate = t >= m.GENERATION_STAGE_ORDER.index(GenerationStage.EXTRACTION)
    return RepairAttempt(
        attempt_index=i, outcome=AttemptOutcome.HALTED, request_id=f"req-{i}", request_fingerprint="f" * 64,
        response_id=f"rsp-{i}", candidate_id=f"cand-{i}" if has_candidate else None, parent_candidate_id=parent,
        candidate_sha256=SHA[key] if has_candidate else None, origin=None, stages=st, terminal_stage=None,
        verdict=None, category=None, feedback_sha256=None if i == 0 else "e" * 64, halt_reason=reason,
        repeat_of_candidate_id=repeat_of)


def not_invoked(i: int, *, parent: str) -> RepairAttempt:
    return RepairAttempt(
        attempt_index=i, outcome=AttemptOutcome.NOT_INVOKED, request_id=f"req-{i}", request_fingerprint="f" * 64,
        response_id=None, candidate_id=None, parent_candidate_id=parent, candidate_sha256=None, origin=None,
        stages=tuple(StageRecord(s, StageStatus.NOT_RUN) for s in m.GENERATION_STAGE_ORDER), terminal_stage=None,
        verdict=None, category=None, feedback_sha256="e" * 64)


def result(attempts, stop: Stop, limits: RepairLimits = LIMITS, **kw) -> RepairResult:
    attempts = tuple(attempts)
    verdict, category, candidate_id = r.final_outcome(attempts)
    invoked = [a for a in attempts if a.outcome is not AttemptOutcome.NOT_INVOKED]
    values = dict(
        run_id=RUN, task_id="adder4", sample_id=SMP, trajectory_id=TRJ, attempts=attempts, stop_reason=stop,
        final_verdict=verdict, final_category=category, final_candidate_id=candidate_id,
        provider_calls=len(invoked), repairs_invoked=sum(1 for a in invoked if a.attempt_index > 0),
        prepared_not_invoked=len(attempts) - len(invoked), transport_retries=0, limits=limits,
        started_at="2026-11-22T00:00:00+00:00", finished_at="2026-11-22T00:00:05+00:00", duration_s=5.0)
    values.update(kw)
    return RepairResult(**values)


def compile_feedback(n: int = 1, message: str = "syntax error", **kw) -> SanitizedFeedback:
    entries = tuple(FeedbackEntry(FeedbackKind.COMPILER_DIAGNOSTIC, message, r.PUBLIC_CANDIDATE_LABEL, 3 + i, 7)
                    for i in range(n))
    return SanitizedFeedback("compile_error", entries, kw.pop("truncated", False), **kw)


def checker_feedback(checks=256, errors=12) -> SanitizedFeedback:
    return SanitizedFeedback("test_mismatch", (FeedbackEntry(FeedbackKind.CHECKER_SUMMARY, "", checks=checks,
                                                             errors=errors),), False)


def repair_request(i: int = 1, *, previous: str = "A", feedback: SanitizedFeedback | None = None,
                   parent: str = "cand-0", **overrides) -> RepairRequest:
    feedback = feedback or checker_feedback()
    prompt = f"Repair the adder4 module.\n{RTL[previous]}\nFeedback category: {feedback.category}\n"
    base = initial_request()
    values = dict(
        request_id=f"req-{i}", run_id=RUN, sample_id=SMP, trajectory_id=TRJ, attempt_index=i,
        parent_candidate_id=parent, previous_candidate_sha256=SHA[previous], previous_candidate_text=RTL[previous],
        task=TASK, task_sha256=m.task_content_sha256(TASK), feedback=feedback,
        feedback_sha256=r.feedback_sha256(feedback), prompt_version="repair-v1", prompt_text=prompt,
        prompt_sha256=m.sha256_text(prompt), model_label=base.model_label, max_response_bytes=base.max_response_bytes,
        settings=base.settings, fingerprint_version=r.REPAIR_FINGERPRINT_VERSION, fingerprint="",
        created_at="2026-11-22T00:00:01+00:00")
    values["fingerprint"] = r.repair_request_fingerprint(
        TASK, attempt_index=i, previous_candidate_sha256=SHA[previous], feedback=feedback,
        prompt_version="repair-v1", prompt_text=prompt, model_label=base.model_label,
        max_response_bytes=base.max_response_bytes, settings=base.settings)
    values.update(overrides)
    return RepairRequest(**values)


def candidate(i: int, key: str, *, parent: str | None = None, origin=CandidateOrigin.TEAM_AUTHORED,
              **overrides) -> RepairCandidate:
    evidence = ReviewedFixtureEvidence("adder4-generation-v1", f"case-{key}", f"fixtures/{key}.v", SHA[key], SHA[key])
    values = dict(
        candidate_id=f"cand-{i}", run_id=RUN, task_id="adder4", sample_id=SMP, trajectory_id=TRJ, attempt_index=i,
        parent_candidate_id=parent, request_id=f"req-{i}", response_id=f"rsp-{i}",
        candidate_ref=f"tasks/adder4/samples/{SMP}/attempts/{i:03d}/candidate.v", candidate_sha256=SHA[key],
        candidate_size=len(RTL[key].encode()), extraction=ExtractionStatus.OK, interface=InterfaceStatus.OK,
        admission=StageStatus.OK, origin=origin,
        provenance=Provenance(ProvenanceSource.MOCK_CASE, "repair-mock", f"case-{key}",
                              evidence if origin is CandidateOrigin.TEAM_AUTHORED else None, None, "registry match"))
    values.update(overrides)
    return RepairCandidate(**values)


def fail_then_pass():
    """test_mismatch at attempt 0, reviewed repair passes at attempt 1."""
    attempts = (verified(0, "test_mismatch", "A"), verified(1, "none", "B", parent="cand-0"))
    request1 = repair_request(1, previous="A")
    attempts = (attempts[0], dataclasses.replace(attempts[1], request_fingerprint=request1.fingerprint,
                                                 feedback_sha256=request1.feedback_sha256))
    first = initial_request()
    attempts = (dataclasses.replace(attempts[0], request_fingerprint=first.fingerprint), attempts[1])
    return first, (request1,), (candidate(0, "A"), candidate(1, "B", parent="cand-0")), result(attempts, Stop.PASSED)


# --- M2 contracts are unchanged -----------------------------------------------------


def test_m2_schema_one_still_rejects_later_attempts():
    request = dataclasses.replace(initial_request(), attempt_index=1)
    assert "M2 requests are initial attempts (attempt_index 0)" in m.check_request(request)
    shared = {f.name: getattr(candidate(1, "B", parent="cand-0"), f.name) for f in dataclasses.fields(m.Candidate)
              if f.name != "generation_schema_version"}
    assert any("initial attempts" in p for p in m.check_candidate_consistency(m.Candidate(**shared)))
    assert m.GENERATION_SCHEMA_VERSION == "1" and m.SCHEMA_VERSION == "3" and r.REPAIR_SCHEMA_VERSION == "1"


def test_import_loads_no_tool_storage_controller_or_fixture_code():
    code = ("import sys, verilog_copilot.repair_models; "
            "print(sorted(k for k in sys.modules if k.startswith('verilog_copilot.')))")
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert loaded.strip() == "['verilog_copilot.models', 'verilog_copilot.repair_models']"


def test_module_imports_only_models_and_the_standard_library():
    tree = ast.parse(Path(r.__file__).read_text())
    project = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module
               and n.module.startswith("verilog_copilot")}
    assert project == {"verilog_copilot", "verilog_copilot.models"}
    assert not any(isinstance(n, ast.Name) and n.id in {"open", "eval", "exec"} for n in ast.walk(tree))


def test_model_label_pattern_matches_the_generation_config():
    from verilog_copilot import config
    assert r._MODEL_LABEL_RE.pattern == config._MODEL_LABEL_RE.pattern


# --- limits and configuration -----------------------------------------------------------


def test_default_limits_are_the_adopted_section_8_values():
    assert dataclasses.asdict(LIMITS) == {
        "max_repairs": 2, "max_provider_calls": 3, "transport_retries": 0, "trajectory_deadline_s": 180.0,
        "compile_timeout_s": 30.0, "simulation_timeout_s": 10.0, "max_feedback_entries": 20,
        "max_feedback_bytes": 4096, "max_stream_bytes": 1 << 20, "max_artifact_bytes": 32 << 20,
        "terminal_reserve_bytes": 256 << 10, "max_task_bytes": 64 << 10, "max_prompt_bytes": 64 << 10,
        "max_response_bytes": 1 << 20, "max_candidate_bytes": 1 << 20}
    assert r.check_repair_limits(LIMITS) == []


def test_limits_may_be_lowered_consistently():
    lowered = RepairLimits(max_repairs=1, max_provider_calls=2, trajectory_deadline_s=20.0, compile_timeout_s=5,
                           simulation_timeout_s=2.5, max_artifact_bytes=4 << 20, terminal_reserve_bytes=64 << 10)
    assert r.check_repair_limits(lowered) == []
    assert r.check_repair_limits(RepairLimits(max_repairs=0, max_provider_calls=1)) == []


@pytest.mark.parametrize("name", [f.name for f in dataclasses.fields(RepairLimits)])
def test_limits_cannot_be_raised(name):
    default = getattr(LIMITS, name)
    raised = default + 1 if isinstance(default, int) else default + 0.5
    assert any(name in p for p in r.check_repair_limits(dataclasses.replace(LIMITS, **{name: raised})))


@pytest.mark.parametrize("name,value", [
    ("max_repairs", True), ("max_repairs", 1.0), ("max_repairs", -1), ("max_feedback_bytes", "4096"),
    ("max_artifact_bytes", 0), ("trajectory_deadline_s", math.nan), ("trajectory_deadline_s", math.inf),
    ("compile_timeout_s", -math.inf), ("simulation_timeout_s", 0), ("simulation_timeout_s", True),
    ("terminal_reserve_bytes", None),
])
def test_limits_reject_non_finite_bool_and_out_of_range_values(name, value):
    assert any(name in p for p in r.check_repair_limits(dataclasses.replace(LIMITS, **{name: value})))


@pytest.mark.parametrize("changes,needle", [
    (dict(max_repairs=1), "max_provider_calls must equal"),
    (dict(max_provider_calls=2), "max_provider_calls must equal"),
    (dict(trajectory_deadline_s=20.0), "compile_timeout_s cannot exceed"),
    (dict(max_artifact_bytes=1 << 20, terminal_reserve_bytes=256 << 10, max_stream_bytes=1 << 20), None),
    (dict(max_artifact_bytes=256 << 10), "terminal_reserve_bytes must be smaller"),
    (dict(max_artifact_bytes=512 << 10), "max_stream_bytes cannot exceed"),
    (dict(max_response_bytes=1000, max_candidate_bytes=1001), "max_candidate_bytes cannot exceed"),
    (dict(max_prompt_bytes=4000), "max_feedback_bytes cannot exceed"),
])
def test_limit_relationships(changes, needle):
    problems = r.check_repair_limits(dataclasses.replace(LIMITS, **changes))
    assert (problems == []) if needle is None else any(needle in p for p in problems), problems


def test_transport_retries_stay_zero():
    assert r.check_repair_limits(dataclasses.replace(LIMITS, transport_retries=1))
    assert r.check_repair_limits("not limits") == ["expected RepairLimits, got str"]


def test_repair_config_validation():
    good = r.RepairConfig("adder4", "mock", "offline-mock", Path("runs/repair"), "failing-to-correct")
    assert r.check_repair_config(good) == []
    for provider in ("replay", "live"):
        assert any("provider must be one of" in p
                   for p in r.check_repair_config(dataclasses.replace(good, provider=provider))), provider
    cases = {
        "fixture_sequence_id": dataclasses.replace(good, fixture_sequence_id=None),
        "model_label": dataclasses.replace(good, model_label="bad label"),
        "output_dir": dataclasses.replace(good, output_dir=Path()),
        "settings contain": dataclasses.replace(good, settings=(("temperature", 0.0),)),
        "max_provider_calls must equal": dataclasses.replace(good, limits=RepairLimits(max_repairs=1)),
    }
    for needle, config in cases.items():
        assert any(needle in p for p in r.check_repair_config(config)), needle
    assert r.check_repair_config(dataclasses.replace(good, provider="live"))
    assert r.REPAIR_ALLOWED_PROVIDERS == {"mock": m.ProviderKind.OFFLINE_MOCK}


# --- repairability ----------------------------------------------------------------------


def test_repairability_table_decides_every_category_explicitly():
    every = {c.value for c in FailureCategory} | {c.value for c in GenerationCategory}
    assert set(r.REPAIRABLE_CATEGORIES) == every
    assert {k for k, v in r.REPAIRABLE_CATEGORIES.items() if v} == {"compile_error", "test_mismatch"}


@pytest.mark.parametrize("attempt,expected", [
    (verified(0, "compile_error", "A"), True),
    (verified(0, "test_mismatch", "A"), True),
    (verified(0, "none", "A"), False),
    (verified(0, "simulation_timeout", "A"), False),
    (verified(0, "execution_policy_blocked", "A", origin=CandidateOrigin.MODEL_GENERATED), False),
    (before_verify(0, "candidate_policy_violation"), False),
    (before_verify(0, "extraction_error"), False),
    (before_verify(0, "interface_mismatch"), False),
    (before_verify(0, "provenance_blocked"), False),
    (before_verify(0, "provider_error"), False),
    (before_verify(0, "response_truncated"), False),
])
def test_is_repairable_follows_the_failure_location(attempt, expected):
    assert r.is_repairable(attempt) is expected


def test_contradictory_verifier_evidence_is_not_repairable():
    compile_with_sim = verification("compile_error", "A")
    compile_with_sim = dataclasses.replace(compile_with_sim, simulation=StageResult(StageStatus.OK))
    assert not r.is_repairable(verified(0, "compile_error", "A", verification=compile_with_sim))
    zero_errors = verification("test_mismatch", "A", errors=0)
    assert not r.is_repairable(verified(0, "test_mismatch", "A", verification=zero_errors))
    no_counts = dataclasses.replace(verification("test_mismatch", "A"), checker=None)
    assert not r.is_repairable(verified(0, "test_mismatch", "A", verification=no_counts))
    # The attempt's own origin must be team-authored, not only the embedded M1 record's.
    no_attempt_origin = dataclasses.replace(verified(0, "test_mismatch", "A"), origin=None)
    assert not r.is_repairable(no_attempt_origin)


# --- sanitized feedback ----------------------------------------------------------------------


def test_valid_feedback_shapes():
    assert r.check_feedback(compile_feedback(3)) == []
    assert r.check_feedback(checker_feedback()) == []
    assert r.check_feedback(SanitizedFeedback("compile_error", (), False)) == []  # minimal category summary
    assert r.check_feedback(compile_feedback(1, "candidate.v:3: 'a/b' is not declared")) == []


@pytest.mark.parametrize("feedback,needle", [
    (compile_feedback(21), "limit is 20"),
    (compile_feedback(10, "x" * 500), "limit is 4096"),
    (compile_feedback(1, "bad \ud800 text"), "not encodable"),
    (compile_feedback(1, "error in /Users/student/Capstone/tests/fixtures/adder4/tb_adder4.v"), "absolute path"),
    (compile_feedback(1, "see C:\\work\\tb.v"), "absolute path"),
    (compile_feedback(1, "see ~/secret"), "absolute path"),
    (compile_feedback(1, "line one\nline two\x1b[31m"), "control characters"),
    (compile_feedback(1, "x" * 513), "exceeds 512"),
    (SanitizedFeedback("compile_error", (FeedbackEntry(FeedbackKind.COMPILER_DIAGNOSTIC, "err", "tb_adder4.v", 3),),
                       False), "diagnostics name only"),
    (SanitizedFeedback("compile_error", (FeedbackEntry(FeedbackKind.COMPILER_DIAGNOSTIC, "err", "candidate.v", 0),),
                       False), "positive integer"),
    (SanitizedFeedback("compile_error", (FeedbackEntry(FeedbackKind.COMPILER_DIAGNOSTIC, "err", "candidate.v",
                                                       True),), False), "positive integer"),
    (SanitizedFeedback("compile_error", (FeedbackEntry(FeedbackKind.CHECKER_SUMMARY, "", checks=4, errors=1),),
                       False), "carries only compiler_diagnostic"),
    (SanitizedFeedback("test_mismatch", compile_feedback(1).entries, False), "carries only checker_summary"),
    (checker_feedback(errors=0), "1 <= errors <= checks"),
    (checker_feedback(checks=4, errors=5), "1 <= errors <= checks"),
    (SanitizedFeedback("test_mismatch", checker_feedback().entries * 2, False), "at most one"),
    (SanitizedFeedback("simulation_timeout", (), False), "not repairable"),
    (compile_feedback(1, omitted_entries=3), "require truncated=True"),
    (compile_feedback(1, omitted_entries=-1), "non-negative"),
])
def test_feedback_rejections_are_reported_not_raised(feedback, needle):
    problems = r.check_feedback(feedback)
    assert any(needle in p for p in problems), problems


def test_feedback_byte_bound_counts_encoded_utf8():
    message = "\u00e9" * 200  # 400 UTF-8 bytes, 200 characters
    small = RepairLimits(max_feedback_bytes=2048)
    fb = compile_feedback(5, message)
    assert r.feedback_size_bytes(fb) > 2000 and any("limit is 2048" in p for p in r.check_feedback(fb, small))
    assert r.check_feedback(compile_feedback(20, "e"), RepairLimits(max_feedback_entries=19))


# --- repair request and provider operation ------------------------------------------------------


def test_valid_repair_request_and_provider_view_allowlist():
    request = repair_request()
    assert r.check_repair_request(request) == []
    assert set(request.provider_view()) == r.REPAIR_PROVIDER_VISIBLE_FIELDS
    private = {"bundle", "verification", "path", "dir", "replay", "sequence", "fixture", "log", "checker", "nonce"}
    names = {f.name for f in dataclasses.fields(RepairRequest)}
    assert not {n for n in names if any(word in n for word in private)}
    view = str(request.provider_view())
    assert RUN not in view and "cand-0" not in view


def test_repair_fingerprint_covers_content_not_ids_or_time():
    base = repair_request()
    same = repair_request(request_id="req-other", created_at="2030-01-01T00:00:00+00:00")
    assert base.fingerprint == same.fingerprint
    assert repair_request(previous="B").fingerprint != base.fingerprint
    assert repair_request(feedback=checker_feedback(errors=13)).fingerprint != base.fingerprint
    assert repair_request(2, parent="cand-1").fingerprint != base.fingerprint


@pytest.mark.parametrize("overrides,needle", [
    (dict(previous_candidate_sha256=SHA["B"]), "previous_candidate_sha256"),
    (dict(previous_candidate_text=""), "non-empty"),
    (dict(task_sha256="0" * 64), "task_sha256"),
    (dict(prompt_sha256="0" * 64), "prompt_sha256"),
    (dict(feedback_sha256="0" * 64), "feedback_sha256"),
    (dict(fingerprint="0" * 64), "fingerprint does not match"),
    (dict(attempt_index=0), "attempt_index"),
    (dict(attempt_index=3), "attempt_index"),
    (dict(attempt_index=True), "attempt_index"),
    (dict(parent_candidate_id="../escape"), "parent_candidate_id"),
    (dict(model_label="has space"), "model_label"),
    (dict(max_response_bytes=(1 << 20) + 1), "max_response_bytes"),
    (dict(repair_schema_version="2"), "repair_schema_version"),
    (dict(prompt_text="bad \ud800"), "not canonically serializable"),
    (dict(feedback=SanitizedFeedback("compile_error", (), False, omitted_entries=1)), "feedback:"),
])
def test_repair_request_tampering_is_rejected(overrides, needle):
    problems = r.check_repair_request(repair_request(**overrides))
    assert any(needle in p for p in problems), problems


def test_prompt_budget_problems():
    request = repair_request()
    assert r.prompt_budget_problems(request) == []
    tight = RepairLimits(max_prompt_bytes=len(request.prompt_text.encode()) - 1, max_feedback_bytes=1024)
    assert any("prompt_text" in p for p in r.prompt_budget_problems(request, tight))
    small_candidate = RepairLimits(max_candidate_bytes=10, max_response_bytes=10)
    assert any("previous_candidate_text" in p for p in r.prompt_budget_problems(request, small_candidate))


def test_repair_response_is_an_m2_response_bound_to_the_request():
    request = repair_request()
    from verilog_copilot.providers.base import error_response
    caps = m.ProviderCapabilities("repair-mock", "1", m.ProviderKind.OFFLINE_MOCK, (), 1 << 20,
                                  m.ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY)
    response = error_response(initial_request(), caps, m.ProviderError(m.ProviderErrorCode.SERVICE_UNAVAILABLE, "x"),
                              response_id="rsp-1", latency_s=0.0, created_at="t")
    assert any("does not answer" in p for p in r.check_repair_response_link(request, response))
    response = dataclasses.replace(response, request_id=request.request_id)
    assert r.check_repair_response_link(request, response) == []
    assert any("model label" in p for p in r.check_repair_response_link(
        request, dataclasses.replace(response, model_label="other")))


def test_repair_provider_protocol_is_separate_from_the_m2_provider():
    from verilog_copilot.providers.mock import MockProvider

    class Scripted:
        capabilities = None

        def generate(self, request): ...

        def generate_repair(self, request): ...

    assert isinstance(Scripted(), r.RepairProvider)
    assert not isinstance(MockProvider("raw-correct"), r.RepairProvider)


# --- candidates -------------------------------------------------------------------------------------


def test_repair_candidates_reuse_m2_provenance_rules():
    assert r.check_repair_candidate(candidate(0, "A")) == []
    assert r.check_repair_candidate(candidate(1, "B", parent="cand-0")) == []
    cases = {
        "initial candidate has no parent": candidate(0, "A", parent="cand-x"),
        "needs its parent": candidate(1, "B"),
        "its own parent": candidate(1, "B", parent="cand-1"),
        "attempt_index": candidate(3, "B", parent="cand-2"),
        "reviewed-fixture evidence": candidate(0, "A", provenance=Provenance(
            ProvenanceSource.MOCK_CASE, "repair-mock", "case-A", None, None, "no evidence")),
        "always model_generated": candidate(0, "A", provenance=Provenance(
            ProvenanceSource.LIVE_RESPONSE, "live", None, None, None, "live")),
        "repair_schema_version": candidate(0, "A", repair_schema_version="0"),
    }
    for needle, record in cases.items():
        assert any(needle in p for p in r.check_repair_candidate(record)), needle


# --- attempts, results and stop policy -----------------------------------------------------------------


VALID_TRAJECTORIES = {
    "pass at attempt 0": ((verified(0, "none", "A"),), Stop.PASSED, (1, 0, 0), Verdict.PASS),
    "test_mismatch then pass": ((verified(0, "test_mismatch", "A"), verified(1, "none", "B", parent="cand-0")),
                                Stop.PASSED, (2, 1, 0), Verdict.PASS),
    "compile_error then pass": ((verified(0, "compile_error", "A"), verified(1, "none", "B", parent="cand-0")),
                                Stop.PASSED, (2, 1, 0), Verdict.PASS),
    "exhausted": ((verified(0, "test_mismatch", "A"), verified(1, "compile_error", "B", parent="cand-0"),
                   verified(2, "test_mismatch", "C", parent="cand-1")),
                  Stop.REPAIR_BUDGET_EXHAUSTED, (3, 2, 0), Verdict.FAIL),
    "repeated candidate": ((verified(0, "test_mismatch", "A"),
                            halted(1, Stop.REPEATED_CANDIDATE, parent="cand-0", key="A", repeat_of="cand-0")),
                           Stop.REPEATED_CANDIDATE, (2, 1, 0), Verdict.FAIL),
    "cycle back to the first candidate": (
        (verified(0, "test_mismatch", "A"), verified(1, "compile_error", "B", parent="cand-0"),
         halted(2, Stop.REPEATED_CANDIDATE, parent="cand-1", key="A", repeat_of="cand-0")),
        Stop.REPEATED_CANDIDATE, (3, 2, 0), Verdict.FAIL),
    "prompt budget": ((verified(0, "compile_error", "A"), not_invoked(1, parent="cand-0")),
                      Stop.PROMPT_BUDGET_EXCEEDED, (1, 0, 1), Verdict.FAIL),
    "deadline between attempts": ((verified(0, "test_mismatch", "A"),), Stop.DEADLINE_EXCEEDED, (1, 0, 0),
                                  Verdict.FAIL),
    "artifact budget between attempts": ((verified(0, "test_mismatch", "A"),), Stop.ARTIFACT_BUDGET_EXHAUSTED,
                                         (1, 0, 0), Verdict.FAIL),
    "deadline during the initial attempt": ((halted(0, Stop.DEADLINE_EXCEEDED, parent=None, key="A",
                                                    through=GenerationStage.ADMISSION),),
                                            Stop.DEADLINE_EXCEEDED, (1, 0, 0), Verdict.UNKNOWN),
    "provider failure on repair": ((verified(0, "test_mismatch", "A"),
                                    before_verify(1, "provider_error", parent="cand-0")),
                                   Stop.PROVIDER_FAILURE, (2, 1, 0), Verdict.UNKNOWN),
    "non-repairable initial outcome": ((before_verify(0, "candidate_policy_violation"),),
                                       Stop.NON_REPAIRABLE_OUTCOME, (1, 0, 0), Verdict.FAIL),
    "timeout is not repaired": ((verified(0, "simulation_timeout", "A"),), Stop.NON_REPAIRABLE_OUTCOME, (1, 0, 0),
                                Verdict.UNKNOWN),
    "blocked model output is not repaired": (
        (verified(0, "execution_policy_blocked", "A", origin=CandidateOrigin.MODEL_GENERATED),),
        Stop.NON_REPAIRABLE_OUTCOME, (1, 0, 0), Verdict.UNKNOWN),
}


@pytest.mark.parametrize("name", VALID_TRAJECTORIES)
def test_valid_trajectories(name):
    attempts, stop, counters, verdict = VALID_TRAJECTORIES[name]
    record = result(attempts, stop)
    assert r.check_repair_result(record) == []
    assert (record.provider_calls, record.repairs_invoked, record.prepared_not_invoked) == counters
    assert record.final_verdict is verdict
    assert (record.final_verdict is Verdict.PASS) == (stop is Stop.PASSED)


def test_final_outcome_reports_the_last_completed_attempt():
    attempts, stop, *_ = VALID_TRAJECTORIES["repeated candidate"]
    assert r.final_outcome(attempts) == (Verdict.FAIL, "test_mismatch", "cand-0")
    attempts, *_ = VALID_TRAJECTORIES["deadline during the initial attempt"]
    assert r.final_outcome(attempts) == (Verdict.UNKNOWN, None, None)


def _ok():
    return (verified(0, "test_mismatch", "A"), verified(1, "none", "B", parent="cand-0"))


CONTRADICTIONS = {
    "stop reason must be 'passed'": result(_ok(), Stop.REPAIR_BUDGET_EXHAUSTED),
    "contradicts how the last attempt ended": result((verified(0, "test_mismatch", "A"),),
                                                     Stop.REPAIR_BUDGET_EXHAUSTED),
    "stop reason must be 'repair_budget_exhausted'": result(
        VALID_TRAJECTORIES["exhausted"][0], Stop.DEADLINE_EXCEEDED),
    "follows a non-repairable attempt": result(
        (verified(0, "none", "A"), verified(1, "none", "B", parent="cand-0")), Stop.PASSED),
    "follows a non-repairable attempt ": result(
        (verified(0, "simulation_timeout", "A"), verified(1, "none", "B", parent="cand-0")), Stop.PASSED),
    "without gaps": result((verified(0, "test_mismatch", "A"), verified(2, "none", "B", parent="cand-0")),
                           Stop.PASSED),
    "does not name attempt 0's candidate": result(
        (verified(0, "test_mismatch", "A"), verified(1, "none", "B", parent="cand-x")), Stop.PASSED),
    "fresh candidate_id": result((verified(0, "test_mismatch", "A"),
                                  dataclasses.replace(verified(1, "none", "B", parent="cand-0"),
                                                      candidate_id="cand-0")), Stop.PASSED),
    "fresh request_id": result((verified(0, "test_mismatch", "A"),
                                dataclasses.replace(verified(1, "none", "B", parent="cand-0"), request_id="req-0")),
                               Stop.PASSED),
    "completed instead of halting": result(
        (verified(0, "test_mismatch", "A"), verified(1, "test_mismatch", "A", parent="cand-0")), Stop.DEADLINE_EXCEEDED),
    "first earlier candidate": result(
        (verified(0, "test_mismatch", "A"), verified(1, "compile_error", "B", parent="cand-0"),
         halted(2, Stop.REPEATED_CANDIDATE, parent="cand-1", key="A", repeat_of="cand-1")), Stop.REPEATED_CANDIDATE),
    "provider_calls must count": result(_ok(), Stop.PASSED, provider_calls=3),
    "repairs_invoked must count": result(_ok(), Stop.PASSED, repairs_invoked=0),
    "prepared_not_invoked must count": result(VALID_TRAJECTORIES["prompt budget"][0], Stop.PROMPT_BUDGET_EXCEEDED,
                                              prepared_not_invoked=0),
    "transport_retries is fixed": result(_ok(), Stop.PASSED, transport_retries=1),
    "exceed the 2 permitted": result(VALID_TRAJECTORIES["exhausted"][0], Stop.REPAIR_BUDGET_EXHAUSTED,
                                     limits=RepairLimits(max_repairs=1, max_provider_calls=2)),
    "final verdict, category and candidate": result(_ok(), Stop.PASSED, final_candidate_id="cand-0"),
    "pass exactly when": result((verified(0, "test_mismatch", "A"),), Stop.DEADLINE_EXCEEDED,
                                final_verdict=Verdict.PASS),
    "initial request is always invoked": result(
        (dataclasses.replace(not_invoked(0, parent="x"), parent_candidate_id=None, feedback_sha256=None),),
        Stop.PROMPT_BUDGET_EXCEEDED),
    "only the last attempt may be halted": result(
        (verified(0, "test_mismatch", "A"), not_invoked(1, parent="cand-0"),
         verified(2, "none", "B", parent="cand-1")), Stop.PASSED),
    "halted attempt has no terminal outcome": result(
        (verified(0, "test_mismatch", "A"),
         dataclasses.replace(halted(1, Stop.DEADLINE_EXCEEDED, parent="cand-0", key="B"), verdict=Verdict.FAIL)),
        Stop.DEADLINE_EXCEEDED),
    "contradicts how the last attempt ended ": result(VALID_TRAJECTORIES["prompt budget"][0],
                                                      Stop.REPEATED_CANDIDATE),
    "M1 record is for a different task": result(
        (verified(0, "none", "A", verification=verification("none", "A", task_id="other")),), Stop.PASSED),
    "generation_only is not an attempt outcome": result(
        (dataclasses.replace(before_verify(0, "generation_only", candidate_key="A")),), Stop.NON_REPAIRABLE_OUTCOME),
    "different origin than the attempt's": result(
        (verified(0, "none", "A", verification=verification("none", "A", origin=None)),), Stop.PASSED),
    "verified different bytes": result(
        (verified(0, "none", "A", verification=verification("none", "B")),), Stop.PASSED),
    "an origin is recorded exactly when": result(
        (dataclasses.replace(before_verify(0, "interface_mismatch"), origin=CandidateOrigin.TEAM_AUTHORED),),
        Stop.NON_REPAIRABLE_OUTCOME),
    "a repeated-candidate halt names": result(
        (verified(0, "test_mismatch", "A"), halted(1, Stop.REPEATED_CANDIDATE, parent="cand-0", key="A")),
        Stop.REPEATED_CANDIDATE),
    "never verification": result(
        (verified(0, "test_mismatch", "A"),
         dataclasses.replace(halted(1, Stop.DEADLINE_EXCEEDED, parent="cand-0", key="B"),
                             stages=stages(GenerationStage.VERIFICATION, StageStatus.OK, None))),
        Stop.DEADLINE_EXCEEDED),
}


@pytest.mark.parametrize("needle", CONTRADICTIONS)
def test_contradictory_results_are_refused(needle):
    problems = r.check_repair_result(CONTRADICTIONS[needle])
    assert any(needle.strip() in p for p in problems), problems


def test_result_validator_reports_malformed_records_without_raising():
    assert r.check_repair_result("x") == ["expected RepairResult, got str"]
    assert r.check_repair_result(result((), Stop.PASSED))
    bad_limits = result(_ok(), Stop.PASSED, limits=RepairLimits(max_repairs=5))
    assert any(p.startswith("limits:") for p in r.check_repair_result(bad_limits))
    assert r.check_repair_result(result(_ok(), Stop.PASSED, duration_s=math.nan))


@pytest.mark.parametrize("attempt,kwargs,expected", [
    (verified(0, "none", "A"), {}, Stop.PASSED),
    (before_verify(1, "provider_error", parent="cand-0"), {}, Stop.PROVIDER_FAILURE),
    (before_verify(0, "candidate_policy_violation"), {}, Stop.NON_REPAIRABLE_OUTCOME),
    (verified(0, "simulation_timeout", "A"), {}, Stop.NON_REPAIRABLE_OUTCOME),
    (verified(2, "test_mismatch", "C", parent="cand-1"), {}, Stop.REPAIR_BUDGET_EXHAUSTED),
    (verified(0, "test_mismatch", "A"), {"elapsed_s": 180.0}, Stop.DEADLINE_EXCEEDED),
    (verified(0, "test_mismatch", "A"), {"elapsed_s": math.nan}, Stop.DEADLINE_EXCEEDED),
    (verified(0, "test_mismatch", "A"), {"artifact_bytes_used": (32 << 20) - (256 << 10)}, Stop.ARTIFACT_BUDGET_EXHAUSTED),
    (verified(0, "compile_error", "A"), {}, None),
])
def test_decide_after_attempt(attempt, kwargs, expected):
    args = dict(limits=LIMITS, elapsed_s=1.0, artifact_bytes_used=0, next_stage_reserve_bytes=4 << 20)
    args.update(kwargs)
    assert r.decide_after_attempt(attempt, **args) is expected


def test_policy_decisions_agree_with_the_result_validator():
    """Each terminal decision made after an attempt yields a valid result."""
    for attempts, *_ in VALID_TRAJECTORIES.values():
        last = attempts[-1]
        if last.outcome is not AttemptOutcome.COMPLETED:
            continue
        decision = r.decide_after_attempt(last, limits=LIMITS, elapsed_s=500.0, artifact_bytes_used=0,
                                          next_stage_reserve_bytes=0)
        assert decision is not None and r.check_repair_result(result(attempts, decision)) == []
    with pytest.raises(ValueError):
        r.decide_after_attempt(not_invoked(1, parent="cand-0"), limits=LIMITS, elapsed_s=0,
                               artifact_bytes_used=0, next_stage_reserve_bytes=0)


def test_budget_helpers():
    usable = LIMITS.max_artifact_bytes - LIMITS.terminal_reserve_bytes
    assert r.artifact_budget_allows(usable - 10, 10, LIMITS)
    assert not r.artifact_budget_allows(usable - 10, 11, LIMITS)
    assert not r.artifact_budget_allows(True, 1, LIMITS) and not r.artifact_budget_allows(-1, 1, LIMITS)
    assert r.stage_timeout_s(30.0, 12.5) == 12.5 and r.stage_timeout_s(10.0, 100.0) == 10.0
    assert r.stage_timeout_s(30.0, 0.0) is None and r.stage_timeout_s(30.0, math.nan) is None
    attempts = VALID_TRAJECTORIES["exhausted"][0]
    assert r.first_repeat(SHA["B"], attempts) == "cand-1" and r.first_repeat(SHA["D"], attempts) is None


# --- lineage ---------------------------------------------------------------------------------------


def test_valid_lineage():
    first, requests, candidates, record = fail_then_pass()
    assert r.check_repair_result(record) == []
    assert r.check_repair_lineage(first, requests, candidates, record) == []


@pytest.mark.parametrize("change,needle", [
    (lambda f, q, c, res: (f, q, (c[0], dataclasses.replace(c[1], run_id="run-other")), res),
     "different run"),
    (lambda f, q, c, res: (f, q, (c[0], dataclasses.replace(c[1], parent_candidate_id="cand-x")), res),
     "candidate record and attempt summary disagree"),
    (lambda f, q, c, res: (f, (repair_request(1, previous="B", fingerprint=res.attempts[1].request_fingerprint),),
                           c, res), "does not repair attempt 0"),
    (lambda f, q, c, res: (f, (dataclasses.replace(q[0], model_label="other-model"),), c, res),
     "model label and settings"),
    (lambda f, q, c, res: (f, (), c, res), "exactly one repair request"),
    (lambda f, q, c, res: (dataclasses.replace(f, fingerprint="0" * 64), q, c, res), "initial M2 request"),
    (lambda f, q, c, res: (dataclasses.replace(f, run_id="run-other"), q, c, res), "initial request belongs"),
    (lambda f, q, c, res: (f, (repair_request(feedback=compile_feedback(1)),), c, res), "feedback category differs"),
    (lambda f, q, c, res: (f, (repair_request(feedback=checker_feedback(errors=3)),), c, res),
     "checker counts differ"),
    (lambda f, q, c, res: (f, q, c[:1], res), "candidate record and attempt summary disagree"),
])
def test_lineage_contradictions_are_refused(change, needle):
    problems = r.check_repair_lineage(*change(*fail_then_pass()))
    assert any(needle in p for p in problems), problems


# --- storage-facing layout ---------------------------------------------------------------------------


def test_storage_facing_layout_names():
    assert r.repair_attempt_dir("adder4", SMP, 1) == f"tasks/adder4/samples/{SMP}/attempts/001"
    assert m.is_safe_relative_ref(r.repair_attempt_dir("adder4", SMP, 2))
    for bad in (("adder4", "../x", 1), ("adder4", SMP, 3), ("adder4", SMP, True)):
        with pytest.raises(ValueError):
            r.repair_attempt_dir(*bad)
    assert r.REPAIR_ATTEMPT_FILES == {"request": "request.json", "feedback": "feedback.json",
                                      "response": "response.json", "candidate_record": "candidate.json",
                                      "candidate": "candidate.v"}
    assert (r.REPAIR_TRAJECTORY_FILE, r.REPAIR_VERIFICATION_DIR) == ("trajectory.json", "verification")
    assert set(r.__all__) <= set(dir(r))


# --- records as M2 writes them, and the trajectory record --------------------------------------------------


@pytest.mark.parametrize("category,extraction", [
    ("extraction_error", ExtractionStatus.MULTIPLE_BLOCKS),
    ("candidate_too_large", ExtractionStatus.TOO_LARGE),
])
def test_failed_extraction_passes_every_validator_together(category, extraction):
    """M2 keeps a candidate record without bytes when extraction fails. The candidate,
    attempt, result and lineage validators must all accept that same record."""
    attempt = dataclasses.replace(before_verify(0, category), request_fingerprint=initial_request().fingerprint)
    assert attempt.candidate_id == "cand-0" and attempt.candidate_sha256 is None
    record = candidate(0, "A", origin=None, candidate_ref=None, candidate_sha256=None, candidate_size=None,
                       extraction=extraction, interface=InterfaceStatus.NOT_RUN, admission=StageStatus.NOT_RUN)
    assert r.check_repair_candidate(record) == []
    assert r.check_repair_attempt(attempt) == []
    res = result((attempt,), Stop.NON_REPAIRABLE_OUTCOME)
    assert r.check_repair_result(res) == []
    assert r.check_repair_lineage(initial_request(), (), (record,), res) == []
    assert r.check_repair_attempt(dataclasses.replace(attempt, candidate_sha256=SHA["A"]))
    passed = verified(0, "none", "A")
    assert any("exactly when extraction succeeded" in p
               for p in r.check_repair_attempt(dataclasses.replace(passed, candidate_sha256=None)))


def trajectory(record: RepairResult, sealed: bool = True) -> r.RepairTrajectory:
    entries = tuple(r.TrajectoryEntry(a.attempt_index, r.repair_attempt_dir("adder4", SMP, a.attempt_index),
                                      a.request_id, a.response_id, a.candidate_id, a.parent_candidate_id)
                    for a in record.attempts)
    return r.RepairTrajectory(RUN, "adder4", SMP, TRJ, entries, sealed)


def test_trajectory_record_binds_to_the_result():
    record = fail_then_pass()[3]
    assert r.check_repair_trajectory(trajectory(record), record) == []
    assert r.check_repair_trajectory(trajectory(record, sealed=False)) == []
    cases = {
        "requires a sealed trajectory": (trajectory(record, sealed=False), record),
        "must stay unsealed": (trajectory(record), None),
        "layout path": (dataclasses.replace(trajectory(record), entries=(
            dataclasses.replace(trajectory(record).entries[0], attempt_dir="tasks/adder4/samples/x/attempts/000"),
            trajectory(record).entries[1])), record),
        "previous attempt's candidate": (dataclasses.replace(trajectory(record), entries=(
            trajectory(record).entries[0],
            dataclasses.replace(trajectory(record).entries[1], parent_candidate_id="cand-x"))), record),
        "without gaps": (dataclasses.replace(trajectory(record), entries=trajectory(record).entries[1:]), record),
        "disagree": (dataclasses.replace(trajectory(record), entries=trajectory(record).entries[:1]), record),
        "different runs": (dataclasses.replace(trajectory(record), run_id="run-other"), record),
    }
    for needle, (traj, res) in cases.items():
        assert any(needle in p for p in r.check_repair_trajectory(traj, res)), needle


# --- review M3A-R1 regressions: joint validation (I1) and field shapes (I2) ----------------------------------


def check_all(first, requests, candidates, res):
    """Every applicable validator, run together on the same records."""
    problems = m.check_request(first)
    for request in requests:
        problems += r.check_repair_request(request) + r.prompt_budget_problems(request)
    for record in candidates:
        problems += r.check_repair_candidate(record)
    return problems + r.check_repair_result(res) + r.check_repair_lineage(first, requests, candidates, res)


def test_joint_controls_validate():
    assert check_all(*fail_then_pass()) == []


@pytest.mark.parametrize("changes,needle", [
    (dict(interface=InterfaceStatus.MISMATCH), "candidate interface state disagrees"),
    (dict(interface=InterfaceStatus.NOT_RUN), "candidate interface state disagrees"),
    (dict(admission=StageStatus.FAILED), "candidate admission state disagrees"),
    (dict(admission=StageStatus.NOT_RUN), "candidate admission state disagrees"),
    (dict(candidate_ref=f"tasks/adder4/samples/{SMP}/attempts/000/candidate.v"), "candidate_ref must be this attempt"),
    (dict(candidate_ref=f"tasks/adder4/samples/{SMP}/attempts/001/other.v"), "candidate_ref must be this attempt"),
])
def test_m3a_r1_i1_contradictory_candidate_states_and_paths_are_refused(changes, needle):
    first, requests, candidates, res = fail_then_pass()
    changed = (candidates[0], dataclasses.replace(candidates[1], **changes))
    problems = check_all(first, requests, changed, res)
    assert any(needle in p for p in problems), problems


def test_m3a_r1_i1_verification_ref_is_bound_to_its_attempt():
    first, requests, candidates, res = fail_then_pass()
    wrong = dataclasses.replace(res.attempts[1],
                                verification_ref=f"tasks/adder4/samples/{SMP}/attempts/000/verification/verification.json")
    problems = check_all(first, requests, candidates, dataclasses.replace(res, attempts=(res.attempts[0], wrong)))
    assert any("verification_ref must be this attempt's layout path" in p for p in problems), problems


def _single(attempt, record, stop):
    attempt = dataclasses.replace(attempt, request_fingerprint=initial_request().fingerprint)
    return initial_request(), (), (record,), result((attempt,), stop)


@pytest.mark.parametrize("category,candidate_changes", [
    ("interface_mismatch", dict(interface=InterfaceStatus.MISMATCH, admission=StageStatus.NOT_RUN, origin=None)),
    ("unsupported_interface", dict(interface=InterfaceStatus.UNSUPPORTED, admission=StageStatus.NOT_RUN, origin=None)),
    ("candidate_policy_violation", dict(admission=StageStatus.FAILED, origin=None)),
    ("provenance_blocked", dict(origin=None)),
])
def test_m3a_r1_i1_terminal_rejections_validate_jointly(category, candidate_changes):
    attempt = before_verify(0, category, candidate_key="A")
    record = candidate(0, "A", **candidate_changes)
    if candidate_changes.get("origin", "keep") is None:
        record = dataclasses.replace(record, provenance=dataclasses.replace(record.provenance, reviewed_fixture=None))
    assert check_all(*_single(attempt, record, Stop.NON_REPAIRABLE_OUTCOME)) == []
    # The same candidate with an interface state from a different outcome is refused.
    contradiction = dataclasses.replace(record, interface=InterfaceStatus.OK if category.endswith("interface")
                                        or category == "interface_mismatch" else InterfaceStatus.MISMATCH)
    assert check_all(*_single(attempt, contradiction, Stop.NON_REPAIRABLE_OUTCOME))


@pytest.mark.parametrize("through,states", [
    (GenerationStage.EXTRACTION, dict(interface=InterfaceStatus.NOT_RUN, admission=StageStatus.NOT_RUN, origin=None)),
    (GenerationStage.ADMISSION, dict(origin=None)),
])
def test_m3a_r1_i1_halted_prefixes_validate_jointly(through, states):
    first, requests, candidates, res = fail_then_pass()
    stop_at = halted(1, Stop.DEADLINE_EXCEEDED, parent="cand-0", key="B", through=through)
    stop_at = dataclasses.replace(stop_at, request_fingerprint=requests[0].fingerprint,
                                  feedback_sha256=requests[0].feedback_sha256)
    record = candidate(1, "B", parent="cand-0", **states)
    record = dataclasses.replace(record, provenance=dataclasses.replace(record.provenance, reviewed_fixture=None))
    halted_result = result((res.attempts[0], stop_at), Stop.DEADLINE_EXCEEDED)
    assert check_all(first, requests, (candidates[0], record), halted_result) == []
    assert check_all(first, requests, (candidates[0], dataclasses.replace(record, interface=InterfaceStatus.MISMATCH)),
                     halted_result)


def _cfg():
    return r.RepairConfig("adder4", "mock", "offline-mock", Path("run"), "case-1")


SHAPE_CASES = {
    "config provider list": lambda: r.check_repair_config(dataclasses.replace(_cfg(), provider=[])),
    "config provider None": lambda: r.check_repair_config(dataclasses.replace(_cfg(), provider=None)),
    "config limits None": lambda: r.check_repair_config(dataclasses.replace(_cfg(), limits=None)),
    "request prompt None": lambda: r.check_repair_request(repair_request(prompt_text=None)),
    "request previous None": lambda: r.check_repair_request(repair_request(previous_candidate_text=None)),
    "request settings None": lambda: r.check_repair_request(repair_request(settings=None)),
    "request settings list": lambda: r.check_repair_request(repair_request(settings=[("a", 1)])),
    "request duplicate settings": lambda: r.check_repair_request(repair_request(settings=(("a", 1), ("a", 2)))),
    "request prompt_version None": lambda: r.check_repair_request(repair_request(prompt_version=None)),
    "request fingerprint list": lambda: r.check_repair_request(repair_request(fingerprint=[])),
    "request task None": lambda: r.check_repair_request(repair_request(task=None)),
    "request feedback None": lambda: r.check_repair_request(dataclasses.replace(repair_request(), feedback=None)),
    "feedback category list": lambda: r.check_feedback(dataclasses.replace(checker_feedback(), category=[])),
    "feedback entries list": lambda: r.check_feedback(dataclasses.replace(checker_feedback(), entries=[])),
    "feedback entry None": lambda: r.check_feedback(dataclasses.replace(checker_feedback(), entries=(None,))),
    "result attempt None": lambda: r.check_repair_result(dataclasses.replace(fail_then_pass()[3], attempts=(None,))),
    "result stop text": lambda: r.check_repair_result(dataclasses.replace(fail_then_pass()[3], stop_reason="passed!")),
    "result artifacts None": lambda: r.check_repair_result(dataclasses.replace(fail_then_pass()[3], artifacts=None)),
    "attempt stage None": lambda: r.check_repair_attempt(dataclasses.replace(
        verified(0, "none", "A"), stages=(None,) * len(m.GENERATION_STAGE_ORDER))),
    "attempt category list": lambda: r.check_repair_attempt(dataclasses.replace(verified(0, "none", "A"), category=[])),
    "attempt verdict text": lambda: r.check_repair_attempt(dataclasses.replace(verified(0, "none", "A"), verdict="pass")),
    "candidate interface text": lambda: r.check_repair_candidate(candidate(0, "A", interface="ok")),
    "candidate provenance None": lambda: r.check_repair_candidate(candidate(0, "A", provenance=None)),
    "huge integer time": lambda: r.check_repair_limits(dataclasses.replace(LIMITS, trajectory_deadline_s=10 ** 1000)),
    "huge integer size": lambda: r.check_repair_limits(dataclasses.replace(LIMITS, max_stream_bytes=10 ** 1000)),
    "lineage requests list": lambda: r.check_repair_lineage(fail_then_pass()[0], [], fail_then_pass()[2],
                                                            fail_then_pass()[3]),
    "trajectory entry None": lambda: r.check_repair_trajectory(dataclasses.replace(
        trajectory(fail_then_pass()[3]), entries=(None,))),
    "prompt budget None text": lambda: r.prompt_budget_problems(repair_request(prompt_text=None)),
}


@pytest.mark.parametrize("case", SHAPE_CASES)
def test_m3a_r1_i2_malformed_fields_are_reported_not_raised(case):
    problems = SHAPE_CASES[case]()
    assert isinstance(problems, list) and problems


@pytest.mark.parametrize("name", ["provider_calls", "repairs_invoked", "prepared_not_invoked", "transport_retries"])
def test_m3a_r1_i2_boolean_and_negative_counters_are_refused(name):
    base = result((verified(0, "none", "A"),), Stop.PASSED)
    assert r.check_repair_result(base) == []
    for value in (bool(getattr(base, name)), -1, 1.0):
        problems = r.check_repair_result(dataclasses.replace(base, **{name: value}))
        assert any(f"{name} must be a non-negative integer" in p for p in problems), (name, value)


def test_m3a_r1_i2_boolean_counters_together_are_refused():
    base = result((verified(0, "none", "A"),), Stop.PASSED)
    invalid = dataclasses.replace(base, provider_calls=True, repairs_invoked=False, prepared_not_invoked=False,
                                  transport_retries=False)
    assert r.check_repair_result(invalid)


def test_m3a_r1_i2_valid_settings_shapes_still_pass():
    settings = (("a", 1), ("b", "x"))
    request = repair_request(settings=settings)
    request = dataclasses.replace(request, fingerprint=r.repair_request_fingerprint(
        TASK, attempt_index=1, previous_candidate_sha256=request.previous_candidate_sha256, feedback=request.feedback,
        prompt_version=request.prompt_version, prompt_text=request.prompt_text, model_label=request.model_label,
        max_response_bytes=request.max_response_bytes, settings=settings))
    assert r.check_repair_request(request) == []
    assert request.provider_view()["settings"] == {"a": 1, "b": "x"}
    assert r.check_repair_limits(dataclasses.replace(LIMITS, trajectory_deadline_s=180)) == []


def refingerprinted(**overrides) -> RepairRequest:
    """A request whose fingerprint is recomputed after the change, so only the
    field-shape rule can reject it (review M3A-R1-I2)."""
    request = dataclasses.replace(repair_request(), **overrides)
    return dataclasses.replace(request, fingerprint=r.repair_request_fingerprint(
        request.task, attempt_index=request.attempt_index, previous_candidate_sha256=request.previous_candidate_sha256,
        feedback=request.feedback, prompt_version=request.prompt_version, prompt_text=request.prompt_text,
        model_label=request.model_label, max_response_bytes=request.max_response_bytes, settings=request.settings))


@pytest.mark.parametrize("overrides,needle", [
    (dict(settings=[("a", 1)]), "settings must be a tuple"),
    (dict(settings=(("a", 1), ("a", 2))), "duplicate names"),
    (dict(settings=((1, "x"),)), "string names"),
    (dict(prompt_version=None), "prompt_version must be a safe identifier"),
    (dict(prompt_version=["v1"]), "prompt_version must be a safe identifier"),
])
def test_m3a_r1_i2_refingerprinted_shape_errors_are_still_refused(overrides, needle):
    problems = r.check_repair_request(refingerprinted(**overrides))
    assert any(needle in p for p in problems), problems
