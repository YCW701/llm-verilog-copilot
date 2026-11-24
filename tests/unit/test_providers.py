"""Provider contract and deterministic mock adapter (M2-B). Offline.

Contract cases here are written against the Provider protocol so the replay
adapter (M2-F) can reuse them. The mock alone does not meet M2-AC3, which needs
both adapters.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

import generation_examples as ex
from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot import controller, models
from verilog_copilot.config import GenerationConfig, GenerationLimits
from verilog_copilot.generation_storage import inspect_run
from verilog_copilot.models import (
    MAX_PROVIDER_ERROR_MESSAGE_CHARS,
    FinishReason,
    GenerationMode,
    ProviderErrorCode,
    ProviderKind,
    ProvenancePolicy,
    ResponseStatus,
    check_capabilities,
    check_response,
    request_fingerprint,
)
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers import base
from verilog_copilot.providers.mock import MockProvider
from verilog_copilot.providers.replay import MAX_RESPONSE_RECORD_BYTES, ReplayProvider

TASK = local_tasks.get_task_spec("adder4")
CLOCK = "2026-11-16T12:00:00+00:00"


def request(**limits):
    cfg = GenerationConfig(task_id="adder4", provider="mock", model_label="offline-mock",
                           mode=GenerationMode.VERIFY, output_dir=Path("runs/unused"), mock_case_id="raw-correct",
                           limits=GenerationLimits(**limits))
    return build_generation_request(TASK, cfg, created_at=CLOCK)


def provider(case_id, **kw):
    counter = iter(range(1, 10_000))
    return MockProvider(case_id, clock=lambda: CLOCK, id_factory=lambda p: f"{p}-{next(counter):032x}", **kw)


def test_mock_satisfies_the_protocol_and_declares_capabilities():
    mock = provider("raw-correct")
    assert isinstance(mock, base.Provider)
    caps = mock.capabilities
    assert check_capabilities(caps) == []
    assert (caps.adapter_id, caps.kind, caps.supported_settings, caps.max_response_bytes, caps.provenance_policy) == (
        "mock", ProviderKind.OFFLINE_MOCK, (), 1024 * 1024, ProvenancePolicy.REVIEWED_FIXTURE_REGISTRY)


@pytest.mark.parametrize("case_id", reg.case_ids())
def test_every_registered_case_returns_its_reviewed_response(case_id):
    case = reg.REGISTRY[case_id]
    req = request()
    mock = provider(case_id)
    response = mock.generate(req)
    assert mock.calls == 1
    assert check_response(response) == []
    assert response.request_id == req.request_id and response.model_label == req.model_label
    assert response.response_id == f"rsp-{1:032x}" and response.created_at == CLOCK
    assert (response.usage, response.source, response.provider_request_id) == (None, None, None)
    if case.error is not None:
        assert response.status is ResponseStatus.ERROR and response.error.code is case.error.code
        assert response.raw_text is None
    else:
        assert response.status is ResponseStatus.OK and response.finish_reason is FinishReason.STOP
        assert response.raw_sha256 == case.response_sha256 and response.raw_bytes == case.response_bytes


def test_mock_is_deterministic_with_fresh_ids():
    mock = provider("fenced-correct")
    first, second = mock.generate(request()), mock.generate(request())
    assert first.raw_text == second.raw_text and first.response_id != second.response_id
    assert mock.calls == 2  # each generate() is exactly one invocation; no hidden retries


def test_no_subprocess_or_network_during_generation(monkeypatch):
    def forbidden(*_a, **_k):
        raise AssertionError("providers must not start processes or open sockets")

    for target, name in ((subprocess, "Popen"), (subprocess, "run"), (os, "system"), (socket, "socket"),
                         (socket, "create_connection")):
        monkeypatch.setattr(target, name, forbidden)
    for case_id in reg.case_ids() + ["missing-case"]:
        assert check_response(provider(case_id).generate(request())) == []


def test_unknown_case_and_case_for_another_task():
    assert provider("missing-case").generate(request()).error.code is ProviderErrorCode.CASE_NOT_FOUND
    other = {"raw-correct": dataclasses.replace(reg.REGISTRY["raw-correct"], task_id="mac8")}
    response = provider("raw-correct", registry=other).generate(request())
    assert response.error.code is ProviderErrorCode.CASE_NOT_FOUND and response.raw_text is None


def test_unsupported_setting_is_a_normalized_error():
    req = request()
    settings = (("temperature", 0.2),)
    req = dataclasses.replace(req, settings=settings, fingerprint=request_fingerprint(
        req.task, prompt_version=req.prompt_version, prompt_text=req.prompt_text, model_label=req.model_label,
        max_response_bytes=req.max_response_bytes, settings=settings))
    response = provider("raw-correct").generate(req)
    assert response.error.code is ProviderErrorCode.UNSUPPORTED_SETTING and "temperature" in response.error.message


def test_invalid_request_is_a_normalized_error_not_an_exception():
    req = dataclasses.replace(request(), fingerprint="0" * 64)
    response = provider("raw-correct").generate(req)
    assert response.error.code is ProviderErrorCode.INTERNAL_ERROR and check_response(response) == []


def test_response_over_the_request_limit_returns_no_text():
    req = request(max_response_bytes=200, max_candidate_bytes=200)
    response = provider("fenced-silent-hang").generate(req)  # 468-byte response
    assert response.error.code is ProviderErrorCode.RESPONSE_TOO_LARGE and response.raw_text is None
    assert provider("raw-correct").generate(req).status is ResponseStatus.OK  # 189 bytes fits


def test_tampered_fixture_is_an_integrity_error_never_an_ok_response(tmp_path):
    root = tmp_path / "generation"
    shutil.copytree(reg.GENERATION_FIXTURE_ROOT, root)
    path = root / reg.REGISTRY["fenced-correct"].response_ref
    path.write_bytes(path.read_bytes().replace(b"a + b", b"a - b"))
    response = provider("fenced-correct", fixture_root=root).generate(request())
    assert response.status is ResponseStatus.ERROR and response.raw_text is None
    assert response.error.code is ProviderErrorCode.INTERNAL_ERROR and "integrity" in response.error.message
    untouched = provider("raw-correct", fixture_root=root).generate(request())
    assert untouched.status is ResponseStatus.OK


def test_error_messages_are_bounded():
    long_case = {"raw-correct": dataclasses.replace(reg.REGISTRY["provider-unavailable"], case_id="raw-correct",
                                                    error=reg.REGISTRY["provider-unavailable"].error.__class__(
                                                        ProviderErrorCode.SERVICE_UNAVAILABLE, "x" * 2000))}
    response = provider("raw-correct", registry=long_case).generate(request())
    assert len(response.error.message) == MAX_PROVIDER_ERROR_MESSAGE_CHARS and check_response(response) == []


def test_constructor_and_call_type_guards():
    with pytest.raises(ValueError):
        MockProvider("../escape")
    with pytest.raises(TypeError):
        provider("raw-correct").generate(None)


def test_mock_text_is_data_only():
    """The policy-violation case is returned verbatim as text; nothing executes it."""
    response = provider("fenced-policy-violation").generate(request())
    assert "$display" in response.raw_text
    assert hashlib.sha256(response.raw_text.encode()).hexdigest() == reg.REGISTRY["fenced-policy-violation"].response_sha256


FORBIDDEN_FOR_PROVIDERS = ("verilog_copilot.benchmarks.local_fixtures", "verilog_copilot.tools",
                           "verilog_copilot.rtl", "verilog_copilot.storage", "verilog_copilot.config",
                           "subprocess", "socket", "importlib")


@pytest.mark.parametrize("module", ["__init__.py", "base.py", "mock.py", "replay.py"])
def test_provider_import_boundary(module):
    tree = ast.parse((ex.REPO_ROOT / "src" / "verilog_copilot" / "providers" / module).read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not {m for m in imported for f in FORBIDDEN_FOR_PROVIDERS if m == f or m.startswith(f + ".")}, imported


def test_importing_the_mock_loads_no_verifier_or_tool_code():
    import sys

    code = ("import sys, verilog_copilot.providers.mock; "
            "print(sorted(m for m in sys.modules if m.startswith(('verilog_copilot.tools', "
            "'verilog_copilot.benchmarks.local_fixtures', 'verilog_copilot.rtl', 'verilog_copilot.storage'))))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True,
                         env={"PYTHONPATH": str(ex.REPO_ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.stdout.strip() == "[]"


# --- Review M2B-R1-I1: fixture I/O failures become normalized error responses ------------------

import errno  # noqa: E402


def _assert_normalized_io_error(mock, response, needle):
    assert mock.calls == 1  # one invocation, no retry
    assert response.status is ResponseStatus.ERROR
    assert response.error.code is ProviderErrorCode.INTERNAL_ERROR
    assert "could not be read" in response.error.message and needle in response.error.message
    assert (response.raw_text, response.raw_sha256, response.raw_bytes) == (None, None, None)
    assert len(response.error.message) <= MAX_PROVIDER_ERROR_MESSAGE_CHARS
    assert check_response(response) == []


@pytest.mark.parametrize("raised,needle", [
    (PermissionError(errno.EACCES, "Permission denied (injected)"), "PermissionError"),
    (FileNotFoundError(errno.ENOENT, "No such file (removed after stat, injected)"), "FileNotFoundError"),
    (OSError(errno.EIO, "Input/output error (injected)"), "OSError"),
], ids=["permission", "vanished", "io"])
def test_fixture_open_failure_returns_a_normalized_error(monkeypatch, raised, needle):
    """M2B-R1-I1 reproduction: generate() raised instead of returning a response."""
    def failing_open(*_a, **_k):
        raise raised

    monkeypatch.setattr(reg, "open", failing_open, raising=False)
    mock = provider("fenced-correct")
    _assert_normalized_io_error(mock, mock.generate(request()), needle)


def test_fixture_read_failure_returns_a_normalized_error(monkeypatch):
    class FailingRead:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, _n):
            raise OSError(errno.EIO, "Input/output error (injected read)")

    monkeypatch.setattr(reg, "open", lambda *_a, **_k: FailingRead(), raising=False)
    mock = provider("raw-correct")
    _assert_normalized_io_error(mock, mock.generate(request()), "OSError")


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0,
                    reason="SKIPPED: file permissions are not enforced for root or on this platform")
def test_real_unreadable_fixture_returns_a_normalized_error(tmp_path):
    """The reviewer's real reproduction: a correctly sized copy with mode 000."""
    case = reg.REGISTRY["raw-correct"]
    target = tmp_path / case.response_ref
    target.parent.mkdir(parents=True)
    shutil.copyfile(reg.GENERATION_FIXTURE_ROOT / case.response_ref, target)
    target.chmod(0)
    try:
        mock = provider("raw-correct", fixture_root=tmp_path)
        _assert_normalized_io_error(mock, mock.generate(request()), "PermissionError")
    finally:
        target.chmod(0o600)


def test_valid_and_tampered_controls_after_the_io_fix(tmp_path):
    assert provider("raw-correct").generate(request()).status is ResponseStatus.OK
    root = tmp_path / "generation"
    shutil.copytree(reg.GENERATION_FIXTURE_ROOT, root)
    path = root / reg.REGISTRY["fenced-correct"].response_ref
    path.write_bytes(path.read_bytes().replace(b"a + b", b"a - b"))
    tampered = provider("fenced-correct", fixture_root=root).generate(request())
    assert tampered.error.code is ProviderErrorCode.INTERNAL_ERROR and "pinned size/sha256" in tampered.error.message


@pytest.fixture
def recorded_mock(tmp_path, monkeypatch):
    def create(case_id="raw-correct"):
        output = tmp_path / case_id
        cfg = GenerationConfig(TASK.task_id, "mock", "offline-mock", GenerationMode.GENERATE_ONLY,
                               output, mock_case_id=case_id)
        controller.run_one_shot(TASK, MockProvider(case_id), cfg)
        return output, next(output.rglob("response.json"))

    monkeypatch.setattr(controller, "collect_code_revision",
                        lambda _: {"revision": None, "dirty": None, "reason": "fixture run"})
    return create


def rewrite_source(root, path, value):
    """Replace one scratch source document and make the result point at its new hash."""
    data = json.dumps(value).encode()
    path.write_bytes(data)
    result_path = root / "result.json"
    result = json.loads(result_path.read_bytes())
    ref = next(ref for ref in result["artifacts"] if ref["path"] == path.relative_to(root).as_posix())
    ref["sha256"] = models.sha256_bytes(data)
    result_path.write_text(json.dumps(result))


@pytest.mark.parametrize("kind", ["mock", "replay"])
def test_offline_adapters_share_one_request_response_contract(kind, recorded_mock, monkeypatch):
    _, path = recorded_mock()
    adapter = MockProvider("raw-correct") if kind == "mock" else ReplayProvider(path)
    assert isinstance(adapter, base.Provider)
    assert check_capabilities(adapter.capabilities) == []
    assert adapter.capabilities.supported_settings == ()

    def forbidden(*args, **kwargs):
        pytest.fail("provider attempted a process or network call")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(socket, "socket", forbidden)
    req, other = request(), request()
    first, second = adapter.generate(req), adapter.generate(other)
    assert check_response(first) == check_response(second) == []
    assert first.status is second.status is ResponseStatus.OK
    assert first.request_id == req.request_id and second.request_id == other.request_id
    assert first.response_id != second.response_id
    assert first.raw_text.encode() == second.raw_text.encode() == (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes()
    assert first.raw_sha256 == second.raw_sha256 and first.usage is second.usage is None
    assert adapter.calls == 2
    if kind == "replay":
        original = json.loads(path.read_bytes())
        assert first.response_id != original["response_id"]
        assert first.source.original_response_id == original["response_id"]
        assert first.source.original_response_sha256 == original["raw_sha256"]


@pytest.mark.parametrize("kind", ["mock", "replay"])
def test_offline_adapters_share_error_and_budget_contract(kind, recorded_mock):
    _, path = recorded_mock()
    adapter = MockProvider("raw-correct") if kind == "mock" else ReplayProvider(path)
    req = request()
    settings = (("temperature", 0.1),)
    unsupported = dataclasses.replace(req, settings=settings, fingerprint=request_fingerprint(
        req.task, prompt_version=req.prompt_version, prompt_text=req.prompt_text, model_label=req.model_label,
        max_response_bytes=req.max_response_bytes, settings=settings))
    for bad, code in [(unsupported, ProviderErrorCode.UNSUPPORTED_SETTING),
                      (request(max_response_bytes=10, max_candidate_bytes=10), ProviderErrorCode.RESPONSE_TOO_LARGE),
                      (dataclasses.replace(req, fingerprint="0" * 64), ProviderErrorCode.INTERNAL_ERROR)]:
        response = adapter.generate(bad)
        assert check_response(response) == []
        assert response.status is ResponseStatus.ERROR and response.error.code is code
        assert response.raw_text is None and response.source is None
    assert adapter.calls == 3


def test_replay_preserves_recorded_provider_failure(recorded_mock):
    _, path = recorded_mock("provider-unavailable")
    response = ReplayProvider(path).generate(request())
    assert check_response(response) == [] and response.error.code is ProviderErrorCode.SERVICE_UNAVAILABLE
    assert response.source.original_response_sha256 == models.sha256_bytes(path.read_bytes())
    assert response.source.original_kind is ProviderKind.OFFLINE_MOCK


def test_replay_requires_the_original_request_fingerprint(recorded_mock):
    _, path = recorded_mock()
    response = ReplayProvider(path).generate(request(max_response_bytes=1000, max_candidate_bytes=1000))
    assert check_response(response) == []
    assert response.error.code is ProviderErrorCode.REPLAY_FINGERPRINT_MISMATCH


@pytest.mark.parametrize("field,value", [
    ("generation_schema_version", "2"), ("raw_sha256", "0" * 64), ("raw_bytes", True),
    ("raw_text", "\ud800"), ("finish_reason", "unknown"), ("origin", "team_authored"),
    ("request_id", "different-request"), ("provider_kind", "offline_replay"),
])
def test_replay_rejects_schema_hash_and_identity_errors_even_if_artifact_hash_matches(recorded_mock, field, value):
    root, path = recorded_mock()
    doc = json.loads(path.read_bytes())
    doc[field] = value
    rewrite_source(root, path, doc)
    response = ReplayProvider(path).generate(request())
    assert check_response(response) == [] and response.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID
    assert response.raw_text is None and response.source is None


def test_replay_rejects_duplicate_keys_and_over_limit_records(recorded_mock):
    _, path = recorded_mock()
    data = path.read_bytes()
    path.write_bytes(data.replace(b"{", b'{"status": "ok",', 1))
    duplicate = ReplayProvider(path).generate(request())
    assert duplicate.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID
    assert "duplicate" in duplicate.error.message
    with path.open("wb") as handle:
        handle.truncate(MAX_RESPONSE_RECORD_BYTES + 1)
    too_large = ReplayProvider(path).generate(request())
    assert too_large.error.code is ProviderErrorCode.RESPONSE_TOO_LARGE
    assert check_response(too_large) == []


def test_replay_checks_the_published_result_and_refuses_symlinked_parents(recorded_mock, tmp_path):
    root, path = recorded_mock()
    path.write_bytes(path.read_bytes() + b"\n")
    mismatched = ReplayProvider(path).generate(request())
    assert mismatched.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID
    assert "hash or role" in mismatched.error.message
    original = path.parent
    external = tmp_path / "separate-directory"
    original.rename(external)
    original.symlink_to(external, target_is_directory=True)
    escaped = ReplayProvider(path).generate(request())
    assert escaped.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID
    assert "symbolic links" in escaped.error.message


def test_replayed_live_fixture_bytes_reach_the_model_origin_gate(recorded_mock, tmp_path, monkeypatch):
    from verilog_copilot.benchmarks.local_fixtures import get_bundle
    from verilog_copilot.tools import simulation
    from verilog_copilot.tools.icarus import IcarusTools

    root, path = recorded_mock()
    original = json.loads(path.read_bytes())
    original.update(provider_kind="live", adapter_id="synthetic-live", provider_request_id="fixture-request",
                    usage={"input_tokens": 100, "output_tokens": 40, "simulated": False})
    rewrite_source(root, path, original)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["provider"].update(kind="live", adapter_id="synthetic-live", provenance_policy="model_output")
    rewrite_source(root, manifest_path, manifest)

    def forbidden(*args, **kwargs):
        pytest.fail("model RTL reached a compiler or simulator")

    monkeypatch.setattr(simulation, "run_process", forbidden)
    cfg = GenerationConfig(TASK.task_id, "replay", "offline-mock", GenerationMode.VERIFY,
                           tmp_path / "replay", replay_source=path)
    context = controller.VerificationContext(get_bundle(TASK.task_id), IcarusTools(None, None))
    result = controller.run_one_shot(TASK, ReplayProvider(path), cfg, context)
    saved_response = json.loads(next(cfg.output_dir.rglob("response.json")).read_bytes())
    assert saved_response["source"]["original_provenance"] == "live_response"
    assert saved_response["usage"] is None and saved_response["provider_request_id"] is None
    assert result.category == "execution_policy_blocked"
    assert result.verification.candidate_origin is models.CandidateOrigin.MODEL_GENERATED
    assert result.verification.compile.status is models.StageStatus.NOT_RUN
    from verilog_copilot.generation_storage import inspect_run
    assert inspect_run(cfg.output_dir).complete


# --- M2-F completion (Claude Code): additional replay contract and boundary tests ------------------


def _make_live(root, path):
    """Turn a scratch mock recording into a consistently re-hashed synthetic live one."""
    doc = json.loads(path.read_bytes())
    doc.update(provider_kind="live", adapter_id="synthetic-live")
    rewrite_source(root, path, doc)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["provider"].update(kind="live", adapter_id="synthetic-live", provenance_policy="model_output")
    rewrite_source(root, manifest_path, manifest)


def _replay_run(path, output, mode=GenerationMode.VERIFY, tools=None):
    from verilog_copilot.benchmarks.local_fixtures import get_bundle
    from verilog_copilot.tools.icarus import find_tools

    cfg = GenerationConfig(TASK.task_id, "replay", "offline-mock", mode, output, replay_source=path)
    context = controller.VerificationContext(get_bundle(TASK.task_id), tools or find_tools())
    return controller.run_one_shot(TASK, ReplayProvider(path), cfg,
                                   context if mode is GenerationMode.VERIFY else None), cfg


@pytest.mark.skipif(not (shutil.which("iverilog") and shutil.which("vvp")),
                    reason="SKIPPED: iverilog and/or vvp not found on PATH")
def test_replayed_live_output_launches_no_process_even_with_real_tools(recorded_mock, tmp_path, monkeypatch):
    """Strengthens the draft's live-gate test (which used absent tools): with the real
    Icarus tools available, no process at all is launched once the run starts."""
    root, path = recorded_mock()
    _make_live(root, path)
    launched = []
    real_popen = subprocess.Popen

    def spy(argv, *args, **kwargs):
        launched.append(argv)
        return real_popen(argv, *args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", spy)
    result, cfg = _replay_run(path, tmp_path / "replay")
    assert result.category == "execution_policy_blocked" and result.verdict is models.Verdict.UNKNOWN
    assert result.verification.candidate_origin is models.CandidateOrigin.MODEL_GENERATED
    assert launched == []  # no iverilog/vvp, not even a version probe
    from verilog_copilot.generation_storage import inspect_run
    assert inspect_run(cfg.output_dir).complete


def test_replayed_live_output_in_generate_only_keeps_model_origin(recorded_mock, tmp_path):
    root, path = recorded_mock()
    _make_live(root, path)
    result, cfg = _replay_run(path, tmp_path / "replay", GenerationMode.GENERATE_ONLY)
    candidate = json.loads(next(cfg.output_dir.rglob("candidate.json")).read_bytes())
    assert result.category == "generation_only" and result.verdict is models.Verdict.UNKNOWN
    assert candidate["origin"] == "model_generated"
    assert candidate["provenance"]["replay_source"]["original_provenance"] == "live_response"


def test_truncated_original_stays_truncated(recorded_mock, tmp_path):
    root, path = recorded_mock()
    doc = json.loads(path.read_bytes())
    doc["finish_reason"] = "length"
    rewrite_source(root, path, doc)
    result, _ = _replay_run(path, tmp_path / "replay")
    assert result.category == "response_truncated" and result.candidate_id is None


@pytest.mark.parametrize("payload", [b"[" * 100_000, b'{"a": 1e999}', b'{"a": ' + b"9" * 50 + b"}",
                                     b'{"a": NaN}', b"\xff\xfe not utf-8"],
                         ids=["deep-nesting", "infinite-float", "huge-int", "nan", "not-utf8"])
def test_hostile_recordings_are_normalized_errors(recorded_mock, payload):
    _, path = recorded_mock()
    path.write_bytes(payload)
    response = ReplayProvider(path).generate(request())
    assert response.status is ResponseStatus.ERROR and response.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID
    assert check_response(response) == [] and response.raw_text is None


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="SKIPPED: FIFOs unavailable on this platform")
def test_fifo_in_place_of_the_record_does_not_block(recorded_mock, tmp_path):
    """M2F-R1-N1: the replay runs in a bounded child process, so a regressed file-type
    guard that blocks on open() fails this test by timeout instead of stalling pytest."""
    _, path = recorded_mock()
    path.unlink()
    os.mkfifo(path)
    output = tmp_path / "fifo-replay"
    try:
        result = subprocess.run(
            [sys.executable, "-m", "verilog_copilot", "generate", "--task", "adder4", "--provider", "replay",
             "--record", str(path), "--mode", "generate-only", "--output", str(output)],
            check=False, capture_output=True, text=True, timeout=24,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    except subprocess.TimeoutExpired:
        pytest.fail("replay blocked on a FIFO in place of response.json")
    assert result.returncode == 3, (result.stdout, result.stderr)
    record = json.loads((output / "result.json").read_bytes())
    stored = json.loads(next(output.rglob("response.json")).read_bytes())
    assert record["category"] == "provider_error" and stored["error"]["code"] == "replay_record_invalid"


@pytest.mark.parametrize("damage", ["symlinked-result", "missing-result", "symlinked-run-root"])
def test_source_run_containment_and_completeness(recorded_mock, tmp_path, damage):
    root, path = recorded_mock()
    record = path
    if damage == "symlinked-result":
        copy = tmp_path / "elsewhere.json"
        copy.write_bytes((root / "result.json").read_bytes())
        (root / "result.json").unlink()
        (root / "result.json").symlink_to(copy)
    elif damage == "missing-result":
        (root / "result.json").unlink()
    else:
        link = tmp_path / "linked-run"
        link.symlink_to(root, target_is_directory=True)
        record = link / path.relative_to(root)
    response = ReplayProvider(record).generate(request())
    assert response.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID and response.source is None


@pytest.mark.skipif(os.name != "posix", reason="POSIX descriptor-relative reads required")
def test_replay_refuses_a_file_swapped_to_a_symlink_before_open(recorded_mock, tmp_path, monkeypatch):
    _, path = recorded_mock()
    outside = tmp_path / "elsewhere.json"
    outside.write_bytes(path.read_bytes())
    real_stat = os.stat
    swapped = False

    def swap_after_stat(name, *, dir_fd=None, follow_symlinks=True):
        nonlocal swapped
        info = real_stat(name, dir_fd=dir_fd, follow_symlinks=follow_symlinks)
        if name == "response.json" and dir_fd is not None:
            path.unlink()
            path.symlink_to(outside)
            swapped = True
        return info

    monkeypatch.setattr(os, "stat", swap_after_stat)
    response = ReplayProvider(path).generate(request())
    assert swapped and response.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID


def test_replay_leaves_unconsumed_evidence_to_run_inspection(recorded_mock):
    root, response_path = recorded_mock()
    candidate = response_path.with_name("candidate.v")
    candidate.write_bytes(candidate.read_bytes() + b"\n// changed saved candidate copy\n")
    assert not inspect_run(root).complete
    response = ReplayProvider(response_path).generate(request())
    assert response.status is ResponseStatus.OK
    assert response.raw_sha256 == json.loads(response_path.read_bytes())["raw_sha256"]


def test_each_replay_invocation_gets_fresh_ids_but_the_same_bytes(recorded_mock, tmp_path):
    _, path = recorded_mock()
    a, cfg_a = _replay_run(path, tmp_path / "a", GenerationMode.GENERATE_ONLY)
    b, cfg_b = _replay_run(path, tmp_path / "b", GenerationMode.GENERATE_ONLY)
    for field in ("run_id", "sample_id", "request_id", "response_id", "candidate_id"):
        assert getattr(a, field) != getattr(b, field), field
    assert next(cfg_a.output_dir.rglob("candidate.v")).read_bytes() == \
        next(cfg_b.output_dir.rglob("candidate.v")).read_bytes() == (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes()


def _edit_latency(doc):
    doc["latency_s"] = doc["latency_s"] + 1.5


def _edit_rtl(doc):
    # Wrong behavior, but a consistent record: raw hash and byte count are recomputed.
    assert "a + b" in doc["raw_text"]
    doc["raw_text"] = doc["raw_text"].replace("a + b", "a - b")
    data = doc["raw_text"].encode("utf-8")
    doc["raw_sha256"], doc["raw_bytes"] = models.sha256_bytes(data), len(data)


@pytest.mark.parametrize("edit", [_edit_latency, _edit_rtl], ids=["metadata-latency", "rtl-content"])
def test_edited_and_rehashed_mock_recording_is_replayed_but_cannot_verify(recorded_mock, tmp_path, monkeypatch, edit):
    """M2F-R1-N2: a real edit, re-hashed consistently, passes the integrity checks and is
    replayed as edited, yet replayed mock content never gains execution authority."""
    root, path = recorded_mock()
    original = json.loads(path.read_bytes())
    doc = json.loads(path.read_bytes())
    edit(doc)
    assert doc != original
    rewrite_source(root, path, doc)
    called = []
    monkeypatch.setattr(controller, "verify", lambda *a, **k: called.append(a))
    result, cfg = _replay_run(path, tmp_path / "replay")
    assert result.category == "provenance_blocked" and called == []
    replayed = json.loads(next(cfg.output_dir.rglob("response.json")).read_bytes())
    assert replayed["status"] == "ok" and replayed["raw_text"] == doc["raw_text"]
    assert replayed["raw_sha256"] == doc["raw_sha256"]


def test_replay_of_a_replay_is_rejected_in_process_as_single_hop(recorded_mock, tmp_path):
    """Pins the single-hop rule without a CLI subprocess: a replay's own response.json
    is not an original mock or live response and must not be replayed again."""
    _, path = recorded_mock()
    first, cfg = _replay_run(path, tmp_path / "first", GenerationMode.GENERATE_ONLY)
    assert first.category == "generation_only"
    (second_hop,) = cfg.output_dir.rglob("response.json")
    response = ReplayProvider(second_hop).generate(request())
    assert check_response(response) == [] and response.source is None
    assert response.error.code is ProviderErrorCode.REPLAY_RECORD_INVALID
    assert "single-hop" in response.error.message
