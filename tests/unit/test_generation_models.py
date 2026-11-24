"""M2-A generation contract tests (generation schema "1"). Offline; no tools run.

M2-P1..P5 were adopted November 16, 2026; DECISIONS section 7. Tables tagged with an M2-P
ID are pinned here so any change to them is a visible, reviewed edit rather than
drift.
"""

from __future__ import annotations

import dataclasses
import json
import math

import pytest

import generation_examples as ex
from verilog_copilot import models as m
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.models import (
    CandidateOrigin,
    ExtractionStatus,
    FailureCategory,
    GenerationCategory,
    GenerationStage,
    InterfaceStatus,
    ProvenanceSource,
    StageStatus,
    Verdict,
)
from verilog_copilot.storage import create_run_dir
from verilog_copilot.tools.icarus import find_tools
from verilog_copilot.tools.simulation import SimulationLimits, verify

# --- M1 compatibility (must not change in M2-A) -------------------------------------


def test_m1_schema_and_enum_values_unchanged():
    assert m.SCHEMA_VERSION == "3"
    assert {v.value for v in Verdict} == {"pass", "fail", "unknown"}
    assert {v.value for v in StageStatus} == {"not_run", "ok", "failed", "timeout", "tool_error"}
    assert {v.value for v in CandidateOrigin} == {"team_authored", "model_generated"}
    assert {v.value for v in FailureCategory} == {
        "none", "candidate_policy_violation", "execution_policy_blocked", "compile_error", "compile_timeout",
        "test_mismatch", "simulation_timeout", "simulation_error", "checker_inconclusive", "missing_tool",
        "infrastructure_error"}


def test_m1_record_fields_unchanged():
    assert [f.name for f in dataclasses.fields(m.VerificationResult)] == [
        "task_id", "candidate_source", "candidate_copy", "trusted_files", "compile", "simulation", "verdict",
        "failure_category", "message", "started_at", "duration_s", "checker", "candidate_origin", "rtl_screen",
        "policy_violations", "schema_version", "integrity_errors"]
    assert [f.name for f in dataclasses.fields(m.StageResult)] == ["status", "tool_version", "process",
                                                                  "version_probe", "message"]


def test_generation_schema_is_separate():
    assert m.GENERATION_SCHEMA_VERSION == "1" and m.FINGERPRINT_VERSION == "1"
    # Generation documents carry their own marker; embedded M1 records keep "3".
    assert "schema_version" not in {f.name for f in dataclasses.fields(m.OneShotResult)}
    assert ex.result_model_blocked().verification.schema_version == "3"


# --- Adopted decision tables (pinned) ------------------------------------------------


def test_generation_categories_are_disjoint_from_m1_categories():
    assert {c.value for c in GenerationCategory}.isdisjoint({c.value for c in FailureCategory})


def test_m2_p4_terminal_outcome_table():
    U, F = Verdict.UNKNOWN, Verdict.FAIL
    S = GenerationStage
    assert m.GENERATION_OUTCOMES == {
        GenerationCategory.PROVIDER_ERROR: (S.PROVIDER, StageStatus.TOOL_ERROR, U),
        GenerationCategory.RESPONSE_TRUNCATED: (S.PROVIDER, StageStatus.FAILED, U),
        GenerationCategory.RESPONSE_TOO_LARGE: (S.PROVIDER, StageStatus.FAILED, U),
        GenerationCategory.CANDIDATE_TOO_LARGE: (S.EXTRACTION, StageStatus.FAILED, U),
        GenerationCategory.EXTRACTION_ERROR: (S.EXTRACTION, StageStatus.FAILED, F),
        GenerationCategory.INTERFACE_MISMATCH: (S.INTERFACE, StageStatus.FAILED, F),
        GenerationCategory.UNSUPPORTED_INTERFACE: (S.INTERFACE, StageStatus.FAILED, U),
        GenerationCategory.PROVENANCE_BLOCKED: (S.PROVENANCE, StageStatus.FAILED, U),
        GenerationCategory.GENERATION_ONLY: (S.VERIFICATION, StageStatus.NOT_RUN, U),
    }
    assert m.ADMISSION_REJECTION_OUTCOME == (S.ADMISSION, StageStatus.FAILED,
                                             FailureCategory.CANDIDATE_POLICY_VIOLATION, F)
    # Nothing produced by the generation envelope alone can be a functional pass.
    assert all(verdict is not Verdict.PASS for *_, verdict in m.GENERATION_OUTCOMES.values())


def test_stage_order():
    assert [s.value for s in m.GENERATION_STAGE_ORDER] == [
        "provider", "extraction", "interface", "admission", "provenance", "verification"]


def test_m2_p1_provenance_policy_table():
    assert m.PROVIDER_PROVENANCE_POLICIES == {
        m.ProviderKind.OFFLINE_MOCK: m.ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY,
        m.ProviderKind.OFFLINE_REPLAY: m.ProvenancePolicy.PRESERVE_RECORDED_ORIGIN,
        m.ProviderKind.LIVE: m.ProvenancePolicy.MODEL_OUTPUT,
    }


def test_m2_p3_extraction_and_interface_statuses():
    assert {s.value for s in ExtractionStatus} == {
        "not_run", "ok", "empty_response", "malformed_fence", "multiple_blocks", "unsupported_fence_language",
        "invalid_encoding", "too_large"}
    assert {s.value for s in InterfaceStatus} == {"not_run", "ok", "mismatch", "unsupported"}
    E = GenerationCategory.EXTRACTION_ERROR
    assert m.EXTRACTION_FAILURE_CATEGORIES == {
        ExtractionStatus.EMPTY_RESPONSE: E, ExtractionStatus.MALFORMED_FENCE: E, ExtractionStatus.MULTIPLE_BLOCKS: E,
        ExtractionStatus.UNSUPPORTED_FENCE_LANGUAGE: E, ExtractionStatus.INVALID_ENCODING: E,
        ExtractionStatus.TOO_LARGE: GenerationCategory.CANDIDATE_TOO_LARGE}
    assert m.INTERFACE_FAILURE_CATEGORIES == {InterfaceStatus.MISMATCH: GenerationCategory.INTERFACE_MISMATCH,
                                              InterfaceStatus.UNSUPPORTED: GenerationCategory.UNSUPPORTED_INTERFACE}


def test_oversize_is_unknown_consistently_with_m1():
    """A response or candidate over its byte bound is a harness limit, not design
    evidence: unknown, like M1's oversize candidate (unknown/infrastructure_error)."""
    for category in (GenerationCategory.RESPONSE_TOO_LARGE, GenerationCategory.CANDIDATE_TOO_LARGE):
        assert m.GENERATION_OUTCOMES[category][2] is Verdict.UNKNOWN


# --- Public / private separation --------------------------------------------------------

PRIVATE_FIELD_WORDS = ("checker", "testbench", "reference", "golden", "bundle", "path", "vector", "private")


def test_task_spec_public_field_allowlist():
    assert m.TASK_SPEC_PUBLIC_FIELDS == {
        "task_id", "revision", "description", "top_module", "ports", "language_profile", "parameters", "clock",
        "reset", "constraints"}
    for name in m.TASK_SPEC_PUBLIC_FIELDS | m.PROVIDER_VISIBLE_REQUEST_FIELDS:
        assert not any(word in name for word in PRIVATE_FIELD_WORDS), name


def test_provider_view_is_exactly_the_public_allowlist():
    view = ex.request().provider_view()
    assert set(view) == m.PROVIDER_VISIBLE_REQUEST_FIELDS
    assert set(view["task"]) == m.TASK_SPEC_PUBLIC_FIELDS


def test_request_has_no_channel_for_private_configuration():
    """Contract support for M2-AC2; the prompt builder that fills requests is M2-B.
    Config-only values (output/replay paths, mock case, limits, simulation) have no
    field in the request, and private checker material is absent from it."""
    from verilog_copilot.config import GenerationConfig

    private_config = {"output_dir", "replay_source", "mock_case_id", "limits", "simulation", "provider"}
    assert private_config <= {f.name for f in dataclasses.fields(GenerationConfig)}
    assert private_config.isdisjoint(f.name for f in dataclasses.fields(m.GenerationRequest))
    assert private_config.isdisjoint(m.PROVIDER_VISIBLE_REQUEST_FIELDS)
    bundle = local_fixtures.get_bundle("adder4")
    checker = bundle.trusted_files[0]
    request = ex.request()
    for text in (json.dumps(request.provider_view()), json.dumps(m.to_jsonable(request))):
        for secret in (str(checker.path), checker.sha256, "tb_adder4", "CHECKER_RESULT", bundle.nonce_plusarg,
                       checker.path.read_text()[:200], str(ex.config().output_dir)):
            assert secret not in text


def test_a_verification_bundle_is_not_a_task_spec():
    assert m.check_task_spec(local_fixtures.get_bundle("adder4")) == ["expected TaskSpec, got VerificationBundle"]


# --- Hashes, fingerprints and IDs ---------------------------------------------------------

ADDER4_TASK_SHA256 = "6352f6090fe7ee83890df4eb489a819aaf90a7925a50d2a5da0711a72ee923d0"
EXAMPLE_FINGERPRINT = "4ec9fd710c0cab78f1da50121ea5b70c0a09cdbe43914ace0c8cb0a33eefe5ea"


def test_task_hash_and_fingerprint_are_pinned():
    assert m.task_content_sha256(ex.ADDER4_TASK) == ADDER4_TASK_SHA256
    assert ex.request().fingerprint == EXAMPLE_FINGERPRINT


def _fp(**overrides):
    args = dict(prompt_version=ex.PROMPT_VERSION, prompt_text=ex.PROMPT_TEXT, model_label=ex.MODEL_LABEL,
                max_response_bytes=ex.MAX_RESPONSE_BYTES, settings=())
    args.update(overrides)
    task = args.pop("task", ex.ADDER4_TASK)
    return m.request_fingerprint(task, **args)


def test_fingerprint_ignores_ids_timestamps_and_paths():
    a = ex.request()
    b = dataclasses.replace(a, request_id=m.new_id("req"), run_id=m.new_id("run"), sample_id=m.new_id("smp"),
                            trajectory_id=m.new_id("trj"), created_at="2030-01-01T00:00:00+00:00")
    assert m.check_request(b) == [] and b.fingerprint == a.fingerprint


@pytest.mark.parametrize("change", [
    {"prompt_text": ex.PROMPT_TEXT + " "},
    {"prompt_version": "example-1"},
    {"model_label": "other-model"},
    {"max_response_bytes": 1024},
    {"settings": (("seed", 1),)},
    {"task": dataclasses.replace(ex.ADDER4_TASK, revision="r2")},
    {"task": dataclasses.replace(ex.ADDER4_TASK, description="different public text")},
])
def test_fingerprint_covers_request_content(change):
    assert _fp(**change) != _fp()


def test_canonical_json_is_deterministic_and_rejects_nan():
    assert m.canonical_json_bytes({"b": 1, "a": "é"}) == '{"a":"é","b":1}'.encode()
    with pytest.raises(ValueError):
        m.canonical_json_bytes({"x": math.nan})


def test_ids_are_unique_and_path_safe():
    ids = {m.new_id("cand") for _ in range(200)}
    assert len(ids) == 200 and all(m.is_safe_id(i) and i.startswith("cand-") for i in ids)
    with pytest.raises(ValueError):
        m.new_id("../x")


@pytest.mark.parametrize("value", ["", ".", "..", "-x", "a/b", "a\\b", "a b", "x" * 129, None, 3])
def test_unsafe_ids_rejected(value):
    assert not m.is_safe_id(value)


@pytest.mark.parametrize("value", ["/abs/x.v", "../x.v", "a/../b", "a//b", "a\\b", "", "./a"])
def test_unsafe_relative_refs_rejected(value):
    assert not m.is_safe_relative_ref(value)


def test_safe_relative_ref_accepted():
    assert m.is_safe_relative_ref(f"{ex.attempt_dir(1)}/candidate.v")


# --- Task and port records -------------------------------------------------------------------


def test_port_width_keeps_orientation():
    up, down = m.PortSpec("x", m.PortDirection.INPUT, False, 0, 3), m.PortSpec("x", m.PortDirection.INPUT, False, 3, 0)
    assert up.width == down.width == 4 and up != down
    assert m.PortSpec("c", m.PortDirection.INPUT).width == 1


@pytest.mark.parametrize("port,needle", [
    (m.PortSpec("1bad", m.PortDirection.INPUT), "identifier"),
    (m.PortSpec("a$b", m.PortDirection.INPUT), "identifier"),
    (m.PortSpec("x", m.PortDirection.INPUT, False, 3, None), "both"),
    (m.PortSpec("x", m.PortDirection.INPUT, False, -1, 0), "non-negative"),
    (m.PortSpec("x", m.PortDirection.INPUT, False, True, 0), "non-negative"),
])
def test_bad_ports_rejected(port, needle):
    assert any(needle in p for p in m.check_port_spec(port))


@pytest.mark.parametrize("change,needle", [
    ({"ports": ex.ADDER4_TASK.ports + (ex.ADDER4_TASK.ports[0],)}, "duplicate"),
    ({"parameters": ("WIDTH",)}, "parameters are unsupported"),
    ({"clock": "sum"}, "clock"),
    ({"language_profile": "systemverilog"}, "language_profile"),
    ({"task_id": "../adder4"}, "task_id"),
    ({"description": "  "}, "description"),
])
def test_task_spec_checks(change, needle):
    assert any(needle in p for p in m.check_task_spec(dataclasses.replace(ex.ADDER4_TASK, **change)))


# --- Provider records -----------------------------------------------------------------------------


def test_capabilities_must_match_kind_policy_and_reject_unsupported_settings():
    caps = ex.capabilities()
    assert m.check_capabilities(caps) == []
    bad = dataclasses.replace(caps, provenance_policy=m.ProvenancePolicy.PRESERVE_RECORDED_ORIGIN)
    assert any("provenance policy" in p for p in m.check_capabilities(bad))
    assert m.check_capabilities(dataclasses.replace(caps, supported_settings=("seed", "a"))) != []
    assert m.unsupported_settings((("temperature", 0.2), ("seed", 1)), caps) == ["seed", "temperature"]


@pytest.mark.parametrize("change,needle", [
    ({"raw_sha256": "0" * 64}, "raw_sha256"),
    ({"raw_bytes": 1}, "raw_sha256"),
    ({"finish_reason": m.FinishReason.ERROR}, "finish"),
    ({"error": m.ProviderError(m.ProviderErrorCode.INTERNAL_ERROR, "x")}, "no error"),
    ({"usage": m.Usage(10, 20, simulated=False)}, "real token usage"),
    ({"source": ex.replay_source_live()}, "ResponseSource"),
    ({"response_id": "../r"}, "response_id"),
])
def test_ok_response_invariants(change, needle):
    assert m.check_response(ex.response_ok()) == []
    assert any(needle in p for p in m.check_response(dataclasses.replace(ex.response_ok(), **change)))


def test_error_response_invariants():
    assert m.check_response(ex.response_error()) == []
    with_text = dataclasses.replace(ex.response_error(), raw_text="x")
    assert any("no raw text" in p for p in m.check_response(with_text))
    long = dataclasses.replace(ex.response_error(),
                               error=m.ProviderError(m.ProviderErrorCode.INTERNAL_ERROR, "x" * 501))
    assert any("bound" in p for p in m.check_response(long))


def test_replay_response_requires_original_source():
    replay = dataclasses.replace(ex.response_ok(), provider_kind=m.ProviderKind.OFFLINE_REPLAY, adapter_id="replay")
    assert any("ResponseSource" in p for p in m.check_response(replay))
    assert m.check_response(dataclasses.replace(replay, source=ex.replay_source_live())) == []


def test_classify_response():
    ok, err = ex.response_ok(), ex.response_error()
    assert m.classify_response(ok, ex.MAX_RESPONSE_BYTES) is None
    assert m.classify_response(err, ex.MAX_RESPONSE_BYTES) is GenerationCategory.PROVIDER_ERROR
    too_large = dataclasses.replace(err, error=m.ProviderError(m.ProviderErrorCode.RESPONSE_TOO_LARGE, "x"))
    assert m.classify_response(too_large, ex.MAX_RESPONSE_BYTES) is GenerationCategory.RESPONSE_TOO_LARGE
    assert m.classify_response(ok, ok.raw_bytes - 1) is GenerationCategory.RESPONSE_TOO_LARGE
    truncated = dataclasses.replace(ok, finish_reason=m.FinishReason.LENGTH)
    assert m.classify_response(truncated, ex.MAX_RESPONSE_BYTES) is GenerationCategory.RESPONSE_TRUNCATED


# --- Extraction and candidates -------------------------------------------------------------------


def test_extraction_span_must_reproduce_candidate_hash():
    result = ex.extraction()
    raw = ex.raw_response_text()
    assert m.check_extraction(result, raw) == []
    assert raw.encode()[result.span_start:result.span_end] == (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes()
    shifted = dataclasses.replace(result, span_start=result.span_start + 1, candidate_size=result.candidate_size - 1)
    assert any("does not match" in p for p in m.check_extraction(shifted, raw))


def test_failed_extraction_records_no_candidate():
    failed = m.ExtractionResult(ExtractionStatus.MULTIPLE_BLOCKS, m.ExtractionMethod.NONE, "example-0",
                                None, None, None, None, ("2 fenced blocks found",))
    assert m.check_extraction(failed) == []
    fabricated = dataclasses.replace(failed, candidate_sha256="0" * 64)
    assert any("must not record" in p for p in m.check_extraction(fabricated))
    flood = dataclasses.replace(failed, diagnostics=tuple(f"d{i}" for i in range(22)))
    assert any("bound" in p for p in m.check_extraction(flood))


def _failed_extraction_candidate(**changes):
    base = dataclasses.replace(ex.candidate_reviewed(), candidate_ref=None, candidate_sha256=None,
                               candidate_size=None, extraction=ExtractionStatus.EMPTY_RESPONSE,
                               interface=InterfaceStatus.NOT_RUN, admission=StageStatus.NOT_RUN, origin=None)
    return dataclasses.replace(base, **changes)


def test_candidate_lineage_and_extraction_rules():
    assert m.check_candidate_consistency(ex.candidate_reviewed()) == []
    assert m.check_candidate_consistency(_failed_extraction_candidate()) == []
    assert m.check_candidate_consistency(_failed_extraction_candidate(candidate_sha256="0" * 64)) != []
    assert m.check_candidate_consistency(_failed_extraction_candidate(interface=InterfaceStatus.OK)) != []
    assert any("attempt_index 0" in p for p in m.check_candidate_consistency(
        dataclasses.replace(ex.candidate_reviewed(), parent_candidate_id=m.new_id("cand"))))
    assert m.check_candidate_consistency(dataclasses.replace(ex.candidate_reviewed(),
                                                             candidate_ref="../escape.v")) != []


def test_identical_bytes_keep_distinct_ids():
    a = ex.candidate_reviewed()
    b = dataclasses.replace(a, candidate_id=m.new_id("cand"), request_id=m.new_id("req"),
                            response_id=m.new_id("rsp"), sample_id=m.new_id("smp"))
    assert m.check_candidate_consistency(b) == []
    assert a.candidate_sha256 == b.candidate_sha256 and a.candidate_id != b.candidate_id


def _with_provenance(**changes):
    cand = ex.candidate_reviewed()
    return dataclasses.replace(cand, provenance=dataclasses.replace(cand.provenance, **changes))


def test_team_authored_requires_matching_reviewed_fixture_evidence():
    cand = ex.candidate_reviewed()
    evidence = cand.provenance.reviewed_fixture
    assert any("evidence" in p for p in m.check_candidate_consistency(_with_provenance(reviewed_fixture=None)))
    tampered = dataclasses.replace(evidence, observed_sha256="1" * 64)
    assert any("matching" in p for p in m.check_candidate_consistency(_with_provenance(reviewed_fixture=tampered)))
    other_bytes = dataclasses.replace(cand, candidate_sha256="1" * 64)
    assert any("matching" in p for p in m.check_candidate_consistency(other_bytes))


def test_live_model_output_is_never_team_authored_even_when_replayed():
    live = _with_provenance(source=ProvenanceSource.LIVE_RESPONSE, case_id=None)
    assert m.check_candidate_consistency(live) != []
    replayed_live = _with_provenance(source=ProvenanceSource.REPLAY_RECORD, replay_source=ex.replay_source_live())
    problems = m.check_candidate_consistency(replayed_live)
    assert any("always model_generated" in p for p in problems)
    as_model = dataclasses.replace(replayed_live, origin=CandidateOrigin.MODEL_GENERATED)
    assert m.check_candidate_consistency(as_model) == []


def test_replay_of_reviewed_mock_case_may_be_team_authored():
    source = dataclasses.replace(ex.replay_source_live(), original_kind=m.ProviderKind.OFFLINE_MOCK,
                                 original_adapter_id="mock", original_provenance=ProvenanceSource.MOCK_CASE)
    assert m.check_candidate_consistency(
        _with_provenance(source=ProvenanceSource.REPLAY_RECORD, replay_source=source)) == []


def test_admitted_candidate_needs_resolved_origin():
    assert any("resolved origin" in p for p in m.check_candidate_consistency(
        dataclasses.replace(ex.candidate_reviewed(), origin=None)))


# --- One-shot results -----------------------------------------------------------------------------

RESULTS = [ex.result_generation_only, ex.result_interface_mismatch, ex.result_provider_error,
           ex.result_model_blocked]


@pytest.mark.parametrize("build", RESULTS, ids=lambda f: f.__name__)
def test_example_results_are_consistent(build):
    assert m.check_one_shot_result(build()) == []


def test_generation_only_is_never_a_pass():
    result = ex.result_generation_only()
    assert result.verdict is Verdict.UNKNOWN and result.verification is None
    assert any("requires verdict unknown" in p
               for p in m.check_one_shot_result(dataclasses.replace(result, verdict=Verdict.PASS)))
    assert any("generate_only" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, mode=m.GenerationMode.VERIFY)))
    assert any("no M1 record" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, verification=ex.blocked_m1_record())))


def test_verification_category_and_verdict_come_from_m1_unchanged():
    result = ex.result_model_blocked()
    assert any("unchanged" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, category=FailureCategory.TEST_MISMATCH.value)))
    assert any("requires verdict" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, verdict=Verdict.PASS)))
    old_schema = dataclasses.replace(result.verification, schema_version="2")
    assert any("schema_version" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, verification=old_schema)))


def test_fixed_one_shot_counts_and_stage_layout():
    result = ex.result_interface_mismatch()
    for change in ({"provider_calls": 2}, {"transport_retries": 1}, {"repair_attempts": 1}):
        assert any("exactly one provider call" in p
                   for p in m.check_one_shot_result(dataclasses.replace(result, **change)))
    stages = list(result.stages)
    stages[3] = m.StageRecord(GenerationStage.ADMISSION, StageStatus.OK)  # ran after the terminal stage
    assert any("must be not_run" in p
               for p in m.check_one_shot_result(dataclasses.replace(result, stages=tuple(stages))))
    assert any("in order" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, stages=result.stages[::-1])))


def test_provider_failure_has_no_candidate_and_admission_keeps_m1_category():
    result = ex.result_provider_error()
    assert any("candidate record" in p for p in m.check_one_shot_result(
        dataclasses.replace(result, candidate_id=m.new_id("cand"))))
    stage, status, category, verdict = m.ADMISSION_REJECTION_OUTCOME
    admission = dataclasses.replace(
        ex.result_interface_mismatch(), stages=ex._stages(stage, status, category.value), terminal_stage=stage,
        verdict=verdict, category=category.value)
    assert m.check_one_shot_result(admission) == []


def test_unsafe_artifact_reference_rejected():
    result = dataclasses.replace(ex.result_generation_only(),
                                 artifacts=(m.ArtifactRef("candidate", "/etc/passwd"),))
    assert any("unsafe" in p for p in m.check_one_shot_result(result))


def test_example_blocked_record_matches_real_m1_verify(tmp_path):
    """The embedded M1 record in the example has the shape public verify()
    actually returns for MODEL_GENERATED input. No tool runs: the stub tool paths
    do not exist and the origin gate stops first."""
    rtl = tmp_path / "candidate.v"
    rtl.write_bytes((ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes())
    run = create_run_dir(tmp_path / "verification")
    real = verify(rtl, local_fixtures.get_bundle("adder4"), SimulationLimits(), run,
                  find_tools(str(tmp_path / "no-iverilog"), str(tmp_path / "no-vvp")),
                  origin=CandidateOrigin.MODEL_GENERATED)
    example = ex.blocked_m1_record()
    for name in ("verdict", "failure_category", "candidate_origin", "rtl_screen", "schema_version", "message",
                 "checker", "policy_violations", "integrity_errors"):
        assert getattr(real, name) == getattr(example, name), name
    assert real.compile == example.compile and real.simulation == example.simulation
    assert list(run.iterdir()) == []
    wrapped = dataclasses.replace(ex.result_model_blocked(), verification=real)
    assert m.check_one_shot_result(wrapped) == []


# --- Cross-record links (one attempt) -------------------------------------------------------------


@pytest.mark.parametrize("name", list(ex.scenarios()))
def test_scenarios_are_coherent_attempts(name):
    request, response, candidate, result = ex.scenarios()[name]
    assert m.check_request(request) == [] and m.check_response(response) == []
    assert m.check_one_shot_result(result) == []
    if candidate is not None:
        assert m.check_candidate_consistency(candidate) == []
    assert m.check_attempt_links(request, response, candidate, result) == []


def test_scenarios_use_distinct_ids_and_share_one_fingerprint():
    seen = {}
    for name, (request, response, candidate, result) in ex.scenarios().items():
        for value in (request.request_id, request.run_id, request.sample_id, request.trajectory_id,
                      response.response_id, result.candidate_id):
            if value is not None:
                assert seen.setdefault(value, name) == name, f"{value} reused by {seen[value]} and {name}"
    # Same public content -> same reproducibility key, despite distinct IDs.
    assert len({s[0].fingerprint for s in ex.scenarios().values()}) == 1


def test_link_check_catches_disagreeing_records():
    request, response, candidate, result = ex.scenarios()["interface_mismatch"]
    ok_interface = dataclasses.replace(candidate, interface=InterfaceStatus.OK)
    assert any("interface stage" in p for p in m.check_attempt_links(request, response, ok_interface, result))
    other_request = ex.request(9)
    assert any("request_id" in p or "disagree" in p
               for p in m.check_attempt_links(other_request, response, candidate, result))
    unsupported = dataclasses.replace(candidate, interface=InterfaceStatus.UNSUPPORTED)
    assert any("interface stage" in p for p in m.check_attempt_links(request, response, unsupported, result))
    assert any("not supplied" in p for p in m.check_attempt_links(request, response, None, result))


def test_link_check_ties_m1_record_to_candidate_origin_and_bytes():
    request, response, candidate, result = ex.scenarios()["replayed_model_blocked"]
    claimed_team = dataclasses.replace(result.verification, candidate_origin=CandidateOrigin.TEAM_AUTHORED)
    assert any("different origin" in p for p in m.check_attempt_links(
        request, response, candidate, dataclasses.replace(result, verification=claimed_team)))
    other_bytes = dataclasses.replace(result.verification,
                                      candidate_source=m.FileRecord("x/candidate.v", "1" * 64))
    assert any("different bytes" in p for p in m.check_attempt_links(
        request, response, candidate, dataclasses.replace(result, verification=other_bytes)))


def test_link_check_ties_provider_stage_to_response():
    request, response, candidate, result = ex.scenarios()["provider_error"]
    ok_response = ex.response_ok(2)
    assert any("provider stage" in p for p in m.check_attempt_links(request, ok_response, candidate, result))


def test_replayed_model_output_equal_to_a_fixture_stays_model_generated():
    cand = ex.candidate_replayed_model()
    assert cand.candidate_sha256 == ex.candidate_reviewed().candidate_sha256  # same bytes as correct.v
    assert cand.origin is CandidateOrigin.MODEL_GENERATED and m.check_candidate_consistency(cand) == []
    forged = dataclasses.replace(cand, origin=CandidateOrigin.TEAM_AUTHORED)
    assert m.check_candidate_consistency(forged) != []


# --- Serialized examples (golden) ------------------------------------------------------------------


def test_serialized_examples_match_builder():
    """docs/contracts/generation_v1/*.json are generated by generation_examples.py.
    Regenerate with `--write` only after a deliberate, reviewed contract change."""
    expected = ex.examples()
    on_disk = {p.name for p in ex.EXAMPLES_DIR.glob("*.json")}
    assert on_disk == set(expected)
    for name, obj in expected.items():
        assert (ex.EXAMPLES_DIR / name).read_text(encoding="utf-8") == ex.render(obj), name


def test_examples_are_plain_json_with_schema_markers():
    for name in ex.examples():
        data = json.loads((ex.EXAMPLES_DIR / name).read_text(encoding="utf-8"))
        if name.startswith(("generation_request", "generation_response", "candidate", "one_shot_result")):
            assert data["generation_schema_version"] == "1", name
    blocked = json.loads((ex.EXAMPLES_DIR / "one_shot_result.model_blocked.json").read_text())
    assert blocked["verification"]["schema_version"] == "3"
    assert blocked["category"] == "execution_policy_blocked" and blocked["verdict"] == "unknown"


# --- Review M2A-R1-I2 / I3 / I4 regressions ------------------------------------------------------


def _raw_fixture():
    raw = (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_text()
    return raw, len(raw.encode("utf-8"))


def test_span_beyond_end_of_response_is_rejected():
    """M2A-R1-I2 reproduction: span [0, n+1000) with the real hash returned []."""
    raw, n = _raw_fixture()
    ext = m.ExtractionResult(ExtractionStatus.OK, m.ExtractionMethod.RAW, "review-1", 0, n + 1000,
                             m.sha256_text(raw), n + 1000)
    assert any("beyond" in p for p in m.check_extraction(ext, raw))


def test_fenced_span_beyond_end_is_rejected():
    raw = ex.raw_response_text(1)
    good = ex.extraction(1)
    n = len(raw.encode("utf-8"))
    past = dataclasses.replace(good, span_end=n + 5, candidate_size=n + 5 - good.span_start)
    assert any("beyond" in p for p in m.check_extraction(past, raw))


@pytest.mark.parametrize("change,needle", [
    ({"span_start": True}, "non-negative integers"),
    ({"span_start": -1}, "non-negative integers"),
    ({"span_end": 10.0}, "non-negative integers"),
    ({"candidate_size": "189"}, "non-negative integers"),
    ({"candidate_sha256": "not-a-hash"}, "sha256"),
])
def test_span_fields_must_be_well_typed(change, needle):
    assert any(needle in p for p in m.check_extraction(dataclasses.replace(ex.extraction(1), **change),
                                                        ex.raw_response_text(1)))


def test_valid_raw_and_fenced_spans_still_pass():
    raw, n = _raw_fixture()
    whole = m.ExtractionResult(ExtractionStatus.OK, m.ExtractionMethod.RAW, "review-1", 0, n,
                               m.sha256_text(raw), n)
    assert m.check_extraction(whole, raw) == []
    assert m.check_extraction(ex.extraction(1), ex.raw_response_text(1)) == []
    assert m.check_extraction(ex.extraction(3), ex.raw_response_text(3)) == []


def test_pinned_provenance_source_table():
    assert m.PROVENANCE_SOURCE_FOR_KIND == {
        m.ProviderKind.OFFLINE_MOCK: ProvenanceSource.MOCK_CASE,
        m.ProviderKind.OFFLINE_REPLAY: ProvenanceSource.REPLAY_RECORD,
        m.ProviderKind.LIVE: ProvenanceSource.LIVE_RESPONSE,
    }


def test_live_response_cannot_back_a_reviewed_mock_candidate():
    """M2A-R1-I3a reproduction: every validator returned [] before the fix."""
    req, rsp, cand, result = ex.scenarios()["reviewed_generation_only"]
    live = dataclasses.replace(rsp, provider_kind=m.ProviderKind.LIVE, adapter_id="anthropic-messages")
    problems = m.check_attempt_links(req, live, cand, result)
    assert any("contradicts a 'live' response" in p for p in problems)
    assert any("different adapter" in p for p in problems)


@pytest.mark.parametrize("scenario,change,needle", [
    ("reviewed_generation_only", {"adapter_id": "other-mock"}, "different adapter"),
    ("reviewed_generation_only", {"provider_kind": m.ProviderKind.OFFLINE_REPLAY, "adapter_id": "mock",
                                  "source": None}, "contradicts"),
    ("replayed_model_blocked", {"source": None}, "replay source"),
])
def test_response_and_candidate_provenance_must_agree(scenario, change, needle):
    req, rsp, cand, result = ex.scenarios()[scenario]
    assert any(needle in p for p in m.check_attempt_links(req, dataclasses.replace(rsp, **change), cand, result))


def test_replay_source_must_match_the_responses_recorded_source():
    req, rsp, cand, result = ex.scenarios()["replayed_model_blocked"]
    other = dataclasses.replace(rsp.source, source_run_ref="runs/some-other-run")
    forged = dataclasses.replace(cand, provenance=dataclasses.replace(cand.provenance, replay_source=other))
    assert any("replay source" in p for p in m.check_attempt_links(req, rsp, forged, result))


def test_embedded_verifier_record_must_be_for_the_same_task():
    """M2A-R1-I3b reproduction: an unrelated verifier task returned []."""
    req, rsp, cand, result = ex.scenarios()["replayed_model_blocked"]
    unrelated = dataclasses.replace(result, verification=dataclasses.replace(result.verification,
                                                                             task_id="unrelated_task"))
    assert any("different task" in p for p in m.check_one_shot_result(unrelated))
    assert any("different task" in p for p in m.check_attempt_links(req, rsp, cand, unrelated))


@pytest.mark.parametrize("version", ["999", "0", "", "3"])
def test_unsupported_response_schema_is_rejected(version):
    """M2A-R1-I4 reproduction: "999" returned [] before the fix. "3" is M1's
    schema, not a generation schema."""
    for response in (ex.response_ok(1), ex.response_error(2), ex.response_ok(4)):
        assert any("generation_schema_version" in p
                   for p in m.check_response(dataclasses.replace(response, generation_schema_version=version)))


def test_every_generation_document_checks_its_schema_version():
    bad = {"generation_schema_version": "999"}
    assert m.check_request(dataclasses.replace(ex.request(1), **bad)) != []
    assert m.check_response(dataclasses.replace(ex.response_ok(1), **bad)) != []
    assert m.check_candidate_consistency(dataclasses.replace(ex.candidate_reviewed(), **bad)) != []
    assert m.check_one_shot_result(dataclasses.replace(ex.result_generation_only(), **bad)) != []


# --- Review M2A-R3-I1 regressions: replay original kind/provenance consistency -------------------


def test_pinned_supported_replay_origins():
    """M2-P2 (adopted): replay-of-replay is unsupported in M2."""
    assert m.SUPPORTED_REPLAY_ORIGINS == {
        m.ProviderKind.OFFLINE_MOCK: ProvenanceSource.MOCK_CASE,
        m.ProviderKind.LIVE: ProvenanceSource.LIVE_RESPONSE,
    }


@pytest.mark.parametrize("kind", list(m.ProviderKind), ids=lambda k: k.value)
@pytest.mark.parametrize("prov", list(ProvenanceSource), ids=lambda p: p.value)
def test_every_original_kind_provenance_pair(kind, prov):
    source = dataclasses.replace(ex.replay_source_live(), original_kind=kind, original_provenance=prov)
    consistent = m.SUPPORTED_REPLAY_ORIGINS.get(kind) is prov
    assert (m.check_response_source(source) == []) is consistent


def _r3_contradictory_scenario():
    """Verbatim M2A-R3-I1 reproduction: LIVE original kind, MOCK_CASE original
    provenance, team_authored candidate. All validators returned [] before the fix."""
    req, rsp, cand, result = ex.scenarios()["reviewed_generation_only"]
    source = m.ResponseSource("runs/prior-live", "rsp-" + "f" * 32, "anthropic-messages", m.ProviderKind.LIVE,
                              "example-model", rsp.raw_sha256, ProvenanceSource.MOCK_CASE)
    rsp = dataclasses.replace(rsp, provider_kind=m.ProviderKind.OFFLINE_REPLAY, adapter_id="replay", source=source)
    cand = dataclasses.replace(cand, provenance=dataclasses.replace(
        cand.provenance, source=ProvenanceSource.REPLAY_RECORD, adapter_id="replay", replay_source=source))
    return req, rsp, cand, result


def test_r3_contradictory_live_original_is_rejected():
    req, rsp, cand, result = _r3_contradictory_scenario()
    assert cand.origin is CandidateOrigin.TEAM_AUTHORED
    assert any("contradicts original kind 'live'" in p for p in m.check_response(rsp))
    problems = m.check_candidate_consistency(cand)
    assert any("contradicts original kind 'live'" in p for p in problems)
    assert any("requires a reviewed mock case" in p for p in problems)
    assert any("always model_generated" in p for p in problems)


def test_r3_case_is_not_laundered_by_relabeling_origin():
    """Declaring the contradictory record model_generated does not make it valid:
    the source itself is still inconsistent."""
    _, rsp, cand, _ = _r3_contradictory_scenario()
    as_model = dataclasses.replace(cand, origin=CandidateOrigin.MODEL_GENERATED)
    assert any("contradicts" in p for p in m.check_candidate_consistency(as_model))


def test_mock_kind_with_live_provenance_is_rejected():
    source = dataclasses.replace(ex.replay_source_live(), original_kind=m.ProviderKind.OFFLINE_MOCK,
                                 original_adapter_id="mock")
    assert any("contradicts original kind 'offline_mock'" in p for p in m.check_response_source(source))
    cand = dataclasses.replace(ex.candidate_replayed_model(), provenance=dataclasses.replace(
        ex.candidate_replayed_model().provenance, replay_source=source))
    problems = m.check_candidate_consistency(cand)
    assert any("contradicts" in p for p in problems)


def test_replay_of_replay_is_rejected_explicitly():
    source = dataclasses.replace(ex.replay_source_live(), original_kind=m.ProviderKind.OFFLINE_REPLAY,
                                 original_provenance=ProvenanceSource.REPLAY_RECORD)
    assert any("replay-of-replay is unsupported" in p for p in m.check_response_source(source))
    rsp = dataclasses.replace(ex.response_ok(4), source=source)
    assert any("replay-of-replay" in p for p in m.check_response(rsp))


def test_valid_replay_controls_still_pass():
    # Consistent live-model replay (scenario 4) stays model_generated and valid.
    req, rsp, cand, result = ex.scenarios()["replayed_model_blocked"]
    assert m.check_response(rsp) == [] and m.check_candidate_consistency(cand) == []
    assert m.check_attempt_links(req, rsp, cand, result) == []
    # Consistent replay of a reviewed mock case may remain team_authored.
    mock_source = dataclasses.replace(ex.replay_source_live(), original_kind=m.ProviderKind.OFFLINE_MOCK,
                                      original_adapter_id="mock", original_provenance=ProvenanceSource.MOCK_CASE)
    reviewed = ex.candidate_reviewed()
    replayed = dataclasses.replace(reviewed, provenance=dataclasses.replace(
        reviewed.provenance, source=ProvenanceSource.REPLAY_RECORD, adapter_id="replay", replay_source=mock_source))
    assert m.check_response_source(mock_source) == [] and m.check_candidate_consistency(replayed) == []
    assert replayed.origin is CandidateOrigin.TEAM_AUTHORED


# --- Review M2C-R1-F1: validators report unencodable text instead of raising ------------------


def test_check_response_reports_a_lone_surrogate():
    """Reproduction: check_response raised UnicodeEncodeError."""
    rsp = dataclasses.replace(ex.response_ok(1), raw_text="module adder4;\ud800\n")
    assert m.check_response(rsp) == ["raw_text is not encodable as UTF-8"]


def test_check_request_reports_unserializable_content():
    assert m.check_request(dataclasses.replace(ex.request(1), prompt_text="x\ud800")) == [
        "request content is not canonically serializable: UnicodeEncodeError"]
    bad_task = dataclasses.replace(ex.ADDER4_TASK, description="adder \udfff")
    assert m.check_request(dataclasses.replace(ex.request(1), task=bad_task))[0].startswith(
        "request content is not canonically serializable")
    for value in (float("nan"), object()):
        problems = m.check_request(dataclasses.replace(ex.request(1), settings=(("t", value),)))
        assert problems and problems[0].startswith("request content is not canonically serializable")


def test_check_extraction_reports_unencodable_raw_text():
    assert m.check_extraction(ex.extraction(1), "x\ud800") == ["raw_text is not encodable as UTF-8"]


def test_valid_non_ascii_utf8_still_validates():
    text = "Voilà — ünïcode prose:\n```verilog\n" + (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_text() + "```\n"
    rsp = dataclasses.replace(ex.response_ok(1), raw_text=text, raw_sha256=m.sha256_text(text),
                              raw_bytes=len(text.encode("utf-8")))
    assert m.check_response(rsp) == []
    prompt = ex.PROMPT_TEXT + " — é"
    req = dataclasses.replace(ex.request(1), prompt_text=prompt, prompt_sha256=m.sha256_text(prompt),
                              fingerprint=m.request_fingerprint(
                                  ex.ADDER4_TASK, prompt_version=ex.PROMPT_VERSION, prompt_text=prompt,
                                  model_label=ex.MODEL_LABEL, max_response_bytes=ex.MAX_RESPONSE_BYTES, settings=()))
    assert m.check_request(req) == []
    for scenario in ex.scenarios().values():  # all approved examples still pass unchanged
        assert m.check_request(scenario[0]) == [] and m.check_response(scenario[1]) == []
