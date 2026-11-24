"""M3-E1 bounded repair controller.

Evidence types are labeled per test:
* REAL: the scripted reviewed provider, the closed registry and real Icarus
  (skipped when the tools are missing).
* OFFLINE: the real controller, provider, registry trust and storage with a
  synthetic verifier shaped like M1's record for the registry's reviewed outcome.
* DOUBLE: an explicit test double for a case the reviewed fixtures cannot
  produce (default-limit exhaustion, provenance denial, provider faults, clock
  control). Doubles are injected through ``run_repair``'s parameters; the
  production defaults are unchanged.
"""

from __future__ import annotations

import dataclasses
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

import test_repair_storage as storage_tests
from verilog_copilot import models as m
from verilog_copilot import repair_controller as rc
from verilog_copilot import repair_models as r
from verilog_copilot import repair_storage as rs
from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.benchmarks import local_fixtures, local_tasks
from verilog_copilot.benchmarks import repair_sequences as seqs
from verilog_copilot.config import ConfigError
from verilog_copilot.feedback import FeedbackBudgetError
from verilog_copilot.providers.repair_mock import RepairMockProvider
from verilog_copilot.repair_models import RepairStopReason as Stop
from verilog_copilot.tools.icarus import find_tools

TASK = local_tasks.get_task_spec("adder4")
BUNDLE = local_fixtures.get_bundle("adder4")
needs_icarus = pytest.mark.skipif(not (shutil.which("iverilog") and shutil.which("vvp")),
                                  reason="iverilog and/or vvp not found on PATH")


def context(tools=None):
    return rc.RepairContext(BUNDLE, tools or find_tools())


def config(tmp_path, sid, **limit_changes):
    limits = dataclasses.replace(seqs.SEQUENCES[sid].limits, **limit_changes)
    return r.RepairConfig("adder4", "mock", "offline-mock", tmp_path / "run", sid, limits=limits)


class Verifier:
    """OFFLINE verifier: M1-shaped record for the reviewed outcome of the exact
    candidate bytes (looked up by pinned candidate hash). Counts calls."""

    def __init__(self, outcome_for=None):
        self.calls = []
        self.outcome_for = outcome_for

    def __call__(self, candidate, bundle, limits, directory, tools, *, origin):
        self.calls.append((candidate, origin))
        sha = hashlib.sha256(Path(candidate).read_bytes()).hexdigest()
        expected = self.outcome_for(sha) if self.outcome_for else next(
            c.expected_outcome for c in reg.REGISTRY.values() if c.expected_candidate_sha256 == sha)
        return storage_tests.fake_verify(Path(candidate), Path(directory), expected)


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def run(tmp_path, sid, *, verifier=None, **kw):
    limit_changes = kw.pop("limits", {})
    return rc.run_repair(TASK, config(tmp_path, sid, **limit_changes), context(), verifier=verifier or Verifier(), **kw)


# --- preflight: nothing is created or called -------------------------------------------------------


class SpyProvider:
    def __init__(self, inner):
        self.inner, self.initial, self.repairs = inner, [], []

    @property
    def capabilities(self):
        return self.inner.capabilities

    def generate(self, request):
        self.initial.append(request)
        return self.inner.generate(request)

    def generate_repair(self, request):
        self.repairs.append(request)
        return self.inner.generate_repair(request)


@pytest.mark.parametrize("changes,needle", [
    (dict(fixture_sequence_id="no-such-sequence"), "not registered"),
    (dict(limits=r.RepairLimits(max_repairs=1, max_provider_calls=2)), "own repair limit"),
    (dict(limits=dataclasses.replace(r.DEFAULT_REPAIR_LIMITS, max_feedback_bytes=100)), "max_feedback_bytes"),
    (dict(provider="live"), "provider must be one of"),
    (dict(task_id="other"), "same task"),
])
def test_preflight_refuses_before_any_file_or_call(tmp_path, changes, needle):
    cfg = dataclasses.replace(config(tmp_path, "pass-first"), **changes)
    spy = SpyProvider(RepairMockProvider("pass-first"))
    with pytest.raises(ConfigError) as caught:
        rc.run_repair(TASK, cfg, context(), provider=spy, verifier=Verifier())
    assert any(needle in p for p in caught.value.problems), caught.value.problems
    assert not cfg.output_dir.exists() and spy.initial == [] and spy.repairs == []


def test_feedback_floor_covers_every_supported_feedback_record():
    """M3B-R2-N1: after preflight a feedback-budget error cannot occur for valid
    captured evidence."""
    floor = rc.feedback_budget_floor(r.DEFAULT_REPAIR_LIMITS)
    limits = dataclasses.replace(r.DEFAULT_REPAIR_LIMITS, max_feedback_bytes=floor)
    assert r.check_repair_limits(limits) == []
    from verilog_copilot.feedback import feedback_from_compiler_text
    flood = "".join(f"candidate.v:1: error: {'z' * 40}\n" for _ in range(20000))
    result = feedback_from_compiler_text([flood], candidate_names={"candidate.v"}, candidate_line_count=1,
                                         limits=limits)
    assert r.check_feedback(result, limits) == []


def test_revision_is_collected_before_the_output_directory_exists(tmp_path, monkeypatch):
    cfg = config(tmp_path, "pass-first")
    seen = []

    def revision(_):
        seen.append(cfg.output_dir.exists())
        return {"revision": None, "dirty": None, "reason": "test"}
    monkeypatch.setattr(rc, "collect_code_revision", revision)
    rc.run_repair(TASK, cfg, context(), verifier=Verifier())
    assert seen == [False]


def test_wrong_verification_context_is_refused(tmp_path):
    other = dataclasses.replace(BUNDLE, task_id="other")
    with pytest.raises(ConfigError):
        rc.run_repair(TASK, config(tmp_path, "pass-first"), rc.RepairContext(other, find_tools()),
                      verifier=Verifier())


# --- every reviewed sequence -------------------------------------------------------------------------


@pytest.mark.parametrize("sid", seqs.sequence_ids())
def test_offline_every_sequence_reaches_its_reviewed_outcome(tmp_path, sid):
    """OFFLINE: real controller/provider/trust/storage, synthetic verifier."""
    verifier = Verifier()
    outcome = run(tmp_path, sid, verifier=verifier)
    seq = seqs.SEQUENCES[sid]
    assert (outcome.result.stop_reason, outcome.result.provider_calls) == (seq.expected_stop,
                                                                           seq.expected_cases_consumed)
    assert rs.inspect_repair_run(outcome.run_root).complete
    verified = [a for a in outcome.result.attempts if a.verification is not None]
    assert len(verifier.calls) == len(verified)
    assert all(origin is m.CandidateOrigin.TEAM_AUTHORED for _, origin in verifier.calls)


@needs_icarus
@pytest.mark.parametrize("sid", seqs.sequence_ids())
def test_real_icarus_every_sequence_reaches_its_reviewed_outcome(tmp_path, sid):
    """REAL: reviewed provider, registry trust, real M1 verify, real storage."""
    outcome = rc.run_repair(TASK, config(tmp_path, sid, simulation_timeout_s=1.0), context())
    seq = seqs.SEQUENCES[sid]
    assert (outcome.result.stop_reason, outcome.result.provider_calls) == (seq.expected_stop,
                                                                           seq.expected_cases_consumed)
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_offline_repaired_mismatch_lineage(tmp_path):
    outcome = run(tmp_path, "wrong-behavior-then-correct")
    a0, a1 = outcome.result.attempts
    assert (a0.category, a1.category, outcome.result.final_verdict) == ("test_mismatch", "none", m.Verdict.PASS)
    assert a1.parent_candidate_id == a0.candidate_id and a1.feedback_sha256 is not None
    stored = (outcome.run_root / r.candidate_file_ref("adder4", outcome.result.sample_id, 0)).read_bytes()
    request = rs.load_record(r.RepairRequest, __import__("json").loads((outcome.run_root / (
        r.repair_attempt_dir("adder4", outcome.result.sample_id, 1) + "/request.json")).read_bytes()))[0]
    assert request.previous_candidate_text.encode() == stored  # feedback line numbers refer to these bytes


# --- DOUBLE: default-limit exhaustion (M3C-R1-N1, user decision: test double) -------------------------


WRONG = ["assign sum = a - b;", "assign sum = a | b;", "assign sum = {1'b0, a ^ b};"]


def _response(request, caps, text):
    return m.GenerationResponse(
        response_id=m.new_id("rsp"), request_id=request.request_id, adapter_id=caps.adapter_id,
        adapter_version=caps.adapter_version, provider_kind=caps.kind, model_label=request.model_label,
        status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=text, raw_sha256=m.sha256_text(text),
        raw_bytes=len(text.encode()), error=None, latency_s=0.0, provider_request_id=None, usage=None, source=None,
        created_at="2026-11-23T00:00:00+00:00")


class ScriptedDouble:
    """DOUBLE provider: three distinct, compilable wrong-behavior designs."""

    def __init__(self):
        self.caps = RepairMockProvider("cycle-back").capabilities
        self.calls = 0

    @property
    def capabilities(self):
        return self.caps

    def _text(self, k):
        return ("module adder4(input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\n"
                f"  {WRONG[k]}\nendmodule\n")

    def generate(self, request):
        self.calls += 1
        return _response(request, self.caps, self._text(0))

    def generate_repair(self, request):
        self.calls += 1
        return _response(request, self.caps, self._text(request.provider_view()["attempt_index"]))


def double_trust(case_id, task, response, data):
    sha = hashlib.sha256(data).hexdigest()
    return m.ReviewedFixtureEvidence("test-double", case_id, "test-double", sha, sha)


def test_double_default_limit_exhaustion_after_three_distinct_repairable_failures(tmp_path):
    """DOUBLE (provider, trust, verifier): with the default two repairs, three
    distinct test_mismatch candidates end in repair_budget_exhausted."""
    provider = ScriptedDouble()
    verifier = Verifier(outcome_for=lambda sha: "test_mismatch")
    cfg = config(tmp_path, "cycle-back")
    assert cfg.limits.max_repairs == r.DEFAULT_REPAIR_LIMITS.max_repairs == 2
    outcome = rc.run_repair(TASK, cfg, context(), provider=provider, verifier=verifier, trust=double_trust)
    result = outcome.result
    assert result.stop_reason is Stop.REPAIR_BUDGET_EXHAUSTED and provider.calls == 3 and len(verifier.calls) == 3
    assert [a.category for a in result.attempts] == ["test_mismatch"] * 3
    assert len({a.candidate_sha256 for a in result.attempts}) == 3
    assert (result.final_verdict, result.final_category) == (m.Verdict.FAIL, "test_mismatch")
    assert rs.inspect_repair_run(outcome.run_root).complete


# --- DOUBLE: provenance denial (AC4/AC8) -------------------------------------------------------------------


class SwappingProvider(SpyProvider):
    """DOUBLE: answers one attempt with other registered bytes or a flipped byte."""

    def __init__(self, sid, attempt, mode):
        super().__init__(RepairMockProvider(sid))
        self.attempt, self.mode = attempt, mode

    def _swap(self, request, response):
        if self.mode == "other-case":
            text = reg.load_response_text(reg.REGISTRY["raw-correct"], max_bytes=1 << 20)
        else:
            text = response.raw_text.replace("a + b", "a+b ")  # same size, changed bytes
        return _response(request, self.capabilities, text)

    def generate(self, request):
        response = super().generate(request)
        return self._swap(request, response) if self.attempt == 0 else response

    def generate_repair(self, request):
        response = super().generate_repair(request)
        return self._swap(request, response) if request.attempt_index == self.attempt else response


@pytest.mark.parametrize("sid,attempt,mode,verifier_calls", [
    ("wrong-behavior-then-correct", 1, "other-case", 1),
    ("wrong-behavior-then-correct", 1, "flipped", 1),
    ("pass-first", 0, "flipped", 0),
])
def test_double_untrusted_bytes_are_provenance_blocked_and_never_verified(tmp_path, sid, attempt, mode,
                                                                          verifier_calls):
    verifier = Verifier()
    outcome = rc.run_repair(TASK, config(tmp_path, sid), context(), provider=SwappingProvider(sid, attempt, mode),
                            verifier=verifier)
    result = outcome.result
    last = result.attempts[-1]
    assert (last.category, last.origin, result.stop_reason) == ("provenance_blocked", None,
                                                                Stop.NON_REPAIRABLE_OUTCOME)
    assert len(verifier.calls) == verifier_calls and result.final_verdict is not m.Verdict.PASS
    assert rs.inspect_repair_run(outcome.run_root).complete


@needs_icarus
def test_real_untrusted_bytes_launch_no_process(tmp_path, monkeypatch):
    """DOUBLE provider + REAL verify: no subprocess is launched for blocked bytes."""
    launched = []
    real = subprocess.Popen
    monkeypatch.setattr(subprocess, "Popen", lambda argv, *a, **k: (launched.append(argv), real(argv, *a, **k))[1])
    monkeypatch.setattr(rc, "collect_code_revision", lambda _: {"revision": None, "dirty": None, "reason": "test"})
    outcome = rc.run_repair(TASK, config(tmp_path, "pass-first"), context(),
                            provider=SwappingProvider("pass-first", 0, "flipped"))
    assert outcome.result.attempts[0].category == "provenance_blocked" and launched == []


# --- budgets, deadline and faults -----------------------------------------------------------------------


def test_prompt_budget_stores_the_request_but_never_sends_it(tmp_path):
    first = run(tmp_path / "probe", "wrong-behavior-then-correct").run_root
    import json
    initial_prompt = json.loads(next(first.rglob("attempts/000/request.json")).read_bytes())["prompt_text"]
    spy = SpyProvider(RepairMockProvider("wrong-behavior-then-correct"))
    limit = len(initial_prompt.encode()) + 16
    outcome = rc.run_repair(TASK, config(tmp_path, "wrong-behavior-then-correct", max_prompt_bytes=limit,
                                         max_feedback_bytes=512), context(), provider=spy, verifier=Verifier())
    result = outcome.result
    assert result.stop_reason is Stop.PROMPT_BUDGET_EXCEEDED and spy.repairs == []
    assert (result.provider_calls, result.prepared_not_invoked) == (1, 1)
    assert result.attempts[1].outcome is r.AttemptOutcome.NOT_INVOKED
    assert (result.final_verdict, result.final_category) == (m.Verdict.FAIL, "test_mismatch")
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_deadline_between_attempts(tmp_path):
    clock = Clock()

    def slow_verifier(*args, **kw):
        clock.t = 1000.0  # the trajectory deadline passes during verification
        return Verifier()(*args, **kw)
    outcome = run(tmp_path, "wrong-behavior-then-correct", verifier=slow_verifier, clock=clock)
    assert outcome.result.stop_reason is Stop.DEADLINE_EXCEEDED and outcome.result.provider_calls == 1
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_deadline_before_verification_halts_without_running_it(tmp_path):
    clock = Clock()
    verifier = Verifier()

    def late_trust(*args):
        clock.t = 179.0  # less than both probes plus the compile and simulation caps remain
        return rc.reviewed_trust(*args)
    outcome = run(tmp_path, "pass-first", verifier=verifier, clock=clock, trust=late_trust)
    attempt = outcome.result.attempts[0]
    assert (attempt.outcome, attempt.halt_reason) == (r.AttemptOutcome.HALTED, Stop.DEADLINE_EXCEEDED)
    assert verifier.calls == [] and outcome.result.final_verdict is m.Verdict.UNKNOWN
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_artifact_budget_halts_before_verification(tmp_path):
    verifier = Verifier()
    outcome = run(tmp_path, "pass-first", verifier=verifier,
                  limits=dict(max_artifact_bytes=1 << 20, terminal_reserve_bytes=64 << 10, max_stream_bytes=1024))
    attempt = outcome.result.attempts[0]
    assert (attempt.outcome, attempt.halt_reason) == (r.AttemptOutcome.HALTED, Stop.ARTIFACT_BUDGET_EXHAUSTED)
    assert verifier.calls == []
    assert rs.inspect_repair_run(outcome.run_root).complete


class RaisingProvider(SpyProvider):
    def generate_repair(self, request):
        raise RuntimeError("adapter bug")


def test_provider_exception_is_a_recorded_provider_failure(tmp_path):
    outcome = rc.run_repair(TASK, config(tmp_path, "wrong-behavior-then-correct"), context(),
                            provider=RaisingProvider(RepairMockProvider("wrong-behavior-then-correct")),
                            verifier=Verifier())
    last = outcome.result.attempts[-1]
    assert (outcome.result.stop_reason, last.category, outcome.result.provider_calls) == (
        Stop.PROVIDER_FAILURE, "provider_error", 2)
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_feedback_budget_error_after_preflight_leaves_the_run_incomplete(tmp_path, monkeypatch):
    def impossible(*a, **k):
        raise FeedbackBudgetError("invariant violated")
    monkeypatch.setattr(rc, "build_feedback", impossible)
    cfg = config(tmp_path, "wrong-behavior-then-correct")
    with pytest.raises(FeedbackBudgetError):
        rc.run_repair(TASK, cfg, context(), verifier=Verifier())
    inspection = rs.inspect_repair_run(cfg.output_dir)
    assert not inspection.complete and "result.json" not in inspection.files


@needs_icarus
def test_real_repair_requests_carry_no_private_material(tmp_path):
    """REAL (AC7): the provider-visible repair view built from a real compile log."""
    spy = SpyProvider(RepairMockProvider("syntax-error-then-correct"))
    cfg = config(tmp_path, "syntax-error-then-correct")
    outcome = rc.run_repair(TASK, cfg, context(), provider=spy)
    assert outcome.result.stop_reason is Stop.PASSED and len(spy.repairs) == 1
    view = m.canonical_json_bytes(spy.repairs[0].provider_view()).decode()
    tb = str(BUNDLE.trusted_files[0].path)
    for private in (tb, Path(tb).name, BUNDLE.testbench_top, BUNDLE.nonce_plusarg, str(tmp_path),
                    str(Path(__file__).resolve().parents[2])):
        assert private not in view
    assert spy.repairs[0].feedback.entries  # real diagnostics reached the repair


def test_existing_output_is_refused_untouched(tmp_path):
    cfg = config(tmp_path, "pass-first")
    cfg.output_dir.mkdir()
    (cfg.output_dir / "keep").write_text("keep")
    with pytest.raises(rs.OutputExistsError):
        rc.run_repair(TASK, cfg, context(), verifier=Verifier())
    assert [p.name for p in cfg.output_dir.iterdir()] == ["keep"]


def test_reviewed_trust_requires_both_the_pinned_response_and_the_reviewed_candidate():
    """Both gates of per-attempt trust, independently: response pins and exact
    reviewed candidate bytes. Sequence expectations are never consulted."""
    from verilog_copilot import rtl
    case = reg.REGISTRY["fenced-correct"]
    first = storage_tests.initial_request_for_loader()
    text = reg.load_response_text(case, max_bytes=1 << 20)
    response = _response(first, RepairMockProvider("pass-first").capabilities, text)
    data = rtl.extracted_bytes(response, rtl.extract_rtl(response, max_response_bytes=1 << 20,
                                                         max_candidate_bytes=1 << 20))
    assert rc.reviewed_trust("fenced-correct", TASK, response, data) is not None
    assert rc.reviewed_trust("fenced-correct", TASK, response, data + b"\n") is None  # pinned response, other bytes
    assert rc.reviewed_trust("raw-correct", TASK, response, data) is None              # another case's pins
    assert rc.reviewed_trust("no-such-case", TASK, response, data) is None
    assert rc.reviewed_trust(None, TASK, response, data) is None
    assert rc.reviewed_trust("fenced-correct", dataclasses.replace(TASK, task_id="other"), response, data) is None
    changed = _response(first, RepairMockProvider("pass-first").capabilities, text + " ")
    assert rc.reviewed_trust("fenced-correct", TASK, changed, data) is None


# --- review M3E-R1 regressions ---------------------------------------------------------------------------


def test_m3e_r1_n1_deadline_after_request_preparation_never_invokes_the_repair(tmp_path, monkeypatch):
    """OFFLINE + clock double: the request is stored, never sent."""
    clock = Clock()
    spy = SpyProvider(RepairMockProvider("wrong-behavior-then-correct"))
    original = rc.build_repair_request

    def late(*args, **kwargs):
        request = original(*args, **kwargs)
        clock.t = 181.0
        return request
    monkeypatch.setattr(rc, "build_repair_request", late)
    outcome = rc.run_repair(TASK, config(tmp_path, "wrong-behavior-then-correct"), context(), provider=spy,
                            clock=clock, verifier=Verifier())
    result = outcome.result
    assert result.stop_reason is Stop.DEADLINE_EXCEEDED and spy.repairs == []
    assert (result.provider_calls, result.prepared_not_invoked) == (1, 1)
    assert result.attempts[1].outcome is r.AttemptOutcome.NOT_INVOKED
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_m3e_r1_i1_reservation_includes_runner_cleanup():
    limits = r.DEFAULT_REPAIR_LIMITS
    from verilog_copilot.tools.icarus import VERSION_PROBE_TIMEOUT_S
    from verilog_copilot.tools.process import _PIPE_DRAIN_GRACE_S
    stages = 2 * VERSION_PROBE_TIMEOUT_S + limits.compile_timeout_s + limits.simulation_timeout_s
    assert rc.verification_time_needed(limits) == stages + 4 * (2 * _PIPE_DRAIN_GRACE_S + rc.REAP_MARGIN_S) == 104.0


@pytest.mark.parametrize("short_by,verifies", [(0.0, True), (1.0, False)])
def test_m3e_r1_i1_verification_starts_only_with_the_full_reservation(tmp_path, short_by, verifies):
    """OFFLINE + clock double: exactly the reservation remaining starts verify;
    one second less halts before it."""
    clock, verifier = Clock(), Verifier()
    limits = r.DEFAULT_REPAIR_LIMITS
    at = limits.trajectory_deadline_s - rc.verification_time_needed(limits) + short_by

    def late_trust(*args):
        clock.t = at
        return rc.reviewed_trust(*args)
    outcome = run(tmp_path, "pass-first", verifier=verifier, clock=clock, trust=late_trust)
    assert bool(verifier.calls) is verifies
    expected = Stop.PASSED if verifies else Stop.DEADLINE_EXCEEDED
    assert outcome.result.stop_reason is expected and rs.inspect_repair_run(outcome.run_root).complete


def test_m3e_r1_i1_a_verification_using_its_full_reservation_stays_within_the_deadline(tmp_path):
    """Codex's R1 counterexample: verification that uses every stage cap plus
    cleanup can no longer push the trajectory past its deadline."""
    clock, verifier = Clock(), Verifier()
    limits = r.DEFAULT_REPAIR_LIMITS

    def late_trust(*args):
        clock.t = 119.0
        return rc.reviewed_trust(*args)

    def uses_everything(*args, **kwargs):
        clock.t += rc.verification_time_needed(limits)
        return verifier(*args, **kwargs)
    outcome = run(tmp_path, "pass-first", verifier=uses_everything, clock=clock, trust=late_trust)
    assert outcome.result.duration_s <= limits.trajectory_deadline_s
    assert outcome.result.stop_reason is Stop.DEADLINE_EXCEEDED and verifier.calls == []


class MetadataProvider(SpyProvider):
    """DOUBLE: the reviewed response with one metadata field replaced."""

    def __init__(self, sid, attempt, **changes):
        super().__init__(RepairMockProvider(sid))
        self.attempt, self.changes = attempt, changes

    def generate(self, request):
        response = super().generate(request)
        return dataclasses.replace(response, **self.changes) if self.attempt == 0 else response

    def generate_repair(self, request):
        response = super().generate_repair(request)
        return dataclasses.replace(response, **self.changes) if request.attempt_index == self.attempt else response


@pytest.mark.parametrize("sid,attempt,field", [
    ("pass-first", 0, "created_at"), ("pass-first", 0, "provider_request_id"),
    ("wrong-behavior-then-correct", 1, "created_at"),
])
def test_m3e_r1_i2_unencodable_response_metadata_becomes_a_recorded_provider_error(tmp_path, sid, attempt, field):
    verifier = Verifier()
    outcome = rc.run_repair(TASK, config(tmp_path, sid), context(),
                            provider=MetadataProvider(sid, attempt, **{field: "\ud800"}), verifier=verifier)
    result = outcome.result
    last = result.attempts[-1]
    assert (result.stop_reason, last.attempt_index, last.category) == (Stop.PROVIDER_FAILURE, attempt, "provider_error")
    assert len(verifier.calls) == attempt and result.provider_calls == attempt + 1
    assert result.final_verdict is m.Verdict.UNKNOWN
    inspection = rs.inspect_repair_run(outcome.run_root)
    assert inspection.complete, inspection.problems


def test_m3e_r1_i2_valid_non_ascii_metadata_is_kept(tmp_path):
    outcome = rc.run_repair(TASK, config(tmp_path, "pass-first"), context(),
                            provider=MetadataProvider("pass-first", 0, provider_request_id="請求-α-1"), verifier=Verifier())
    assert outcome.result.stop_reason is Stop.PASSED
    assert rs.inspect_repair_run(outcome.run_root).complete


def test_m3_r1_n1_checker_inconclusive_is_unknown_and_never_repaired(tmp_path):
    """DOUBLE (M3-R1-N1, AC4): no reviewed fixture or trusted checker produces an
    inconclusive result, so a synthetic verifier returns an M1-shaped record whose
    checker did not finish. No trusted checker is added or altered. The real
    controller must stop with unknown after one call, never prepare or send a
    repair, and save an inspectable result."""
    sid = "wrong-behavior-then-correct"  # would be repairable had the checker reported a mismatch
    spy = SpyProvider(RepairMockProvider(sid))
    verified = []

    def inconclusive(candidate, bundle, limits, directory, tools, *, origin):
        verified.append(candidate)
        record = storage_tests.fake_verify(Path(candidate), Path(directory), "none")
        checker = m.CheckerSummary(m.Verdict.UNKNOWN, m.FailureCategory.CHECKER_INCONCLUSIVE, 0, None, None, 256,
                                   "synthetic test record: checker did not finish")
        return dataclasses.replace(record, verdict=m.Verdict.UNKNOWN,
                                   failure_category=m.FailureCategory.CHECKER_INCONCLUSIVE, checker=checker)

    outcome = run(tmp_path, sid, provider=spy, verifier=inconclusive)
    result = outcome.result
    assert (result.stop_reason, result.final_verdict, result.final_category) == (
        Stop.NON_REPAIRABLE_OUTCOME, m.Verdict.UNKNOWN, "checker_inconclusive")
    assert (result.provider_calls, result.repairs_invoked, result.prepared_not_invoked) == (1, 0, 0)
    assert len(spy.initial) == 1 and spy.repairs == [] and len(verified) == 1
    assert [a.category for a in result.attempts] == ["checker_inconclusive"]
    assert rs.inspect_repair_run(outcome.run_root).complete
    assert not list((outcome.run_root / "tasks" / "adder4" / "samples").glob("*/attempts/001"))
