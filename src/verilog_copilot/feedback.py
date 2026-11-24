"""M3-B safe repair feedback: verifier evidence -> provider-visible SanitizedFeedback.

Compiler output is untrusted text that can also name private verification
material (the trusted testbench's path, its top-level name and hierarchy, the
checker nonce). This module turns one repairable M1 ``VerificationResult`` into
a ``SanitizedFeedback`` record (repair schema "1") that always passes
``repair_models.check_feedback``:

* ``compile_error``: only diagnostics that name the executed candidate copy, with
  a line inside that file, rewritten to the public label ``candidate.v``.
  Continuation lines, lines naming other files, unlabeled lines (summaries,
  global warnings) and any line that still contains private material after
  scope-clause removal are dropped. Control characters are removed and long
  messages are clipped. If nothing safe remains, the feedback has no entries
  (a minimal category-only summary).
* ``test_mismatch``: one aggregate checker summary (checks and errors) only. The
  simulation logs and the checker's free-text detail are never read.

Private terms are derived from the verification record itself (trusted file
paths and names, the compile ``-s`` top, simulation plusargs), so this module
needs no verification bundle. It imports only ``models`` and ``repair_models``
and reads only the executed candidate copy and the captured compile logs, each
with a hard byte bound.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path, PurePath
from typing import Collection, Sequence

from verilog_copilot import models as m
from verilog_copilot.models import CandidateOrigin, FailureCategory, StageStatus, Verdict, VerificationResult
from verilog_copilot.repair_models import (
    DEFAULT_REPAIR_LIMITS,
    MAX_FEEDBACK_MESSAGE_CHARS,
    PUBLIC_CANDIDATE_LABEL,
    FeedbackEntry,
    FeedbackKind,
    RepairLimits,
    SanitizedFeedback,
    check_feedback,
    feedback_size_bytes,
)

FEEDBACK_BUILDER_VERSION = "1"
_CLIP_MARK = "..."
# "<file>:<line>[:<column>]:<message>" as printed by Icarus (no column today).
_DIAGNOSTIC_RE = re.compile(r"^(?P<file>[^:\n]+?):(?P<line>\d{1,9})(?::(?P<column>\d{1,9}))?:(?P<message>.*)$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
# Hierarchical scope clauses such as " in `tb_adder4.dut'" name the private
# testbench; they are removed when they contain a private term.
_SCOPE_CLAUSE_RE = re.compile(r"\s+in\s+`[^`'\n]*'")
_ABSOLUTE_PATH_RE = re.compile(r"(?:^|[\s'\"(=:,\[<`])(?:/[^\s/]|~/|[A-Za-z]:[\\/])")


class FeedbackError(ValueError):
    """The verification record cannot produce repair feedback (not repairable)."""


class FeedbackBudgetError(FeedbackError):
    """Even the smallest valid feedback record for this outcome exceeds
    ``limits.max_feedback_bytes`` (review M3B-R1-I2). No repair request can be
    built, so the controller must stop before invoking a repair; this is a budget
    outcome, never evidence about the design."""


def minimum_feedback_bytes(category: str, omitted_entries: int = 0) -> int:
    """Encoded size of the smallest valid feedback record: the category-only
    summary with ``truncated=True`` and the given omitted count."""
    return feedback_size_bytes(SanitizedFeedback(category, (), True, omitted_entries))


def _identifier_pattern(term: str) -> re.Pattern[str]:
    # A private name matches only as a whole token: not inside a longer
    # identifier, so short names such as ``tb`` can be kept (review M3B-R1-I3).
    return re.compile(rf"(?<![A-Za-z0-9_$]){re.escape(term)}(?![A-Za-z0-9_$])")


def _contains_private(text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def private_terms_from_verification(verification: VerificationResult) -> frozenset[str]:
    """Names that must never reach a provider, read from the verification record:
    every trusted file path, its name and stem, the compile ``-s`` top, and each
    simulation plusarg name and value. Short names are kept: they are matched
    at identifier boundaries, never discarded (review M3B-R1-I3)."""
    terms: set[str] = set()
    for record in verification.trusted_files:
        if isinstance(record.path, str) and record.path:
            path = PurePath(record.path)
            terms.update({record.path, path.name, path.stem})
    for process in (verification.compile.process, verification.simulation.process):
        argv = list(process.argv) if process is not None and isinstance(process.argv, list) else []
        for i, arg in enumerate(argv):
            if arg == "-s" and i + 1 < len(argv):
                terms.add(argv[i + 1])
            elif isinstance(arg, str) and arg.startswith("+"):
                name, _, value = arg[1:].partition("=")
                terms.update(t for t in (name, value) if t)
    return frozenset(t for t in terms if isinstance(t, str) and t)


def _clean_message(message: str, candidate_names: Collection[str],
                   private: Sequence[re.Pattern[str]]) -> str | None:
    """Public message text, or None when the line cannot be made safe."""
    text = _ANSI_RE.sub("", message)
    text = _CONTROL_RE.sub(" ", text)
    for name in sorted(candidate_names, key=len, reverse=True):
        if name.startswith("/"):
            text = text.replace(name, PUBLIC_CANDIDATE_LABEL)
    if _contains_private(text, private):
        text = _SCOPE_CLAUSE_RE.sub(lambda match: "" if _contains_private(match.group(0), private)
                                    else match.group(0), text)
    text = " ".join(text.split())
    if not text or _contains_private(text, private) or _ABSOLUTE_PATH_RE.search(text):
        return None
    return text


def feedback_from_compiler_text(streams: Sequence[str], *, candidate_names: Collection[str],
                                candidate_line_count: int, private_terms: Collection[str] = (),
                                limits: RepairLimits = DEFAULT_REPAIR_LIMITS,
                                input_truncated: bool = False) -> SanitizedFeedback:
    """Pure core for ``compile_error`` feedback. ``streams`` are the captured
    compiler outputs in reading order; ``candidate_names`` are the exact path
    tokens that denote the executed candidate copy (as spelled in the compile
    argv and as an absolute path). The result always passes ``check_feedback``;
    ``FeedbackBudgetError`` is raised instead when not even the minimal summary
    fits ``limits.max_feedback_bytes``."""
    names = {n for n in candidate_names if isinstance(n, str) and n}
    private = [_identifier_pattern(t) for t in sorted({t for t in private_terms if isinstance(t, str) and t})]
    entries: list[FeedbackEntry] = []
    clipped = bool(input_truncated)
    for stream in streams:
        if not isinstance(stream, str):
            continue
        for raw in stream.splitlines():
            match = _DIAGNOSTIC_RE.match(raw.rstrip("\r"))
            if match is None or match.group("file") not in names:
                continue
            message = match.group("message")
            if message.lstrip(" \t").startswith(":"):
                continue  # continuation of a preceding (possibly private) diagnostic
            line = int(match.group("line"))
            column = int(match.group("column")) if match.group("column") else None
            if not 1 <= line <= candidate_line_count or (column is not None and column < 1):
                continue
            text = _clean_message(message, names, private)
            if text is None:
                continue
            if len(text) > MAX_FEEDBACK_MESSAGE_CHARS:
                text = text[:MAX_FEEDBACK_MESSAGE_CHARS - len(_CLIP_MARK)].rstrip() + _CLIP_MARK
                clipped = True
            entries.append(FeedbackEntry(FeedbackKind.COMPILER_DIAGNOSTIC, text, PUBLIC_CANDIDATE_LABEL,
                                         line, column))
    return _bounded_compile_feedback(entries, clipped, limits)


def _bounded_compile_feedback(entries: list[FeedbackEntry], clipped: bool, limits: RepairLimits) -> SanitizedFeedback:
    """Apply the entry and byte bounds. Raises ``FeedbackBudgetError`` when even
    the minimal summary cannot fit (review M3B-R1-I2); never returns an
    over-budget or otherwise invalid record."""
    category = FailureCategory.COMPILE_ERROR.value
    omitted = max(0, len(entries) - limits.max_feedback_entries)
    entries = entries[:limits.max_feedback_entries]
    feedback = SanitizedFeedback(category, tuple(entries), clipped or omitted > 0, omitted)
    while entries and (feedback_size_bytes(feedback) or limits.max_feedback_bytes + 1) > limits.max_feedback_bytes:
        entries.pop()
        omitted += 1
        feedback = SanitizedFeedback(category, tuple(entries), True, omitted)
    if check_feedback(feedback, limits):
        # Defensive: never hand an invalid record to a provider.
        feedback = SanitizedFeedback(category, (), True, omitted + len(entries))
    return _within_budget(feedback, limits)


def _within_budget(feedback: SanitizedFeedback, limits: RepairLimits) -> SanitizedFeedback:
    problems = check_feedback(feedback, limits)
    if problems:
        size = feedback_size_bytes(feedback)
        if size is not None and size > limits.max_feedback_bytes:
            raise FeedbackBudgetError(f"the smallest {feedback.category} feedback is {size} bytes; "
                                      f"limits.max_feedback_bytes is {limits.max_feedback_bytes}")
        raise FeedbackError("feedback could not be made valid: " + "; ".join(problems))
    return feedback


def checker_feedback(verification: VerificationResult,
                     limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> SanitizedFeedback:
    """``test_mismatch`` feedback: aggregate counts only."""
    checker = verification.checker
    entry = FeedbackEntry(FeedbackKind.CHECKER_SUMMARY, "", checks=checker.checks, errors=checker.errors)
    feedback = SanitizedFeedback(FailureCategory.TEST_MISMATCH.value, (entry,), False)
    size = feedback_size_bytes(feedback)
    if size is not None and size > limits.max_feedback_bytes:
        # Like the compile path: degrade to the category-only summary first.
        feedback = SanitizedFeedback(FailureCategory.TEST_MISMATCH.value, (), True, 1)
    return _within_budget(feedback, limits)


def _repairable_category(verification: VerificationResult) -> str:
    """The repairable category of a trusted M1 record, or FeedbackError. Mirrors
    ``repair_models.is_repairable`` for the verification part of an attempt."""
    if not isinstance(verification, VerificationResult):
        raise FeedbackError(f"expected VerificationResult, got {type(verification).__name__}")
    if verification.candidate_origin is not CandidateOrigin.TEAM_AUTHORED or verification.verdict is not Verdict.FAIL:
        raise FeedbackError("feedback is built only from a trusted, executed, failed verification")
    category = verification.failure_category
    if category is FailureCategory.COMPILE_ERROR and verification.compile.status is StageStatus.FAILED \
            and verification.simulation.status is StageStatus.NOT_RUN and verification.compile.process is not None:
        return category.value
    checker = verification.checker
    if category is FailureCategory.TEST_MISMATCH and verification.compile.status is StageStatus.OK \
            and verification.simulation.status is StageStatus.OK and checker is not None \
            and isinstance(checker.checks, int) and isinstance(checker.errors, int) \
            and not isinstance(checker.checks, bool) and not isinstance(checker.errors, bool) \
            and 1 <= checker.errors <= checker.checks:
        return category.value
    raise FeedbackError(f"category {getattr(category, 'value', category)!r} is not repairable")


def _read_bounded(path: str | None, limit: int) -> tuple[bytes | None, bool]:
    """Up to ``limit`` bytes of a regular file, and whether more existed.

    The file is opened non-blocking without following a final symlink, and the
    opened descriptor's type is checked before any read, so a FIFO or device
    substituted for evidence cannot stall the caller (review M3B-R1-I1). Returns
    ``(None, False)`` when the evidence is missing, unreadable or not a regular
    file; callers treat that as lost evidence."""
    if not isinstance(path, str) or not path:
        return None, False
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None, False
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None, False
        chunks, remaining = [], limit + 1
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1 << 16))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
    except OSError:
        return None, False
    finally:
        os.close(fd)
    data = b"".join(chunks)
    return data[:limit], len(data) > limit


def build_feedback(verification: VerificationResult,
                   limits: RepairLimits = DEFAULT_REPAIR_LIMITS) -> SanitizedFeedback:
    """Sanitized feedback for one repairable verification record.

    Raises ``FeedbackError`` when the record is not a trusted repairable failure,
    and ``FeedbackBudgetError`` when no valid feedback fits the byte budget.
    Evidence that cannot be read safely yields the minimal summary with
    ``truncated=True``; a missing or unreadable expected log is lost evidence and
    also sets ``truncated`` (review M3B-R1-N1)."""
    category = _repairable_category(verification)
    if category == FailureCategory.TEST_MISMATCH.value:
        return checker_feedback(verification, limits)
    minimal = _within_budget(SanitizedFeedback(category, (), True), limits)
    copy_path = verification.candidate_copy.path
    data, too_big = _read_bounded(copy_path, limits.max_candidate_bytes)
    if data is None or too_big or m.sha256_bytes(data) != verification.candidate_copy.sha256:
        return minimal  # not provably the executed copy: no line information is trusted
    try:
        line_count = len(data.decode("utf-8").splitlines())
    except UnicodeDecodeError:
        return minimal
    process = verification.compile.process
    argv = process.argv if isinstance(process.argv, list) else []
    names = {copy_path}
    copy_name = Path(copy_path).name
    if copy_name in argv:
        names.add(copy_name)  # as spelled on the compile command line (relative to its cwd)
    streams, truncated = [], bool(process.stdout_truncated or process.stderr_truncated or process.capture_errors)
    for path in (process.stderr_path, process.stdout_path):
        raw, more = _read_bounded(path, limits.max_stream_bytes)
        truncated = truncated or more or raw is None  # a lost stream is incomplete evidence
        if raw is not None:
            streams.append(raw.decode("utf-8", errors="replace"))
    return feedback_from_compiler_text(streams, candidate_names=names, candidate_line_count=line_count,
                                       private_terms=private_terms_from_verification(verification), limits=limits,
                                       input_truncated=truncated)


__all__ = ["FEEDBACK_BUILDER_VERSION", "FeedbackBudgetError", "FeedbackError", "build_feedback", "checker_feedback",
           "feedback_from_compiler_text", "minimum_feedback_bytes", "private_terms_from_verification"]
