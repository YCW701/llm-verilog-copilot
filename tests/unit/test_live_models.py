"""Live demo L1 contracts: live schema "1" and isolated-verification schema "1".

All tests are pure and offline: no SDK, network, credential, isolation runtime or
HDL tool. Isolated results here are hand-built records, not executions; the
qualified-profile registries passed to some tests are test values, never the
module's (empty) registries.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import pytest

import live_examples as ex
from verilog_copilot import config as cfg
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot import repair_models as r

R = dataclasses.replace
LIMITS = L.PROPOSED_LIVE_LIMITS


def check_result(result):
    """The example results carry LD-D4's US$25 total (historical records, demo_v1 §10), so the
    structural tests read them as a stored-result reader does."""
    return L.check_live_result(result, spend_bounds=L.HISTORICAL_SPEND_BOUNDS)
REPO = Path(__file__).resolve().parents[2]
TEST_POLICIES = frozenset({L.EXECUTION_POLICY_VERSION})
TEST_PROFILES = frozenset({ex.PROFILE_SHA256})


def repaired():
    return ex.result_repaired()


def first_attempt():
    return repaired().attempts[0]


def with_attempts(result, *attempts, **changes):
    return R(result, attempts=tuple(attempts), **changes)


# --- module boundary and offline contracts unchanged ----------------------------------------------


def test_live_models_imports_only_models_and_repair_models():
    tree = ast.parse((REPO / "src/verilog_copilot/live_models.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module if node.module != "verilog_copilot" else
                         f"verilog_copilot.{node.names[0].name}")
    assert imported == {"__future__", "dataclasses", "math", "re", "enum", "pathlib", "typing",
                        "verilog_copilot.models", "verilog_copilot.repair_models"}


def test_importing_live_models_loads_no_sdk_tools_config_or_storage():
    code = ("import sys, verilog_copilot.live_models\n"
            "print('\\n'.join(sorted(n for n in sys.modules if n.startswith(('verilog_copilot', 'anthropic', "
            "'subprocess', 'streamlit')))))")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True)
    assert set(done.stdout.split()) == {"verilog_copilot", "verilog_copilot.models",
                                        "verilog_copilot.repair_models", "verilog_copilot.live_models"}


def test_offline_contracts_keep_their_meaning():
    """L1 is additive: offline repair still allows only the mock, the M2 config
    only mock/replay, and the offline trajectory deadline stays 180 s."""
    assert r.REPAIR_ALLOWED_PROVIDERS == {"mock": m.ProviderKind.OFFLINE_MOCK}
    assert set(cfg.ALLOWED_PROVIDERS) == {"mock", "replay"}
    assert r.DEFAULT_REPAIR_LIMITS.trajectory_deadline_s == 180.0 and LIMITS.trajectory_deadline_s == 600.0
    assert r.REPAIRABLE_CATEGORIES[m.FailureCategory.COMPILE_ERROR.value]


def test_model_label_pattern_matches_config():
    assert L._MODEL_LABEL_RE.pattern == cfg._MODEL_LABEL_RE.pattern


# --- profile, settings, request and response identity --------------------------------------------


def test_selected_profile_is_c19():
    assert (L.SELECTED_PROFILE.provider, L.SELECTED_PROFILE.model, L.SELECTED_PROFILE.effort) == (
        "anthropic", "claude-opus-5-5", "high")
    assert L.check_live_profile(L.SELECTED_PROFILE) == []


@pytest.mark.parametrize("field_name,value", [("model", "claude-sonnet-5-5"), ("effort", "medium"),
                                              ("provider", "other"), ("api", "completions")])
def test_other_profile_values_are_rejected_not_substituted(field_name, value):
    problems = L.check_live_profile(R(L.SELECTED_PROFILE, **{field_name: value}))
    assert problems and field_name in problems[0]


def test_live_settings_are_an_exact_allowlist():
    assert L.live_settings(LIMITS) == (("effort", "high"), ("max_output_tokens", 8192))
    assert L.check_live_settings(L.live_settings(LIMITS), LIMITS) == []


@pytest.mark.parametrize("settings,needle", [
    ((("effort", "high"), ("max_output_tokens", 8192), ("temperature", 0.2)), "temperature"),
    ((("effort", "high"), ("max_output_tokens", 8192), ("top_p", 0.9)), "top_p"),
    ((("effort", "high"), ("max_output_tokens", 8192), ("thinking", "disabled")), "thinking"),
    ((("max_output_tokens", 8192), ("effort", "high")), "in that order"),
    ((("effort", "high"),), "exactly"),
    ((("effort", "low"), ("max_output_tokens", 8192)), "selected effort"),
    ((("effort", "high"), ("max_output_tokens", 9000)), "max_output_tokens"),
    ([("effort", "high")], "tuple"),
])
def test_unsupported_or_altered_settings_are_rejected(settings, needle):
    problems = L.check_live_settings(settings, LIMITS)
    assert problems and needle in problems[0]


def test_live_request_identity_is_covered_by_the_existing_fingerprint():
    request = ex.live_request()
    assert m.check_request(request) == []
    assert L.check_live_request_identity(request.model_label, request.settings, request.max_response_bytes,
                                         LIMITS) == []
    other = m.request_fingerprint(request.task, prompt_version=request.prompt_version,
                                  prompt_text=request.prompt_text, model_label=request.model_label,
                                  max_response_bytes=request.max_response_bytes,
                                  settings=(("effort", "medium"), ("max_output_tokens", 8192)))
    assert other != request.fingerprint
    assert L.check_live_request_identity("offline-mock", request.settings, request.max_response_bytes, LIMITS)


def test_live_response_rules():
    response = ex.live_response()
    assert L.check_live_response(response, LIMITS) == [] and response.usage is None
    assert L.check_live_response(R(response, usage=m.Usage(10, 20, True)), LIMITS)
    assert L.check_live_response(R(response, usage=m.Usage(10, 9000, False)), LIMITS)
    assert L.check_live_response(R(response, usage=m.Usage(10, 20, False)), LIMITS) == []
    assert L.check_live_response(R(response, model_label="claude-sonnet-5-5"), LIMITS)
    assert L.check_live_response(R(response, provider_kind=m.ProviderKind.OFFLINE_MOCK), LIMITS)
    small = R(LIMITS, max_response_bytes=64, max_candidate_bytes=64)
    assert any("raw_bytes" in p for p in L.check_live_response(response, small))


def test_live_candidate_reuses_the_repair_candidate_and_stays_model_generated():
    candidate = ex.live_candidate()
    assert r.check_repair_candidate(candidate) == []
    assert r.check_repair_candidate(R(candidate, origin=m.CandidateOrigin.TEAM_AUTHORED))


# --- limits and spend ------------------------------------------------------------------------------


def test_proposed_limits_are_valid_and_retain_offline_byte_limits():
    assert L.check_live_limits(LIMITS) == []
    for name in ("max_feedback_entries", "max_feedback_bytes", "max_stream_bytes", "max_artifact_bytes",
                 "terminal_reserve_bytes", "max_task_bytes", "max_prompt_bytes", "max_response_bytes",
                 "max_candidate_bytes"):
        assert getattr(LIMITS, name) == getattr(r.DEFAULT_REPAIR_LIMITS, name)
    assert (LIMITS.max_inference_calls, LIMITS.max_repairs, LIMITS.transport_retries, LIMITS.max_input_tokens,
            LIMITS.max_output_tokens, LIMITS.inference_timeout_s) == (3, 2, 0, 16384, 8192, 90.0)


@pytest.mark.parametrize("name", L._LIVE_INT_LIMITS + L._LIVE_TIME_LIMITS)
def test_limits_cannot_be_raised(name):
    raised = getattr(LIMITS, name) + 1
    assert any(name in p for p in L.check_live_limits(R(LIMITS, **{name: raised})))


@pytest.mark.parametrize("changes,needle", [
    (dict(transport_retries=True), "transport_retries"),
    (dict(max_inference_calls=2), "max_repairs + 1"),
    (dict(max_token_count_calls=2), "max_token_count_calls"),
    (dict(trajectory_deadline_s=60.0), "inference_timeout_s"),
    (dict(trajectory_deadline_s=float("nan")), "trajectory_deadline_s"),
    (dict(max_transport_bytes=1024), "max_transport_bytes"),
])
def test_inconsistent_limits_are_rejected(changes, needle):
    assert any(needle in p for p in L.check_live_limits(R(LIMITS, **changes)))


def test_limits_can_be_lowered():
    assert L.check_live_limits(R(LIMITS, max_repairs=0, max_inference_calls=1, max_token_count_calls=1,
                                 trajectory_deadline_s=300.0)) == []


def test_live_and_offline_limit_types_are_not_interchangeable():
    assert "expected RepairLimits" in r.check_repair_limits(LIMITS)[0]
    assert "expected LiveLimits" in L.check_live_limits(r.DEFAULT_REPAIR_LIMITS)[0]


def test_worst_case_reservation_matches_the_plan():
    worst = L.worst_case_inference_microusd(LIMITS, L.PricingSnapshot())
    assert worst == 688_128  # about US$0.69 for 3 x (16,384 in + 8,192 out) at $4 / $20 per Mtok
    assert L.check_spend_policy(L.PROPOSED_SPEND_POLICY, LIMITS) == []
    assert L.usage_estimate_microusd(1000, 500, L.PricingSnapshot()) == 14_000


@pytest.mark.parametrize("changes,needle", [
    (dict(trajectory_reservation_microusd=600_000), "worst-case"),
    (dict(session_ceiling_microusd=500_000), "trajectory <= session"),
    (dict(development_ceiling_microusd=30_000_000), "current new-run bound (20000000 µUSD)"),
    (dict(development_ceiling_microusd=20_000_001), "current new-run bound"),
    (dict(trajectory_reservation_microusd=1.5), "integer"),
    (dict(pricing=L.PricingSnapshot(model="other")), "pricing.model"),
    (dict(pricing=L.PricingSnapshot(checked_on="Nov 23")), "checked_on"),
])
def test_spend_policy_rules(changes, needle):
    assert any(needle in p for p in L.check_spend_policy(R(L.PROPOSED_SPEND_POLICY, **changes), LIMITS))


# --- configuration -------------------------------------------------------------------------------


def test_example_configs_and_loader_round_trip():
    # V1-B (declared change): the L1 example configs carry LD-D4's US$25 total, so a new run refuses them
    # (demo_v1 contract §10 item 6). With the current spend policy they round-trip as before.
    for name in ("live_config.generate_only.json", "live_config.verify_isolated.json"):
        data = json.loads((ex.EXAMPLES_DIR / name).read_text(encoding="utf-8"))
        assert data["spend"]["development_ceiling_microusd"] == 25_000_000
        with pytest.raises(L.LiveConfigError) as err:
            L.load_live_config(data)
        assert err.value.problems == [
            "spend.development_ceiling_microusd must be a positive integer no larger than the current new-run "
            "bound (20000000 µUSD)"]
        data["spend"] = m.to_jsonable(L.CURRENT_SPEND_POLICY)
        assert L.load_live_config(data) == R(ex.examples()[name], spend=L.CURRENT_SPEND_POLICY)
    assert L.load_live_config({"task_id": "adder4", "mode": "generate_only", "output_dir": "runs/x"}) == \
        L.LiveRunConfig("adder4", L.LiveMode.GENERATE_ONLY, Path("runs/x"))


@pytest.mark.parametrize("data,needle", [
    ({"mode": "verify_isolated"}, "execution_profile_id"),
    ({"execution_profile_id": "example-icarus-worker"}, "takes no execution profile"),
    ({"fixture_sequence_id": "pass-first"}, "not a fixture sequence"),
    ({"mock_case_id": "fenced-correct"}, "not a fixture sequence"),
    ({"task_id": "other"}, "task_id"),
    ({"mode": "verify"}, "mode must be"),
    ({"provider": "mock"}, "unknown fields"),
    ({"profile": {"model": "claude-sonnet-5-5"}}, "profile.model"),
    ({"limits": {"max_repairs": 3, "max_inference_calls": 4}}, "max_repairs"),
    ({"limits": {"surprise": 1}}, "limits has unknown fields"),
    ({"spend": {"pricing": {"model": "other"}}}, "pricing.model"),
    ({"output_dir": ""}, "output_dir"),
])
def test_loader_rejects_invalid_configuration(data, needle):
    base = {"task_id": "adder4", "mode": "generate_only", "output_dir": "runs/x"}
    with pytest.raises(L.LiveConfigError) as err:
        L.load_live_config({**base, **data})
    assert any(needle in p for p in err.value.problems), err.value.problems


@pytest.mark.parametrize("data", [{"api_key": "sk-ant-0123456789abcdef"},
                                  {"limits": {"ANTHROPIC_API_KEY": "sk-ant-0123456789abcdef"}},
                                  {"authorization": "Bearer sk-ant-0123456789abcdef"},
                                  {"spend": {"pricing": {"client_secret": "sk-ant-0123456789abcdef"}}}])
def test_credentials_are_refused_without_echoing_the_value(data):
    base = {"task_id": "adder4", "mode": "generate_only", "output_dir": "runs/x"}
    with pytest.raises(L.LiveConfigError) as err:
        L.load_live_config({**base, **data})
    assert "backend environment" in str(err.value) and "sk-ant-" not in str(err.value)
    assert L.CREDENTIAL_ENV_VAR == "ANTHROPIC_API_KEY"


def test_no_live_record_has_a_credential_field():
    for cls in (L.LiveRunConfig, L.LiveLimits, L.SpendPolicy, L.PricingSnapshot, L.LiveModelProfile,
                L.ExecutionProfile, L.ExecutionReceipt, L.IsolatedVerificationResult, L.LiveAttempt, L.LiveResult):
        assert not [f.name for f in dataclasses.fields(cls) if L._CREDENTIAL_KEY_RE.search(f.name)], cls


def test_live_and_offline_configs_are_not_interchangeable():
    assert "expected RepairConfig" in r.check_repair_config(ex.config_generate_only())[0]
    offline = r.RepairConfig("adder4", "mock", "offline-mock", Path("runs/x"), "pass-first")
    assert "expected LiveRunConfig" in L.check_live_config(offline)[0]


def test_secret_scan_names_patterns_without_returning_matches():
    leaked = R(ex.isolated_blocked(), message="debug: x-api-key: sk-ant-abcdefghijklmnop")
    problems = L.secret_like_problems(leaked)
    assert {"credential-like text found: anthropic_key", "credential-like text found: x_api_key_header"} <= \
        set(problems)
    assert all("sk-ant-" not in p for p in problems)
    assert all(L.secret_like_problems(obj) == [] for obj in ex.examples().values())


# --- execution gate and isolated evidence ----------------------------------------------------------


def test_registries_hold_only_the_ld_d5_policy_and_profile():
    """LD-D5 (November 30, 2026) adopted policy "1" and one daemon-bound profile.
    The placeholder example profile is still refused; without an adopted policy
    the gate refuses first, as in L1."""
    assert L.ADOPTED_EXECUTION_POLICIES == frozenset({"1"})
    assert L.QUALIFIED_EXECUTION_PROFILES == frozenset(
        {"f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952"})
    assert L.execution_gate(ex.PROFILE) is L.IsolationBlockedReason.PROFILE_UNQUALIFIED
    assert L.execution_gate(None) is L.IsolationBlockedReason.RUNTIME_UNAVAILABLE
    empty = frozenset()
    assert L.execution_gate(ex.PROFILE, adopted_policies=empty, qualified_profiles=empty) \
        is L.IsolationBlockedReason.NO_ADOPTED_POLICY


def test_execution_gate_order():
    gate = L.execution_gate
    assert gate(None, adopted_policies=TEST_POLICIES) is L.IsolationBlockedReason.RUNTIME_UNAVAILABLE
    assert gate(ex.PROFILE, adopted_policies=TEST_POLICIES) is L.IsolationBlockedReason.PROFILE_UNQUALIFIED
    assert gate(ex.PROFILE, adopted_policies=TEST_POLICIES, qualified_profiles=TEST_PROFILES) is None
    weakened = R(ex.PROFILE, network="bridge")
    assert gate(weakened, adopted_policies=TEST_POLICIES,
                qualified_profiles=frozenset({L.execution_profile_sha256(weakened)})) is \
        L.IsolationBlockedReason.PROFILE_UNQUALIFIED


@pytest.mark.parametrize("changes,needle", [
    (dict(network="bridge"), "network"), (dict(read_only_root=False), "read_only_root"),
    (dict(run_as_non_root=1), "run_as_non_root"), (dict(drop_all_capabilities=False), "drop_all_capabilities"),
    (dict(no_new_privileges=False), "no_new_privileges"), (dict(seccomp="unconfined"), "seccomp"),
    (dict(mounts=("candidate", "trusted", "scratch", "home")), "mounts"),
    (dict(inherited_env=("ANTHROPIC_API_KEY",)), "environment"),
    (dict(memory_bytes=1024 ** 3), "memory_bytes"), (dict(swap_bytes=1), "swap_bytes"),
    (dict(pids_limit=65), "pids_limit"), (dict(scratch_bytes=1024 ** 3), "scratch_bytes"),
    (dict(cpus=2.0), "cpus"), (dict(image_digest="latest"), "image_digest"),
    (dict(policy_version="0"), "policy_version"), (dict(runtime="a\nb"), "runtime"),
])
def test_execution_profile_targets(changes, needle):
    assert L.check_execution_profile(ex.PROFILE) == []
    assert any(needle in p for p in L.check_execution_profile(R(ex.PROFILE, **changes)))


@pytest.mark.parametrize("changes,needle", [
    (dict(staged_candidate_sha256="0" * 64), "staged"),
    (dict(trusted_files_after=(m.FileRecord("trusted/tb_adder4.v", "1" * 64),)), "trusted files changed"),
    (dict(imported_files=(m.FileRecord("sim.vvp", "1" * 64),)), "imported_files"),
    (dict(trusted_files=(m.FileRecord("/abs/tb.v", "1" * 64),), trusted_files_after=(
        m.FileRecord("/abs/tb.v", "1" * 64),)), "trusted_files"),
    (dict(issued_by="provider"), "host"),
    (dict(policy_version="2"), "policy_version"),
])
def test_receipt_rules(changes, needle):
    receipt = ex.isolated_pass().receipt
    assert L.check_execution_receipt(receipt) == []
    assert any(needle in p for p in L.check_execution_receipt(R(receipt, **changes)))


@pytest.mark.parametrize("field_name", ["network_disabled", "read_only_root", "run_as_non_root",
                                        "capabilities_dropped", "no_new_privileges"])
def test_receipt_requires_enforced_controls(field_name):
    receipt = ex.isolated_pass().receipt
    weakened = R(receipt, enforced=R(receipt.enforced, **{field_name: False}))
    assert any(field_name in p for p in L.check_execution_receipt(weakened))


def test_every_m1_category_has_an_isolated_rule():
    assert set(L._ISOLATED_OUTCOMES) == set(m.FailureCategory)


def test_examples_validate():
    for name in ("blocked", "compile_error", "pass"):
        assert L.check_isolated_result(ex.examples()[f"isolated_verification.{name}.json"], expected_checks=256) == []


def _process_with(result, stage, **changes):
    stage_result = getattr(result, stage)
    return R(result, **{stage: m.StageResult(stage_result.status, stage_result.tool_version,
                                             R(stage_result.process, **changes))})


@pytest.mark.parametrize("make,needle", [
    (lambda: R(ex.isolated_blocked(), receipt=ex.isolated_pass().receipt), "no receipt"),
    (lambda: R(ex.isolated_blocked(), compile=ex.isolated_pass().compile), "compile status"),
    (lambda: R(ex.isolated_blocked(), rtl_screen=m.StageStatus.OK), "gate precedes"),
    (lambda: R(ex.isolated_blocked(), blocked_reason=None), "blocked reason"),
    (lambda: R(ex.isolated_pass(), receipt=None), "receipt"),
    (lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, cleanup_ok=False)), "cleanup"),
    (lambda: _process_with(ex.isolated_pass(), "simulation", capture_errors=["disk full"]), "contradicts"),
    (lambda: _process_with(ex.isolated_pass(), "compile", exit_code=None, signal=9), "contradicts"),  # canonical kill
    (lambda: R(ex.isolated_pass(), checker=m.CheckerSummary(m.Verdict.PASS, m.FailureCategory.NONE, 1, 255, 0,
                                                            256, "")), "every expected check"),
    (lambda: R(ex.isolated_pass(), verdict=m.Verdict.FAIL), "verdict"),
    (lambda: R(ex.isolated_pass(), candidate_sha256="0" * 64), "different candidate bytes"),
    (lambda: R(ex.isolated_pass(), simulation=m.StageResult()), "simulation status"),
    (lambda: R(ex.isolated_compile_error(), simulation=ex.isolated_pass().simulation), "simulation status"),
    (lambda: R(ex.isolated_pass(), failure_category=m.FailureCategory.TEST_MISMATCH, verdict=m.Verdict.FAIL),
     "matching checker summary"),
    (lambda: R(ex.isolated_pass(), failure_category=m.FailureCategory.TEST_MISMATCH, verdict=m.Verdict.FAIL,
               checker=m.CheckerSummary(m.Verdict.FAIL, m.FailureCategory.TEST_MISMATCH, 1, 256, 0, 256, "")),
     "at least one error"),
    (lambda: R(ex.isolated_pass(), rtl_screen=m.StageStatus.FAILED), "admission screen"),
    (lambda: R(ex.isolated_pass(), isolated_schema_version="3"), "isolated_schema_version"),
])
def test_inconsistent_isolated_results_are_rejected(make, needle):
    assert any(needle in p for p in L.check_isolated_result(make(), expected_checks=256))


def test_infrastructure_outcomes_absorb_capture_and_cleanup_failures():
    broken = _process_with(ex.isolated_pass(), "simulation", capture_errors=["disk full"])
    broken = R(broken, simulation=R(broken.simulation, status=m.StageStatus.TOOL_ERROR))
    infra = R(broken, verdict=m.Verdict.UNKNOWN, failure_category=m.FailureCategory.INFRASTRUCTURE_ERROR,
              checker=None)
    assert L.check_isolated_result(infra) == []
    no_cleanup = R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, cleanup_ok=False))
    assert L.check_isolated_result(R(no_cleanup, verdict=m.Verdict.UNKNOWN, checker=None,
                                     failure_category=m.FailureCategory.INFRASTRUCTURE_ERROR)) == []


def test_isolated_and_m1_records_are_not_interchangeable():
    m1 = ex.isolated_pass()
    assert "expected IsolatedVerificationResult" in L.check_isolated_result(object())[0]
    attempt = r.RepairAttempt(0, r.AttemptOutcome.COMPLETED, "req-1", "0" * 64, "rsp-1", "cand-1", None, "0" * 64,
                              m.CandidateOrigin.TEAM_AUTHORED, (), m.GenerationStage.VERIFICATION, m.Verdict.PASS,
                              "none", verification=m1)
    assert any("verification must be a VerificationResult" in p for p in r.check_repair_attempt(attempt))


HOST = dict(trusted_files=ex.TRUSTED, expected_checks=256, profile=ex.PROFILE)
GRANTED = dict(adopted_policies=TEST_POLICIES, qualified_profiles=TEST_PROFILES)


def authority(result, **changes):
    args = {"candidate_sha256": result.candidate_sha256, **HOST, **GRANTED, **changes}
    return L.isolated_authority_problems(result, **args)


def test_authority_needs_host_values_and_both_registries():
    result = ex.isolated_pass()
    empty = frozenset()
    problems = L.isolated_authority_problems(result, candidate_sha256=result.candidate_sha256, **HOST,
                                             adopted_policies=empty, qualified_profiles=empty)
    assert {"the receipt's policy version is not the adopted policy of the host profile",
            "the host profile is not qualified"} <= set(problems)
    # With the LD-D5 registries the policy is adopted, but the placeholder profile is still not qualified.
    problems = L.isolated_authority_problems(result, candidate_sha256=result.candidate_sha256, **HOST)
    assert "the host profile is not qualified" in problems
    assert "the receipt's policy version is not the adopted policy of the host profile" not in problems
    assert authority(result) == []
    assert authority(result, candidate_sha256="0" * 64)
    assert authority(result, trusted_files=(m.FileRecord("trusted/tb_adder4.v", "2" * 64),))
    assert authority(result, expected_checks=255)
    assert authority(result, expected_checks=0) == ["expected_checks must be the trusted checker's positive count"]


# --- repairability -------------------------------------------------------------------------------


def test_live_repairability_needs_evidence_host_context_and_both_registries():
    attempt = first_attempt()
    assert L.has_repairable_live_evidence(attempt)
    assert not L.is_live_repairable(attempt)  # no host context (and an unqualified example profile)
    assert not L.is_live_repairable(attempt, **HOST)  # L1 registries
    assert not L.is_live_repairable(attempt, adopted_policies=TEST_POLICIES, **HOST)
    assert not L.is_live_repairable(attempt, **GRANTED)  # registries but no host context
    assert L.is_live_repairable(attempt, **HOST, **GRANTED)
    assert not L.is_live_repairable(attempt, **{**HOST, "profile": R(ex.PROFILE, memory_bytes=256 * 1024 * 1024)},
                                    **GRANTED)


def _isolated_with(attempt, **changes):
    return R(attempt, isolated=R(attempt.isolated, **changes))


@pytest.mark.parametrize("make", [
    lambda a: R(a, origin=None),
    lambda a: R(a, origin=m.CandidateOrigin.TEAM_AUTHORED),
    lambda a: _isolated_with(a, candidate_origin=m.CandidateOrigin.TEAM_AUTHORED),
    lambda a: _isolated_with(a, receipt=R(a.isolated.receipt, candidate_sha256="0" * 64,
                                          staged_candidate_sha256="0" * 64)),
    lambda a: _isolated_with(a, receipt=None),
    lambda a: R(a, category="compile_timeout"),
    lambda a: R(a, verdict=m.Verdict.UNKNOWN),
    lambda a: R(a, outcome=r.AttemptOutcome.HALTED),
    lambda a: R(a, isolated=None),
])
def test_altered_evidence_is_not_repairable(make):
    assert not L.is_live_repairable(make(first_attempt()), **HOST, **GRANTED)


def test_blocked_and_passing_attempts_are_not_repairable():
    assert not L.is_live_repairable(ex.result_execution_blocked().attempts[0], **HOST, **GRANTED)
    assert not L.is_live_repairable(repaired().attempts[1], **HOST, **GRANTED)


def test_offline_is_repairable_still_rejects_model_generated_verification():
    """The live path does not widen the offline rule (M3-P3)."""
    verification = m.VerificationResult(
        "adder4", m.FileRecord("candidate.v", "a" * 64), m.FileRecord("copy/candidate.v", "a" * 64), [],
        m.StageResult(m.StageStatus.FAILED), m.StageResult(), m.Verdict.FAIL, m.FailureCategory.COMPILE_ERROR, "",
        "2026-11-23T00:00:00+00:00", 0.1, candidate_origin=m.CandidateOrigin.MODEL_GENERATED,
        rtl_screen=m.StageStatus.OK)
    attempt = r.RepairAttempt(0, r.AttemptOutcome.COMPLETED, "req-1", "0" * 64, "rsp-1", "cand-1", None, "a" * 64,
                              m.CandidateOrigin.MODEL_GENERATED, ex._stages(
                                  m.GenerationStage.VERIFICATION, m.StageStatus.OK, "compile_error"),
                              m.GenerationStage.VERIFICATION, m.Verdict.FAIL, "compile_error",
                              verification=verification)
    assert not r.is_repairable(attempt)


# --- attempts and results ------------------------------------------------------------------------


def test_example_results_validate():
    for name in ("generate_only", "execution_blocked", "repaired"):
        assert check_result(ex.examples()[f"live_result.{name}.json"]) == [], name


def test_stop_reasons_extend_offline_reasons_and_differ_from_categories():
    assert {s.value for s in r.RepairStopReason} < {s.value for s in L.LiveStopReason}
    categories = {c.value for c in m.FailureCategory} | {c.value for c in m.GenerationCategory}
    assert not categories & {s.value for s in L.LiveStopReason}


def test_mode_rules():
    generate_only = ex.result_generate_only()
    assert check_result(R(generate_only, mode=L.LiveMode.VERIFY_ISOLATED))
    blocked = ex.result_execution_blocked()
    assert any("one attempt and no isolated record" in p
               for p in check_result(R(blocked, mode=L.LiveMode.GENERATE_ONLY)))


@pytest.mark.parametrize("make,needle", [
    (lambda res: R(res, stop_reason=L.LiveStopReason.REPAIR_BUDGET_EXHAUSTED), "stop_reason"),
    (lambda res: with_attempts(res, res.attempts[0], R(res.attempts[1], parent_candidate_id="cand-other")),
     "parent"),
    (lambda res: with_attempts(res, ex.result_execution_blocked().attempts[0], R(
        res.attempts[1], parent_candidate_id=ex.result_execution_blocked().attempts[0].candidate_id)),
     "without repairable isolated evidence"),
    (lambda res: R(res, inference_calls=3), "inference_calls"),
    (lambda res: R(res, token_count_calls=1), "token_count_calls"),
    (lambda res: R(res, transport_retries=1), "transport_retries"),
    (lambda res: R(res, final_verdict=m.Verdict.UNKNOWN), "final"),
    (lambda res: R(res, usage_input_tokens=0, usage_output_tokens=0), "usage totals"),
    (lambda res: R(res, estimated_microusd=0), "estimated_microusd"),
    (lambda res: R(res, reserved_microusd=0), "reserved_microusd"),
    (lambda res: with_attempts(res, res.attempts[0], R(res.attempts[1], isolated_ref="elsewhere/x.json")),
     "layout path"),
    (lambda res: R(res, profile=R(L.SELECTED_PROFILE, effort="max")), "profile.effort"),
])
def test_inconsistent_results_are_rejected(make, needle):
    problems = check_result(make(repaired()))
    assert any(needle in p for p in problems), problems


def test_usage_totals_and_estimate_follow_reported_usage():
    res = repaired()
    a0, a1 = (R(a, usage=m.Usage(1000, 500, False)) for a in res.attempts)
    full = with_attempts(res, a0, a1, usage_input_tokens=2000, usage_output_tokens=1000,
                         estimated_microusd=L.usage_estimate_microusd(2000, 1000, L.PricingSnapshot()))
    assert check_result(full) == []
    partial = with_attempts(res, a0, R(a1, usage=m.Usage(None, 500, False)), usage_input_tokens=None,
                            usage_output_tokens=1000, estimated_microusd=None)
    assert check_result(partial) == []


@pytest.mark.parametrize("make,needle", [
    (lambda a: R(a, token_count_calls=0, counted_input_tokens=None), "input-token count"),
    (lambda a: R(a, counted_input_tokens=LIMITS.max_input_tokens + 1), "max_input_tokens"),
    (lambda a: R(a, origin=m.CandidateOrigin.TEAM_AUTHORED), "always model_generated"),
    (lambda a: R(a, usage=m.Usage(1, 1, True)), "never simulated"),
    (lambda a: R(a, stages=a.stages[:-1]), "every generation stage"),
    (lambda a: R(a, isolated_ref="/abs/isolated.json"), "safe relative"),
    (lambda a: R(a, attempt_index=3), "attempt_index"),
])
def test_inconsistent_attempts_are_rejected(make, needle):
    problems = L.check_live_attempt(make(first_attempt()))
    assert any(needle in p for p in problems), problems


def test_not_invoked_and_halted_attempts():
    res = repaired()
    not_sent = R(res.attempts[1], outcome=r.AttemptOutcome.NOT_INVOKED, response_id=None, candidate_id=None,
                 candidate_sha256=None, origin=None, stages=tuple(R(s, status=m.StageStatus.NOT_RUN, category=None)
                                                                  for s in res.attempts[1].stages),
                 terminal_stage=None, verdict=None, category=None, isolated=None, isolated_ref=None,
                 counted_input_tokens=LIMITS.max_input_tokens + 5)
    prompt_stop = with_attempts(res, res.attempts[0], not_sent, stop_reason=L.LiveStopReason.PROMPT_BUDGET_EXCEEDED,
                                final_verdict=m.Verdict.FAIL, final_category="compile_error",
                                final_candidate_id=res.attempts[0].candidate_id, inference_calls=1,
                                repairs_invoked=0, prepared_not_invoked=1)
    assert check_result(prompt_stop) == []
    stages = tuple(R(s, status=m.StageStatus.OK if i < 5 else m.StageStatus.NOT_RUN, category=None)
                   for i, s in enumerate(res.attempts[1].stages))
    repeat = R(res.attempts[1], outcome=r.AttemptOutcome.HALTED, stages=stages, terminal_stage=None, verdict=None,
               category=None, isolated=None, isolated_ref=None, halt_reason=L.LiveStopReason.REPEATED_CANDIDATE,
               repeat_of_candidate_id=res.attempts[0].candidate_id,
               candidate_sha256=res.attempts[0].candidate_sha256)  # a repeat has the earlier bytes (M3L1-R1-I5)
    halted = with_attempts(res, res.attempts[0], repeat, stop_reason=L.LiveStopReason.REPEATED_CANDIDATE,
                           final_verdict=m.Verdict.FAIL, final_category="compile_error",
                           final_candidate_id=res.attempts[0].candidate_id)
    assert check_result(halted) == []
    assert L.check_live_attempt(R(repeat, repeat_of_candidate_id=None))


def test_credential_text_in_a_result_is_reported():
    res = repaired()
    leaked = with_attempts(res, res.attempts[0], _isolated_with(res.attempts[1], message="sk-ant-abcdefghijk1"))
    assert "credential-like text found: anthropic_key" in check_result(leaked)


# --- layout and record-family dispatch -----------------------------------------------------------


def test_layout_is_separate_from_offline_verification_records():
    assert L.live_attempt_dir("adder4", "smp-1", 2) == r.repair_attempt_dir("adder4", "smp-1", 2)
    assert L.isolated_verification_ref("adder4", "smp-1", 0).endswith("/attempts/000/isolated_verification.json")
    assert r.REPAIR_VERIFICATION_DIR not in (*L.LIVE_ATTEMPT_FILES.values(), L.LIVE_ISOLATED_DIR)
    with pytest.raises(ValueError):
        L.live_attempt_dir("adder4", "../x", 0)


EXPECTED_FAMILIES = {
    "live_config.generate_only.json": None, "live_config.verify_isolated.json": None,
    "execution_profile.example.json": None,
    "generation_request.live.json": L.RecordFamily.GENERATION,
    "generation_response.live.json": L.RecordFamily.GENERATION,
    "candidate.live.json": L.RecordFamily.REPAIR,
    "isolated_verification.blocked.json": L.RecordFamily.ISOLATED,
    "isolated_verification.compile_error.json": L.RecordFamily.ISOLATED,
    "isolated_verification.pass.json": L.RecordFamily.ISOLATED,
    "live_result.generate_only.json": L.RecordFamily.LIVE,
    "live_result.execution_blocked.json": L.RecordFamily.LIVE,
    "live_result.repaired.json": L.RecordFamily.LIVE,
}


def _family(path: Path):
    try:
        return L.record_family(json.loads(path.read_text(encoding="utf-8")))
    except L.RecordFamilyError as exc:
        assert "no schema tag" in str(exc)
        return None


def test_every_example_dispatches_to_its_family():
    assert set(EXPECTED_FAMILIES) == set(ex.examples())
    for name, family in EXPECTED_FAMILIES.items():
        assert _family(ex.EXAMPLES_DIR / name) is family, name


def test_legacy_examples_keep_their_family():
    legacy = REPO / "docs/contracts/generation_v1"
    families = {p.name: _family(p) for p in legacy.glob("*.json")}
    assert {n for n, f in families.items() if f is None} == {
        "generation_config.mock.json", "provider_capabilities.mock.json", "task_spec.adder4.json"}
    assert {f for f in families.values() if f is not None} == {L.RecordFamily.GENERATION}
    assert L.record_family(json.loads(json.dumps(m.to_jsonable(m.VerificationResult(
        "adder4", m.FileRecord("a", None), m.FileRecord("b", None), [], m.StageResult(), m.StageResult(),
        m.Verdict.UNKNOWN, m.FailureCategory.EXECUTION_POLICY_BLOCKED, "", "", 0.0))))) is \
        L.RecordFamily.M1_VERIFICATION


@pytest.mark.parametrize("data,needle", [
    ({"live_schema_version": "1", "repair_schema_version": "1"}, "ambiguous"),
    ({"live_schema_version": "2"}, "unsupported"),
    ({"schema_version": "2"}, "unsupported"),
    ({"isolated_schema_version": 1}, "unsupported"),
    ({}, "no schema tag"),
    ([], "JSON object"),
])
def test_dispatch_refuses_unknown_or_ambiguous_records(data, needle):
    with pytest.raises(L.RecordFamilyError, match=needle):
        L.record_family(data)


# --- golden examples -----------------------------------------------------------------------------


def test_serialized_examples_match_builder():
    expected = ex.examples()
    assert {p.name for p in ex.EXAMPLES_DIR.glob("*.json")} == set(expected)
    for name, obj in expected.items():
        assert (ex.EXAMPLES_DIR / name).read_text(encoding="utf-8") == ex.render(obj), name


def test_examples_carry_no_invented_usage_or_qualification():
    for name, obj in ex.examples().items():
        data = json.loads(ex.render(obj))
        if "usage" in data:
            assert data["usage"] is None, name
        for attempt in data.get("attempts", []):
            assert attempt["usage"] is None, name
    assert ex.PROFILE_SHA256 not in L.QUALIFIED_EXECUTION_PROFILES


# --- review R1 regressions (M3L1-R1-I1..I5) ------------------------------------------------------
#
# Each negative mirrors a reviewer probe in docs/reviews/M3L1_CONTRACTS_REVIEW_R1.md. Two call sites
# are adapted: M1's CheckerSummary names the marker count ``result_lines`` (the probe's
# ``marker_count`` does not exist on that unchanged type), and isolated_authority_problems now
# requires the host's trusted checker count and selected profile.


def _with_process(result, stage, **changes):
    s = getattr(result, stage)
    return R(result, **{stage: R(s, process=R(s.process, **changes))})


def mismatch():
    v = ex.isolated_pass()
    return R(v, verdict=m.Verdict.FAIL, failure_category=m.FailureCategory.TEST_MISMATCH,
             checker=m.CheckerSummary(m.Verdict.FAIL, m.FailureCategory.TEST_MISMATCH, 1, 256, 120, 256, ""))


def _timeout(stage):
    v = ex.isolated_pass() if stage == "simulation" else ex.isolated_compile_error()
    v = _with_process(v, stage, timed_out=True, signal=9, exit_code=None)
    v = R(v, **{stage: R(getattr(v, stage), status=m.StageStatus.TIMEOUT)})
    category = m.FailureCategory.SIMULATION_TIMEOUT if stage == "simulation" else m.FailureCategory.COMPILE_TIMEOUT
    return R(v, verdict=m.Verdict.UNKNOWN, failure_category=category, checker=None)


@pytest.mark.parametrize("make", [
    lambda: _with_process(ex.isolated_pass(), "compile", exit_code=7),
    lambda: _with_process(ex.isolated_pass(), "simulation", exit_code=1),
    lambda: _with_process(ex.isolated_pass(), "simulation", timed_out=True, signal=9, exit_code=None),
    lambda: R(ex.isolated_pass(), checker=R(ex.isolated_pass().checker, result_lines=0)),
    lambda: R(ex.isolated_pass(), checker=R(ex.isolated_pass().checker, result_lines=2)),
    lambda: R(ex.isolated_pass(), checker=R(ex.isolated_pass().checker, checks=0, expected_checks=0, result_lines=0)),
    lambda: _with_process(ex.isolated_compile_error(), "compile", exit_code=0),
    lambda: _with_process(ex.isolated_compile_error(), "compile", signal=11),
    lambda: R(mismatch(), checker=R(mismatch().checker, result_lines=0)),
], ids=["compiler-nonzero", "simulator-nonzero", "timed-out-pass", "missing-marker", "two-markers", "zero-checks",
        "compile-error-exit-0", "compile-error-signal", "mismatch-no-marker"])
def test_i1_contradictory_process_or_checker_evidence_is_rejected(make):
    v = make()
    assert L.check_isolated_result(v) and authority(v)


def test_i1_pass_binds_the_trusted_checker_count():
    v = ex.isolated_pass()
    self_declared = R(v, checker=R(v.checker, checks=10, expected_checks=10))
    assert L.check_isolated_result(self_declared) == []  # consistent in isolation...
    assert any("trusted checker" in p for p in authority(self_declared))  # ...but not against the host's 256


@pytest.mark.parametrize("make", [
    lambda: ex.isolated_compile_error(), mismatch, lambda: _timeout("simulation"), lambda: _timeout("compile"),
    lambda: R(ex.isolated_pass(), verdict=m.Verdict.UNKNOWN, failure_category=m.FailureCategory.CHECKER_INCONCLUSIVE,
              checker=m.CheckerSummary(m.Verdict.UNKNOWN, m.FailureCategory.CHECKER_INCONCLUSIVE, 0, None, None, 256,
                                       "no result line")),
    lambda: R(_with_process(mismatch(), "simulation", exit_code=1), verdict=m.Verdict.UNKNOWN, checker=None,
              failure_category=m.FailureCategory.SIMULATION_ERROR,
              simulation=R(ex.isolated_pass().simulation, status=m.StageStatus.FAILED,
                           process=R(ex.isolated_pass().simulation.process, exit_code=1))),
    lambda: R(_with_process(ex.isolated_pass(), "simulation", signal=9, exit_code=None), verdict=m.Verdict.UNKNOWN,
              failure_category=m.FailureCategory.INFRASTRUCTURE_ERROR, checker=None,
              simulation=R(ex.isolated_pass().simulation, status=m.StageStatus.TOOL_ERROR,
                           process=R(ex.isolated_pass().simulation.process, signal=9, exit_code=None))),
], ids=["compile-error", "mismatch", "simulation-timeout", "compile-timeout", "inconclusive", "simulation-error",
        "signal-is-infrastructure"])
def test_i1_legitimate_outcomes_validate(make):
    assert L.check_isolated_result(make(), expected_checks=256) == []


@pytest.mark.parametrize("make,needle", [
    (lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, image_digest="0" * 64)), "image_digest"),
    (lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, iverilog_version="different-compiler")),
     "tool version"),
    (lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, imported_files=())), "logs"),
    (lambda: _with_process(ex.isolated_pass(), "simulation", stdout_path="../../outside.log"), "logs"),
    (lambda: _with_process(ex.isolated_pass(), "simulation", stdout_path="compile.stdout.log"), "logs"),
    (lambda: _with_process(ex.isolated_pass(), "compile", argv=["/bin/sh", "-c", "true"]), "must run iverilog"),
    (lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, profile_id="other-profile")),
     "different execution profile"),
    (lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, enforced=R(
        ex.isolated_pass().receipt.enforced, memory_bytes=256 * 1024 * 1024))), "enforced memory_bytes"),
    (lambda: R(ex.isolated_compile_error(), receipt=ex.isolated_pass().receipt), "different candidate bytes"),
], ids=["image", "tool", "no-logs", "escaping-log", "wrong-stage-log", "wrong-tool", "profile-id",
        "enforced-limit", "foreign-receipt"])
def test_i2_receipt_must_bind_profile_tools_and_logs(make, needle):
    v = make()
    problems = L.check_isolated_result(v) or authority(v)
    assert any(needle in p for p in problems), problems


@pytest.mark.parametrize("make", [
    lambda: R(ex.isolated_pass(), receipt={}),
    lambda: R(ex.isolated_pass(), compile=R(ex.isolated_pass().compile, process={})),
    lambda: R(ex.isolated_pass(), receipt=R(ex.isolated_pass().receipt, trusted_files=(m.FileRecord([], "0" * 64),))),
    lambda: R(ex.isolated_pass(), checker=R(ex.isolated_pass().checker, result_lines="1")),
    lambda: R(ex.isolated_pass(), message="bad-\ud800"),
    lambda: _with_process(ex.isolated_pass(), "compile", argv="iverilog"),
    lambda: _with_process(ex.isolated_pass(), "compile", capture_errors=None),
    lambda: R(ex.isolated_pass(), compile=R(ex.isolated_pass().compile, status="ok")),
], ids=["receipt-object", "process-object", "unhashable-path", "checker-field", "surrogate-message", "argv-string",
        "capture-errors-none", "status-string"])
def test_i3_malformed_nested_records_report_problems(make):
    v = make()
    assert L.check_isolated_result(v)
    assert authority(v)


def test_i3_surrogate_profile_is_rejected_and_never_hashed():
    bad = R(ex.PROFILE, runtime="bad-\ud800")
    assert any("runtime" in p for p in L.check_execution_profile(bad))
    assert L.execution_gate(bad, **GRANTED) is L.IsolationBlockedReason.PROFILE_UNQUALIFIED
    assert any("host profile" in p for p in authority(ex.isolated_pass(), profile=bad))


def test_i3_valid_non_ascii_text_is_accepted():
    unicode_profile = R(ex.PROFILE, runtime="runtime-é-ü")
    assert L.check_execution_profile(unicode_profile) == []
    assert L.execution_gate(unicode_profile, adopted_policies=TEST_POLICIES, qualified_profiles=frozenset(
        {L.execution_profile_sha256(unicode_profile)})) is None
    assert L.check_isolated_result(R(ex.isolated_pass(), message="vérifié ✓")) == []


def test_i3_malformed_attempt_and_result_values_report_problems():
    a = first_attempt()
    assert L.check_live_attempt(R(a, counted_input_tokens="600"))
    assert not L.has_repairable_live_evidence(R(a, isolated=R(a.isolated, receipt={})))
    assert check_result(R(repaired(), inference_calls="2"))
    assert check_result(R(repaired(), started_at="bad-\ud800"))
    assert check_result(with_attempts(repaired(), R(a, stages=tuple(
        R(s, message="bad-\ud800") for s in a.stages)), repaired().attempts[1]))


def _not_invoked(attempt, **changes):
    return R(attempt, outcome=r.AttemptOutcome.NOT_INVOKED, response_id=None, candidate_id=None,
             candidate_sha256=None, origin=None, terminal_stage=None, verdict=None, category=None, isolated=None,
             isolated_ref=None, usage=None,
             stages=tuple(R(s, status=m.StageStatus.NOT_RUN, category=None) for s in attempt.stages), **changes)


def _initial_stop(stop, **attempt_changes):
    res = ex.result_generate_only()
    attempt = _not_invoked(res.attempts[0], **attempt_changes)
    return R(res, attempts=(attempt,), stop_reason=stop, final_verdict=m.Verdict.UNKNOWN, final_category=None,
             final_candidate_id=None, inference_calls=0, repairs_invoked=0, prepared_not_invoked=1,
             token_count_calls=attempt.token_count_calls, usage_input_tokens=0, usage_output_tokens=0,
             estimated_microusd=0)


@pytest.mark.parametrize("stop,changes", [
    (L.LiveStopReason.PROMPT_BUDGET_EXCEEDED, dict(counted_input_tokens=LIMITS.max_input_tokens + 1)),
    (L.LiveStopReason.TOKEN_COUNT_FAILED, dict(token_count_calls=1, counted_input_tokens=None)),
    (L.LiveStopReason.DEADLINE_EXCEEDED, dict(token_count_calls=0, counted_input_tokens=None)),
    (L.LiveStopReason.DEADLINE_EXCEEDED, dict(counted_input_tokens=600)),
], ids=["initial-over-limit", "initial-count-failed", "deadline-before-count", "deadline-after-count"])
def test_i4_initial_preflight_stops_record_zero_inference(stop, changes):
    res = _initial_stop(stop, **changes)
    assert check_result(res) == []
    assert (res.inference_calls, res.repairs_invoked, res.final_verdict) == (0, 0, m.Verdict.UNKNOWN)


@pytest.mark.parametrize("stop,changes", [
    (L.LiveStopReason.TOKEN_COUNT_FAILED, dict(counted_input_tokens=LIMITS.max_input_tokens + 1)),
    (L.LiveStopReason.PROMPT_BUDGET_EXCEEDED, dict(token_count_calls=1, counted_input_tokens=None)),
    (L.LiveStopReason.PROMPT_BUDGET_EXCEEDED, dict(counted_input_tokens=600)),
    (L.LiveStopReason.PROVIDER_FAILURE, dict(token_count_calls=1, counted_input_tokens=None)),
])
def test_i4_preflight_stop_must_match_the_count(stop, changes):
    assert check_result(_initial_stop(stop, **changes))


def test_i4_repair_preflight_failure_and_accounting():
    res = repaired()
    failed = with_attempts(res, res.attempts[0], _not_invoked(res.attempts[1], counted_input_tokens=None),
                           stop_reason=L.LiveStopReason.TOKEN_COUNT_FAILED, final_verdict=m.Verdict.FAIL,
                           final_category="compile_error", final_candidate_id=res.attempts[0].candidate_id,
                           inference_calls=1, repairs_invoked=0, prepared_not_invoked=1)
    assert check_result(failed) == []
    assert any("repairs_invoked" in p for p in check_result(R(failed, repairs_invoked=-1)))
    assert L.preflight_state(failed.attempts[1], LIMITS) is L.PreflightState.COUNT_FAILED


def _halted_repeat(attempt, of):
    stages = tuple(R(s, status=m.StageStatus.OK if i < 2 else m.StageStatus.NOT_RUN, category=None)
                   for i, s in enumerate(attempt.stages))
    return R(attempt, outcome=r.AttemptOutcome.HALTED, origin=None, stages=stages, terminal_stage=None, verdict=None,
             category=None, isolated=None, isolated_ref=None, halt_reason=L.LiveStopReason.REPEATED_CANDIDATE,
             repeat_of_candidate_id=of.candidate_id)


def _stopped_at(res, attempts, last_completed):
    return R(res, attempts=attempts, stop_reason=L.LiveStopReason.REPEATED_CANDIDATE,
             final_verdict=last_completed.verdict, final_category=last_completed.category,
             final_candidate_id=last_completed.candidate_id, inference_calls=len(attempts),
             token_count_calls=len(attempts), repairs_invoked=len(attempts) - 1)


def _second_compile_error():
    """A distinct failing repair (illustrative bytes) with consistent isolated evidence."""
    a1 = repaired().attempts[1]
    digest = "c" * 64
    v = ex.isolated_compile_error()
    v = R(v, candidate_sha256=digest, receipt=R(v.receipt, candidate_sha256=digest, staged_candidate_sha256=digest))
    return R(a1, candidate_sha256=digest, isolated=v, verdict=m.Verdict.FAIL, category="compile_error",
             stages=ex._stages(m.GenerationStage.VERIFICATION, m.StageStatus.OK, "compile_error"))


@pytest.mark.parametrize("case", ["false-repeat", "duplicate-candidate-id", "repeat-verified", "self-repeat",
                                  "duplicate-request-id", "repeat-names-later-candidate"])
def test_i5_invalid_lineage_is_rejected(case):
    res = repaired()
    a0, a1 = res.attempts
    if case == "false-repeat":  # different bytes, named as a repeat
        res = _stopped_at(res, (a0, _halted_repeat(a1, a0)), a0)
    elif case == "duplicate-candidate-id":
        res = with_attempts(res, a0, R(a1, candidate_id=a0.candidate_id), final_candidate_id=a0.candidate_id)
    elif case == "repeat-verified":  # repeated bytes completed another verification
        v = R(a1.isolated, candidate_sha256=a0.candidate_sha256, receipt=R(
            a1.isolated.receipt, candidate_sha256=a0.candidate_sha256, staged_candidate_sha256=a0.candidate_sha256))
        res = with_attempts(res, a0, R(a1, candidate_sha256=a0.candidate_sha256, isolated=v))
    elif case == "self-repeat":
        repeat = R(_halted_repeat(a1, a1), candidate_sha256=a0.candidate_sha256)
        res = _stopped_at(res, (a0, repeat), a0)
    elif case == "duplicate-request-id":
        res = with_attempts(res, a0, R(a1, request_id=a0.request_id))
    else:
        b1 = _second_compile_error()
        repeat = R(_halted_repeat(R(a1, attempt_index=2, request_id="req-third", response_id="rsp-third",
                                    candidate_id="cand-third", parent_candidate_id=b1.candidate_id), b1),
                   candidate_sha256=a0.candidate_sha256)
        res = _stopped_at(res, (a0, b1, repeat), b1)
    assert check_result(res), case


def test_i5_immediate_repeat_and_longer_cycle_validate():
    res = repaired()
    a0, a1 = res.attempts
    immediate = R(_halted_repeat(a1, a0), candidate_sha256=a0.candidate_sha256)
    assert check_result(_stopped_at(res, (a0, immediate), a0)) == []
    b1 = _second_compile_error()
    cycle = R(_halted_repeat(R(a1, attempt_index=2, request_id="req-third", response_id="rsp-third",
                                candidate_id="cand-third", parent_candidate_id=b1.candidate_id), a0),
              candidate_sha256=a0.candidate_sha256)
    assert check_result(_stopped_at(res, (a0, b1, cycle), b1)) == []


def test_examples_satisfy_the_corrected_contract():
    assert authority(ex.isolated_pass()) == [] and authority(ex.isolated_compile_error()) == []
    for stage in ("compile", "simulation"):
        process = getattr(ex.isolated_pass(), stage).process
        assert (process.stdout_path, process.stderr_path) == L.stage_logs(stage)


@pytest.mark.parametrize("stop,changes,valid", [
    (L.LiveStopReason.DEADLINE_EXCEEDED, dict(token_count_calls=0, counted_input_tokens=None), True),
    (L.LiveStopReason.DEADLINE_EXCEEDED, dict(counted_input_tokens=600), True),
    (L.LiveStopReason.PROMPT_BUDGET_EXCEEDED, dict(counted_input_tokens=600), False),
], ids=["repair-deadline-before-count", "repair-deadline-after-count", "within-limit-is-not-a-prompt-stop"])
def test_i4_repair_pre_invocation_deadline(stop, changes, valid):
    res = repaired()
    stopped = with_attempts(res, res.attempts[0], _not_invoked(res.attempts[1], **changes), stop_reason=stop,
                            final_verdict=m.Verdict.FAIL, final_category="compile_error",
                            final_candidate_id=res.attempts[0].candidate_id, inference_calls=1, repairs_invoked=0,
                            prepared_not_invoked=1, token_count_calls=1 + changes.get("token_count_calls", 1))
    assert (check_result(stopped) == []) is valid


# --- review R2 regressions (M3L1-R2-I1) ----------------------------------------------------------
#
# A definite compile error needs a real normal exit: a non-negative, non-zero exit code with no
# timeout, signal, spawn or capture failure. Process records follow the runner's canonical form
# (tools/process.run_process): exit_code None plus a positive signal for a killed process.


@pytest.mark.parametrize("changes", [
    dict(exit_code=None, signal=None, timed_out=False, spawn_error=None),
    dict(exit_code=None, signal=None, timed_out=False, spawn_error=""),
    dict(exit_code=-9, signal=None, timed_out=False, spawn_error=None),
    dict(exit_code=1, signal=9),
    dict(exit_code=None, signal=0),
    dict(exit_code=None, signal=-9),
], ids=["no-completion", "empty-spawn-error", "negative-exit-no-signal", "exit-and-signal", "zero-signal",
        "negative-signal"])
def test_r2_i1_compile_error_requires_an_actual_normal_exit(changes):
    v = _with_process(ex.isolated_compile_error(), "compile", **changes)
    attempt = R(first_attempt(), isolated=v)
    assert L.check_isolated_result(v)
    assert authority(v)
    assert not L.is_live_repairable(attempt, **HOST, **GRANTED)


def test_r2_i1_valid_compile_error_is_still_repairable():
    v = ex.isolated_compile_error()
    assert L.check_isolated_result(v, expected_checks=256) == [] and authority(v) == []
    assert L.is_live_repairable(R(first_attempt(), isolated=v), **HOST, **GRANTED)


@pytest.mark.parametrize("kind", ["compile-timeout", "simulation-timeout", "spawn-error", "signal-killed",
                                  "pass"])
def test_r2_i1_canonical_process_outcomes_remain_recordable(kind):
    if kind == "compile-timeout":
        v = _with_process(ex.isolated_compile_error(), "compile", exit_code=None, signal=9, timed_out=True)
        v = R(v, compile=R(v.compile, status=m.StageStatus.TIMEOUT), verdict=m.Verdict.UNKNOWN,
              failure_category=m.FailureCategory.COMPILE_TIMEOUT)
    elif kind == "simulation-timeout":
        v = _timeout("simulation")
    elif kind == "spawn-error":
        v = _with_process(ex.isolated_compile_error(), "compile", exit_code=None, signal=None,
                          spawn_error="worker could not start compiler")
        v = R(v, compile=R(v.compile, status=m.StageStatus.TOOL_ERROR), verdict=m.Verdict.UNKNOWN,
              failure_category=m.FailureCategory.INFRASTRUCTURE_ERROR)
    elif kind == "signal-killed":
        v = _with_process(ex.isolated_compile_error(), "compile", exit_code=None, signal=11)
        v = R(v, compile=R(v.compile, status=m.StageStatus.TOOL_ERROR), verdict=m.Verdict.UNKNOWN,
              failure_category=m.FailureCategory.INFRASTRUCTURE_ERROR)
    else:
        v = ex.isolated_pass()
    assert L.check_isolated_result(v, expected_checks=256) == []
    assert authority(v) == []


# --- L7 slice C1b: custom task ids (custom_spec v1 §4.2) -------------------------------------------

CUSTOM_ID = "custom-9c1fc4999e2bd1f6"
ID_SHAPES = [CUSTOM_ID, "custom-0123456789abcdef", "custom-9C1FC4999E2BD1F6", "custom-9c1fc4999e2bd1f",
             "custom-9c1fc4999e2bd1f60", CUSTOM_ID + "\n", "\n" + CUSTOM_ID, "custom-", "custom_9c1fc4999e2bd1f6",
             "Custom-9c1fc4999e2bd1f6", "adder4", "", None, 7, b"custom-9c1fc4999e2bd1f6", ["custom-"]]


def custom_config(**kw):
    return R(L.LiveRunConfig(task_id=CUSTOM_ID, mode=L.LiveMode.GENERATE_ONLY, output_dir=Path("runs/x")), **kw)


def test_a_custom_task_id_is_accepted_only_in_generate_only_mode():
    assert L.check_live_config(custom_config()) == []
    problems = L.check_live_config(custom_config(mode=L.LiveMode.VERIFY_ISOLATED, execution_profile_id="p1"))
    assert any("only in generate_only" in p for p in problems)
    assert any("takes no execution profile" in p for p in L.check_live_config(custom_config(execution_profile_id="p1")))


@pytest.mark.parametrize("task_id", ID_SHAPES[2:])
def test_malformed_or_unknown_task_ids_are_refused(task_id):
    if task_id == "adder4":
        assert L.check_live_config(custom_config(task_id=task_id)) == []
        return
    problems = L.check_live_config(custom_config(task_id=task_id))
    assert any(p.startswith("task_id must be one of: adder4") for p in problems)


def test_the_live_id_rule_agrees_with_custom_spec():
    from verilog_copilot import custom_spec
    for value in ID_SHAPES:
        assert L.is_custom_live_task_id(value) == custom_spec.is_custom_task_id(value), value
    assert L.CUSTOM_TASK_ID_RE.pattern == custom_spec._TASK_ID_RE.pattern


# --- demo v1 V1-B: current new-run bound versus historical record bounds (contract demo_v1 §10) ----------


@pytest.mark.parametrize("ceiling, current_ok, historical_ok", [
    (10_000_000, True, True),        # a lower cap stays allowed
    (20_000_000, True, True),
    (20_000_001, False, True),
    (25_000_000, False, True),       # LD-D4's original total: readable, never a new run
    (25_000_001, False, False),
])
def test_the_development_ceiling_is_bounded_by_the_named_policy(ceiling, current_ok, historical_ok):
    policy = R(L.CURRENT_SPEND_POLICY, development_ceiling_microusd=ceiling)
    assert (L.check_spend_policy(policy, LIMITS) == []) is current_ok
    assert (L.check_spend_policy(policy, LIMITS, bounds=L.CURRENT_SPEND_POLICY) == []) is current_ok
    assert (L.check_spend_policy(policy, LIMITS, bounds=L.HISTORICAL_SPEND_BOUNDS) == []) is historical_ok
    if not historical_ok:
        assert "historical record bound (25000000 µUSD)" in L.check_spend_policy(
            policy, LIMITS, bounds=L.HISTORICAL_SPEND_BOUNDS)[0]


def test_session_and_reservation_bounds_are_the_same_in_both_policies():
    for bounds in (L.CURRENT_SPEND_POLICY, L.HISTORICAL_SPEND_BOUNDS):
        assert L.check_spend_policy(R(L.CURRENT_SPEND_POLICY, session_ceiling_microusd=5_000_001), LIMITS,
                                    bounds=bounds)
        assert L.check_spend_policy(R(L.CURRENT_SPEND_POLICY, trajectory_reservation_microusd=1_000_001), LIMITS,
                                    bounds=bounds)


def test_a_us25_result_is_refused_by_the_writer_default_and_read_with_historical_bounds():
    """``LiveRun.write_result`` calls ``check_live_result`` with its default (current) bounds; the inspector
    names the historical bounds."""
    for name in ("generate_only", "execution_blocked", "repaired"):
        old = ex.examples()[f"live_result.{name}.json"]
        assert old.spend.development_ceiling_microusd == 25_000_000
        assert L.check_live_result(old) == [
            "spend.development_ceiling_microusd must be a positive integer no larger than the current new-run "
            "bound (20000000 µUSD)"], name
        assert L.check_live_result(old, spend_bounds=L.HISTORICAL_SPEND_BOUNDS) == [], name
        current = R(old, spend=L.CURRENT_SPEND_POLICY)
        assert L.check_live_result(current) == [], name


def test_a_default_config_carries_the_current_policy():
    config = L.load_live_config({"task_id": "adder4", "mode": "generate_only", "output_dir": "runs/x"})
    assert config.spend == L.CURRENT_SPEND_POLICY
    assert config.spend.development_ceiling_microusd == 20_000_000
