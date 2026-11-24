import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from verilog_copilot.generation_storage import inspect_run
from verilog_copilot.tools.icarus import find_tools


def generate(output: Path, case: str, mode: str = "verify") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "verilog_copilot", "generate", "--task", "adder4", "--provider", "mock",
         "--case", case, "--mode", mode, "--output", str(output), "--sim-timeout", "0.5"],
        check=False, capture_output=True, text=True, timeout=24,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


@pytest.mark.parametrize("case,expected_exit,category", [
    ("raw-correct", 0, "none"),
    ("fenced-wrong-behavior", 1, "test_mismatch"),
    ("fenced-syntax-error", 1, "compile_error"),
    ("fenced-silent-hang", 3, "simulation_timeout"),
])
def test_cli_persists_real_icarus_outcomes(tmp_path, case, expected_exit, category):
    if find_tools().missing:
        pytest.skip("iverilog and/or vvp not found on PATH")
    output = tmp_path / "generated"
    result = generate(output, case)
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    record = json.loads((output / "result.json").read_text())
    assert record["category"] == category and record["provider_calls"] == 1
    assert record["verification"]["candidate_origin"] == "team_authored"
    if category == "none":
        assert record["verification"]["checker"]["checks"] == 256
    elif category == "compile_error":
        assert record["verification"]["simulation"]["status"] == "not_run"
    assert inspect_run(output).complete


@pytest.mark.parametrize("case,mode,expected_exit,category", [
    ("fenced-correct", "generate-only", 3, "generation_only"),
    ("provider-unavailable", "verify", 3, "provider_error"),
    ("empty", "verify", 1, "extraction_error"),
    ("wrong-interface", "verify", 1, "interface_mismatch"),
    ("fenced-policy-violation", "verify", 1, "candidate_policy_violation"),
])
def test_cli_stops_at_terminal_stage_and_preserves_evidence(tmp_path, case, mode, expected_exit, category):
    output = tmp_path / "generated"
    result = generate(output, case, mode)
    assert result.returncode == expected_exit, (result.stdout, result.stderr)
    record = json.loads((output / "result.json").read_text())
    assert record["category"] == category and record["provider_calls"] == 1
    assert record["verification"] is None
    assert not list(output.rglob("verification"))
    assert inspect_run(output).complete


def test_cli_rejects_an_unknown_mock_case_without_creating_a_run(tmp_path):
    output = tmp_path / "generated"
    result = generate(output, "unregistered-case")
    assert result.returncode == 2 and "invalid choice" in result.stderr
    assert not output.exists()


def test_cli_reports_an_unusable_output_parent_as_usage_error(tmp_path):
    parent = tmp_path / "regular-file"
    parent.write_text("keep me")
    result = generate(parent / "generated", "raw-correct", "generate-only")
    assert result.returncode == 2 and "cannot create output directory" in result.stderr
    assert parent.read_text() == "keep me"


def test_cli_refuses_to_replace_completed_run(tmp_path):
    output = tmp_path / "generated"
    assert generate(output, "raw-correct", "generate-only").returncode == 3
    result_path = output / "result.json"
    snapshot = result_path.read_bytes()
    assert generate(output, "empty").returncode == 2
    assert result_path.read_bytes() == snapshot


def test_cli_handles_missing_icarus_as_unknown(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    if not find_tools().missing:
        pytest.skip("Icarus remains available on the restricted PATH")
    output = tmp_path / "generated"
    result = generate(output, "raw-correct")
    assert result.returncode == 3, (result.stdout, result.stderr)
    record = json.loads((output / "result.json").read_text())
    assert record["category"] == "missing_tool" and record["verdict"] == "unknown"
    assert inspect_run(output).complete


def replay(output: Path, source: Path, *, mode="generate-only", model_label="offline-mock"):
    return subprocess.run(
        [sys.executable, "-m", "verilog_copilot", "generate", "--task", "adder4", "--provider", "replay",
         "--record", str(source), "--mode", mode, "--output", str(output), "--model-label", model_label],
        check=False, capture_output=True, text=True, timeout=24,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def test_cli_switches_to_replay_then_refuses_a_second_hop(tmp_path):
    original, playback, nested = (tmp_path / name for name in ("original", "playback", "nested"))
    assert generate(original, "fenced-correct", "generate-only").returncode == 3
    source = next(original.rglob("response.json"))
    run = replay(playback, source)
    assert run.returncode == 3, (run.stdout, run.stderr)
    assert inspect_run(playback).complete
    result = json.loads((playback / "result.json").read_bytes())
    assert result["category"] == "generation_only" and result["verdict"] == "unknown"
    provenance = next(stage for stage in result["stages"] if stage["stage"] == "provenance")
    assert (provenance["status"], provenance["category"]) == ("failed", "provenance_blocked")
    assert not list(playback.rglob("verification"))
    assert next(playback.rglob("candidate.v")).read_bytes() == next(original.rglob("candidate.v")).read_bytes()
    candidate = json.loads(next(playback.rglob("candidate.json")).read_bytes())
    assert candidate["origin"] is None and candidate["provenance"]["source"] == "replay_record"
    recorded = json.loads(source.read_bytes())
    replayed_path = next(playback.rglob("response.json"))
    replayed = json.loads(replayed_path.read_bytes())
    assert replayed["response_id"] != recorded["response_id"]
    assert replayed["request_id"] != recorded["request_id"]
    assert replayed["source"]["original_response_id"] == recorded["response_id"]
    original_manifest = json.loads((original / "manifest.json").read_bytes())
    assert replayed["source"]["source_run_ref"] == original_manifest["run_id"]
    playback_manifest = (playback / "manifest.json").read_text()
    assert json.loads(playback_manifest)["provider"]["replay_source"] is None
    assert str(original) not in playback_manifest + replayed_path.read_text()
    again = replay(nested, replayed_path)
    assert again.returncode == 3 and inspect_run(nested).complete
    error = json.loads(next(nested.rglob("response.json")).read_bytes())["error"]
    assert error["code"] == "replay_record_invalid" and "single-hop" in error["message"]
    assert not list(nested.rglob("candidate.v"))


def test_verify_mode_rejects_authority_from_user_editable_mock_replay(tmp_path):
    original, playback = tmp_path / "original", tmp_path / "playback"
    assert generate(original, "raw-correct", "generate-only").returncode == 3
    run = replay(playback, next(original.rglob("response.json")), mode="verify")
    assert run.returncode == 3, (run.stdout, run.stderr)
    result = json.loads((playback / "result.json").read_bytes())
    assert result["category"] == "provenance_blocked" and result["verification"] is None
    assert not list(playback.rglob("verification"))
    assert inspect_run(playback).complete


@pytest.mark.parametrize("use_missing_record,code", [(True, "replay_record_invalid"),
                                                     (False, "replay_fingerprint_mismatch")])
def test_cli_records_replay_errors_as_unknown(tmp_path, use_missing_record, code):
    original, playback = tmp_path / "original", tmp_path / "playback"
    assert generate(original, "raw-correct", "generate-only").returncode == 3
    source = next(original.rglob("response.json"))
    if use_missing_record:
        source.unlink()
    run = replay(playback, source, model_label="different-model")
    assert run.returncode == 3, (run.stdout, run.stderr)
    response = json.loads(next(playback.rglob("response.json")).read_bytes())
    assert response["error"]["code"] == code
    assert response["source"] is None and response["raw_text"] is None
    result = json.loads((playback / "result.json").read_bytes())
    assert result["category"] == "provider_error" and result["candidate_id"] is None
    assert inspect_run(playback).complete


# --- M2-F completion (Claude Code): additional public-CLI replay tests --------------------------------


def _rehash(root: Path, path: Path, doc: dict) -> None:
    data = json.dumps(doc).encode()
    path.write_bytes(data)
    result = json.loads((root / "result.json").read_bytes())
    import hashlib
    next(a for a in result["artifacts"] if a["path"] == path.relative_to(root).as_posix())["sha256"] = \
        hashlib.sha256(data).hexdigest()
    (root / "result.json").write_text(json.dumps(result))


def _stub_tools(directory: Path, marker: Path) -> dict:
    """iverilog/vvp stand-ins that only record that they were launched."""
    directory.mkdir()
    for name in ("iverilog", "vvp"):
        tool = directory / name
        tool.write_text(f"#!/bin/sh\necho {name} >> '{marker}'\nexit 1\n")
        tool.chmod(0o755)
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PATH": f"{directory}{os.pathsep}{os.environ.get('PATH', '')}"}


@pytest.mark.skipif(os.name != "posix", reason="SKIPPED: POSIX shell stubs required")
def test_cli_replayed_live_output_reaches_the_gate_without_launching_tools(tmp_path):
    """Public CLI, verify mode: a synthetic live recording whose bytes equal the trusted
    correct adder4 stays model_generated and M1 blocks it. Stub iverilog/vvp first on
    PATH would leave a marker if any compiler, simulator or version probe ran."""
    original, playback, marker = tmp_path / "original", tmp_path / "playback", tmp_path / "launched.txt"
    assert generate(original, "raw-correct", "generate-only").returncode == 3
    source = next(original.rglob("response.json"))
    doc = json.loads(source.read_bytes())
    doc.update(provider_kind="live", adapter_id="synthetic-live")
    _rehash(original, source, doc)
    manifest = json.loads((original / "manifest.json").read_bytes())
    manifest["provider"].update(kind="live", adapter_id="synthetic-live", provenance_policy="model_output")
    _rehash(original, original / "manifest.json", manifest)
    run = subprocess.run(
        [sys.executable, "-m", "verilog_copilot", "generate", "--task", "adder4", "--provider", "replay",
         "--record", str(source), "--mode", "verify", "--output", str(playback)],
        check=False, capture_output=True, text=True, timeout=24, env=_stub_tools(tmp_path / "stubs", marker))
    assert run.returncode == 3, (run.stdout, run.stderr)
    result = json.loads((playback / "result.json").read_bytes())
    assert result["category"] == "execution_policy_blocked" and result["verdict"] == "unknown"
    assert result["verification"]["candidate_origin"] == "model_generated"
    assert not marker.exists(), marker.read_text()
    assert inspect_run(playback).complete


def test_cli_malformed_recording_is_a_recorded_provider_error(tmp_path):
    original, playback = tmp_path / "original", tmp_path / "playback"
    assert generate(original, "raw-correct", "generate-only").returncode == 3
    source = next(original.rglob("response.json"))
    source.write_bytes(source.read_bytes().replace(b"{", b'{"status": "ok",', 1))  # duplicate key
    run = replay(playback, source, mode="verify")
    assert run.returncode == 3, (run.stdout, run.stderr)
    response = json.loads(next(playback.rglob("response.json")).read_bytes())
    assert response["error"]["code"] == "replay_record_invalid" and response["source"] is None
    assert not list(playback.rglob("candidate.json")) and inspect_run(playback).complete


def test_cli_replay_twice_gives_fresh_ids_and_identical_rtl(tmp_path):
    original, first, second = tmp_path / "original", tmp_path / "first", tmp_path / "second"
    assert generate(original, "fenced-correct", "generate-only").returncode == 3
    source = next(original.rglob("response.json"))
    assert replay(first, source).returncode == replay(second, source).returncode == 3
    a, b = (json.loads((run / "result.json").read_bytes()) for run in (first, second))
    for field in ("run_id", "sample_id", "request_id", "response_id", "candidate_id"):
        assert a[field] != b[field], field
    assert next(first.rglob("candidate.v")).read_bytes() == next(second.rglob("candidate.v")).read_bytes() \
        == next(original.rglob("candidate.v")).read_bytes()
