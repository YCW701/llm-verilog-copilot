"""Closed reviewed mock-case registry (M2-C prerequisite; M2-P2). Offline.

The registry pins every response file and every expected candidate by sha256.
These tests check the pins against the real files, the linkage to the approved
M2-A examples and to reviewed M1 candidates, bounded/contained loading, and that
``reviewed_evidence`` recognizes only exact bytes.
"""

from __future__ import annotations

import dataclasses
import hashlib
import shutil
import subprocess

import pytest

import generation_examples as ex
from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.models import ExtractionStatus, FailureCategory, GenerationCategory, ProviderErrorCode

MiB = 1024 * 1024
CANDIDATE_CASES = [c for c in reg.case_ids() if reg.REGISTRY[c].expected_candidate_sha256]


def _candidate_bytes(case: reg.MockCase) -> bytes:
    if case.reviewed_fixture_ref:
        return (ex.REPO_ROOT / case.reviewed_fixture_ref).read_bytes()
    assert case.case_id == "wrong-interface"
    return ex.WRONG_INTERFACE_RTL


def test_registry_identity_and_closed_case_set():
    assert reg.REGISTRY_ID == "adder4-generation-v1"
    assert reg.case_ids() == sorted([
        "raw-correct", "fenced-correct", "fenced-wrong-behavior", "fenced-syntax-error", "fenced-silent-hang",
        "fenced-policy-violation", "wrong-interface", "empty", "multiple-blocks", "provider-unavailable"])
    assert reg.get_case("missing-case") is None  # the approved error example's unregistered case
    assert all(c.task_id == "adder4" for c in reg.REGISTRY.values())


@pytest.mark.parametrize("case_id", [c for c in reg.case_ids() if reg.REGISTRY[c].response_ref])
def test_pinned_response_files_match(case_id):
    case = reg.REGISTRY[case_id]
    path = reg.GENERATION_FIXTURE_ROOT / case.response_ref
    data = path.read_bytes()
    assert len(data) == case.response_bytes
    assert hashlib.sha256(data).hexdigest() == case.response_sha256
    assert reg.load_response_text(case, max_bytes=MiB) == data.decode("utf-8")


@pytest.mark.parametrize("case_id", CANDIDATE_CASES)
def test_expected_candidates_are_exact_reviewed_bytes_inside_the_response(case_id):
    case = reg.REGISTRY[case_id]
    body = _candidate_bytes(case)
    assert hashlib.sha256(body).hexdigest() == case.expected_candidate_sha256
    response = (reg.GENERATION_FIXTURE_ROOT / case.response_ref).read_bytes()
    if case_id == "raw-correct":
        assert response == body
    else:
        assert response.count(body) == 1 and response.count(b"```verilog\n") == 1
        assert response.index(body) == response.index(b"```verilog\n") + len(b"```verilog\n")
    assert case.expected_extraction is ExtractionStatus.OK


def test_failure_cases_have_their_reviewed_shapes():
    empty, multi, error = (reg.REGISTRY[c] for c in ("empty", "multiple-blocks", "provider-unavailable"))
    assert empty.response_bytes == 0 and reg.load_response_text(empty, max_bytes=MiB) == ""
    assert (reg.GENERATION_FIXTURE_ROOT / multi.response_ref).read_bytes().count(b"```verilog\n") == 2
    assert error.response_ref is None and error.error.code is ProviderErrorCode.SERVICE_UNAVAILABLE
    for case in (empty, multi, error):
        assert case.expected_candidate_sha256 is None and case.reviewed_fixture_ref is None


def test_expected_outcomes_are_contract_categories():
    valid = {c.value for c in GenerationCategory} | {c.value for c in FailureCategory}
    assert {c.expected_outcome for c in reg.REGISTRY.values()} <= valid
    assert reg.REGISTRY["fenced-correct"].expected_outcome == FailureCategory.NONE.value


def test_registry_links_to_the_approved_m2a_examples():
    assert reg.REGISTRY["fenced-correct"].response_sha256 == ex.response_ok(1).raw_sha256
    assert reg.REGISTRY["wrong-interface"].response_sha256 == ex.response_ok(3).raw_sha256
    example = ex.candidate_reviewed().provenance.reviewed_fixture
    evidence = reg.reviewed_evidence("fenced-correct", (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes())
    assert evidence == example


# --- reviewed_evidence: exact bytes only -----------------------------------------------------


@pytest.mark.parametrize("case_id", CANDIDATE_CASES)
def test_reviewed_evidence_for_exact_bytes(case_id):
    case = reg.REGISTRY[case_id]
    evidence = reg.reviewed_evidence(case_id, _candidate_bytes(case))
    assert evidence is not None and evidence.matched
    assert evidence.registry_id == reg.REGISTRY_ID and evidence.case_id == case_id
    assert evidence.expected_sha256 == evidence.observed_sha256 == case.expected_candidate_sha256
    if case_id == "wrong-interface":
        assert evidence.fixture_ref == "tests/fixtures/generation/adder4/wrong-interface.response"


@pytest.mark.parametrize("case_id", CANDIDATE_CASES)
def test_reviewed_evidence_rejects_changed_bytes(case_id):
    body = _candidate_bytes(reg.REGISTRY[case_id])
    one_byte = body[:-2] + bytes([body[-2] ^ 1]) + body[-1:]
    crlf = body.replace(b"\n", b"\r\n")
    for changed in (one_byte, crlf, body + b"\n", body[:-1], b""):
        assert reg.reviewed_evidence(case_id, changed) is None


def test_reviewed_evidence_ignores_unknown_cases_and_non_bytes():
    correct = (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes()
    assert reg.reviewed_evidence("missing-case", correct) is None
    assert reg.reviewed_evidence("empty", b"") is None
    assert reg.reviewed_evidence("multiple-blocks", correct) is None
    assert reg.reviewed_evidence("fenced-correct", correct.decode()) is None  # str, not bytes
    # Same bytes, other case: evidence names the case actually asked about.
    assert reg.reviewed_evidence("raw-correct", correct).case_id == "raw-correct"


# --- Bounded, contained loading -----------------------------------------------------------------


def _tmp_case(tmp_path, data: bytes, **pins):
    (tmp_path / "adder4").mkdir(exist_ok=True)
    (tmp_path / "adder4" / "x.response").write_bytes(data)
    return dataclasses.replace(reg.REGISTRY["fenced-correct"], response_ref="adder4/x.response",
                               response_bytes=len(data), response_sha256=hashlib.sha256(data).hexdigest(), **pins)


def test_tampered_same_size_file_is_rejected(tmp_path):
    good = (reg.GENERATION_FIXTURE_ROOT / "adder4" / "fenced-correct.response").read_bytes()
    case = _tmp_case(tmp_path, good)
    (tmp_path / "adder4" / "x.response").write_bytes(good.replace(b"a + b", b"a - b"))
    with pytest.raises(reg.RegistryIntegrityError, match="pinned size/sha256"):
        reg.load_response_text(case, max_bytes=MiB, root=tmp_path)


def test_grown_file_and_low_limit_are_rejected(tmp_path):
    case = _tmp_case(tmp_path, b"module m; endmodule\n")
    with pytest.raises(reg.RegistryIntegrityError, match="exceeds"):
        reg.load_response_text(case, max_bytes=5, root=tmp_path)
    (tmp_path / "adder4" / "x.response").write_bytes(b"module m; endmodule\n// grown\n")
    with pytest.raises(reg.RegistryIntegrityError, match="exceeds"):
        reg.load_response_text(case, max_bytes=MiB, root=tmp_path)


@pytest.mark.parametrize("ref", ["../outside.response", "/etc/hosts", "adder4/../../outside.response", "",
                                 "adder4//x.response", None])
def test_unsafe_references_are_rejected(tmp_path, ref):
    case = dataclasses.replace(_tmp_case(tmp_path, b"x"), response_ref=ref)
    with pytest.raises(reg.RegistryIntegrityError):
        reg.load_response_text(case, max_bytes=MiB, root=tmp_path)


def test_symlink_escaping_the_root_is_rejected(tmp_path):
    root, outside = tmp_path / "root", tmp_path / "outside.response"
    (root / "adder4").mkdir(parents=True)
    outside.write_bytes(b"x")
    (root / "adder4" / "x.response").symlink_to(outside)
    case = dataclasses.replace(reg.REGISTRY["fenced-correct"], response_ref="adder4/x.response",
                               response_bytes=1, response_sha256=hashlib.sha256(b"x").hexdigest())
    with pytest.raises(reg.RegistryIntegrityError, match="outside"):
        reg.load_response_text(case, max_bytes=MiB, root=root)


def test_missing_file_and_invalid_utf8_are_rejected(tmp_path):
    case = _tmp_case(tmp_path, b"\xff\xfe not utf-8")
    with pytest.raises(reg.RegistryIntegrityError, match="UTF-8"):
        reg.load_response_text(case, max_bytes=MiB, root=tmp_path)
    (tmp_path / "adder4" / "x.response").unlink()
    with pytest.raises(reg.RegistryIntegrityError, match="missing"):
        reg.load_response_text(case, max_bytes=MiB, root=tmp_path)


def test_response_fixtures_are_byte_exact_in_git():
    if shutil.which("git") is None or not (ex.REPO_ROOT / ".git").exists():
        pytest.skip("SKIPPED: git checkout not available")
    paths = [f"tests/fixtures/generation/{reg.REGISTRY[c].response_ref}" for c in reg.case_ids()
             if reg.REGISTRY[c].response_ref]
    out = subprocess.run(["git", "check-attr", "text", "--", *paths], cwd=ex.REPO_ROOT, capture_output=True,
                         text=True, check=True, timeout=30).stdout.splitlines()
    assert len(out) == len(paths) and all(line.endswith(": text: unset") for line in out), out


def test_reviewed_evidence_cannot_be_given_a_caller_registry():
    """Trust anchor: only the module's pinned REGISTRY is consulted. A caller-built
    case carrying the hash of arbitrary bytes cannot produce evidence."""
    import inspect

    assert list(inspect.signature(reg.reviewed_evidence).parameters) == ["case_id", "candidate_bytes"]
    forged_bytes = b"module adder4(input [3:0] a, b, output [4:0] sum); assign sum = 0; endmodule\n"
    forged = {"fenced-correct": dataclasses.replace(reg.REGISTRY["fenced-correct"],
                                                    expected_candidate_sha256=hashlib.sha256(forged_bytes).hexdigest())}
    with pytest.raises(TypeError):
        reg.reviewed_evidence("fenced-correct", forged_bytes, forged)
    with pytest.raises(TypeError):
        reg.reviewed_evidence("fenced-correct", forged_bytes, registry=forged)
    assert reg.reviewed_evidence("fenced-correct", forged_bytes) is None


# --- Review M2B-R1-I1: filesystem errors become RegistryIntegrityError --------------------------

import errno  # noqa: E402
import os  # noqa: E402
import pathlib  # noqa: E402

FENCED = reg.REGISTRY["fenced-correct"]


class _FailingRead:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, _n):
        raise OSError(errno.EIO, "Input/output error (injected)")


@pytest.mark.parametrize("raised,needle", [
    (PermissionError(errno.EACCES, "Permission denied (injected)"), "PermissionError"),
    (FileNotFoundError(errno.ENOENT, "No such file (removed after stat, injected)"), "FileNotFoundError"),
    (OSError(errno.EIO, "Input/output error (injected)"), "OSError"),
], ids=["permission", "vanished", "io"])
def test_open_failures_are_registry_integrity_errors(monkeypatch, raised, needle):
    """M2B-R1-I1 reproduction: these escaped as raw OSError before the fix."""
    def failing_open(*_a, **_k):
        raise raised

    monkeypatch.setattr(reg, "open", failing_open, raising=False)
    with pytest.raises(reg.RegistryIntegrityError, match=f"could not be read: {needle}") as info:
        reg.load_response_text(FENCED, max_bytes=MiB)
    assert info.value.__cause__ is raised


def test_read_failure_is_a_registry_integrity_error(monkeypatch):
    monkeypatch.setattr(reg, "open", lambda *_a, **_k: _FailingRead(), raising=False)
    with pytest.raises(reg.RegistryIntegrityError, match="could not be read"):
        reg.load_response_text(FENCED, max_bytes=MiB)


def test_stat_failure_is_a_registry_integrity_error(monkeypatch):
    real_stat = pathlib.Path.stat

    def failing_stat(self, *args, **kwargs):
        if self.name == "fenced-correct.response":
            raise PermissionError(errno.EACCES, "Permission denied (injected stat)")
        return real_stat(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "stat", failing_stat)
    with pytest.raises(reg.RegistryIntegrityError):
        reg.load_response_text(FENCED, max_bytes=MiB)


def test_symlink_loop_is_a_registry_integrity_error(tmp_path):
    (tmp_path / "adder4").mkdir()
    loop = tmp_path / "adder4" / "fenced-correct.response"
    loop.symlink_to(loop)
    with pytest.raises(reg.RegistryIntegrityError):
        reg.load_response_text(FENCED, max_bytes=MiB, root=tmp_path)


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="SKIPPED: file permissions are not enforced for root or on this platform")
def test_real_unreadable_file_is_a_registry_integrity_error(tmp_path):
    """The reviewer's real reproduction: a correctly sized copy with mode 000."""
    target = tmp_path / FENCED.response_ref
    target.parent.mkdir(parents=True)
    shutil.copyfile(reg.GENERATION_FIXTURE_ROOT / FENCED.response_ref, target)
    target.chmod(0)
    try:
        with pytest.raises(reg.RegistryIntegrityError, match="PermissionError"):
            reg.load_response_text(FENCED, max_bytes=MiB, root=tmp_path)
    finally:
        target.chmod(0o600)


def test_cancellation_is_not_converted(monkeypatch):
    def interrupted(*_a, **_k):
        raise KeyboardInterrupt

    monkeypatch.setattr(reg, "open", interrupted, raising=False)
    with pytest.raises(KeyboardInterrupt):
        reg.load_response_text(FENCED, max_bytes=MiB)


def test_normal_loading_still_works_after_the_fix():
    for case_id in reg.case_ids():
        case = reg.REGISTRY[case_id]
        if case.response_ref:
            assert len(reg.load_response_text(case, max_bytes=MiB).encode()) == case.response_bytes
