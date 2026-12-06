"""Provider-visible repair feedback from an isolated verification (live demo L4a).

The offline builder (``feedback.build_feedback``) accepts only a team-authored
M1 ``VerificationResult``. A live candidate is model-generated and its evidence
is an ``IsolatedVerificationResult``, so this module adapts that evidence to the
same reviewed sanitizer, without relabelling anything:

* ``compile_error``: the worker's compile logs go through
  ``feedback.feedback_from_compiler_text``. Only diagnostics naming the staged
  candidate (``/work/candidate/candidate.v`` inside the worker) with a line
  inside the candidate survive, rewritten to the public label ``candidate.v``.
  Lines naming another file, private names or any absolute path are dropped.
* ``test_mismatch``: one aggregate checker summary (checks and errors) only.
  The simulation logs and the checker's detail are never read.

Private terms come from the **host-held** bundle (trusted file names, stems and
their worker paths, the testbench top, the nonce plusarg) and from the record's
own compile/simulation argv (``-s`` top, ``+name=value`` plusargs, which carry
this run's nonce), never from provider text. The caller passes the candidate
bytes and log bytes it holds; this module reads no file, imports no tool,
storage or provider code, and decides no stop.

``live_repair_limits`` maps ``LiveLimits`` onto the ``RepairLimits`` the reused
repair prompt and feedback validators take. Only the feedback, prompt, text and
tool limits are carried over; the offline trajectory deadline keeps its
default, because the live deadline is enforced by the live service.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from verilog_copilot import live_models as L
from verilog_copilot.feedback import (FeedbackBudgetError, FeedbackError, feedback_from_compiler_text,
                                     minimum_feedback_bytes)
from verilog_copilot.models import (CandidateOrigin, FailureCategory, StageStatus, Verdict, VerificationBundle,
                                    sha256_bytes)
from verilog_copilot.repair_models import (
    FeedbackEntry,
    FeedbackKind,
    RepairLimits,
    SanitizedFeedback,
    check_feedback,
    feedback_size_bytes,
)

# Worker paths (tools.isolation.MOUNT_TARGETS and isolated_simulation.CANDIDATE_NAME),
# repeated here so this module imports no tool code; a test pins them together.
WORKER_CANDIDATE_PATH = "/work/candidate/candidate.v"
WORKER_TRUSTED_DIR = "/work/trusted"
WORKER_SCRATCH_DIR = "/scratch"


def live_repair_limits(limits: L.LiveLimits) -> RepairLimits:
    """The ``RepairLimits`` equivalent of ``limits`` for the reused repair
    validators. Every live text/feedback/tool value is at most its offline
    ceiling (L1), so the result is always a valid ``RepairLimits``."""
    return RepairLimits(
        max_repairs=limits.max_repairs, max_provider_calls=limits.max_inference_calls, transport_retries=0,
        compile_timeout_s=limits.compile_timeout_s, simulation_timeout_s=limits.simulation_timeout_s,
        max_feedback_entries=limits.max_feedback_entries, max_feedback_bytes=limits.max_feedback_bytes,
        max_stream_bytes=limits.max_stream_bytes, max_artifact_bytes=limits.max_artifact_bytes,
        terminal_reserve_bytes=limits.terminal_reserve_bytes, max_task_bytes=limits.max_task_bytes,
        max_prompt_bytes=limits.max_prompt_bytes, max_response_bytes=limits.max_response_bytes,
        max_candidate_bytes=limits.max_candidate_bytes)


def feedback_budget_floor(limits: RepairLimits) -> int:
    """Smallest ``max_feedback_bytes`` that always holds a valid feedback record,
    by the offline rule (``repair_controller.feedback_budget_floor``, review
    M3B-R2-N1): the category-only summary with the largest omitted count two
    captured compile streams can produce. Repeated here so the live service does
    not import the offline controller; a test pins the two together."""
    worst_omitted = 2 * limits.max_stream_bytes
    return max(minimum_feedback_bytes(FailureCategory.COMPILE_ERROR.value, worst_omitted),
               minimum_feedback_bytes(FailureCategory.TEST_MISMATCH.value, 1))


def private_terms(bundle: VerificationBundle, result: L.IsolatedVerificationResult | None = None) -> frozenset[str]:
    """Names that must never reach a provider: each trusted file's name, stem,
    host path and worker path; the worker directories; the testbench top; the
    nonce plusarg; and, from the record, the compile ``-s`` top and every
    simulation plusarg name and value (the run's nonce)."""
    terms: set[str] = {WORKER_TRUSTED_DIR, WORKER_SCRATCH_DIR, bundle.testbench_top, bundle.nonce_plusarg}
    for trusted in bundle.trusted_files:
        name = PurePosixPath(str(trusted.path)).name
        terms.update({str(trusted.path), name, PurePosixPath(name).stem, f"{WORKER_TRUSTED_DIR}/{name}"})
    if result is not None:
        for stage in (result.compile, result.simulation):
            argv = stage.process.argv if stage.process is not None and isinstance(stage.process.argv, list) else []
            for i, arg in enumerate(argv):
                if arg == "-s" and i + 1 < len(argv) and isinstance(argv[i + 1], str):
                    terms.add(argv[i + 1])
                elif isinstance(arg, str) and arg.startswith("+"):
                    name, _, value = arg[1:].partition("=")
                    terms.update(t for t in (name, value) if t)
    return frozenset(t for t in terms if isinstance(t, str) and t)


def _repairable_category(result: L.IsolatedVerificationResult, candidate: bytes) -> str:
    """The repairable category of a model-generated isolated record, or
    ``FeedbackError``. Mirrors ``live_models.has_repairable_live_evidence`` for
    the verification part; authority is checked by the service beforehand."""
    if not isinstance(result, L.IsolatedVerificationResult) or L.check_isolated_result(result):
        raise FeedbackError("feedback is built only from a consistent isolated record")
    if result.candidate_origin is not CandidateOrigin.MODEL_GENERATED or result.verdict is not Verdict.FAIL \
            or result.blocked_reason is not None or result.receipt is None:
        raise FeedbackError("feedback is built only from an executed, failed, receipted live verification")
    if not isinstance(candidate, bytes) or sha256_bytes(candidate) != result.candidate_sha256:
        raise FeedbackError("the candidate bytes are not the bytes that were verified")
    category = result.failure_category
    if category is FailureCategory.COMPILE_ERROR and result.compile.status is StageStatus.FAILED \
            and result.simulation.status is StageStatus.NOT_RUN and result.compile.process is not None:
        return category.value
    checker = result.checker
    if category is FailureCategory.TEST_MISMATCH and result.compile.status is StageStatus.OK \
            and result.simulation.status is StageStatus.OK and checker is not None \
            and type(checker.checks) is int and type(checker.errors) is int and 1 <= checker.errors <= checker.checks:
        return category.value
    raise FeedbackError(f"category {getattr(category, 'value', category)!r} is not repairable")


def _valid(feedback: SanitizedFeedback, limits: RepairLimits) -> SanitizedFeedback:
    problems = check_feedback(feedback, limits)
    if problems:
        size = feedback_size_bytes(feedback)
        if size is not None and size > limits.max_feedback_bytes:
            raise FeedbackBudgetError(f"the smallest {feedback.category} feedback is {size} bytes; "
                                      f"limits.max_feedback_bytes is {limits.max_feedback_bytes}")
        raise FeedbackError("feedback could not be made valid: " + "; ".join(problems))
    return feedback


def build_live_feedback(result: L.IsolatedVerificationResult, *, candidate: bytes, bundle: VerificationBundle,
                        compile_stdout: bytes | None, compile_stderr: bytes | None,
                        limits: RepairLimits) -> SanitizedFeedback:
    """Sanitized feedback for one repairable isolated record.

    ``compile_stdout``/``compile_stderr`` are the imported compile logs as the
    host holds them, already checked against the receipt (None when lost; that
    marks the feedback truncated). Raises ``FeedbackError`` when the record is not
    a repairable model-generated failure and ``FeedbackBudgetError`` when no valid
    feedback fits ``limits.max_feedback_bytes``."""
    category = _repairable_category(result, candidate)
    if category == FailureCategory.TEST_MISMATCH.value:
        entry = FeedbackEntry(FeedbackKind.CHECKER_SUMMARY, "", checks=result.checker.checks,
                              errors=result.checker.errors)
        feedback = SanitizedFeedback(category, (entry,), False)
        size = feedback_size_bytes(feedback)
        if size is not None and size > limits.max_feedback_bytes:
            feedback = SanitizedFeedback(category, (), True, 1)  # the category-only summary
        return _valid(feedback, limits)
    minimal = _valid(SanitizedFeedback(category, (), True), limits)
    try:
        line_count = len(candidate.decode("utf-8").splitlines())
    except UnicodeDecodeError:
        return minimal
    process = result.compile.process
    truncated = bool(process.stdout_truncated or process.stderr_truncated)
    streams = []
    for raw in (compile_stderr, compile_stdout):
        if raw is None or len(raw) > limits.max_stream_bytes:
            truncated = True  # lost or unexpectedly large evidence: never read past the bound
            continue
        streams.append(raw.decode("utf-8", errors="replace"))
    return feedback_from_compiler_text(streams, candidate_names={WORKER_CANDIDATE_PATH},
                                       candidate_line_count=line_count,
                                       private_terms=private_terms(bundle, result), limits=limits,
                                       input_truncated=truncated)


__all__ = ["WORKER_CANDIDATE_PATH", "WORKER_SCRATCH_DIR", "WORKER_TRUSTED_DIR", "build_live_feedback",
           "feedback_budget_floor", "live_repair_limits", "private_terms"]
