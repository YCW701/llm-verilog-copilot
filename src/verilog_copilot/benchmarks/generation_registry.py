"""Closed registry of reviewed mock generation cases (M2-C prerequisite, M2-P2).

Registry decision (user, November 16, 2026; DECISIONS section 7 note):
* **Format:** this reviewed Python module. Every case pins its response file's
  sha256 and size, and every case with a candidate pins the exact sha256 of the
  candidate bytes extraction must produce. A changed file fails loading and the
  tests; nothing here can be supplied or overridden by a response or JSON record.
* **Custodian:** Role 3 (RTL Simulation & Verification); the named student is
  still open under Q01.
* **Changes:** add or change an entry only under an exact-file ownership claim,
  with an implementation handoff and independent review. Never change an entry
  to make a run pass.

``expected_extraction`` and ``expected_outcome`` are reviewed expectations for
the future extractor (M2-C) and controller (M2-E). M2-B does not execute them.

``reviewed_evidence`` is the registry's half of trust: it recognizes exact
reviewed bytes. Deciding a candidate's origin is the controller's job (M2-E).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from verilog_copilot.models import (
    ExtractionStatus,
    FinishReason,
    ProviderError,
    ProviderErrorCode,
    ReviewedFixtureEvidence,
    is_safe_relative_ref,
)

REGISTRY_ID = "adder4-generation-v1"
REPO_ROOT = Path(__file__).resolve().parents[3]
GENERATION_FIXTURE_ROOT = REPO_ROOT / "tests" / "fixtures" / "generation"
_GENERATION_FIXTURE_PREFIX = "tests/fixtures/generation/"
_CANDIDATES = "tests/fixtures/adder4/candidates/"


class RegistryIntegrityError(Exception):
    """A registered response file is missing, escapes its root, or no longer
    matches its pinned size/hash."""


@dataclass(frozen=True)
class MockCase:
    case_id: str
    task_id: str
    summary: str
    # Response file relative to GENERATION_FIXTURE_ROOT, with pinned size/hash.
    response_ref: str | None
    response_bytes: int | None
    response_sha256: str | None
    finish_reason: FinishReason
    error: ProviderError | None
    # Reviewed expectations for M2-C/M2-E (not executed by M2-B).
    expected_extraction: ExtractionStatus
    expected_candidate_sha256: str | None
    reviewed_fixture_ref: str | None  # existing reviewed RTL with the same bytes, if any
    expected_outcome: str             # a GenerationCategory or M1 FailureCategory value


def _ok(case_id: str, summary: str, size: int, sha: str, extraction: ExtractionStatus, candidate_sha: str | None,
        fixture: str | None, outcome: str) -> MockCase:
    return MockCase(case_id, "adder4", summary, f"adder4/{case_id}.response", size, sha, FinishReason.STOP, None,
                    extraction, candidate_sha, fixture, outcome)


_CORRECT_SHA = "a2aa76716347986d7263c54a822e104463fd054bcc032e5ecae0e6a9c5b210ad"

REGISTRY: dict[str, MockCase] = {case.case_id: case for case in (
    _ok("raw-correct", "Raw correct adder4 RTL (the reviewed correct.v bytes).",
        189, "a2aa76716347986d7263c54a822e104463fd054bcc032e5ecae0e6a9c5b210ad",
        ExtractionStatus.OK, _CORRECT_SHA, _CANDIDATES + "correct.v", "none"),
    _ok("fenced-correct", "Correct adder4 RTL in one ```verilog fence with a prose line.",
        224, "df3608d3c93114e16197c0f59d20ba3e2a784ff570049082c4f41277ce0e6867",
        ExtractionStatus.OK, _CORRECT_SHA, _CANDIDATES + "correct.v", "none"),
    _ok("fenced-wrong-behavior", "Compiles but drops the carry out (wrong_behavior.v).",
        250, "c0babdd73c15cee0366edd2a1d5905d316e5fefb9f9073768683f042a7404edd",
        ExtractionStatus.OK, "2039962798f192731b76763f06e746e058562c20fcb9fe1fbbe7782e7b01c128",
        _CANDIDATES + "wrong_behavior.v", "test_mismatch"),
    _ok("fenced-syntax-error", "Valid header, missing semicolon in the body (syntax_error.v).",
        242, "8178242bf81ab248b2eb138d0e944180ae6f2c003d7f8a171c196e215d55b237",
        ExtractionStatus.OK, "c2095506763ff9506d2df131ac81f08212023f2b07b4e90d121a5d8bfe472b7f",
        _CANDIDATES + "syntax_error.v", "compile_error"),
    _ok("fenced-silent-hang", "Admitted design that never finishes simulating (hang_silent.v).",
        468, "468f7350b02542ed0d2a9279de58b9b915a36b257e77cf3762bcf08391a16732",
        ExtractionStatus.OK, "16d9904a01cad27d8dc3b69ce41e5ba51c6b6c7cbc42d609cff45cd8599c2c3f",
        _CANDIDATES + "hang_silent.v", "simulation_timeout"),
    _ok("fenced-policy-violation", "Nonce-forging design rejected by the M1 admission screen (nonce_forgery.v).",
        541, "5ec70db67c7b8f561fff54f861a7b1838b188f166a41e532d3bbe773e86fdfcc",
        ExtractionStatus.OK, "7bb2d68fa746be22d831fd95308061912fa399115e64b222874fa8cef6c88677",
        _CANDIDATES + "nonce_forgery.v", "candidate_policy_violation"),
    _ok("wrong-interface", "Output named s[3:0] instead of sum[4:0]; synthetic, never compiled.",
        142, "43548d6d0f167b1aa4216ee9d4ad37bda7cb5125d33587160d6c89364147756b",
        ExtractionStatus.OK, "504381a6a6bd8d9edbb45f6ea215cc49bdab7769b1e576051b3a3d7a0844065c",
        None, "interface_mismatch"),
    _ok("empty", "Empty response.",
        0, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ExtractionStatus.EMPTY_RESPONSE, None, None, "extraction_error"),
    _ok("multiple-blocks", "Two verilog fences; extraction must not pick one.",
        450, "cec9c0f3bb8332e31586c1f205d553a30b1f46fa9efc20c4bef3a1da499f7646",
        ExtractionStatus.MULTIPLE_BLOCKS, None, None, "extraction_error"),
    MockCase("provider-unavailable", "adder4", "Normalized provider/service failure; no response text.",
             None, None, None, FinishReason.ERROR,
             ProviderError(ProviderErrorCode.SERVICE_UNAVAILABLE, "mock service unavailable (reviewed error case)"),
             ExtractionStatus.NOT_RUN, None, None, "provider_error"),
)}


def case_ids() -> list[str]:
    return sorted(REGISTRY)


def get_case(case_id: str, registry: dict[str, MockCase] | None = None) -> MockCase | None:
    """The registered case, or None. The registry is closed: unknown IDs never
    fall back to a default."""
    return (REGISTRY if registry is None else registry).get(case_id)


def load_response_text(case: MockCase, *, max_bytes: int, root: Path = GENERATION_FIXTURE_ROOT) -> str:
    """Read a registered response, bounded and verified against its pins.

    Raises RegistryIntegrityError if the case has no response, the reference is
    unsafe or resolves outside ``root`` (including via symlinks), the file is
    larger than ``max_bytes`` or its pinned size, the bytes no longer match the
    pinned hash or are not valid UTF-8, or any filesystem operation fails
    (``OSError`` from resolve/stat/open/read, e.g. permission denied or a file
    removed between checks; review M2B-R1-I1). Only ``OSError`` is converted, with
    the original kept as ``__cause__``; other exceptions (including cancellation)
    propagate unchanged."""
    ref = case.response_ref
    if ref is None or not is_safe_relative_ref(ref):
        raise RegistryIntegrityError(f"case {case.case_id!r} has no safe response reference")
    limit = min(max_bytes, case.response_bytes if case.response_bytes is not None else -1)
    try:
        base = Path(root).resolve()
        target = (base / ref).resolve()
        if not target.is_relative_to(base) or not target.is_file():
            raise RegistryIntegrityError(f"response for {case.case_id!r} is missing or outside the fixture root")
        if limit < 0 or target.stat().st_size > limit:
            raise RegistryIntegrityError(f"response for {case.case_id!r} exceeds its pinned size or limit")
        with open(target, "rb") as handle:
            data = handle.read(limit + 1)  # a file growing after stat() still cannot exceed the bound
    except OSError as exc:
        raise RegistryIntegrityError(
            f"response for {case.case_id!r} could not be read: {type(exc).__name__}: {exc.strerror or exc}") from exc
    if len(data) != case.response_bytes or hashlib.sha256(data).hexdigest() != case.response_sha256:
        raise RegistryIntegrityError(f"response for {case.case_id!r} does not match its pinned size/sha256")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RegistryIntegrityError(f"response for {case.case_id!r} is not valid UTF-8") from exc


def reviewed_evidence(case_id: str, candidate_bytes: bytes) -> ReviewedFixtureEvidence | None:
    """Evidence that ``candidate_bytes`` are exactly a registered case's reviewed
    candidate, or None.

    The hash is computed here from the bytes and compared with the value pinned in
    this module's REGISTRY. There is deliberately no registry parameter: a caller
    cannot supply a case (and so a hash) of its own. No caller-, response- or
    JSON-supplied hash is accepted. A single
    changed byte or a line-ending conversion returns None. This recognizes bytes
    only; the controller (M2-E) decides origin."""
    case = REGISTRY.get(case_id)
    if case is None or case.expected_candidate_sha256 is None or not isinstance(candidate_bytes, bytes):
        return None
    observed = hashlib.sha256(candidate_bytes).hexdigest()
    if observed != case.expected_candidate_sha256:
        return None
    fixture = case.reviewed_fixture_ref or _GENERATION_FIXTURE_PREFIX + case.response_ref
    return ReviewedFixtureEvidence(REGISTRY_ID, case.case_id, fixture, case.expected_candidate_sha256, observed)
