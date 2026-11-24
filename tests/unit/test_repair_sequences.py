"""M3-C closed registry of reviewed repair fixture sequences. Offline; no tools run."""

from __future__ import annotations

import ast
import dataclasses
import subprocess
import sys
from pathlib import Path

import pytest

from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.benchmarks import repair_sequences as rs
from verilog_copilot.repair_models import DEFAULT_REPAIR_LIMITS, RepairStopReason as Stop

EXPECTED = {
    "pass-first": (("raw-correct",), Stop.PASSED, 1, 2),
    "wrong-behavior-then-correct": (("fenced-wrong-behavior", "fenced-correct"), Stop.PASSED, 2, 2),
    "syntax-error-then-correct": (("fenced-syntax-error", "raw-correct"), Stop.PASSED, 2, 2),
    "repeat-wrong-behavior": (("fenced-wrong-behavior", "fenced-wrong-behavior"), Stop.REPEATED_CANDIDATE, 2, 2),
    "cycle-back": (("fenced-wrong-behavior", "fenced-syntax-error", "fenced-wrong-behavior"),
                   Stop.REPEATED_CANDIDATE, 3, 2),
    "exhausted-one-repair": (("fenced-wrong-behavior", "fenced-syntax-error"), Stop.REPAIR_BUDGET_EXHAUSTED, 2, 1),
    "provider-failure-on-repair": (("fenced-wrong-behavior", "provider-unavailable"), Stop.PROVIDER_FAILURE, 2, 2),
    "timeout-not-repaired": (("fenced-silent-hang", "fenced-correct"), Stop.NON_REPAIRABLE_OUTCOME, 1, 2),
    "policy-violation-not-repaired": (("fenced-policy-violation", "fenced-correct"), Stop.NON_REPAIRABLE_OUTCOME, 1, 2),
    "extraction-error-not-repaired": (("empty", "fenced-correct"), Stop.NON_REPAIRABLE_OUTCOME, 1, 2),
    "interface-mismatch-not-repaired": (("wrong-interface", "fenced-correct"), Stop.NON_REPAIRABLE_OUTCOME, 1, 2),
    "provider-failure-initial": (("provider-unavailable", "fenced-correct"), Stop.PROVIDER_FAILURE, 1, 2),
}


def test_closed_sequence_set_and_identity():
    assert rs.SEQUENCE_REGISTRY_ID == "adder4-repair-sequences-v1"
    assert rs.sequence_ids() == sorted(EXPECTED)
    for sid, (cases, stop, consumed, max_repairs) in EXPECTED.items():
        seq = rs.SEQUENCES[sid]
        assert (seq.case_ids, seq.expected_stop, seq.expected_cases_consumed, seq.max_repairs) == \
            (cases, stop, consumed, max_repairs), sid
    assert rs.get_sequence("unknown") is None and rs.get_sequence(None) is None


def test_every_sequence_is_consistent_with_the_registry_and_policy():
    assert rs.check_registry() == []


@pytest.mark.parametrize("sid", sorted(EXPECTED))
def test_declared_expectation_equals_the_policy_prediction(sid):
    seq = rs.SEQUENCES[sid]
    prediction = rs.predict(seq.case_ids, seq.max_repairs)
    assert (prediction.stop, prediction.cases_consumed) == (seq.expected_stop, seq.expected_cases_consumed)
    expected_outcomes = tuple(reg.REGISTRY[c].expected_outcome for c in seq.case_ids[:prediction.cases_consumed])
    if prediction.stop is Stop.REPEATED_CANDIDATE:
        assert prediction.attempt_outcomes == expected_outcomes[:-1] + (None,)
        repeated = reg.REGISTRY[seq.case_ids[prediction.cases_consumed - 1]].expected_candidate_sha256
        assert reg.REGISTRY[seq.case_ids[prediction.repeat_of_attempt]].expected_candidate_sha256 == repeated
    else:
        assert prediction.attempt_outcomes == expected_outcomes
    assert seq.guard_case_ids == seq.case_ids[prediction.cases_consumed:]


def test_acceptance_coverage():
    stops = {seq.expected_stop for seq in rs.SEQUENCES.values()}
    assert {Stop.PASSED, Stop.REPEATED_CANDIDATE, Stop.REPAIR_BUDGET_EXHAUSTED, Stop.PROVIDER_FAILURE,
            Stop.NON_REPAIRABLE_OUTCOME} <= stops
    first_outcomes = {reg.REGISTRY[seq.case_ids[0]].expected_outcome for seq in rs.SEQUENCES.values()}
    assert {"test_mismatch", "compile_error", "none", "simulation_timeout", "candidate_policy_violation",
            "extraction_error", "interface_mismatch", "provider_error"} <= first_outcomes


def test_a_sequence_never_reaches_an_unscripted_attempt_under_its_limits():
    for seq in rs.SEQUENCES.values():
        assert len(seq.case_ids) <= seq.max_repairs + 1
        assert seq.limits.max_provider_calls == seq.max_repairs + 1


def test_running_under_other_limits_is_detected_as_a_misconfiguration():
    seq = rs.SEQUENCES["exhausted-one-repair"]
    assert isinstance(rs.predict(seq.case_ids, DEFAULT_REPAIR_LIMITS.max_repairs), str)
    assert "does not script" in rs.predict(seq.case_ids, 2)


@pytest.mark.parametrize("changes,needle", [
    (dict(case_ids=("raw-correct", "no-such-case")), "not in the closed registry"),
    (dict(expected_stop=Stop.REPAIR_BUDGET_EXHAUSTED), "differs from the policy prediction"),
    (dict(expected_cases_consumed=2), "differs from the policy prediction"),
    (dict(guard_case_ids=()), "declared as a guard"),
    (dict(case_ids=("fenced-wrong-behavior", "fenced-syntax-error", "fenced-correct"), max_repairs=1),
     "more attempts than its limits"),
    (dict(case_ids=("fenced-wrong-behavior", "fenced-syntax-error"), expected_stop=Stop.PASSED,
          expected_cases_consumed=2, guard_case_ids=()), "does not script"),
    (dict(max_repairs=3), "max_repairs is out of range"),
    (dict(max_repairs=True), "max_repairs is out of range"),
    (dict(task_id="other"), "belongs to task"),
    (dict(case_ids=()), "non-empty tuple"),
    (dict(sequence_id="../x"), "safe identifiers"),
])
def test_inconsistent_sequences_are_refused(changes, needle):
    base = rs.SEQUENCES["timeout-not-repaired"]
    problems = rs.check_sequence(dataclasses.replace(base, **changes))
    assert any(needle in p for p in problems), problems


def test_case_for_attempt():
    seq = rs.SEQUENCES["cycle-back"]
    assert [rs.case_for_attempt(seq, i) for i in range(4)] == list(seq.case_ids) + [None]
    assert rs.case_for_attempt(seq, -1) is None and rs.case_for_attempt(seq, True) is None
    assert rs.case_for_attempt(seq, "1") is None


def test_membership_grants_no_trust_and_imports_no_tools():
    for module in ("benchmarks/repair_sequences.py", "providers/repair_mock.py"):
        source = (Path(rs.__file__).parents[1] / module).read_text()
        names = {n.id for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Name)} | \
                {n.attr for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Attribute)}
        assert not {"reviewed_evidence", "CandidateOrigin", "ReviewedFixtureEvidence"} & names, module
    code = ("import sys, verilog_copilot.benchmarks.repair_sequences; "
            "print(sorted(k for k in sys.modules if k.startswith('verilog_copilot.')))")
    loaded = eval(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout)
    assert loaded == ["verilog_copilot.benchmarks", "verilog_copilot.benchmarks.generation_registry",
                      "verilog_copilot.benchmarks.repair_sequences", "verilog_copilot.models",
                      "verilog_copilot.repair_models"]


def test_the_closed_case_registry_is_unchanged():
    assert reg.REGISTRY_ID == "adder4-generation-v1" and len(reg.REGISTRY) == 10
