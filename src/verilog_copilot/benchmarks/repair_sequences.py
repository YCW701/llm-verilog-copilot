"""Closed registry of reviewed repair fixture sequences (M3-C).

A sequence scripts which closed-registry mock case (``generation_registry``)
answers each attempt of one offline repair trajectory: index 0 answers the
initial request, index k answers repair attempt k. Sequences reuse existing
reviewed cases only; this module changes no registry entry or fixture.

* **Membership grants nothing.** A sequence holds case IDs, the limits it was
  designed for and its expected result. It never produces reviewed-fixture
  evidence or a candidate origin. The repair controller (M3-E) must re-derive
  trust for every attempt from ``generation_registry`` and the exact extracted
  bytes, as for M2.
* **Expectations are derived, not asserted.** ``predict`` computes the stop
  reason and the cases consumed from each case's reviewed ``expected_outcome``
  and pinned ``expected_candidate_sha256`` with the M3-A repair policy
  (repairability table, provider-stage categories, first-repeated-hash halt).
  Tests pin each declared expectation against the prediction.
* **Declared limits.** Each sequence names the ``max_repairs`` it was designed
  for. Under those limits it never reaches an attempt it does not script. M3-E
  must refuse to run a sequence under other limits before the run starts.
* **Guard cases.** Some sequences deliberately script a correct repair after a
  non-repairable outcome; that case must never be consumed.

Changes follow the registry rule: add or change a sequence only under an
exact-file claim, with a handoff and independent review.
"""

from __future__ import annotations

from dataclasses import dataclass

from verilog_copilot.benchmarks import generation_registry
from verilog_copilot.models import is_safe_id
from verilog_copilot.repair_models import (
    DEFAULT_REPAIR_LIMITS,
    PROVIDER_STAGE_CATEGORIES,
    REPAIRABLE_CATEGORIES,
    RepairLimits,
    RepairStopReason,
)

SEQUENCE_REGISTRY_ID = "adder4-repair-sequences-v1"
_PASS = "none"


@dataclass(frozen=True)
class RepairSequence:
    sequence_id: str
    task_id: str
    summary: str
    case_ids: tuple[str, ...]      # case for attempt 0, 1, 2, ...
    max_repairs: int               # the limits this sequence is designed for
    expected_stop: RepairStopReason
    expected_cases_consumed: int   # provider invocations the trajectory makes
    guard_case_ids: tuple[str, ...] = ()  # scripted but never consumed

    @property
    def limits(self) -> RepairLimits:
        return RepairLimits(max_repairs=self.max_repairs, max_provider_calls=self.max_repairs + 1)


@dataclass(frozen=True)
class Prediction:
    stop: RepairStopReason
    cases_consumed: int
    attempt_outcomes: tuple[str | None, ...]  # expected category per consumed attempt; None = halted repeat
    repeat_of_attempt: int | None = None


def predict(case_ids: tuple[str, ...], max_repairs: int) -> Prediction | str:
    """Expected stop for a scripted trajectory, or a problem string.

    Applies the M3-A policy to the registry's reviewed expectations: a pass
    stops; a provider-stage outcome is a provider failure; any other
    non-repairable outcome stops; a repeated extracted hash halts before
    verification; a repairable failure at ``max_repairs`` exhausts the budget.
    Deadlines, artifact and prompt budgets are runtime events, not predicted."""
    seen: dict[str, int] = {}
    outcomes: list[str | None] = []
    for index, case_id in enumerate(case_ids):
        case = generation_registry.get_case(case_id)
        if case is None:
            return f"attempt {index}: case {case_id!r} is not in the closed registry"
        sha = case.expected_candidate_sha256
        if sha is not None and sha in seen:
            outcomes.append(None)
            return Prediction(RepairStopReason.REPEATED_CANDIDATE, index + 1, tuple(outcomes), seen[sha])
        if sha is not None:
            seen[sha] = index
        outcome = case.expected_outcome
        outcomes.append(outcome)
        if outcome == _PASS:
            return Prediction(RepairStopReason.PASSED, index + 1, tuple(outcomes))
        if outcome in PROVIDER_STAGE_CATEGORIES:
            return Prediction(RepairStopReason.PROVIDER_FAILURE, index + 1, tuple(outcomes))
        if not REPAIRABLE_CATEGORIES.get(outcome, False):
            return Prediction(RepairStopReason.NON_REPAIRABLE_OUTCOME, index + 1, tuple(outcomes))
        if index >= max_repairs:
            return Prediction(RepairStopReason.REPAIR_BUDGET_EXHAUSTED, index + 1, tuple(outcomes))
    return (f"the trajectory needs attempt {len(case_ids)}, which the sequence does not script "
            f"(max_repairs={max_repairs})")


def _sequence(sequence_id: str, summary: str, case_ids: tuple[str, ...], stop: RepairStopReason, consumed: int, *,
              max_repairs: int = DEFAULT_REPAIR_LIMITS.max_repairs, guards: tuple[str, ...] = ()) -> RepairSequence:
    return RepairSequence(sequence_id, "adder4", summary, case_ids, max_repairs, stop, consumed, guards)


SEQUENCES: dict[str, RepairSequence] = {s.sequence_id: s for s in (
    _sequence("pass-first", "Correct at attempt 0: one provider call, no repair.",
              ("raw-correct",), RepairStopReason.PASSED, 1),
    _sequence("wrong-behavior-then-correct", "Checker mismatch, then a reviewed correct repair (M3-AC1).",
              ("fenced-wrong-behavior", "fenced-correct"), RepairStopReason.PASSED, 2),
    _sequence("syntax-error-then-correct", "Compile error, then a reviewed correct repair (M3-AC2).",
              ("fenced-syntax-error", "raw-correct"), RepairStopReason.PASSED, 2),
    _sequence("repeat-wrong-behavior", "The repair repeats the failing bytes; halts before compiling again.",
              ("fenced-wrong-behavior", "fenced-wrong-behavior"), RepairStopReason.REPEATED_CANDIDATE, 2),
    _sequence("cycle-back", "Mismatch, compile error, then the first candidate again; halts on the cycle.",
              ("fenced-wrong-behavior", "fenced-syntax-error", "fenced-wrong-behavior"),
              RepairStopReason.REPEATED_CANDIDATE, 3),
    _sequence("exhausted-one-repair", "Two distinct repairable failures under max_repairs=1: budget exhausted. "
              "Default-limit exhaustion needs a third reviewed repairable case (team decision).",
              ("fenced-wrong-behavior", "fenced-syntax-error"), RepairStopReason.REPAIR_BUDGET_EXHAUSTED, 2,
              max_repairs=1),
    _sequence("provider-failure-on-repair", "The repair invocation fails at the provider; it is counted and stops.",
              ("fenced-wrong-behavior", "provider-unavailable"), RepairStopReason.PROVIDER_FAILURE, 2),
    _sequence("timeout-not-repaired", "Simulation timeout is not repairable; the scripted repair is never used.",
              ("fenced-silent-hang", "fenced-correct"), RepairStopReason.NON_REPAIRABLE_OUTCOME, 1,
              guards=("fenced-correct",)),
    _sequence("policy-violation-not-repaired", "Admission rejection is not repairable.",
              ("fenced-policy-violation", "fenced-correct"), RepairStopReason.NON_REPAIRABLE_OUTCOME, 1,
              guards=("fenced-correct",)),
    _sequence("extraction-error-not-repaired", "An empty response is not repairable.",
              ("empty", "fenced-correct"), RepairStopReason.NON_REPAIRABLE_OUTCOME, 1, guards=("fenced-correct",)),
    _sequence("interface-mismatch-not-repaired", "A wrong interface is not repairable.",
              ("wrong-interface", "fenced-correct"), RepairStopReason.NON_REPAIRABLE_OUTCOME, 1,
              guards=("fenced-correct",)),
    _sequence("provider-failure-initial", "The initial invocation fails; no repair.",
              ("provider-unavailable", "fenced-correct"), RepairStopReason.PROVIDER_FAILURE, 1,
              guards=("fenced-correct",)),
)}


def sequence_ids() -> list[str]:
    return sorted(SEQUENCES)


def get_sequence(sequence_id: str) -> RepairSequence | None:
    """The registered sequence, or None. The registry is closed."""
    return SEQUENCES.get(sequence_id) if isinstance(sequence_id, str) else None


def case_for_attempt(sequence: RepairSequence, attempt_index: int) -> str | None:
    """The scripted case ID for an attempt, or None outside the script."""
    if not isinstance(attempt_index, int) or isinstance(attempt_index, bool) \
            or not 0 <= attempt_index < len(sequence.case_ids):
        return None
    return sequence.case_ids[attempt_index]


def check_sequence(sequence: RepairSequence) -> list[str]:
    """Consistency of one sequence with the closed registry and the policy."""
    if not isinstance(sequence, RepairSequence):
        return [f"expected RepairSequence, got {type(sequence).__name__}"]
    problems = []
    if not is_safe_id(sequence.sequence_id) or not is_safe_id(sequence.task_id):
        problems.append("sequence_id and task_id must be safe identifiers")
    if not isinstance(sequence.case_ids, tuple) or not sequence.case_ids or not all(
            isinstance(c, str) for c in sequence.case_ids):
        return problems + ["case_ids must be a non-empty tuple of case IDs"]
    limit_problems = [] if isinstance(sequence.max_repairs, int) and not isinstance(sequence.max_repairs, bool) \
        and 0 <= sequence.max_repairs <= DEFAULT_REPAIR_LIMITS.max_repairs else ["max_repairs is out of range"]
    if limit_problems:
        return problems + limit_problems
    if len(sequence.case_ids) > sequence.max_repairs + 1:
        problems.append("the sequence scripts more attempts than its limits permit")
    for index, case_id in enumerate(sequence.case_ids):
        case = generation_registry.get_case(case_id)
        if case is None:
            problems.append(f"attempt {index}: case {case_id!r} is not in the closed registry")
        elif case.task_id != sequence.task_id:
            problems.append(f"attempt {index}: case {case_id!r} belongs to task {case.task_id!r}")
    if problems:
        return problems
    prediction = predict(sequence.case_ids, sequence.max_repairs)
    if isinstance(prediction, str):
        return [prediction]
    if (prediction.stop, prediction.cases_consumed) != (sequence.expected_stop, sequence.expected_cases_consumed):
        problems.append(f"declared ({sequence.expected_stop.value}, {sequence.expected_cases_consumed}) differs from "
                        f"the policy prediction ({prediction.stop.value}, {prediction.cases_consumed})")
    unconsumed = sequence.case_ids[prediction.cases_consumed:]
    if tuple(unconsumed) != tuple(sequence.guard_case_ids):
        problems.append("every scripted case after the stop must be declared as a guard, and only those")
    if sequence.guard_case_ids and prediction.stop is RepairStopReason.PASSED:
        problems.append("a passing sequence has no guard cases")
    return problems


def check_registry() -> list[str]:
    problems = []
    for key, sequence in SEQUENCES.items():
        if key != sequence.sequence_id:
            problems.append(f"registry key {key!r} differs from its sequence_id")
        problems.extend(f"{key}: {p}" for p in check_sequence(sequence))
    return problems


__all__ = ["Prediction", "RepairSequence", "SEQUENCES", "SEQUENCE_REGISTRY_ID", "case_for_attempt", "check_registry",
           "check_sequence", "get_sequence", "predict", "sequence_ids"]
