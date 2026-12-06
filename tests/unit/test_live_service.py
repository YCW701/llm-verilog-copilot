"""Live demo L2b: the generate-only service, its storage and its spend ledger use.

Evidence types:
* SDK + MOCK HTTP: the real ``AnthropicProvider`` and ``anthropic`` SDK against an
  ``httpx2.MockTransport`` (fixtures from the adapter suite). Skipped when the
  optional SDK is absent.
* FAKE PROVIDER: a small stand-in with the adapter's interface and call records,
  for ledger, deadline and refusal paths that need no SDK.
The autouse guard blocks the network, the real name lookup and HDL tools, and
removes every Anthropic variable from the environment: no test can make a paid
call, reach DNS or run iverilog/vvp.
"""

from __future__ import annotations

import dataclasses
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

import live_examples as ex
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot.benchmarks import generation_registry
from verilog_copilot.generation_storage import check_code_revision, inspect_run
from verilog_copilot.live_ledger import (BudgetUnavailable, EntryStatus, LedgerBusy, SpendLedger)
from verilog_copilot.live_service import (MIN_INFERENCE_TIMEOUT_S, STAGE_RESERVE_S, run_live_demo)
from verilog_copilot.live_storage import LiveRun, LiveStorageError
from verilog_copilot.providers import anthropic as A
from verilog_copilot.repair_storage import inspect_repair_run
from verilog_copilot.storage import OutputExistsError

import test_anthropic_provider as fx

needs_sdk = fx.needs_sdk
R = dataclasses.replace
FAKE_KEY = fx.FAKE_KEY
ENV = fx.ENV
CORRECT = "```verilog\n" + (Path(__file__).resolve().parents[1] / "fixtures/adder4/candidates/correct.v").read_text() \
    + "```\n"


class Blocked(BaseException):
    """Raised by the guard; a BaseException so nothing can turn it into a result."""


@pytest.fixture(autouse=True)
def guard(monkeypatch):
    def refuse(*args, **kwargs):
        raise Blocked("network or name lookup attempted in an offline test")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(A, "resolve_in_child", refuse)
    for name in list(os.environ):
        if name.startswith("ANTHROPIC"):
            monkeypatch.delenv(name)

    def no_hdl(*args, **kwargs):
        raise Blocked("an HDL tool path was used by generate-only code")
    import verilog_copilot.tools.icarus as icarus
    import verilog_copilot.tools.simulation as simulation
    monkeypatch.setattr(icarus, "find_tools", no_hdl)
    monkeypatch.setattr(simulation, "verify", no_hdl)
    started = []
    real_popen = subprocess.Popen

    class WatchedPopen(real_popen):
        def __init__(self, argv, *args, **kwargs):
            name = Path(str(argv[0] if isinstance(argv, (list, tuple)) else argv)).name
            if name in ("iverilog", "vvp"):
                raise Blocked(f"HDL tool {name} started")
            started.append(name)
            super().__init__(argv, *args, **kwargs)
    monkeypatch.setattr(subprocess, "Popen", WatchedPopen)
    return started


# --- providers ------------------------------------------------------------------------------------


class Router:
    """MockTransport handler: token counts and messages get separate scripted answers."""

    def __init__(self, count=None, message=None):
        self.count = count if count is not None else (lambda r: fx.httpx2.Response(200, json={"input_tokens": 600}))
        self.message = message if message is not None else (lambda r: fx.sse_response(texts=(CORRECT,)))
        self.paths = []

    def __call__(self, request):
        self.paths.append(request.url.path)
        handler = self.count if request.url.path.endswith("/count_tokens") else self.message
        return handler(request)


def live(router, *, environ=ENV, **kw):
    return A.AnthropicProvider(limits=ex.LIMITS, environ=environ, transport=fx.httpx2.MockTransport(router), **kw)


def FakeRecord(operation, request_id, sdk_calls, input_tokens=None, output_tokens=None, *, failure=None):
    """A call record in the adapter's exact ``LiveCallRecord`` shape (review
    M3L4B-R1-I3), so stored runs inspect like real ones. A token count without a
    count is a failed count (connection), as the adapter records it."""
    if failure is None and operation == "count_tokens" and input_tokens is None:
        failure = A.LiveFailureKind.CONNECTION
    return A.LiveCallRecord(
        operation=operation, request_id=request_id, sdk_calls=sdk_calls,
        outcome=failure.value if failure else "ok", failure_kind=failure, http_status=None,
        provider_message_id=None, stop_reason=None, refusal_category=None, served_model=None,
        streamed_delta_bytes=0, transport_bytes=0, service_error_type=None, input_tokens=input_tokens,
        output_tokens=None if operation == "count_tokens" else output_tokens, duration_s=0.0)


class FakeProvider:
    """The adapter's interface without the SDK. ``on_count``/``on_generate``
    may advance a clock or raise."""

    def __init__(self, *, counted=600, text=CORRECT, usage=(12, 34), on_count=None, on_generate=None,
                 response=None):
        self.capabilities = m.ProviderCapabilities(A.ADAPTER_ID, A.ADAPTER_VERSION, m.ProviderKind.LIVE,
                                                   L.LIVE_SETTING_NAMES, ex.LIMITS.max_response_bytes,
                                                   m.ProvenancePolicy.MODEL_OUTPUT)
        self.calls, self.counted, self.text, self.usage = [], counted, text, usage
        self.on_count, self.on_generate, self.response, self.timeouts = on_count, on_generate, response, []

    def count_input_tokens(self, request):
        if self.on_count:
            self.on_count()
        self.calls.append(FakeRecord("count_tokens", request.request_id, 1, self.counted))
        return A.TokenCountResult(request.request_id, self.counted, None if self.counted is not None
                                  else A.LiveFailureKind.CONNECTION, "")

    def generate(self, request, *, timeout_s=None):
        self.timeouts.append(timeout_s)
        if self.on_generate:
            self.on_generate()
        self.calls.append(FakeRecord("generate", request.request_id, 1, *self.usage))
        if self.response is not None:
            return self.response(request)
        raw = self.text.encode()
        return m.GenerationResponse(
            response_id=m.new_id("rsp"), request_id=request.request_id, adapter_id=A.ADAPTER_ID,
            adapter_version=A.ADAPTER_VERSION, provider_kind=m.ProviderKind.LIVE, model_label=L.LIVE_MODEL,
            status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=self.text,
            raw_sha256=m.sha256_bytes(raw), raw_bytes=len(raw), error=None, latency_s=1.0,
            provider_request_id=None, usage=m.Usage(*self.usage, simulated=False), source=None,
            created_at=ex.T0)


class Clock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


def config(tmp_path, **kw):
    return R(L.LiveRunConfig(task_id="adder4", mode=L.LiveMode.GENERATE_ONLY, output_dir=tmp_path / "run"), **kw)


def run(tmp_path, provider, *, session="rehearsal-1", **kw):
    return run_live_demo(config(tmp_path), session_id=session, provider=provider, ledger_dir=tmp_path / "ledger",
                         **kw)


def ledger_entries(tmp_path):
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        return held.entries()


def files(root):
    return sorted(p.relative_to(root).as_posix() for p in Path(root).rglob("*") if p.is_file())


def attempt_files(outcome, *names):
    base = L.live_attempt_dir("adder4", outcome.result.sample_id, 0)
    return [f"{base}/{name}" for name in names]


ESTIMATE = L.usage_estimate_microusd(12, 34, L.PROPOSED_SPEND_POLICY.pricing)


# --- success through the real adapter -------------------------------------------------------------


@needs_sdk
def test_generate_only_success_through_the_real_adapter(tmp_path, guard):
    router = Router()
    outcome = run(tmp_path, live(router))
    result = outcome.result
    assert L.check_live_result(result) == []
    assert (result.stop_reason, result.final_verdict, result.final_category) == (
        L.LiveStopReason.GENERATED_NOT_VERIFIED, m.Verdict.UNKNOWN, "generation_only")
    assert (result.inference_calls, result.token_count_calls, result.usage_input_tokens,
            result.usage_output_tokens, result.estimated_microusd) == (1, 1, 12, 34, ESTIMATE)
    assert router.paths == ["/v1/messages/count_tokens", "/v1/messages"]
    attempt = result.attempts[0]
    assert attempt.origin is m.CandidateOrigin.MODEL_GENERATED and attempt.counted_input_tokens == 600
    assert files(outcome.run_root) == sorted(["manifest.json", "public_task.json", "result.json", *attempt_files(
        outcome, "request.json", "provider_calls.json", "response.json", "candidate.json", "candidate.v")])
    calls = json.loads((outcome.run_root / attempt_files(outcome, "provider_calls.json")[0]).read_text())
    assert [c["operation"] for c in calls["calls"]] == ["count_tokens", "generate"]
    assert [c["outcome"] for c in calls["calls"]] == ["ok", "ok"]
    entry = outcome.ledger_entry
    assert (entry.status, entry.charged_microusd) == (EntryStatus.SETTLED, ESTIMATE)
    assert ledger_entries(tmp_path) == [entry]
    manifest = json.loads((outcome.run_root / "manifest.json").read_text())
    assert L.record_family(manifest) is L.RecordFamily.LIVE
    assert manifest["spend"]["ledger_entry_id"] == entry.entry_id
    assert check_code_revision(manifest["code_revision"]) == []  # recorded before the run files
    assert "iverilog" not in guard and "vvp" not in guard  # only git ran (code revision)


@needs_sdk
def test_no_stored_file_contains_the_key_or_credential_text(tmp_path):
    outcome = run(tmp_path, live(Router()))
    for path in Path(outcome.run_root).rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert FAKE_KEY.encode() not in data
            assert L.secret_like_problems(data.decode("utf-8")) == []
    assert FAKE_KEY.encode() not in (tmp_path / "ledger" / "spend_ledger.json").read_bytes()


@needs_sdk
def test_reviewed_fixture_bytes_from_the_live_model_stay_model_generated(tmp_path):
    case = generation_registry.get_case("fenced-correct")
    text = generation_registry.load_response_text(case, max_bytes=ex.LIMITS.max_response_bytes)
    outcome = run(tmp_path, live(Router(message=lambda r: fx.sse_response(texts=(text,)))))
    record = json.loads((outcome.run_root / attempt_files(outcome, "candidate.json")[0]).read_text())
    assert record["origin"] == "model_generated" and record["provenance"]["source"] == "live_response"
    assert record["provenance"]["reviewed_fixture"] is None
    assert outcome.result.attempts[0].origin is m.CandidateOrigin.MODEL_GENERATED


# --- failures through the real adapter -------------------------------------------------------------


@needs_sdk
def test_missing_key_stops_before_any_request_and_settles_at_zero(tmp_path):
    router = Router()
    outcome = run(tmp_path, live(router, environ={}))
    result = outcome.result
    assert result.stop_reason is L.LiveStopReason.TOKEN_COUNT_FAILED and result.inference_calls == 0
    assert router.paths == []
    assert (outcome.ledger_entry.status, outcome.ledger_entry.charged_microusd) == (EntryStatus.SETTLED, 0)
    calls = json.loads((outcome.run_root / attempt_files(outcome, "provider_calls.json")[0]).read_text())["calls"]
    assert [(c["operation"], c["failure_kind"], c["sdk_calls"]) for c in calls] == [
        ("count_tokens", "missing_credentials", 0)]
    assert not (outcome.run_root / attempt_files(outcome, "response.json")[0]).exists()


@needs_sdk
@pytest.mark.parametrize("count", [
    lambda r: fx.httpx2.Response(429, json=fx._error_body("rate_limit_error")),
    lambda r: fx.httpx2.Response(200, json={"unexpected": 1}),
])
def test_a_failed_token_count_sends_no_inference_request(tmp_path, count):
    router = Router(count=count)
    outcome = run(tmp_path, live(router))
    assert outcome.result.stop_reason is L.LiveStopReason.TOKEN_COUNT_FAILED
    assert router.paths == ["/v1/messages/count_tokens"] and outcome.ledger_entry.charged_microusd == 0
    assert fx.BODY_SENTINEL not in "".join(p.read_text() for p in Path(outcome.run_root).rglob("*.json"))


@needs_sdk
def test_an_over_limit_count_sends_no_inference_request(tmp_path):
    router = Router(count=lambda r: fx.httpx2.Response(200, json={"input_tokens": ex.LIMITS.max_input_tokens + 1}))
    outcome = run(tmp_path, live(router))
    result = outcome.result
    assert result.stop_reason is L.LiveStopReason.PROMPT_BUDGET_EXCEEDED and result.inference_calls == 0
    assert result.attempts[0].counted_input_tokens == ex.LIMITS.max_input_tokens + 1
    assert router.paths == ["/v1/messages/count_tokens"] and outcome.ledger_entry.charged_microusd == 0


@needs_sdk
@pytest.mark.parametrize("message,kind", [
    (lambda r: fx.httpx2.Response(429, json=fx._error_body("rate_limit_error")), "rate_limited"),
    (lambda r: fx.httpx2.Response(529, json=fx._error_body("overloaded_error")), "overloaded"),
    (lambda r: fx.sse_response(stop="refusal", refusal_category="cyber"), "refusal"),
    (lambda r: fx.sse_response(body=b"event: message_start\ndata: {not json\n\n"), "malformed"),
])
def test_an_inference_failure_is_a_provider_failure_with_an_ambiguous_reservation(tmp_path, message, kind):
    outcome = run(tmp_path, live(Router(message=message)))
    result = outcome.result
    assert L.check_live_result(result) == []
    assert (result.stop_reason, result.final_verdict, result.final_category) == (
        L.LiveStopReason.PROVIDER_FAILURE, m.Verdict.UNKNOWN, "provider_error")
    assert result.estimated_microusd is None and result.usage_input_tokens is None
    assert outcome.ledger_entry.status is EntryStatus.AMBIGUOUS
    calls = json.loads((outcome.run_root / attempt_files(outcome, "provider_calls.json")[0]).read_text())["calls"]
    assert calls[-1]["failure_kind"] == kind
    text = "".join(p.read_text() for p in Path(outcome.run_root).rglob("*.json"))
    assert fx.BODY_SENTINEL not in text and "sk-ant-api03" not in text


@needs_sdk
def test_an_inference_deadline_is_a_provider_failure(tmp_path):
    clock = fx.Clock(10.0)  # the adapter's own clock: every read is 10 s later than the last
    outcome = run(tmp_path, live(Router(message=lambda r: fx.httpx2.Response(
        200, headers={"content-type": "text/event-stream"}, stream=fx.Trickle(fx.stream_events()))),
        monotonic=clock))
    assert outcome.result.stop_reason is L.LiveStopReason.PROVIDER_FAILURE
    calls = json.loads((outcome.run_root / attempt_files(outcome, "provider_calls.json")[0]).read_text())["calls"]
    assert calls[-1]["failure_kind"] == "deadline" and outcome.ledger_entry.status is EntryStatus.AMBIGUOUS


@needs_sdk
@pytest.mark.parametrize("text,category,verdict", [
    ("```verilog\nmodule a;\nendmodule\n```\n```verilog\nmodule b;\nendmodule\n```\n", "extraction_error",
     m.Verdict.FAIL),
    ("```verilog\nmodule other(input a);\nendmodule\n```\n", "interface_mismatch", m.Verdict.FAIL),
])
def test_unusable_model_text_is_a_non_repairable_outcome(tmp_path, text, category, verdict):
    outcome = run(tmp_path, live(Router(message=lambda r: fx.sse_response(texts=(text,)))))
    result = outcome.result
    assert L.check_live_result(result) == []
    assert (result.stop_reason, result.final_verdict, result.final_category) == (
        L.LiveStopReason.NON_REPAIRABLE_OUTCOME, verdict, category)
    assert outcome.ledger_entry.charged_microusd == ESTIMATE


@needs_sdk
def test_a_policy_violating_candidate_is_saved_but_never_executed(tmp_path, guard):
    case = generation_registry.get_case("fenced-policy-violation")
    text = generation_registry.load_response_text(case, max_bytes=ex.LIMITS.max_response_bytes)
    outcome = run(tmp_path, live(Router(message=lambda r: fx.sse_response(texts=(text,)))))
    assert outcome.result.final_category == "candidate_policy_violation"
    assert (outcome.run_root / attempt_files(outcome, "candidate.v")[0]).is_file()
    assert "iverilog" not in guard and "vvp" not in guard


@needs_sdk
def test_cancellation_mid_stream_keeps_the_reservation_and_writes_no_result(tmp_path):
    with pytest.raises(KeyboardInterrupt):
        run(tmp_path, live(Router(message=fx._interrupting)))
    assert not (tmp_path / "run" / "result.json").exists()
    [entry] = ledger_entries(tmp_path)  # the lock was released: it can be taken again
    assert entry.status is EntryStatus.RESERVED and entry.committed_microusd == entry.reserved_microusd


# --- service rules (fake provider; no SDK needed) ---------------------------------------------------


def test_fake_provider_success_matches_the_contract(tmp_path):
    p = FakeProvider()
    outcome = run(tmp_path, p)
    assert L.check_live_result(outcome.result) == [] and outcome.ledger_entry.charged_microusd == ESTIMATE
    assert p.timeouts == [ex.LIMITS.inference_timeout_s]


def test_inference_timeout_is_capped_by_the_time_left(tmp_path):
    clock = Clock()
    p = FakeProvider(on_count=lambda: setattr(clock, "now", clock.now + 550.0))
    run(tmp_path, p, monotonic=clock)
    assert p.timeouts == [pytest.approx(600.0 - 550.0 - STAGE_RESERVE_S)]


@pytest.mark.parametrize("spent_before_count,spent_in_count,stop,counts", [
    (600.0 - ex.LIMITS.token_count_timeout_s - STAGE_RESERVE_S + 0.5, 0.0, L.LiveStopReason.DEADLINE_EXCEEDED, 0),
    (0.0, 600.0 - STAGE_RESERVE_S - MIN_INFERENCE_TIMEOUT_S + 0.5, L.LiveStopReason.DEADLINE_EXCEEDED, 1),
])
def test_no_api_call_starts_without_the_time_it_needs(tmp_path, spent_before_count, spent_in_count, stop, counts):
    clock = Clock()
    p = FakeProvider(on_count=lambda: setattr(clock, "now", clock.now + spent_in_count))
    reads = []

    def monotonic():  # the first read starts the trajectory; time then jumps by spent_before_count
        reads.append(clock.now)
        if len(reads) == 1:
            clock.now += spent_before_count
        return reads[-1]
    outcome = run(tmp_path, p, monotonic=monotonic)
    result = outcome.result
    assert L.check_live_result(result) == []
    assert (result.stop_reason, result.token_count_calls, result.inference_calls) == (stop, counts, 0)
    assert p.timeouts == [] and outcome.ledger_entry.charged_microusd == 0


def test_an_inconsistent_provider_response_becomes_a_provider_failure(tmp_path):
    p = FakeProvider(response=lambda request: "not a response")
    outcome = run(tmp_path, p)
    assert outcome.result.stop_reason is L.LiveStopReason.PROVIDER_FAILURE
    assert L.check_live_result(outcome.result) == []


def test_verify_isolated_without_a_host_verifier_is_refused_before_anything_is_reserved(tmp_path):
    # L4a: verify_isolated needs the host's measured verifier; the full mode is tested in test_live_verify.py.
    cfg = R(config(tmp_path), mode=L.LiveMode.VERIFY_ISOLATED, execution_profile_id="worker-1")
    with pytest.raises(L.LiveConfigError, match="needs the host's verifier"):
        run_live_demo(cfg, session_id="s", provider=FakeProvider(), ledger_dir=tmp_path / "ledger")
    assert not (tmp_path / "run").exists() and not (tmp_path / "ledger").exists()


def test_a_non_live_provider_is_refused(tmp_path):
    p = FakeProvider()
    p.capabilities = R(p.capabilities, kind=m.ProviderKind.OFFLINE_MOCK)
    with pytest.raises(L.LiveConfigError):
        run(tmp_path, p)
    assert not (tmp_path / "ledger").exists()


def test_an_existing_output_is_refused_before_reserving(tmp_path):
    (tmp_path / "run").mkdir()
    with pytest.raises(OutputExistsError):
        run(tmp_path, FakeProvider())
    assert not (tmp_path / "ledger").exists()


def test_a_second_concurrent_run_is_refused(tmp_path):
    p = FakeProvider()
    with SpendLedger(tmp_path / "ledger").acquire():
        with pytest.raises(LedgerBusy):
            run(tmp_path, p)
    assert p.calls == [] and not (tmp_path / "run").exists()


def test_the_session_ceiling_stops_a_run_before_any_request(tmp_path):
    for i in range(5):  # five open US$1 reservations fill the US$5 session ceiling
        with SpendLedger(tmp_path / "ledger").acquire() as held:
            held.reserve(run_id=f"run-old-{i}", session_id="rehearsal-1", policy=L.PROPOSED_SPEND_POLICY)
    p = FakeProvider()
    with pytest.raises(BudgetUnavailable, match="session"):
        run(tmp_path, p)
    assert p.calls == [] and not (tmp_path / "run").exists()
    assert run(tmp_path, p, session="rehearsal-2").result.inference_calls == 1  # another session still has room


def test_a_storage_failure_after_inference_still_closes_the_reservation(tmp_path, monkeypatch):
    def fail(self, result):
        raise LiveStorageError("scripted storage failure")
    monkeypatch.setattr(LiveRun, "write_result", fail)
    with pytest.raises(LiveStorageError):
        run(tmp_path, FakeProvider())
    [entry] = ledger_entries(tmp_path)
    assert (entry.status, entry.charged_microusd) == (EntryStatus.SETTLED, ESTIMATE)


def test_a_ledger_failure_during_error_cleanup_does_not_mask_the_error(tmp_path, monkeypatch):
    from verilog_copilot.live_ledger import HeldLedger, LedgerError

    def fail_write(self, result):
        raise LiveStorageError("scripted storage failure")

    def fail_settle(self, *args, **kwargs):
        raise LedgerError("scripted ledger failure")
    monkeypatch.setattr(LiveRun, "write_result", fail_write)
    monkeypatch.setattr(HeldLedger, "settle", fail_settle)
    with pytest.raises(LiveStorageError):
        run(tmp_path, FakeProvider())
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED  # still counts in full


def test_an_unknown_usage_after_a_sent_request_is_ambiguous(tmp_path):
    p = FakeProvider(usage=(None, None))  # the call record has no usage either

    def response(request):
        raw = CORRECT.encode()
        return m.GenerationResponse(
            response_id=m.new_id("rsp"), request_id=request.request_id, adapter_id=A.ADAPTER_ID,
            adapter_version=A.ADAPTER_VERSION, provider_kind=m.ProviderKind.LIVE, model_label=L.LIVE_MODEL,
            status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=CORRECT,
            raw_sha256=m.sha256_bytes(raw), raw_bytes=len(raw), error=None, latency_s=1.0,
            provider_request_id=None, usage=None, source=None, created_at=ex.T0)
    p.response = response
    outcome = run(tmp_path, p)
    assert outcome.result.estimated_microusd is None and outcome.ledger_entry.status is EntryStatus.AMBIGUOUS


def test_offline_inspectors_refuse_a_live_run(tmp_path):
    outcome = run(tmp_path, FakeProvider())
    generation, repair = inspect_run(outcome.run_root), inspect_repair_run(outcome.run_root)
    assert not generation.complete and generation.problems
    assert not repair.complete and repair.problems


def test_an_inference_that_failed_before_sending_settles_at_zero(tmp_path):
    p = FakeProvider(usage=(None, None), response=lambda request: pre_send_error(request))
    real_generate = p.generate

    def generate(request, *, timeout_s=None):
        response = real_generate(request, timeout_s=timeout_s)
        # The adapter failed before opening the SDK stream (records are frozen, as the adapter's are).
        p.calls[-1] = R(p.calls[-1], sdk_calls=0, outcome=A.LiveFailureKind.INVALID_REQUEST.value,
                        failure_kind=A.LiveFailureKind.INVALID_REQUEST)
        return response
    p.generate = generate
    outcome = run(tmp_path, p)
    assert outcome.result.stop_reason is L.LiveStopReason.PROVIDER_FAILURE
    assert (outcome.ledger_entry.status, outcome.ledger_entry.charged_microusd) == (EntryStatus.SETTLED, 0)


def pre_send_error(request):
    from verilog_copilot.providers.base import error_response
    caps = FakeProvider().capabilities
    return error_response(request, caps, m.ProviderError(m.ProviderErrorCode.INTERNAL_ERROR, "invalid request"),
                          response_id=m.new_id("rsp"), latency_s=0.0, created_at=ex.T0)


def test_the_prompt_byte_budget_stops_before_counting(tmp_path):
    limits = R(ex.LIMITS, max_prompt_bytes=100, max_feedback_bytes=50)
    p = FakeProvider()
    outcome = run_live_demo(config(tmp_path, limits=limits), session_id="s", provider=p,
                            ledger_dir=tmp_path / "ledger")
    result = outcome.result
    assert (result.stop_reason, result.token_count_calls, result.inference_calls) == (
        L.LiveStopReason.PROMPT_BUDGET_EXCEEDED, 0, 0)
    assert p.calls == [] and outcome.ledger_entry.charged_microusd == 0


def _storage(tmp_path):
    return LiveRun.create(tmp_path / "run", run_id="run-1", task_id="adder4", sample_id="smp-1", limits=ex.LIMITS)


def test_storage_refuses_credential_text_in_authored_records(tmp_path):
    store = _storage(tmp_path)
    with pytest.raises(LiveStorageError, match="anthropic_key"):
        store.write_manifest({"live_schema_version": "1", "run_id": "run-1", "note": "sk-ant-api03-abcdefghijkl"})
    assert files(store.root) == []


def test_storage_refuses_to_publish_a_result_over_unexpected_files(tmp_path):
    p = FakeProvider()
    original = LiveRun.write_result

    def write_result(self, result):
        (self.root / "stray.txt").write_text("not written by the run")
        return original(self, result)
    import unittest.mock
    with unittest.mock.patch.object(LiveRun, "write_result", write_result):
        with pytest.raises(LiveStorageError, match="exactly the files"):
            run(tmp_path, p)
    assert not (tmp_path / "run" / "result.json").exists()


def test_the_reservation_is_on_disk_before_the_first_request(tmp_path):
    seen = []

    def read_ledger():
        seen.append(json.loads((tmp_path / "ledger" / "spend_ledger.json").read_text())["entries"])
    run(tmp_path, FakeProvider(on_count=read_ledger))
    [[entry]] = seen
    assert entry["status"] == "reserved" and entry["reserved_microusd"] == L.MICROUSD_PER_USD


def test_storage_refuses_a_result_that_omits_a_written_file(tmp_path):
    original = LiveRun.write_result

    def write_result(self, result):
        return original(self, dataclasses.replace(result, artifacts=result.artifacts[:-1]))
    import unittest.mock
    with unittest.mock.patch.object(LiveRun, "write_result", write_result):
        with pytest.raises(LiveStorageError, match="exactly the files"):
            run(tmp_path, FakeProvider())


@pytest.mark.parametrize("spend", [
    R(L.PROPOSED_SPEND_POLICY, trajectory_reservation_microusd=1, pricing=R(
        L.PricingSnapshot(), input_microusd_per_mtok=1, output_microusd_per_mtok=1)),
    R(L.PROPOSED_SPEND_POLICY, pricing=R(L.PricingSnapshot(), checked_on="2026-11-24")),
    R(L.PROPOSED_SPEND_POLICY, trajectory_reservation_microusd=900_000),
])
def test_a_config_cannot_weaken_the_adopted_reservation_or_pricing(tmp_path, spend):
    p = FakeProvider()
    with pytest.raises(L.LiveConfigError, match="spend"):
        run_live_demo(config(tmp_path, spend=spend), session_id="s", provider=p, ledger_dir=tmp_path / "ledger")
    assert p.calls == [] and not (tmp_path / "ledger").exists()


def test_lower_ceilings_are_still_allowed(tmp_path):
    spend = R(L.PROPOSED_SPEND_POLICY, session_ceiling_microusd=2 * L.MICROUSD_PER_USD)
    outcome = run_live_demo(config(tmp_path, spend=spend), session_id="s", provider=FakeProvider(),
                            ledger_dir=tmp_path / "ledger")
    assert outcome.result.inference_calls == 1


def test_a_ledger_failure_after_publication_keeps_the_run_and_the_reservation(tmp_path, monkeypatch):
    from verilog_copilot.live_ledger import HeldLedger, LedgerError

    def fail_settle(self, *args, **kwargs):
        raise LedgerError("scripted ledger failure")
    monkeypatch.setattr(HeldLedger, "settle", fail_settle)
    outcome = run(tmp_path, FakeProvider())
    assert (outcome.run_root / "result.json").is_file() and "stays open" in outcome.ledger_warning
    assert outcome.ledger_entry.status is EntryStatus.RESERVED
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED


def test_the_manifest_names_the_governing_ledger(tmp_path):
    outcome = run(tmp_path, FakeProvider())
    manifest = json.loads((outcome.run_root / "manifest.json").read_text())
    assert manifest["spend"]["ledger_dir"] == str((tmp_path / "ledger").resolve())


# --- review M3L2B-R1-I1/I2: unsafe evidence files and real operating-system failures ---------------

from test_live_ledger import within  # noqa: E402  (SIGALRM bound: fail rather than hang)
from verilog_copilot import live_ledger, live_storage  # noqa: E402


def _audit_after(tmp_path, damage):
    store = _storage(tmp_path)
    store.write_manifest({"live_schema_version": "1", "run_id": "run-1"})
    damage(store.root / "manifest.json")
    with within():
        store._check_disk()


def _fifo(path):
    path.unlink()
    os.mkfifo(path)


def _same_bytes_symlink(path):
    outside = path.parent.parent / "outside.json"
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)


def _grown(path):
    path.write_bytes(path.read_bytes() + b" " * 4096)


@pytest.mark.parametrize("damage", [_fifo, _same_bytes_symlink, _grown], ids=["fifo", "same-bytes-symlink", "grown"])
def test_the_final_audit_refuses_substituted_evidence_at_once(tmp_path, damage):
    with pytest.raises(LiveStorageError):
        _audit_after(tmp_path, damage)


def test_the_final_audit_accepts_untouched_regular_files(tmp_path):
    _audit_after(tmp_path, lambda path: None)


def test_a_real_publication_failure_is_a_storage_error_and_closes_the_reservation(tmp_path, monkeypatch):
    real_link = os.link

    def link(src, dst, *args, **kwargs):
        if Path(dst).name == "response.json":
            raise PermissionError("scripted publication failure")
        return real_link(src, dst, *args, **kwargs)
    monkeypatch.setattr(live_storage.os, "link", link)
    with pytest.raises(LiveStorageError, match="response.json could not be written"):
        run(tmp_path, FakeProvider())
    [entry] = ledger_entries(tmp_path)
    assert (entry.status, entry.charged_microusd) == (EntryStatus.SETTLED, ESTIMATE)  # the usage was reported
    assert not (tmp_path / "run" / "result.json").exists()
    assert not [p for p in (tmp_path / "run").rglob(".*.tmp")]  # no temporary left behind


def test_a_failed_run_directory_creation_is_a_storage_error(tmp_path, monkeypatch):
    from verilog_copilot import storage

    def mkdir(path, *args, **kwargs):
        raise PermissionError("scripted mkdir failure")
    monkeypatch.setattr(storage.Path, "mkdir", mkdir)
    with pytest.raises(LiveStorageError, match="run directory"):
        live_storage.LiveRun.create(tmp_path / "run", run_id="run-1", task_id="adder4", sample_id="smp-1",
                                    limits=ex.LIMITS)


def _fail_ledger_replace(monkeypatch, on_call):
    real_replace, count = os.replace, [0]

    def replace(src, dst, *args, **kwargs):
        if Path(dst).name == live_ledger.LEDGER_FILE:
            count[0] += 1
            if count[0] == on_call:
                raise PermissionError("scripted ledger replace failure")
        return real_replace(src, dst, *args, **kwargs)
    monkeypatch.setattr(live_ledger.os, "replace", replace)


def test_a_real_settlement_failure_returns_the_run_with_its_actual_ledger_state(tmp_path, monkeypatch):
    _fail_ledger_replace(monkeypatch, on_call=2)  # the reservation succeeds; settling fails
    outcome = run(tmp_path, FakeProvider())
    assert (outcome.run_root / "result.json").is_file()
    assert "stays open" in outcome.ledger_warning
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED is outcome.ledger_entry.status


def test_a_settlement_whose_durability_is_unconfirmed_reports_the_recorded_state(tmp_path, monkeypatch):
    import stat
    real_fsync, count = os.fsync, [0]

    def fsync(fd):
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            count[0] += 1
            if count[0] == 2:  # after the settlement replaced the ledger
                raise OSError("scripted directory fsync failure")
        return real_fsync(fd)
    monkeypatch.setattr(live_ledger.os, "fsync", fsync)
    outcome = run(tmp_path, FakeProvider())
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.SETTLED is outcome.ledger_entry.status
    assert "records it as settled" in outcome.ledger_warning and "may not survive a crash" in outcome.ledger_warning


def test_a_real_cleanup_failure_never_replaces_the_original_error(tmp_path, monkeypatch):
    _fail_ledger_replace(monkeypatch, on_call=2)

    def fail(self, result):
        raise LiveStorageError("original storage failure")
    monkeypatch.setattr(LiveRun, "write_result", fail)
    with pytest.raises(LiveStorageError, match="original storage failure") as raised:
        run(tmp_path, FakeProvider())
    if sys.version_info >= (3, 11):  # exception notes exist only from Python 3.11
        assert any("could not be closed" in note for note in raised.value.__notes__)
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED


# --- review M3L2B-R2-N1/N2 --------------------------------------------------------------------------


def _fail_unlink(monkeypatch, prefix):
    real_unlink = os.unlink

    def unlink(path, *args, **kwargs):
        if Path(path).name.startswith(prefix):
            raise PermissionError("scripted temporary-file cleanup failure")
        return real_unlink(path, *args, **kwargs)
    monkeypatch.setattr(live_storage.os, "unlink", unlink)


def test_a_terminal_temporary_file_left_behind_is_reported(tmp_path, monkeypatch):
    _fail_unlink(monkeypatch, ".result.json.")
    outcome = run(tmp_path, FakeProvider())
    leftovers = [p.name for p in outcome.run_root.iterdir() if p.name.startswith(".result.json.")]
    assert len(leftovers) == 1 and leftovers[0] in outcome.storage_warning
    assert (outcome.run_root / "result.json").is_file() and L.check_live_result(outcome.result) == []
    assert outcome.ledger_entry.status is EntryStatus.SETTLED and outcome.ledger_warning is None


def test_an_earlier_temporary_file_left_behind_fails_the_final_inventory(tmp_path, monkeypatch):
    _fail_unlink(monkeypatch, ".response.json.")
    with pytest.raises(LiveStorageError, match="exactly the files"):
        run(tmp_path, FakeProvider())
    assert not (tmp_path / "run" / "result.json").exists()


def test_a_clean_run_has_no_storage_warning(tmp_path):
    assert run(tmp_path, FakeProvider()).storage_warning is None


class NoNotesError(LiveStorageError):
    """Models an exception without ``add_note`` (Python 3.10)."""
    add_note = None


def test_without_exception_notes_the_original_error_still_propagates(tmp_path, monkeypatch):
    _fail_ledger_replace(monkeypatch, on_call=2)

    def fail(self, result):
        raise NoNotesError("original storage failure")
    monkeypatch.setattr(LiveRun, "write_result", fail)
    with pytest.raises(NoNotesError, match="original storage failure"):
        run(tmp_path, FakeProvider())
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED


# --- L7 slice C1b: custom tasks (custom_spec v1 §4.2-§4.3, §7; fake provider) -------------------------

from verilog_copilot import custom_spec as CS  # noqa: E402
from verilog_copilot.prompts import render_custom_prompt  # noqa: E402
from verilog_copilot.repair_storage import load_record, parse_strict_json  # noqa: E402

VECTOR_SPEC = CS.from_form({
    "description": ("A 4-bit up counter. On each rising clock edge, if rst is high q becomes 0; otherwise, if en "
                    "is high, q increments by 1 and wraps from 15 to 0."),
    "top_module": "counter4", "ports": "input clk\ninput rst\ninput en\noutput [3:0] q",
    "clock": "clk", "reset": "rst"})
COUNTER = """```verilog
module counter4 (
    input clk,
    input rst,
    input en,
    output reg [3:0] q
);
    always @(posedge clk) begin
        if (rst) q <= 4'd0;
        else if (en) q <= q + 4'd1;
    end
endmodule
```
"""
TWO_FENCES = "```verilog\nmodule a;\nendmodule\n```\n```verilog\nmodule b;\nendmodule\n```\n"


def custom_config(tmp_path, spec=VECTOR_SPEC, **kw):
    return config(tmp_path, task_id=spec.task_id(), **kw)


def run_custom(tmp_path, provider, spec=VECTOR_SPEC, cfg=None, **kw):
    return run_live_demo(cfg or custom_config(tmp_path), session_id="rehearsal-1", provider=provider,
                         ledger_dir=tmp_path / "ledger", custom_spec=spec, **kw)


def custom_files(outcome, *names):
    base = L.live_attempt_dir(outcome.result.task_id, outcome.result.sample_id, 0)
    return [f"{base}/{name}" for name in names]


def test_a_custom_run_uses_the_spec_task_custom_prompt_and_source(tmp_path, guard):
    p = FakeProvider(text=COUNTER)
    outcome = run_custom(tmp_path, p)
    result, root, task = outcome.result, outcome.run_root, VECTOR_SPEC.to_task_spec()
    assert L.check_live_result(result) == []
    assert (result.task_id, result.final_verdict, result.final_category, result.stop_reason) == (
        "custom-9c1fc4999e2bd1f6", m.Verdict.UNKNOWN, "generation_only", L.LiveStopReason.GENERATED_NOT_VERIFIED)
    assert len(result.attempts) == 1 and result.attempts[0].isolated is None
    assert [c.operation for c in p.calls] == ["count_tokens", "generate"]
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["task_source"] == {"kind": "custom", "custom_spec_version": "1",
                                       "spec_sha256": VECTOR_SPEC.spec_sha256()}
    assert manifest["prompt"]["version"] == "rtl-custom-v1"
    assert manifest["execution"] == {"hdl_tools": "never launched (generate_only)"}
    stored, problems = load_record(m.TaskSpec, parse_strict_json((root / "public_task.json").read_bytes()))
    assert problems == [] and stored == task
    [request_path] = custom_files(outcome, "request.json")
    request = json.loads((root / request_path).read_text())
    assert (request["prompt_version"], request["prompt_text"]) == ("rtl-custom-v1", render_custom_prompt(task))
    assert "iverilog" not in guard and "vvp" not in guard and "docker" not in guard
    assert outcome.ledger_entry.status is EntryStatus.SETTLED and outcome.ledger_entry.charged_microusd == ESTIMATE


def test_registry_runs_record_the_registry_source_and_keep_the_one_shot_prompt(tmp_path):
    from verilog_copilot.prompts import render_prompt
    from verilog_copilot.benchmarks import local_tasks
    outcome = run(tmp_path, FakeProvider())
    root = outcome.run_root
    assert json.loads((root / "manifest.json").read_text())["task_source"] == {"kind": "registry"}
    request = json.loads((root / attempt_files(outcome, "request.json")[0]).read_text())
    assert (request["prompt_version"], request["prompt_text"]) == (
        "rtl-oneshot-v1", render_prompt(local_tasks.get_task_spec("adder4")))


def test_different_specs_reach_the_provider_as_different_requests(tmp_path):
    other = CS.from_form({"description": "A 4-bit down counter.", "top_module": "counter4",
                          "ports": "input clk\ninput rst\ninput en\noutput [3:0] q", "clock": "clk", "reset": "rst"})
    seen = []

    def capture(request):
        seen.append((request.task.task_id, request.prompt_text))
        return pre_send_error(request)
    run_custom(tmp_path / "a", FakeProvider(response=capture))
    run_custom(tmp_path / "b", FakeProvider(response=capture), spec=other, cfg=custom_config(tmp_path / "b", other))
    assert seen[0][0] != seen[1][0] and seen[0][1] != seen[1][1]
    assert "A 4-bit down counter." in seen[1][1] and "A 4-bit down counter." not in seen[0][1]


# The stored outcome of each contract §7 row that the service decides. CLI exit statuses (C1c)
# and page headlines (C2) are not part of this slice.
@pytest.mark.parametrize("provider_kw, limits_kw, verdict, category, stop", [
    ({"text": COUNTER}, {}, m.Verdict.UNKNOWN, "generation_only", L.LiveStopReason.GENERATED_NOT_VERIFIED),
    ({"text": TWO_FENCES}, {}, m.Verdict.FAIL, "extraction_error", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"text": COUNTER}, {"max_candidate_bytes": 150}, m.Verdict.UNKNOWN, "candidate_too_large",
     L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"text": CORRECT}, {}, m.Verdict.FAIL, "interface_mismatch", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"text": COUNTER.replace("    always", '    initial $display("hi");\n    always')}, {}, m.Verdict.FAIL,
     "candidate_policy_violation", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"response": pre_send_error}, {}, m.Verdict.UNKNOWN, "provider_error", L.LiveStopReason.PROVIDER_FAILURE),
    ({"counted": None}, {}, m.Verdict.UNKNOWN, None, L.LiveStopReason.TOKEN_COUNT_FAILED),
    ({"counted": 20_000}, {}, m.Verdict.UNKNOWN, None, L.LiveStopReason.PROMPT_BUDGET_EXCEEDED),
])
def test_custom_outcome_matrix_keeps_the_existing_generate_only_records(tmp_path, guard, provider_kw, limits_kw,
                                                                        verdict, category, stop):
    cfg = custom_config(tmp_path, limits=R(ex.LIMITS, **limits_kw)) if limits_kw else None
    outcome = run_custom(tmp_path, FakeProvider(**provider_kw), cfg=cfg)
    result = outcome.result
    assert L.check_live_result(result) == []
    assert (result.final_verdict, result.final_category, result.stop_reason) == (verdict, category, stop)
    assert len(result.attempts) == 1 and result.attempts[0].isolated is None and result.inference_calls <= 1
    assert result.final_verdict is not m.Verdict.PASS
    assert "iverilog" not in guard and "vvp" not in guard and "docker" not in guard
    if stop in (L.LiveStopReason.TOKEN_COUNT_FAILED, L.LiveStopReason.PROMPT_BUDGET_EXCEEDED):
        assert result.inference_calls == 0 and outcome.ledger_entry.charged_microusd == 0


def test_cancelling_a_custom_run_keeps_the_reservation_open(tmp_path):
    def interrupt():
        raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        run_custom(tmp_path, FakeProvider(text=COUNTER, on_generate=interrupt))
    assert not (tmp_path / "run" / "result.json").exists()
    [entry] = ledger_entries(tmp_path)
    assert entry.status is EntryStatus.RESERVED and entry.committed_microusd == entry.reserved_microusd


def _bad_spec(**changes):
    return dataclasses.replace(VECTOR_SPEC, **changes)


@pytest.mark.parametrize("cfg_kw, spec, needle", [
    ({}, None, "a custom task needs its specification"),
    ({"task_id": "adder4"}, VECTOR_SPEC, "only for custom task ids"),
    ({"task_id": "custom-0000000000000000"}, VECTOR_SPEC, "name different tasks"),
    ({}, "not a spec", "must be a CustomSpec"),
    ({}, _bad_spec(top_module="module"), "custom specification is invalid"),
    ({}, _bad_spec(ports=(m.PortSpec("q", m.PortDirection.INOUT, False, 3, 0),)), "custom specification is invalid"),
    ({}, _bad_spec(description="key sk-ant-" + "A" * 20), "custom specification is invalid"),
    ({}, _bad_spec(ports=("not a port",)), "its ports are not port records"),
    ({"mode": L.LiveMode.VERIFY_ISOLATED, "execution_profile_id": "p1"}, VECTOR_SPEC, "only in generate_only"),
])
def test_custom_pairing_refusals_happen_before_anything_is_reserved(tmp_path, cfg_kw, spec, needle):
    p = FakeProvider(text=COUNTER)
    cfg = config(tmp_path, **{"task_id": VECTOR_SPEC.task_id(), **cfg_kw})
    with pytest.raises(L.LiveConfigError) as info:
        run_live_demo(cfg, session_id="s", provider=p, ledger_dir=tmp_path / "ledger", custom_spec=spec)
    assert any(needle in problem for problem in info.value.problems), info.value.problems
    assert "sk-ant-" not in str(info.value)
    assert p.calls == [] and not (tmp_path / "run").exists() and not (tmp_path / "ledger").exists()


def test_a_tampered_spec_object_is_revalidated_not_trusted(tmp_path):
    """A CustomSpec built directly with an edited description still derives its own
    id, so it cannot be paired with the id of the spec it imitates."""
    forged = _bad_spec(description=VECTOR_SPEC.description + " Also count down.")
    p = FakeProvider(text=COUNTER)
    with pytest.raises(L.LiveConfigError, match="name different tasks"):
        run_live_demo(custom_config(tmp_path), session_id="s", provider=p, ledger_dir=tmp_path / "ledger",
                      custom_spec=forged)
    assert p.calls == []


# --- demo v1 V1-B: a new run is held to the current US$20 policy (contract demo_v1 §10) -------------------


@pytest.mark.parametrize("seeded", [False, True], ids=["no-ledger", "existing-ledger"])
def test_a_us25_configuration_is_refused_before_any_reservation_or_call(tmp_path, seeded):
    before = None
    if seeded:
        with SpendLedger(tmp_path / "ledger").acquire() as held:
            held.reserve(run_id="run-earlier", session_id="s", policy=L.CURRENT_SPEND_POLICY)
        before = (tmp_path / "ledger" / "spend_ledger.json").read_bytes()
    provider = FakeProvider()
    with pytest.raises(L.LiveConfigError) as err:
        run_live_demo(config(tmp_path, spend=L.HISTORICAL_SPEND_BOUNDS), session_id="s", provider=provider,
                      ledger_dir=tmp_path / "ledger")
    assert "current new-run bound (20000000 µUSD)" in str(err.value)
    assert provider.calls == [] and not (tmp_path / "run").exists()
    if seeded:
        assert (tmp_path / "ledger" / "spend_ledger.json").read_bytes() == before
    else:
        assert not (tmp_path / "ledger").exists()


def test_a_new_run_records_the_current_policy(tmp_path):
    outcome = run(tmp_path, FakeProvider())
    assert outcome.result.spend == L.CURRENT_SPEND_POLICY
    manifest = json.loads((outcome.run_root / "manifest.json").read_text())
    assert manifest["config"]["spend"]["development_ceiling_microusd"] == 20_000_000
