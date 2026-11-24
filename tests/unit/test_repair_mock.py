"""M3-C scripted repair provider. Offline; no tools run."""

from __future__ import annotations

import dataclasses
import socket
import subprocess
import sys

import pytest

from verilog_copilot import models as m
from verilog_copilot import repair_models as r
from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.config import GenerationConfig
from verilog_copilot.models import ProviderErrorCode, ResponseStatus
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers.mock import MockProvider
from verilog_copilot.providers.repair_mock import RepairMockProvider
from verilog_copilot.repair_models import FeedbackEntry, FeedbackKind, SanitizedFeedback
from verilog_copilot.repair_prompts import build_repair_request

TASK = local_tasks.get_task_spec("adder4")
CHECKER = SanitizedFeedback("test_mismatch", (FeedbackEntry(FeedbackKind.CHECKER_SUMMARY, "", checks=256, errors=120),),
                            False)
PREVIOUS = "module adder4(input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\nendmodule\n"


def initial(case="fenced-wrong-behavior"):
    cfg = GenerationConfig("adder4", "mock", "offline-mock", m.GenerationMode.VERIFY, __import__("pathlib").Path("u"),
                           mock_case_id=case)
    return build_generation_request(TASK, cfg)


def repair(first, attempt=1, **kw):
    values = dict(previous_candidate_text=PREVIOUS, parent_candidate_id=f"cand-{attempt - 1}", attempt_index=attempt,
                  feedback=CHECKER, run_id=first.run_id, sample_id=first.sample_id, trajectory_id=first.trajectory_id,
                  model_label=first.model_label, max_response_bytes=first.max_response_bytes, settings=first.settings)
    values.update(kw)
    return build_repair_request(TASK, **values)


def test_implements_the_repair_provider_protocol_with_distinct_capabilities():
    provider = RepairMockProvider("wrong-behavior-then-correct")
    assert isinstance(provider, r.RepairProvider)
    caps = provider.capabilities
    assert (caps.adapter_id, caps.kind, caps.provenance_policy, caps.supported_settings) == (
        "repair-mock", m.ProviderKind.OFFLINE_MOCK, m.ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY, ())
    assert m.check_capabilities(caps) == []
    with pytest.raises(ValueError):
        RepairMockProvider("unknown-sequence")


def test_scripted_cases_are_the_registry_bytes_by_attempt():
    provider = RepairMockProvider("cycle-back")
    first = initial()
    responses = [provider.generate(first), provider.generate_repair(repair(first, 1)),
                 provider.generate_repair(repair(first, 2, parent_candidate_id="cand-1"))]
    for response, case_id, request_id in zip(responses, provider.sequence.case_ids,
                                             [first.request_id, None, None]):
        case = reg.REGISTRY[case_id]
        assert m.check_response(response) == [] and response.status is ResponseStatus.OK
        assert (response.raw_sha256, response.raw_bytes) == (case.response_sha256, case.response_bytes)
        assert response.usage is None and response.source is None and response.adapter_id == "repair-mock"
    assert responses[0].request_id == first.request_id
    assert provider.calls == 3


def test_identical_scripted_bytes_match_the_m2_mock():
    first = initial()
    ours = RepairMockProvider("wrong-behavior-then-correct").generate(first)
    m2 = MockProvider("fenced-wrong-behavior").generate(first)
    assert (ours.raw_text, ours.finish_reason) == (m2.raw_text, m2.finish_reason)


def test_repair_response_answers_the_repair_request():
    provider = RepairMockProvider("wrong-behavior-then-correct")
    first = initial()
    provider.generate(first)
    request = repair(first)
    response = provider.generate_repair(request)
    assert r.check_repair_response_link(request, response) == []
    assert response.raw_sha256 == reg.REGISTRY["fenced-correct"].response_sha256


def test_scripted_provider_error_is_normalized():
    provider = RepairMockProvider("provider-failure-on-repair")
    first = initial()
    provider.generate(first)
    response = provider.generate_repair(repair(first))
    assert m.check_response(response) == [] and response.error.code is ProviderErrorCode.SERVICE_UNAVAILABLE


def test_out_of_script_attempt_is_case_not_found_not_an_exception():
    provider = RepairMockProvider("pass-first")
    first = initial("raw-correct")
    response = provider.generate_repair(repair(first, 1))
    assert response.error.code is ProviderErrorCode.CASE_NOT_FOUND and provider.calls == 1
    assert r.check_repair_response_link(repair(first, 1, request_id=response.request_id), response) == []


def test_invalid_and_unsupported_requests_are_normalized_errors():
    provider = RepairMockProvider("wrong-behavior-then-correct")
    first = initial()
    good = repair(first)
    tampered = dataclasses.replace(good, prompt_text=good.prompt_text + "x")
    assert provider.generate_repair(tampered).error.code is ProviderErrorCode.INTERNAL_ERROR
    with_settings = repair(first, settings=(("temperature", 0.0),))
    assert provider.generate_repair(with_settings).error.code is ProviderErrorCode.UNSUPPORTED_SETTING
    bad_initial = dataclasses.replace(first, prompt_text="changed")
    assert provider.generate(bad_initial).error.code is ProviderErrorCode.INTERNAL_ERROR
    assert provider.calls == 3


def test_type_guards_raise_for_caller_bugs():
    provider = RepairMockProvider("wrong-behavior-then-correct")
    with pytest.raises(TypeError):
        provider.generate(repair(initial()))
    with pytest.raises(TypeError):
        provider.generate_repair(initial())
    assert provider.calls == 0


def test_tampered_fixture_is_an_integrity_error(tmp_path):
    root = tmp_path / "fixtures"
    for case in ("fenced-wrong-behavior", "fenced-correct"):
        target = root / reg.REGISTRY[case].response_ref
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((reg.GENERATION_FIXTURE_ROOT / reg.REGISTRY[case].response_ref).read_bytes())
    (root / reg.REGISTRY["fenced-correct"].response_ref).write_bytes(
        (root / reg.REGISTRY["fenced-correct"].response_ref).read_bytes().replace(b"a + b", b"a - b"))
    provider = RepairMockProvider("wrong-behavior-then-correct", fixture_root=root)
    first = initial()
    assert provider.generate(first).status is ResponseStatus.OK
    response = provider.generate_repair(repair(first))
    assert response.error.code is ProviderErrorCode.INTERNAL_ERROR and "integrity" in response.error.message


def test_response_limit_is_enforced():
    provider = RepairMockProvider("wrong-behavior-then-correct")
    first = initial()
    response = provider.generate_repair(repair(first, max_response_bytes=10))
    assert response.error.code is ProviderErrorCode.RESPONSE_TOO_LARGE


def test_no_network_or_subprocess(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("no process or network access")
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(socket, "socket", refuse)
    provider = RepairMockProvider("syntax-error-then-correct")
    first = initial("fenced-syntax-error")
    assert provider.generate(first).status is ResponseStatus.OK
    assert provider.generate_repair(repair(first)).status is ResponseStatus.OK


def test_import_boundary():
    code = ("import sys, verilog_copilot.providers.repair_mock; "
            "print(sorted(k for k in sys.modules if k.startswith('verilog_copilot.')))")
    loaded = set(eval(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                     check=True).stdout))
    assert loaded == {"verilog_copilot.benchmarks", "verilog_copilot.benchmarks.generation_registry",
                      "verilog_copilot.benchmarks.repair_sequences", "verilog_copilot.models",
                      "verilog_copilot.providers", "verilog_copilot.providers.base",
                      "verilog_copilot.providers.repair_mock", "verilog_copilot.repair_models"}


def test_a_request_for_another_task_gets_no_scripted_case():
    provider = RepairMockProvider("wrong-behavior-then-correct")
    first = initial()
    other_task = dataclasses.replace(TASK, task_id="adder4-other")
    request = build_repair_request(other_task, previous_candidate_text=PREVIOUS, parent_candidate_id="cand-0",
                                   attempt_index=1, feedback=CHECKER, run_id=first.run_id, sample_id=first.sample_id,
                                   trajectory_id=first.trajectory_id, model_label=first.model_label,
                                   max_response_bytes=first.max_response_bytes)
    response = provider.generate_repair(request)
    assert response.error.code is ProviderErrorCode.CASE_NOT_FOUND
