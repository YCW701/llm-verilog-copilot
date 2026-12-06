"""Live demo L4a: verify_isolated mode of the live service with bounded live repair.

Evidence type: FAKE PROVIDER + FAKE LAUNCH. The provider is a scripted stand-in
with the adapter's interface and call records (no SDK, no network, no paid
call). The reviewed isolated backend (``verify_isolated``) runs for real, under
the adopted LD-D5 profile, with only ``tools.isolation.launch`` replaced by a
scripted worker envelope: no container runtime, no Icarus. The service suite's
autouse guard blocks the network, name lookup and any iverilog/vvp process.
The real-container path is tests/integration/test_live_verify_icarus.py.
"""

from __future__ import annotations

import dataclasses
import json
import os
from pathlib import Path

import pytest

from verilog_copilot import live_models as L
from verilog_copilot import live_service as S
from verilog_copilot import models as m
from verilog_copilot.benchmarks import local_fixtures, local_tasks
from verilog_copilot.live_ledger import EntryStatus
from verilog_copilot.live_storage import LiveRun, LiveStorageError
from verilog_copilot.models import CandidateOrigin, FailureCategory, StageStatus, Verdict
from verilog_copilot.live_feedback import live_repair_limits
from verilog_copilot.repair_models import AttemptOutcome, RepairRequest, SanitizedFeedback, feedback_sha256
from verilog_copilot.tools import isolated_simulation as V
from verilog_copilot.tools import isolation as I

import test_isolation as TI
from test_live_service import FakeProvider, FakeRecord, Clock, guard, ledger_entries  # noqa: F401 (autouse guard)

R = dataclasses.replace
CANDIDATES = Path(__file__).resolve().parents[1] / "fixtures" / "adder4" / "candidates"
BUNDLE = local_fixtures.get_bundle("adder4")
PROFILE = TI.ADOPTED_PROFILE  # the LD-D5 profile: qualified by the registries
RUNTIME = TI.RUNTIME


def fenced(name: str, extra: str = "") -> str:
    return "```verilog\n" + (CANDIDATES / f"{name}.v").read_text() + extra + "```\n"


CORRECT, SYNTAX, WRONG = fenced("correct"), fenced("syntax_error"), fenced("wrong_behavior")
WRONG_AGAIN = fenced("wrong_behavior", "// a different, still wrong revision\n")


class ScriptedProvider(FakeProvider):
    """One scripted text per inference call; repairs are recorded separately."""

    def __init__(self, texts, **kw):
        super().__init__(**kw)
        self.texts, self.requests = list(texts), []

    def _answer(self, operation, request, timeout_s):
        self.timeouts.append(timeout_s)
        self.requests.append(request)
        if self.on_generate:
            self.on_generate()
        self.calls.append(FakeRecord(operation, request.request_id, 1, *self.usage))
        text = self.texts.pop(0)
        raw = text.encode()
        return m.GenerationResponse(
            response_id=m.new_id("rsp"), request_id=request.request_id, adapter_id=self.capabilities.adapter_id,
            adapter_version=self.capabilities.adapter_version, provider_kind=m.ProviderKind.LIVE,
            model_label=L.LIVE_MODEL, status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=text,
            raw_sha256=m.sha256_bytes(raw), raw_bytes=len(raw), error=None, latency_s=1.0, provider_request_id=None,
            usage=m.Usage(*self.usage, simulated=False), source=None, created_at="2026-12-01T00:00:00+00:00")

    def generate(self, request, *, timeout_s=None):
        assert not isinstance(request, RepairRequest)
        return self._answer("generate", request, timeout_s)

    def generate_repair(self, request, *, timeout_s=None):
        assert isinstance(request, RepairRequest)
        return self._answer("generate_repair", request, timeout_s)


# --- scripted worker ----------------------------------------------------------------------------------

DIAGNOSTICS = (  # compiler output naming private material next to one safe diagnostic
    "/work/candidate/candidate.v:8: syntax error\n"
    "/work/candidate/candidate.v:8: error: Unknown module type: tb_adder4\n"
    "/work/trusted/tb_adder4.v:12: error: port count mismatch\n"
    "/work/candidate/candidate.v:7: note: see /scratch/sim.vvp\n"
    "/work/candidate/candidate.v:6: warning: plusarg checker_nonce\n"
    f"{BUNDLE.trusted_files[0].path}:1: error: host path\n"
    "I give up.\n")


COMPILE_ARGV = ["iverilog", "-g2005", "-Wall", "-s", "tb_adder4", "-o", "/scratch/sim.vvp",
                "/work/candidate/candidate.v", "/work/trusted/tb_adder4.v"]  # as sandbox/worker.py builds it


def worker(kind: str):
    """A worker envelope for one outcome, given the host's nonce, with the
    worker's real argv shapes (the simulation argv carries the nonce plusarg)."""
    def envelope(nonce):
        versions = dict(iverilog_version=PROFILE.iverilog_version, vvp_version=PROFILE.vvp_version)
        compile_ = dict(argv=COMPILE_ARGV)
        if kind == "compile_error":
            return TI.envelope(compile_record=TI.stage_record("iverilog", exit_code=1, stderr=DIAGNOSTICS.encode(),
                                                              **compile_), compiled=False, **versions)
        if kind == "compile_timeout":
            return TI.envelope(compile_record=TI.stage_record("iverilog", timed_out=True, **compile_),
                               compiled=False, **versions)
        sim_ = dict(argv=["vvp", "-n", "/scratch/sim.vvp", f"+checker_nonce={nonce}"])
        sim = {"pass": dict(stdout=f"CHECKER_RESULT nonce={nonce} checks=256 errors=0\n".encode()),
               "mismatch": dict(stdout=f"CHECKER_RESULT nonce={nonce} checks=256 errors=5\n".encode()),
               "inconclusive": dict(stdout=b"no result line\n"),
               "sim_timeout": dict(timed_out=True)}[kind]
        return TI.envelope(compile_record=TI.stage_record("iverilog", **compile_),
                           simulation=TI.stage_record("vvp", **sim, **sim_), **versions)
    return envelope


class Worker:
    """Replaces ``tools.isolation.launch``: one scripted outcome per launch."""

    def __init__(self, *kinds, before=None, **fields):
        self.kinds, self.before, self.fields, self.launches, self.nonces = list(kinds), before, fields, [], []

    def __call__(self, runtime, profile, *, mounts, command, wall_deadline_s, max_stdout_bytes, work_dir):
        assert profile == PROFILE and runtime == RUNTIME
        self.launches.append((mounts["candidate"] / V.CANDIDATE_NAME).read_bytes())
        if self.before:
            self.before()
        nonce = command[command.index("--nonce") + 1]
        self.nonces.append(nonce)
        kind = self.kinds.pop(0)
        values = dict(stdout=b"" if kind == "crash" else worker(kind)(nonce), exit_code=1 if kind == "crash" else 0,
                      oom_killed=False, enforced=TI.ENFORCED, cleanup_ok=True, started=True, attach=TI._proc())
        values.update(self.fields)
        return I.LaunchResult(**values)


@pytest.fixture
def launch(monkeypatch):
    def install(*kinds, **kw):
        fake = Worker(*kinds, **kw)
        monkeypatch.setattr(I, "launch", fake)
        return fake
    return install


VERIFIER = S.HostVerifier(PROFILE, RUNTIME, BUNDLE)


def config(tmp_path, **limits):
    return L.LiveRunConfig(task_id="adder4", mode=L.LiveMode.VERIFY_ISOLATED, output_dir=tmp_path / "run",
                           execution_profile_id=PROFILE.profile_id, limits=R(L.PROPOSED_LIVE_LIMITS, **limits))


def run(tmp_path, provider, *, verifier=VERIFIER, cfg=None, **kw):
    return S.run_live_demo(cfg or config(tmp_path), session_id="rehearsal-1", provider=provider,
                           ledger_dir=tmp_path / "ledger", verifier=verifier, **kw)


def files(root):
    return sorted(p.relative_to(root).as_posix() for p in Path(root).rglob("*") if p.is_file())


def attempt_path(outcome, index, name):
    return outcome.run_root / L.live_attempt_dir("adder4", outcome.result.sample_id, index) / name


def stored_request(outcome, index):
    return json.loads(attempt_path(outcome, index, "request.json").read_text())


# Sentinels that must never reach a provider (LD-AC8).
SENTINELS = ("tb_adder4", "/work/trusted", "checker_nonce", "/scratch", str(BUNDLE.trusted_files[0].path),
             str(Path.home()))


def leaks(view: dict, extra=()) -> list[str]:
    text = json.dumps(view)
    return [s for s in (*SENTINELS, *extra) if s and s in text]


# --- the main paths ------------------------------------------------------------------------------------


def test_a_first_time_pass_is_verified_in_isolation_as_model_generated(tmp_path, launch, guard):
    worker_ = launch("pass")
    provider = ScriptedProvider([CORRECT])
    outcome = run(tmp_path, provider)
    result = outcome.result
    assert (result.stop_reason, result.final_verdict, result.final_category) == (
        L.LiveStopReason.PASSED, Verdict.PASS, FailureCategory.NONE.value)
    (attempt,) = result.attempts
    assert attempt.origin is CandidateOrigin.MODEL_GENERATED
    assert attempt.isolated.candidate_origin is CandidateOrigin.MODEL_GENERATED
    assert attempt.isolated.receipt.profile_sha256 == TI.ADOPTED_DIGEST
    # The reviewed fixture's bytes came from the (fake) model: they ran under the model gate, never as a fixture.
    assert worker_.launches == [(CANDIDATES / "correct.v").read_bytes()]
    assert (result.inference_calls, result.repairs_invoked, result.token_count_calls) == (1, 0, 1)
    base = L.live_attempt_dir("adder4", result.sample_id, 0)
    assert {f"{base}/isolated_verification.json", *(f"{base}/isolated/{n}" for n in (
        *L.stage_logs("compile"), *L.stage_logs("simulation")))} <= set(files(outcome.run_root))
    manifest = json.loads((outcome.run_root / "manifest.json").read_text())
    assert manifest["execution"]["profile_sha256"] == TI.ADOPTED_DIGEST
    assert manifest["execution"]["expected_checks"] == 256
    assert outcome.ledger_entry.status is EntryStatus.SETTLED
    assert not any(name in ("iverilog", "vvp", "docker") for name in guard)


def test_a_compile_error_is_repaired_with_sanitized_feedback(tmp_path, launch):
    worker_ = launch("compile_error", "pass")
    provider = ScriptedProvider([SYNTAX, CORRECT])
    outcome = run(tmp_path, provider)
    result = outcome.result
    assert result.stop_reason is L.LiveStopReason.PASSED and len(result.attempts) == 2
    first, second = result.attempts
    assert first.category == FailureCategory.COMPILE_ERROR.value and second.verdict is Verdict.PASS
    assert second.parent_candidate_id == first.candidate_id and result.repairs_invoked == 1
    repair = provider.requests[1]
    assert isinstance(repair, RepairRequest) and repair.parent_candidate_id == first.candidate_id
    assert second.feedback_sha256 == feedback_sha256(repair.feedback) == repair.feedback_sha256
    entries = [(e.file_label, e.line, e.message) for e in repair.feedback.entries]
    assert entries == [("candidate.v", 8, "syntax error")]  # only the safe diagnostic survives
    assert repair.feedback.truncated is False
    assert repair.previous_candidate_text == (CANDIDATES / "syntax_error.v").read_text()
    # LD-AC8: the provider-visible payload carries no private material ...
    assert leaks(repair.provider_view()) == []
    # ... and the scan would have found it (positive control).
    assert leaks({**repair.provider_view(), "probe": "see /work/trusted/tb_adder4.v"}) == [
        "tb_adder4", "/work/trusted"]
    assert json.loads(attempt_path(outcome, 1, "feedback.json").read_text())["category"] == "compile_error"
    assert stored_request(outcome, 1)["feedback_sha256"] == repair.feedback_sha256
    assert len(worker_.launches) == 2


def test_a_mismatch_is_repaired_with_aggregate_counts_only(tmp_path, launch):
    worker_ = launch("mismatch", "pass")
    provider = ScriptedProvider([WRONG, CORRECT])
    outcome = run(tmp_path, provider)
    assert outcome.result.stop_reason is L.LiveStopReason.PASSED
    repair = provider.requests[1]
    (entry,) = repair.feedback.entries
    assert (entry.kind.value, entry.checks, entry.errors, entry.message) == ("checker_summary", 256, 5, "")
    assert leaks(repair.provider_view(), extra=(worker_.nonces[0], "CHECKER_RESULT")) == []


def test_two_failed_repairs_exhaust_the_budget(tmp_path, launch):
    launch("compile_error", "mismatch", "mismatch")
    provider = ScriptedProvider([SYNTAX, WRONG, WRONG_AGAIN])
    result = run(tmp_path, provider).result
    assert result.stop_reason is L.LiveStopReason.REPAIR_BUDGET_EXHAUSTED
    assert (result.inference_calls, result.repairs_invoked, result.token_count_calls) == (3, 2, 3)
    assert result.final_verdict is Verdict.FAIL and result.final_category == FailureCategory.TEST_MISMATCH.value
    assert [a.parent_candidate_id for a in result.attempts] == [None, *(a.candidate_id for a in result.attempts[:2])]
    # At most one count and one inference per attempt; repairs use generate_repair; no retries.
    by_request = {}
    for record in provider.calls:
        by_request.setdefault(record.request_id, []).append(record.operation)
    assert list(by_request.values()) == [["count_tokens", "generate"], ["count_tokens", "generate_repair"],
                                         ["count_tokens", "generate_repair"]]


def test_a_repeated_candidate_halts_before_verification(tmp_path, launch):
    worker_ = launch("compile_error")
    provider = ScriptedProvider([SYNTAX, SYNTAX])
    result = run(tmp_path, provider).result
    assert result.stop_reason is L.LiveStopReason.REPEATED_CANDIDATE
    first, second = result.attempts
    assert second.outcome is AttemptOutcome.HALTED and second.repeat_of_candidate_id == first.candidate_id
    assert second.isolated is None and len(worker_.launches) == 1
    assert result.final_category == FailureCategory.COMPILE_ERROR.value


@pytest.mark.parametrize("kind, category", [
    ("compile_timeout", FailureCategory.COMPILE_TIMEOUT), ("sim_timeout", FailureCategory.SIMULATION_TIMEOUT),
    ("inconclusive", FailureCategory.CHECKER_INCONCLUSIVE), ("crash", FailureCategory.INFRASTRUCTURE_ERROR)])
def test_unknown_outcomes_are_never_repaired(tmp_path, launch, kind, category):
    launch(kind)
    provider = ScriptedProvider([CORRECT])
    result = run(tmp_path, provider).result
    assert result.stop_reason is L.LiveStopReason.NON_REPAIRABLE_OUTCOME
    assert (result.final_verdict, result.final_category) == (Verdict.UNKNOWN, category.value)
    assert result.inference_calls == 1 and len(provider.requests) == 1


def test_a_late_log_write_failure_is_an_infrastructure_stop_with_only_listed_logs(tmp_path, launch, monkeypatch):
    # Installed at launch, so only the host's log writes count: simulation.stdout.log fails (M3L3-R2-N1).
    launch("pass", before=lambda: TI.fail_log(monkeypatch, 3, "write"))
    outcome = run(tmp_path, ScriptedProvider([CORRECT]))
    result = outcome.result
    assert (result.stop_reason, result.final_category) == (
        L.LiveStopReason.NON_REPAIRABLE_OUTCOME, FailureCategory.INFRASTRUCTURE_ERROR.value)
    logs = sorted(p.name for p in attempt_path(outcome, 0, "isolated").iterdir())
    assert logs == sorted(L.stage_logs("compile"))  # the receipt's logs, nothing partial


# --- host authority: forged or unbound evidence --------------------------------------------------------


def forge(monkeypatch, change):
    """Wrap the real backend and alter its result or its output directory."""
    real = S.verify_isolated

    def forged(data, **kw):
        result = real(data, **kw)
        return change(result, kw["out_dir"])
    monkeypatch.setattr(S, "verify_isolated", forged)


def _receipt(result, **changes):
    return R(result, receipt=R(result.receipt, **changes))


OTHER = m.FileRecord("trusted/tb_adder4.v", "0" * 64)
FORGERIES = {
    "other trusted files": lambda r, out: _receipt(r, trusted_files=(OTHER,), trusted_files_after=(OTHER,)),
    "other profile": lambda r, out: _receipt(r, profile_id="other-profile",
                                             profile_sha256=L.execution_profile_sha256(TI.PROFILE)),
    "other image": lambda r, out: _receipt(r, image_digest="c" * 64),
    "other bytes": lambda r, out: R(_receipt(r, candidate_sha256="d" * 64, staged_candidate_sha256="d" * 64),
                                    candidate_sha256="d" * 64),
    "no receipt": lambda r, out: R(r, receipt=None),
    "altered log": lambda r, out: (out / "compile.stderr.log").write_bytes(b"swapped") and r,
    "missing log": lambda r, out: (out / "compile.stdout.log").unlink() or r,
}


@pytest.mark.parametrize("forgery", list(FORGERIES))
@pytest.mark.parametrize("kind", ["pass", "compile_error"])
def test_unbound_evidence_is_neither_a_pass_nor_repairable(tmp_path, launch, monkeypatch, forgery, kind):
    launch(kind)
    forge(monkeypatch, FORGERIES[forgery])
    provider = ScriptedProvider([CORRECT if kind == "pass" else SYNTAX, CORRECT])
    outcome = run(tmp_path, provider)
    result = outcome.result
    assert result.stop_reason is L.LiveStopReason.NON_REPAIRABLE_OUTCOME
    assert (result.final_verdict, result.final_category) == (Verdict.UNKNOWN,
                                                             FailureCategory.INFRASTRUCTURE_ERROR.value)
    isolated = result.attempts[0].isolated
    assert isolated.receipt is None and "could not bind" in isolated.message
    assert isolated.candidate_sha256 == result.attempts[0].candidate_sha256  # the host's own bytes
    assert len(provider.requests) == 1  # no repair request was prepared
    assert not attempt_path(outcome, 0, "isolated").exists()


# --- the gate ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("verifier", [
    S.HostVerifier(TI.PROFILE, RUNTIME, BUNDLE),  # a profile the registries do not qualify
    S.HostVerifier(R(PROFILE, pids_limit=32), RUNTIME, BUNDLE),  # even a stricter variant
    S.HostVerifier(None, None, BUNDLE),  # no runtime on this host
    S.HostVerifier(PROFILE, None, BUNDLE),
])
def test_a_closed_gate_refuses_before_any_reservation_call_or_launch(tmp_path, launch, guard, verifier):
    worker_ = launch()
    provider = ScriptedProvider([CORRECT])
    cfg = R(config(tmp_path), execution_profile_id=(verifier.profile or PROFILE).profile_id)
    with pytest.raises(L.LiveConfigError, match="gate is closed"):
        run(tmp_path, provider, verifier=verifier, cfg=cfg)
    assert provider.calls == [] and worker_.launches == []
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "run").exists()
    assert not any(name in ("iverilog", "vvp", "docker") for name in guard)  # LD-AC4: no process dispatched


def test_a_gate_closing_mid_run_is_execution_blocked_without_a_launch(tmp_path, launch, monkeypatch):
    worker_ = launch()
    real, answers = L.execution_gate, []

    def gate(profile, **kw):  # open for the service's check, closed when the backend asks
        answers.append(None if not answers else L.IsolationBlockedReason.PROFILE_UNQUALIFIED)
        return answers[-1] if real(profile, **kw) is None else real(profile, **kw)
    monkeypatch.setattr(L, "execution_gate", gate)
    result = run(tmp_path, ScriptedProvider([CORRECT])).result
    assert result.stop_reason is L.LiveStopReason.EXECUTION_BLOCKED and result.final_verdict is Verdict.UNKNOWN
    assert result.attempts[0].isolated.blocked_reason is L.IsolationBlockedReason.PROFILE_UNQUALIFIED
    assert worker_.launches == []


@pytest.mark.parametrize("change, match", [
    (dict(execution_profile_id="another-profile"), "must name the profile the host measured"),
    (dict(limits=R(L.PROPOSED_LIVE_LIMITS, max_feedback_bytes=64)), "max_feedback_bytes must be at least"),
])
def test_a_mismatched_profile_name_or_too_small_feedback_budget_is_refused(tmp_path, launch, change, match):
    provider = ScriptedProvider([CORRECT])
    with pytest.raises(L.LiveConfigError, match=match):
        run(tmp_path, provider, cfg=R(config(tmp_path), **change))
    assert provider.calls == [] and not (tmp_path / "ledger").exists()


def test_a_wrong_bundle_or_a_verifier_in_generate_only_mode_is_refused(tmp_path):
    other = S.HostVerifier(PROFILE, RUNTIME, R(BUNDLE, task_id="counter8"))
    with pytest.raises(L.LiveConfigError, match="bundle must be for the configured task"):
        run(tmp_path, ScriptedProvider([CORRECT]), verifier=other)
    generate_only = L.LiveRunConfig(task_id="adder4", mode=L.LiveMode.GENERATE_ONLY, output_dir=tmp_path / "run")
    with pytest.raises(L.LiveConfigError, match="generate_only mode takes no host verifier"):
        run(tmp_path, ScriptedProvider([CORRECT]), cfg=generate_only)


# --- time and artifact budgets -------------------------------------------------------------------------


def test_the_inference_timeout_leaves_the_whole_verification(tmp_path, launch):
    launch("pass")
    provider = ScriptedProvider([CORRECT])
    run(tmp_path, provider, cfg=config(tmp_path, trajectory_deadline_s=200.0), monotonic=Clock())
    assert S.verification_time_s(L.PROPOSED_LIVE_LIMITS) == 121.0
    assert provider.timeouts == [200.0 - S.STAGE_RESERVE_S - 121.0]


def test_a_trajectory_too_short_to_verify_makes_no_api_call(tmp_path, launch):
    launch()
    provider = ScriptedProvider([CORRECT])
    result = run(tmp_path, provider, cfg=config(tmp_path, trajectory_deadline_s=140.0), monotonic=Clock()).result
    assert result.stop_reason is L.LiveStopReason.DEADLINE_EXCEEDED and provider.calls == []
    assert result.attempts[0].outcome is AttemptOutcome.NOT_INVOKED and result.inference_calls == 0


def test_a_candidate_without_time_left_to_verify_halts_unverified(tmp_path, launch):
    worker_ = launch()
    clock = Clock()
    provider = ScriptedProvider([CORRECT], on_generate=lambda: setattr(clock, "now", clock.now + 500.0))
    result = run(tmp_path, provider, monotonic=clock).result
    assert result.stop_reason is L.LiveStopReason.DEADLINE_EXCEEDED
    attempt = result.attempts[0]
    assert attempt.outcome is AttemptOutcome.HALTED and attempt.isolated is None and worker_.launches == []
    assert attempt.stages[-1].status is StageStatus.NOT_RUN  # verification never ran


def test_no_repair_is_prepared_without_time_for_a_whole_attempt(tmp_path, launch):
    clock = Clock()
    launch("compile_error", before=lambda: setattr(clock, "now", clock.now + 500.0))  # 100 s left < 143 s
    provider = ScriptedProvider([SYNTAX, CORRECT])
    outcome = run(tmp_path, provider, monotonic=clock)
    assert outcome.result.stop_reason is L.LiveStopReason.DEADLINE_EXCEEDED and len(outcome.result.attempts) == 1
    assert len(provider.requests) == 1 and not attempt_path(outcome, 1, "request.json").exists()


def test_the_artifact_budget_halts_before_verification(tmp_path, launch):
    worker_ = launch()
    result = run(tmp_path, ScriptedProvider([CORRECT]), cfg=config(tmp_path, max_artifact_bytes=4 << 20)).result
    assert result.stop_reason is L.LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED
    assert result.attempts[0].outcome is AttemptOutcome.HALTED and worker_.launches == []


def test_the_artifact_budget_stops_before_preparing_a_repair(tmp_path, launch):
    launch("compile_error")
    provider = ScriptedProvider([SYNTAX, CORRECT])
    outcome = run(tmp_path, provider, cfg=config(tmp_path, max_artifact_bytes=8 << 20))
    assert outcome.result.stop_reason is L.LiveStopReason.ARTIFACT_BUDGET_EXHAUSTED
    assert len(outcome.result.attempts) == 1 and len(provider.requests) == 1


# --- cancellation and storage ---------------------------------------------------------------------------


def test_cancellation_during_verification_keeps_the_reservation_and_writes_no_result(tmp_path, launch):
    def cancel():
        raise KeyboardInterrupt("cancelled during verification")
    launch("pass", before=cancel)
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, ScriptedProvider([CORRECT]))
    assert not (tmp_path / "run" / "result.json").exists()
    (entry,) = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED


def test_storage_publishes_only_the_logs_the_receipt_lists(tmp_path, launch, monkeypatch):
    launch("pass")
    out = tmp_path / "out"
    out.mkdir()
    result = V.verify_isolated((CANDIDATES / "correct.v").read_bytes(), origin=CandidateOrigin.MODEL_GENERATED,
                               bundle=BUNDLE, profile=PROFILE, runtime=RUNTIME, limits=S.isolated_limits(
                                   L.PROPOSED_LIVE_LIMITS), out_dir=out)
    logs = {p.name: p.read_bytes() for p in out.iterdir()}
    storage = LiveRun.create(tmp_path / "run", run_id="run-1", task_id="adder4", sample_id="smp-1",
                             limits=L.PROPOSED_LIVE_LIMITS)
    with pytest.raises(LiveStorageError, match="exactly the files the host receipt lists"):
        storage.write_isolated(0, result, {**logs, "extra.log": b"x"})
    with pytest.raises(LiveStorageError, match="is not the log the receipt lists"):
        storage.write_isolated(0, result, {**logs, "compile.stdout.log": b"swapped"})
    with pytest.raises(LiveStorageError, match="host-issued receipt"):  # an inconsistent record is refused
        storage.write_isolated(0, R(result, receipt=None, failure_category=FailureCategory.INFRASTRUCTURE_ERROR,
                                    verdict=Verdict.UNKNOWN, checker=None), logs)
    refs = storage.write_isolated(0, result, logs)
    assert [r.path.rsplit("/", 1)[-1] for r in refs] == [*sorted(logs), "isolated_verification.json"]


def test_storage_keeps_each_request_type_in_its_attempt(tmp_path):
    storage = LiveRun.create(tmp_path / "run", run_id="run-1", task_id="adder4", sample_id="smp-1",
                             limits=L.PROPOSED_LIVE_LIMITS)
    request = S.build_live_request(local_tasks.get_task_spec("adder4"), L.PROPOSED_LIVE_LIMITS, run_id="run-1",
                                   sample_id="smp-1", trajectory_id="trj-1", request_id="req-1",
                                   created_at="2026-12-01T00:00:00+00:00")
    with pytest.raises(LiveStorageError, match="checked against the repair limits"):
        storage.write_request(1, request)
    with pytest.raises(LiveStorageError, match="only a repair attempt has feedback"):
        storage.write_feedback(0, SanitizedFeedback("compile_error", (), True),
                               repair_limits=live_repair_limits(L.PROPOSED_LIVE_LIMITS))
    storage.write_request(0, request)


def test_the_time_and_byte_reserves_follow_the_limits():
    limits = L.PROPOSED_LIVE_LIMITS
    iso_limits = S.isolated_limits(limits)
    assert (iso_limits.compile_timeout_s, iso_limits.simulation_timeout_s, iso_limits.max_log_bytes,
            iso_limits.max_candidate_bytes) == (30.0, 10.0, limits.max_stream_bytes, limits.max_candidate_bytes)
    assert S.verification_time_s(limits) == iso_limits.wall_deadline_s + I.CLEANUP_ALLOWANCE_S + S.STAGE_RESERVE_S
    assert S.verification_bytes(limits) == 4 * limits.max_stream_bytes + S.ISOLATED_RECORD_ALLOWANCE
    # The defaults hold three whole attempts with their verification inside the artifact budget.
    assert 3 * (S.attempt_bytes(limits) + S.verification_bytes(limits)) < \
        limits.max_artifact_bytes - limits.terminal_reserve_bytes
    assert os.path.basename(V.CANDIDATE_NAME) == "candidate.v"
