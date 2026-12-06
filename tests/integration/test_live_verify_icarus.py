"""Live demo L4a: the verify_isolated service path against the real isolated
worker (Docker Desktop on the qualified development Mac, LD-D5).

Evidence type: FAKE PROVIDER + REAL ISOLATED BACKEND. A scripted provider with
the adapter's interface returns the **reviewed synthetic fixture texts**
(``tests/fixtures/adder4/candidates``); there is no SDK, no network and no paid
call, and no real model output exists here. The service labels those texts
``model_generated``, as it labels all live output, so they pass through the
production model gate and the adopted profile and run in the real container.
This is the first suite that executes model-labelled bytes in the worker; the
bytes themselves are team-reviewed fixtures.

Skipped, with the reason shown, when the Docker CLI, the daemon or the locally
built worker image is unavailable, when ``VC_ISOLATION_TESTS=off``, or when this
runtime is not the LD-D5 qualified profile (the gate stays closed elsewhere).
These tests never build or pull an image. A guard blocks in-process network and
name lookup and any host iverilog/vvp process.
"""

from __future__ import annotations

import dataclasses
import json
import os
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest

from verilog_copilot import live_models as L
from verilog_copilot import live_service as S
from verilog_copilot import models as m
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.live_ledger import EntryStatus
from verilog_copilot.models import CandidateOrigin, FailureCategory, Verdict
from verilog_copilot.providers import anthropic as A
from verilog_copilot.repair_models import AttemptOutcome, FeedbackKind, RepairRequest
from verilog_copilot.tools import isolation as I

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "adder4" / "candidates"
BUNDLE = local_fixtures.get_bundle("adder4")
R = dataclasses.replace


def _environment():
    if os.environ.get("VC_ISOLATION_TESTS") == "off":
        return None, "isolation tests disabled (VC_ISOLATION_TESTS=off)"
    runtime = I.find_docker()
    if runtime is None:
        return None, "no Docker CLI or daemon socket found"
    work = Path(tempfile.mkdtemp(prefix="vc-live-verify-tests-"))
    try:
        profile = I.proposed_profile(runtime, work)
    except I.IsolationError as exc:
        return None, f"isolated worker unavailable: {exc}"
    if L.execution_gate(profile) is not None:
        return None, "this runtime is not the LD-D5 qualified Mac; the gate stays closed here"
    return (runtime, profile, work), None


@pytest.fixture(scope="module")
def env():
    found, reason = _environment()
    if found is None:
        pytest.skip(f"SKIPPED: {reason}")
    runtime, _, work = found
    yield found
    assert I.leftover_containers(runtime, work) == []  # nothing survives the module


@pytest.fixture(autouse=True)
def guard(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network or name lookup attempted")
    for target, name in ((socket.socket, "connect"), (socket, "create_connection"), (socket, "getaddrinfo")):
        monkeypatch.setattr(target, name, refuse)
    for name in list(os.environ):
        if name.startswith("ANTHROPIC"):
            monkeypatch.delenv(name)
    started, real_popen = [], subprocess.Popen

    class WatchedPopen(real_popen):
        def __init__(self, argv, *args, **kwargs):
            name = Path(str(argv[0] if isinstance(argv, (list, tuple)) else argv)).name
            assert name not in ("iverilog", "vvp"), f"host HDL tool {name} started"
            started.append(name)
            super().__init__(argv, *args, **kwargs)
    monkeypatch.setattr(subprocess, "Popen", WatchedPopen)
    return started


@dataclasses.dataclass
class Record:
    operation: str
    request_id: str
    sdk_calls: int
    input_tokens: int | None = 12
    output_tokens: int | None = 34


class ScriptedProvider:
    """The adapter's interface with scripted fixture texts; no SDK or network."""

    def __init__(self, *names):
        self.capabilities = m.ProviderCapabilities(A.ADAPTER_ID, A.ADAPTER_VERSION, m.ProviderKind.LIVE,
                                                   L.LIVE_SETTING_NAMES, L.PROPOSED_LIVE_LIMITS.max_response_bytes,
                                                   m.ProvenancePolicy.MODEL_OUTPUT)
        self.texts = ["```verilog\n" + (FIXTURES / f"{n}.v").read_text() + "```\n" for n in names]
        self.calls, self.requests = [], []

    def count_input_tokens(self, request):
        self.calls.append(Record("count_tokens", request.request_id, 1, 600, None))
        return A.TokenCountResult(request.request_id, 600, None, "")

    def _answer(self, operation, request):
        self.requests.append(request)
        self.calls.append(Record(operation, request.request_id, 1))
        text = self.texts.pop(0)
        raw = text.encode()
        return m.GenerationResponse(
            response_id=m.new_id("rsp"), request_id=request.request_id, adapter_id=A.ADAPTER_ID,
            adapter_version=A.ADAPTER_VERSION, provider_kind=m.ProviderKind.LIVE, model_label=L.LIVE_MODEL,
            status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=text,
            raw_sha256=m.sha256_bytes(raw), raw_bytes=len(raw), error=None, latency_s=1.0,
            provider_request_id=None, usage=m.Usage(12, 34, simulated=False), source=None,
            created_at="2026-12-01T00:00:00+00:00")

    def generate(self, request, *, timeout_s=None):
        return self._answer("generate", request)

    def generate_repair(self, request, *, timeout_s=None):
        assert isinstance(request, RepairRequest)
        return self._answer("generate_repair", request)


def run(env, tmp_path, provider, *, profile=None):
    runtime, measured, _ = env
    profile = profile or measured
    config = L.LiveRunConfig(task_id="adder4", mode=L.LiveMode.VERIFY_ISOLATED, output_dir=tmp_path / "run",
                             execution_profile_id=profile.profile_id)
    return S.run_live_demo(config, session_id="isolation-test", provider=provider, ledger_dir=tmp_path / "ledger",
                           verifier=S.HostVerifier(profile, runtime, BUNDLE))


def test_a_correct_candidate_passes_in_the_real_worker(env, tmp_path, guard):
    outcome = run(env, tmp_path, ScriptedProvider("correct"))
    result = outcome.result
    assert (result.stop_reason, result.final_verdict) == (L.LiveStopReason.PASSED, Verdict.PASS)
    isolated = result.attempts[0].isolated
    assert isolated.candidate_origin is CandidateOrigin.MODEL_GENERATED
    assert isolated.checker.checks == 256 and isolated.checker.errors == 0
    assert isolated.receipt.profile_sha256 in L.QUALIFIED_EXECUTION_PROFILES and isolated.receipt.cleanup_ok
    base = outcome.run_root / L.live_attempt_dir("adder4", result.sample_id, 0)
    assert b"CHECKER_RESULT" in (base / "isolated" / "simulation.stdout.log").read_bytes()
    assert outcome.ledger_entry.status is EntryStatus.SETTLED
    assert "docker" in guard and not {"iverilog", "vvp"} & set(guard)


def test_a_real_compile_error_is_repaired_from_sanitized_real_diagnostics(env, tmp_path):
    provider = ScriptedProvider("syntax_error", "correct")
    result = run(env, tmp_path, provider).result
    assert result.stop_reason is L.LiveStopReason.PASSED and result.repairs_invoked == 1
    first, second = result.attempts
    assert first.category == FailureCategory.COMPILE_ERROR.value and second.parent_candidate_id == first.candidate_id
    feedback = provider.requests[1].feedback
    assert feedback.entries and all(e.file_label == "candidate.v" and e.kind is FeedbackKind.COMPILER_DIAGNOSTIC
                                    for e in feedback.entries)
    view = json.dumps(provider.requests[1].provider_view())
    for private in ("tb_adder4", "/work/", "/scratch", "checker_nonce", str(BUNDLE.trusted_files[0].path)):
        assert private not in view


def test_a_real_mismatch_then_the_same_bytes_halts_as_a_repeat(env, tmp_path):
    provider = ScriptedProvider("wrong_behavior", "wrong_behavior")
    result = run(env, tmp_path, provider).result
    assert result.stop_reason is L.LiveStopReason.REPEATED_CANDIDATE
    first, second = result.attempts
    assert first.category == FailureCategory.TEST_MISMATCH.value and first.isolated.checker.errors > 0
    (entry,) = provider.requests[1].feedback.entries
    assert (entry.kind, entry.checks) == (FeedbackKind.CHECKER_SUMMARY, 256)
    assert second.outcome is AttemptOutcome.HALTED and second.isolated is None


def test_an_altered_profile_on_the_real_runtime_is_refused_before_any_call(env, tmp_path):
    _, measured, _ = env
    provider = ScriptedProvider("correct")
    with pytest.raises(L.LiveConfigError, match="gate is closed"):
        run(env, tmp_path, provider, profile=R(measured, pids_limit=32))
    assert provider.calls == [] and not (tmp_path / "ledger").exists()


# --- review M3L4A-R1-N1: the real adapter (mocked HTTP) with the real worker -----------------------------
#
# Evidence type: REAL ADAPTER + MOCK HTTP + REAL ISOLATED BACKEND. The actual
# ``AnthropicProvider`` and ``anthropic`` SDK run against an ``httpx2.MockTransport``
# that serves the reviewed fixture texts as streamed Messages responses; nothing
# leaves the process and the key is a fake test value. Skipped without the
# optional SDK. The adapter's stream fixtures live in the unit suite.

import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
import test_anthropic_provider as fx  # noqa: E402


@fx.needs_sdk
def test_the_real_adapter_and_the_real_worker_repair_a_compile_error(env, tmp_path):
    runtime, profile, _ = env
    texts = ["```verilog\n" + (FIXTURES / f"{n}.v").read_text() + "```\n" for n in ("syntax_error", "correct")]
    server = fx.Server(lambda r: (fx.httpx2.Response(200, json={"input_tokens": 600})
                                  if r.url.path.endswith("/count_tokens")
                                  else fx.sse_response(texts=(texts.pop(0),))))
    provider = A.AnthropicProvider(limits=L.PROPOSED_LIVE_LIMITS, environ=fx.ENV, transport=server.transport())
    config = L.LiveRunConfig(task_id="adder4", mode=L.LiveMode.VERIFY_ISOLATED, output_dir=tmp_path / "run",
                             execution_profile_id=profile.profile_id)
    outcome = S.run_live_demo(config, session_id="isolation-test", provider=provider, ledger_dir=tmp_path / "ledger",
                              verifier=S.HostVerifier(profile, runtime, BUNDLE))
    result = outcome.result
    assert (result.stop_reason, result.final_verdict, result.repairs_invoked) == (
        L.LiveStopReason.PASSED, Verdict.PASS, 1)
    first, second = result.attempts
    assert first.category == FailureCategory.COMPILE_ERROR.value and second.parent_candidate_id == first.candidate_id
    for attempt in result.attempts:  # host-bound evidence on the measured, qualified profile
        assert attempt.isolated.receipt.profile_sha256 == L.execution_profile_sha256(profile)
        assert attempt.isolated.candidate_origin is CandidateOrigin.MODEL_GENERATED
    # Exactly two counts and two inferences, no retries, each with the fixed live profile.
    paths = [r.url.path for r in server.requests]
    assert paths.count("/v1/messages/count_tokens") == 2 and paths.count("/v1/messages") == 2 and len(paths) == 4
    messages = [b for r, b in zip(server.requests, server.bodies()) if r.url.path == "/v1/messages"]
    for body in messages:
        assert (body["model"], body["max_tokens"], body["output_config"]) == (L.LIVE_MODEL, 8192, {"effort": "high"})
    # The actual outbound repair payload carries sanitized diagnostics and no private material.
    repair = json.dumps(messages[1])
    assert "candidate.v line 8" in repair
    for private in ("tb_adder4", "/work/", "/scratch", "checker_nonce", str(BUNDLE.trusted_files[0].path),
                    fx.FAKE_KEY):
        assert private not in repair
    assert fx.FAKE_KEY not in json.dumps(m.to_jsonable(result))
    assert outcome.ledger_entry.status is EntryStatus.SETTLED
    from verilog_copilot.live_inspection import inspect_live_run
    inspection = inspect_live_run(outcome.run_root)
    assert inspection.complete, inspection.problems
