"""M2-D generation artifact storage. Offline; the only verifier call is public M1
verify() with MODEL_GENERATED origin, which the execution gate stops before any tool."""

from __future__ import annotations

import ast
import dataclasses
import json
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

import generation_examples as ex
from verilog_copilot import generation_storage as gs
from verilog_copilot import rtl
from verilog_copilot.benchmarks import local_fixtures
from verilog_copilot.models import (
    ArtifactRef,
    CandidateOrigin,
    ExtractionStatus,
    GenerationMode,
    GenerationStage,
    InterfaceStatus,
    ProviderCapabilities,
    ProviderKind,
    ProvenancePolicy,
    StageStatus,
    sha256_bytes,
    sha256_text,
)
from verilog_copilot.storage import OutputExistsError
from verilog_copilot.tools.icarus import find_tools
from verilog_copilot.tools.simulation import SimulationLimits, verify

TASK = ex.ADDER4_TASK
MiB = 1024 * 1024
REV = {"revision": None, "dirty": None, "reason": "not collected by this unit test"}
REPLAY_CAPS = ProviderCapabilities("replay", "1", ProviderKind.OFFLINE_REPLAY, (), MiB,
                                   ProvenancePolicy.PRESERVE_RECORDED_ORIGIN)


def _config(response, mode):
    if response.provider_kind is ProviderKind.OFFLINE_REPLAY:
        return dataclasses.replace(ex.config(), provider="replay", mock_case_id=None,
                                   replay_source=Path("records/live.json"), mode=mode), REPLAY_CAPS
    return dataclasses.replace(ex.config(), mode=mode), ex.capabilities()


def _candidate_bytes(response, candidate):
    if candidate is None or candidate.extraction is not ExtractionStatus.OK:
        return None
    return rtl.extracted_bytes(response, rtl.extract_rtl(response, max_response_bytes=MiB, max_candidate_bytes=MiB))


def start(tmp_path, name):
    req, rsp, cand, res = ex.scenarios()[name]
    run = gs.GenerationRun.create(tmp_path / "run", run_id=req.run_id, task_id="adder4", sample_id=req.sample_id)
    cfg, caps = _config(rsp, res.mode)
    manifest = run.write_manifest(gs.build_manifest(cfg, TASK, req, caps, REV, created_at=ex.T0))
    run.write_public_task(TASK)
    return run, (req, rsp, cand, res), manifest


def store(tmp_path, name):
    """Store one approved example scenario through the public storage API."""
    run, (req, rsp, cand, res), manifest = start(tmp_path, name)
    refs = [run.write_request(req), run.write_response(rsp)]
    verification = vref = None
    if cand is not None:
        refs += run.write_candidate(cand, _candidate_bytes(rsp, cand))
    if res.verification is not None:
        vdir = run.create_verification_dir()
        assert list(vdir.iterdir()) == []  # handed to M1 new and empty
        verification = verify(run.root / run.attempt / "candidate.v", local_fixtures.get_bundle("adder4"),
                              SimulationLimits(), vdir, find_tools(str(tmp_path / "no-iverilog"),
                                                                  str(tmp_path / "no-vvp")),
                              origin=cand.origin)
        vref = run.write_verification(verification)[-1].path
    run.write_trajectory()
    # Complete runtime evidence: every file this run stored (review M2D-R1-I1).
    result = dataclasses.replace(res, artifacts=run.written, verification=verification, verification_ref=vref)
    run.write_result(result)
    return run, refs, result


# --- Layout and approved examples ------------------------------------------------------------------


@pytest.mark.parametrize("name", list(ex.scenarios()))
def test_scenarios_store_completely_in_the_approved_layout(tmp_path, name):
    run, refs, result = store(tmp_path, name)
    example = ex.scenarios()[name][3]
    assert {(r.name, r.path) for r in refs} == {(r.name, r.path) for r in example.artifacts}
    assert result.verification_ref == example.verification_ref
    inspection = gs.inspect_run(run.root)
    assert inspection.complete and inspection.problems == ()
    attempt = run.attempt
    expected = {"manifest.json", "public_task.json", "result.json", f"{attempt}/request.json", f"{attempt}/response.json",
                f"tasks/adder4/samples/{run.sample_id}/trajectory.json"}
    cand = ex.scenarios()[name][2]
    if cand is not None:
        expected.add(f"{attempt}/candidate.json")
        if cand.extraction is ExtractionStatus.OK:
            expected.add(f"{attempt}/candidate.v")
    if example.verification is not None:
        expected.add(f"{attempt}/verification/verification.json")
    assert expected <= set(inspection.files)
    assert (f"{attempt}/verification/verification.json" in inspection.files) is (example.verification is not None)
    assert not (run.root / attempt / "verification").exists() or example.verification is not None


def test_attempt_dir_matches_the_examples():
    assert gs.attempt_dir("adder4", ex.ids(1)["sample_id"]) == ex.attempt_dir(1)


def test_stored_bytes_and_records_round_trip(tmp_path):
    run, _, result = store(tmp_path, "reviewed_generation_only")
    _, rsp, cand, _ = ex.scenarios()["reviewed_generation_only"]
    data = (run.root / run.attempt / "candidate.v").read_bytes()
    assert data == (ex.REPO_ROOT / ex.CORRECT_FIXTURE_REF).read_bytes() and sha256_bytes(data) == cand.candidate_sha256
    stored = json.loads((run.root / run.attempt / "response.json").read_text())
    assert stored["raw_text"] == rsp.raw_text and stored["generation_schema_version"] == "1"
    assert json.loads((run.root / "result.json").read_text())["category"] == result.category


def test_non_ascii_and_crlf_response_text_round_trips_exactly(tmp_path):
    run, (req, rsp, _, _), _ = start(tmp_path, "reviewed_generation_only")
    text = "Voilà — ünïcode:\r\n```verilog\r\nmodule adder4;\r\nendmodule\r\n```\r\n"
    rsp = dataclasses.replace(rsp, raw_text=text, raw_sha256=sha256_text(text), raw_bytes=len(text.encode()))
    run.write_request(req)
    run.write_response(rsp)
    assert json.loads((run.root / run.attempt / "response.json").read_bytes().decode("utf-8"))["raw_text"] == text


def test_verification_record_comes_from_real_m1_verify(tmp_path):
    run, _, result = store(tmp_path, "replayed_model_blocked")
    stored = json.loads((run.root / run.attempt / "verification" / "verification.json").read_text())
    assert stored["schema_version"] == "3" and stored["failure_category"] == "execution_policy_blocked"
    assert stored["compile"]["status"] == "not_run" and result.verification.candidate_origin is CandidateOrigin.MODEL_GENERATED
    assert sorted(p.name for p in (run.root / run.attempt / "verification").iterdir()) == ["verification.json"]


def test_trajectory_document_shape(tmp_path):
    run, _, _ = store(tmp_path, "interface_mismatch")
    doc = json.loads((run.root / f"tasks/adder4/samples/{run.sample_id}/trajectory.json").read_text())
    assert tuple(doc) == gs.TRAJECTORY_KEYS and doc["repair_attempts"] == 0
    assert doc["attempts"] == [{"attempt_index": 0, "request_id": ex.ids(3)["request_id"],
                                "response_id": ex.ids(3)["response_id"], "candidate_id": ex.ids(3)["candidate_id"],
                                "parent_candidate_id": None}]


def test_provider_error_trajectory_has_no_candidate(tmp_path):
    run, _, _ = store(tmp_path, "provider_error")
    doc = json.loads((run.root / f"tasks/adder4/samples/{run.sample_id}/trajectory.json").read_text())
    assert doc["attempts"][0]["candidate_id"] is None
    assert not (run.root / run.attempt / "candidate.json").exists()


# --- Manifest -------------------------------------------------------------------------------------


def test_manifest_content(tmp_path):
    run, _, _ = start(tmp_path, "reviewed_generation_only")
    doc = json.loads((run.root / "manifest.json").read_text())
    assert set(doc) == {"generation_schema_version", "layout_version", "created_at", "run_id", "package_version",
                        "python", "platform", "code_revision", "source_sha256", "task", "prompt",
                        "request_fingerprint", "provider", "model_label", "mode", "settings", "limits", "simulation",
                        "policy"}
    assert doc["task"]["sha256"] == "6352f6090fe7ee83890df4eb489a819aaf90a7925a50d2a5da0711a72ee923d0"
    assert doc["request_fingerprint"] == {"version": "1", "value": ex.request(1).fingerprint}
    assert doc["policy"] == {"provider_calls": 1, "transport_retries": 0, "repair_attempts": 0, "samples": 1,
                             "live_inference_calls": 0}
    assert doc["code_revision"] == REV and "generation_storage.py" in doc["source_sha256"]
    assert doc["provider"]["provenance_policy"] == "reviewed_fixture_registry"


@pytest.mark.parametrize("record,ok", [
    ({"revision": "a" * 40, "dirty": True, "reason": None}, True),
    ({"revision": "b" * 64, "dirty": False, "reason": None}, True),
    ({"revision": None, "dirty": None, "reason": "git unavailable"}, True),
    ({"revision": None, "dirty": None, "reason": None}, False),           # unknown needs a reason
    ({"revision": "7b4fbbe", "dirty": False, "reason": None}, False),     # short ids are not accepted
    ({"revision": "A" * 40, "dirty": False, "reason": None}, False),
    ({"revision": "a" * 40, "dirty": "yes", "reason": None}, False),
    ({"revision": "a" * 40, "dirty": False}, False),
    ({"revision": "a" * 40, "dirty": False, "reason": None, "extra": 1}, False),
    ("a" * 40, False),
])
def test_code_revision_shape(record, ok):
    assert (gs.check_code_revision(record) == []) is ok


def test_build_manifest_refuses_inconsistent_inputs():
    req = ex.request(1)
    with pytest.raises(gs.GenerationStorageError, match="model_label"):
        gs.build_manifest(dataclasses.replace(ex.config(), model_label="other"), TASK, req, ex.capabilities(), REV)
    with pytest.raises(gs.GenerationStorageError, match="provider kind"):
        gs.build_manifest(ex.config(), TASK, req, REPLAY_CAPS, REV)
    with pytest.raises(gs.GenerationStorageError, match="code_revision"):
        gs.build_manifest(ex.config(), TASK, req, ex.capabilities(), {"revision": None})
    with pytest.raises(gs.GenerationStorageError, match="same public task"):
        gs.build_manifest(ex.config(), dataclasses.replace(TASK, revision="r2"), req, ex.capabilities(), REV)


# --- Collision, order and ID binding --------------------------------------------------------------


def test_existing_output_is_refused_and_left_unchanged(tmp_path):
    run, _, _ = store(tmp_path, "provider_error")
    before = {p: p.read_bytes() for p in run.root.rglob("*") if p.is_file()}
    with pytest.raises(OutputExistsError):
        gs.GenerationRun.create(tmp_path / "run", run_id=run.run_id, task_id="adder4", sample_id=run.sample_id)
    assert {p: p.read_bytes() for p in run.root.rglob("*") if p.is_file()} == before


def test_unsafe_ids_are_refused(tmp_path):
    with pytest.raises(gs.GenerationStorageError):
        gs.GenerationRun.create(tmp_path / "x", run_id="../escape", task_id="adder4", sample_id="smp-1")
    assert not (tmp_path / "x").exists()


def test_writes_out_of_order_or_twice_are_refused(tmp_path):
    req, rsp, cand, _ = ex.scenarios()["reviewed_generation_only"]
    run = gs.GenerationRun.create(tmp_path / "run", run_id=req.run_id, task_id="adder4", sample_id=req.sample_id)
    with pytest.raises(gs.GenerationStorageError, match="manifest first"):
        run.write_public_task(TASK)
    run.write_manifest(gs.build_manifest(ex.config(), TASK, req, ex.capabilities(), REV))
    with pytest.raises(gs.GenerationStorageError, match="already written"):
        run.write_manifest(gs.build_manifest(ex.config(), TASK, req, ex.capabilities(), REV))
    with pytest.raises(gs.GenerationStorageError, match="public task first"):
        run.write_request(req)
    run.write_public_task(TASK)
    with pytest.raises(gs.GenerationStorageError, match="request first"):
        run.write_response(rsp)
    run.write_request(req)
    with pytest.raises(gs.GenerationStorageError, match="response first"):
        run.write_candidate(cand, b"x")
    with pytest.raises(gs.GenerationStorageError, match="stored candidate.v"):
        run.create_verification_dir()
    with pytest.raises(gs.GenerationStorageError, match="trajectory must be written first|response first"):
        run.write_trajectory()
    run.write_response(rsp)
    with pytest.raises(gs.GenerationStorageError):
        run.write_response(rsp)
    with pytest.raises(gs.GenerationStorageError, match="must be written first"):
        run.write_result(ex.result_generation_only())


def test_ids_must_bind_to_this_run(tmp_path):
    run, (req, rsp, cand, _), _ = start(tmp_path, "reviewed_generation_only")
    with pytest.raises(gs.GenerationStorageError, match="request IDs"):
        run.write_request(ex.request(2))
    run.write_request(req)
    with pytest.raises(gs.GenerationStorageError, match="does not answer"):
        run.write_response(ex.response_ok(3))
    run.write_response(rsp)
    other = dataclasses.replace(cand, response_id=ex.ids(9)["response_id"])
    with pytest.raises(gs.GenerationStorageError, match="candidate IDs"):
        run.write_candidate(other, _candidate_bytes(rsp, cand))


def test_invalid_records_are_refused(tmp_path):
    run, (req, rsp, cand, _), _ = start(tmp_path, "reviewed_generation_only")
    with pytest.raises(gs.GenerationStorageError, match="refusing to store request"):
        run.write_request(dataclasses.replace(req, fingerprint="0" * 64))
    run.write_request(req)
    with pytest.raises(gs.GenerationStorageError, match="refusing to store response"):
        run.write_response(dataclasses.replace(rsp, raw_sha256="0" * 64))
    run.write_response(rsp)
    with pytest.raises(gs.GenerationStorageError, match="refusing to store candidate"):
        run.write_candidate(dataclasses.replace(cand, origin=None), _candidate_bytes(rsp, cand))


# --- Candidate bytes ------------------------------------------------------------------------------


def _ready_for_candidate(tmp_path, name="reviewed_generation_only"):
    run, (req, rsp, cand, res), manifest = start(tmp_path, name)
    run.write_request(req)
    run.write_response(rsp)
    return run, req, rsp, cand, res, manifest


@pytest.mark.parametrize("change", [lambda b: b[:-1] + b"X", lambda b: b + b"\n", lambda b: b.replace(b"\n", b"\r\n")],
                         ids=["changed-byte", "extra-byte", "crlf"])
def test_candidate_bytes_must_match_the_record(tmp_path, change):
    run, _, rsp, cand, _, _ = _ready_for_candidate(tmp_path)
    with pytest.raises(gs.GenerationStorageError, match="sha256/size"):
        run.write_candidate(cand, change(_candidate_bytes(rsp, cand)))
    assert not (run.root / run.attempt / "candidate.v").exists()


def test_failed_extraction_stores_only_the_record(tmp_path):
    run, _, rsp, cand, _, _ = _ready_for_candidate(tmp_path)
    failed = dataclasses.replace(cand, candidate_ref=None, candidate_sha256=None, candidate_size=None,
                                 extraction=ExtractionStatus.MULTIPLE_BLOCKS, interface=InterfaceStatus.NOT_RUN,
                                 admission=StageStatus.NOT_RUN, origin=None)
    with pytest.raises(gs.GenerationStorageError, match="no candidate bytes"):
        run.write_candidate(failed, b"module x; endmodule\n")
    refs = run.write_candidate(failed, None)
    assert [r.path for r in refs] == [f"{run.attempt}/candidate.json"]
    assert not (run.root / run.attempt / "candidate.v").exists()
    with pytest.raises(gs.GenerationStorageError, match="candidate.v"):
        run.create_verification_dir()


def test_candidate_ref_must_be_the_layout_path(tmp_path):
    run, _, rsp, cand, _, _ = _ready_for_candidate(tmp_path)
    moved = dataclasses.replace(cand, candidate_ref="tasks/adder4/elsewhere.v")
    with pytest.raises(gs.GenerationStorageError, match="candidate_ref must be"):
        run.write_candidate(moved, _candidate_bytes(rsp, cand))


# --- Verification evidence ------------------------------------------------------------------------


def test_verification_record_must_match_task_schema_and_bytes(tmp_path):
    run, req, rsp, cand, _, _ = _ready_for_candidate(tmp_path, "replayed_model_blocked")
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    run.create_verification_dir()
    good = ex.blocked_m1_record()
    for bad, needle in ((dataclasses.replace(good, schema_version="2"), "schema-3"),
                        (dataclasses.replace(good, task_id="other"), "different task"),
                        (dataclasses.replace(good, candidate_source=dataclasses.replace(good.candidate_source,
                                                                                        sha256="1" * 64)),
                         "different bytes")):
        with pytest.raises(gs.GenerationStorageError, match=needle):
            run.write_verification(bad)
    run.write_verification(good)
    with pytest.raises(gs.GenerationStorageError, match="once"):
        run.write_verification(good)


def test_generate_only_run_has_no_verification_directory(tmp_path):
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    assert not (run.root / run.attempt / "verification").exists()


# --- Result ---------------------------------------------------------------------------------------


def _ready_for_result(tmp_path):
    run, req, rsp, cand, res, manifest = _ready_for_candidate(tmp_path)
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    run.write_trajectory()
    return run, dataclasses.replace(res, artifacts=run.written)


@pytest.mark.parametrize("mutate,needle", [
    (lambda r: dataclasses.replace(r, artifacts=r.artifacts[1:]), "omit stored evidence: manifest.json"),
    (lambda r: dataclasses.replace(r, artifacts=r.artifacts[:-1] + (dataclasses.replace(r.artifacts[-1],
                                                                                      sha256="0" * 64),)),
     "does not match a file"),
    (lambda r: dataclasses.replace(r, artifacts=r.artifacts + (ArtifactRef("other", "tasks/adder4/other.json",
                                                                           "0" * 64),)), "does not match a file"),
    (lambda r: dataclasses.replace(r, verification=ex.blocked_m1_record()), "no M1 record|stored M1 record"),
    (lambda r: dataclasses.replace(r, candidate_id=None), "candidate"),
    (lambda r: dataclasses.replace(r, verdict=r.verdict.__class__.PASS), "verdict"),
])
def test_inconsistent_results_are_refused_and_the_run_stays_incomplete(tmp_path, mutate, needle):
    run, result = _ready_for_result(tmp_path)
    with pytest.raises(gs.GenerationStorageError, match=needle):
        run.write_result(mutate(result))
    assert not (run.root / "result.json").exists() and not gs.inspect_run(run.root).complete
    run.write_result(result)  # the valid result is still accepted afterwards
    assert gs.inspect_run(run.root).complete


def test_result_links_are_checked_against_the_stored_candidate(tmp_path):
    run, result = _ready_for_result(tmp_path)
    mismatch = dataclasses.replace(ex.result_interface_mismatch(), run_id=result.run_id, sample_id=result.sample_id,
                                   trajectory_id=result.trajectory_id, request_id=result.request_id,
                                   response_id=result.response_id, candidate_id=result.candidate_id,
                                   artifacts=result.artifacts)
    with pytest.raises(gs.GenerationStorageError, match="interface stage"):
        run.write_result(mismatch)


# --- Partial failures and containment -------------------------------------------------------------


@pytest.mark.parametrize("target", ["link", "fsync"])
def test_write_failure_keeps_earlier_artifacts_and_leaves_no_temp_files(tmp_path, monkeypatch, target):
    run, (req, rsp, _, _), _ = start(tmp_path, "reviewed_generation_only")
    run.write_request(req)
    real = getattr(os, target)

    def failing(*args, **kwargs):
        raise OSError(28, "No space left on device (injected)")

    monkeypatch.setattr(os, target, failing)
    with pytest.raises(gs.GenerationStorageError, match="could not write") as info:
        run.write_response(rsp)
    monkeypatch.setattr(os, target, real)
    assert isinstance(info.value.__cause__, OSError)
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and "result.json is missing: the run is incomplete" in inspection.problems
    assert f"{run.attempt}/request.json" in inspection.files and not any(f.endswith(".tmp") for f in inspection.files)
    assert not (run.root / run.attempt / "response.json").exists()


def test_tempfile_failure_is_a_storage_error(tmp_path, monkeypatch):
    run, (req, _, _, _), _ = start(tmp_path, "reviewed_generation_only")
    monkeypatch.setattr(tempfile, "mkstemp", lambda *a, **k: (_ for _ in ()).throw(PermissionError(13, "denied")))
    with pytest.raises(gs.GenerationStorageError):
        run.write_request(req)


def test_cancellation_propagates_and_cleans_up(tmp_path, monkeypatch):
    run, (req, _, _, _), _ = start(tmp_path, "reviewed_generation_only")

    def interrupted(*_a, **_k):
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "link", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run.write_request(req)
    monkeypatch.undo()
    assert not any(p.name.endswith(".tmp") for p in run.root.rglob("*"))


def test_symlinked_artifact_path_is_refused(tmp_path):
    run, (req, _, _, _), _ = start(tmp_path, "reviewed_generation_only")
    outside = tmp_path / "outside.json"
    outside.write_text("untouched")
    (run.root / run.attempt / "request.json").symlink_to(outside)
    with pytest.raises(gs.GenerationStorageError, match="escapes"):
        run.write_request(req)
    assert outside.read_text() == "untouched"


def test_symlinked_attempt_directory_is_refused(tmp_path):
    run, (req, _, _, _), _ = start(tmp_path, "reviewed_generation_only")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    attempt = run.root / run.attempt
    attempt.rmdir()
    attempt.symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises(gs.GenerationStorageError, match="escapes"):
        run.write_request(req)
    assert list(elsewhere.iterdir()) == []


# --- Inspection -----------------------------------------------------------------------------------


def test_inspection_detects_tampering_after_completion(tmp_path):
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    (run.root / run.attempt / "candidate.v").write_bytes(b"module adder4; endmodule\n")
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and any("does not match its recorded sha256" in p for p in inspection.problems)


@pytest.mark.parametrize("content,needle", [
    (b'{"generation_schema_version": "1", "artifacts": [], "x": NaN}', "unreadable"),
    (b"not json", "unreadable"),
    (b'{"generation_schema_version": "9", "artifacts": []}', "generation-schema-1"),
    (b'{"generation_schema_version": "1", "artifacts": [{"path": "../../etc/passwd", "sha256": "0"}]}', "unsafe"),
    (b'{"generation_schema_version": "1", "artifacts": [{"path": "missing.json", "sha256": "0"}]}', "missing"),
], ids=["nan", "garbage", "schema", "traversal", "missing"])
def test_inspection_treats_result_json_as_untrusted(tmp_path, content, needle):
    root = tmp_path / "run"
    root.mkdir()
    (root / "result.json").write_bytes(content)
    inspection = gs.inspect_run(root)
    assert not inspection.complete and any(needle in p for p in inspection.problems), inspection.problems


def test_inspection_of_missing_directory():
    assert gs.inspect_run(Path("/nonexistent/run")).complete is False


# --- Boundaries -----------------------------------------------------------------------------------


def test_storage_module_does_not_execute_processes_or_verify():
    tree = ast.parse((ex.REPO_ROOT / "src" / "verilog_copilot" / "generation_storage.py").read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    forbidden = ("subprocess", "socket", "verilog_copilot.tools", "verilog_copilot.providers",
                 "verilog_copilot.benchmarks", "verilog_copilot.rtl")
    assert not {m for m in imported for f in forbidden if m == f or m.startswith(f + ".")}, imported


def test_storing_a_run_starts_no_process(tmp_path, monkeypatch):
    def forbidden(*_a, **_k):
        raise AssertionError("storage must not start processes")

    for name in ("Popen", "run"):
        monkeypatch.setattr(subprocess, name, forbidden)
    run, _, _ = store(tmp_path, "interface_mismatch")
    assert gs.inspect_run(run.root).complete


# --- Review M2D-R1 regressions ---------------------------------------------------------------------


def test_i1_result_must_reference_every_stored_file(tmp_path):
    """Reproduction: a result referencing only the manifest was accepted."""
    run, result = _ready_for_result(tmp_path)
    manifest_only = dataclasses.replace(result, artifacts=tuple(r for r in result.artifacts if r.path == "manifest.json"))
    with pytest.raises(gs.GenerationStorageError, match="omit stored evidence"):
        run.write_result(manifest_only)
    duplicated = dataclasses.replace(result, artifacts=result.artifacts + result.artifacts[:1])
    with pytest.raises(gs.GenerationStorageError, match="duplicate"):
        run.write_result(duplicated)
    assert not (run.root / "result.json").exists()


def test_i1_changed_file_on_disk_is_refused_at_result_time(tmp_path):
    """Reproduction: candidate.v changed after storage, and the result was still accepted."""
    run, result = _ready_for_result(tmp_path)
    (run.root / run.attempt / "candidate.v").write_bytes(b"module adder4; endmodule\n")
    with pytest.raises(gs.GenerationStorageError, match="changed since they were written"):
        run.write_result(result)
    assert not (run.root / "result.json").exists()


def test_i1_missing_and_foreign_files_are_refused_at_result_time(tmp_path):
    run, result = _ready_for_result(tmp_path)
    (run.root / "notes.txt").write_text("not written by storage")
    with pytest.raises(gs.GenerationStorageError, match="files not written by this run: notes.txt"):
        run.write_result(result)
    (run.root / "notes.txt").unlink()
    (run.root / f"tasks/adder4/samples/{run.sample_id}/trajectory.json").unlink()
    with pytest.raises(gs.GenerationStorageError, match="stored files missing"):
        run.write_result(result)


@pytest.mark.parametrize("victim", ["trajectory", "public_task", "request"])
def test_i1_inspection_requires_complete_evidence(tmp_path, victim):
    """Reproduction: deleting the trajectory of a completed provider-error run left complete=True."""
    run, _, _ = store(tmp_path, "provider_error")
    assert gs.inspect_run(run.root).complete
    path = {"trajectory": run.root / gs.trajectory_path("adder4", run.sample_id),
            "public_task": run.root / "public_task.json",
            "request": run.root / run.attempt / "request.json"}[victim]
    path.unlink()
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and any("missing" in p for p in inspection.problems), inspection.problems


def test_i1_inspection_flags_unreferenced_files(tmp_path):
    run, _, _ = store(tmp_path, "provider_error")
    (run.root / run.attempt / "extra.json").write_text("{}")
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and any("not referenced" in p for p in inspection.problems)


def test_i1_m1_verification_evidence_is_hashed_and_required(tmp_path):
    run, req, rsp, cand, res, _ = _ready_for_candidate(tmp_path, "replayed_model_blocked")
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    vdir = run.create_verification_dir()
    (vdir / "compile.stdout.log").write_bytes(b"simulated M1 evidence\n")  # stands in for files M1 writes
    refs = run.write_verification(ex.blocked_m1_record())
    assert [r.path for r in refs] == [f"{run.attempt}/verification/compile.stdout.log",
                                      f"{run.attempt}/verification/verification.json"]
    assert refs[0].name == "verification-evidence"
    run.write_trajectory()
    result = dataclasses.replace(res, artifacts=run.written, verification=ex.blocked_m1_record(),
                                 verification_ref=refs[-1].path)
    (vdir / "compile.stdout.log").write_bytes(b"tampered\n")
    with pytest.raises(gs.GenerationStorageError, match="changed since"):
        run.write_result(result)


def test_i2_symlinked_result_is_not_complete(tmp_path):
    """Reproduction: result.json replaced by a symlink to a copy elsewhere gave complete=True."""
    run, _, _ = store(tmp_path, "provider_error")
    copy = tmp_path / "elsewhere-result.json"
    copy.write_bytes((run.root / "result.json").read_bytes())
    (run.root / "result.json").unlink()
    (run.root / "result.json").symlink_to(copy)
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and "result.json is a symlink" in inspection.problems  # refused before reading


def test_i2_result_read_is_hard_bounded(tmp_path, monkeypatch):
    run, _, _ = store(tmp_path, "provider_error")
    monkeypatch.setattr(gs, "MAX_INSPECT_JSON_BYTES", 64)  # smaller than the real result.json
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and any("exceeds 64 bytes" in p for p in inspection.problems)


def test_i2_read_and_hash_errors_make_the_run_incomplete(tmp_path, monkeypatch):
    run, _, _ = store(tmp_path, "provider_error")

    def failing(*_a, **_k):
        raise PermissionError(13, "Permission denied (injected)")

    monkeypatch.setattr(gs, "sha256_file", failing)
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and any("PermissionError" in p for p in inspection.problems)
    monkeypatch.undo()
    monkeypatch.setattr(gs, "_read_bounded", failing)
    assert not gs.inspect_run(run.root).complete


def test_i3_trajectory_cannot_be_sealed_before_the_candidate(tmp_path):
    """Reproduction: trajectory.json said candidate_id null while result.json named a candidate."""
    run, _, rsp, cand, _, _ = _ready_for_candidate(tmp_path)
    with pytest.raises(gs.GenerationStorageError, match="write the candidate before sealing"):
        run.write_trajectory()
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    run.write_trajectory()
    doc = json.loads((run.root / gs.trajectory_path("adder4", run.sample_id)).read_text())
    assert doc["attempts"][0]["candidate_id"] == cand.candidate_id


def test_i3_sealed_attempt_accepts_no_more_records(tmp_path):
    run, req, rsp, cand, _, _ = _ready_for_candidate(tmp_path, "replayed_model_blocked")
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    run.create_verification_dir()
    with pytest.raises(gs.GenerationStorageError, match="record its result before sealing"):
        run.write_trajectory()
    run.write_verification(ex.blocked_m1_record())
    run.write_trajectory()
    for action in (run.create_verification_dir, lambda: run.write_verification(ex.blocked_m1_record())):
        with pytest.raises(gs.GenerationStorageError, match="sealed|once"):
            action()


def test_i3_provider_error_path_still_seals_without_a_candidate(tmp_path):
    run, _, _ = store(tmp_path, "provider_error")
    doc = json.loads((run.root / gs.trajectory_path("adder4", run.sample_id)).read_text())
    assert doc["attempts"][0]["candidate_id"] is None and gs.inspect_run(run.root).complete
    run2, (req, rsp, cand, _), _ = start(tmp_path / "second", "provider_error")
    run2.write_request(req)
    run2.write_response(rsp)
    with pytest.raises(gs.GenerationStorageError, match="did not succeed"):
        run2.write_candidate(ex.candidate_reviewed(), None)


def test_i4_request_must_match_the_manifest(tmp_path):
    """Reproduction: a request with a 512-byte budget and recomputed fingerprint
    was stored under a manifest recording 1 MiB."""
    run, (req, _, _, _), _ = start(tmp_path, "reviewed_generation_only")
    small = dataclasses.replace(req, max_response_bytes=512, fingerprint=ex.request_fingerprint(
        req.task, prompt_version=req.prompt_version, prompt_text=req.prompt_text, model_label=req.model_label,
        max_response_bytes=512, settings=()))
    assert gs.check_code_revision(REV) == [] and ex.ids(1)  # the request itself is internally valid
    with pytest.raises(gs.GenerationStorageError, match="response budget"):
        run.write_request(small)
    other_prompt = "different public prompt"
    drifted = dataclasses.replace(req, prompt_text=other_prompt, prompt_sha256=sha256_text(other_prompt),
                                  fingerprint=ex.request_fingerprint(
                                      req.task, prompt_version=req.prompt_version, prompt_text=other_prompt,
                                      model_label=req.model_label, max_response_bytes=req.max_response_bytes,
                                      settings=()))
    with pytest.raises(gs.GenerationStorageError, match="prompt version/hash.*request fingerprint"):
        run.write_request(drifted)
    run.write_request(req)  # the matching request is still accepted


def test_i4_public_task_content_must_match_the_manifest(tmp_path):
    req = ex.request(1)
    run = gs.GenerationRun.create(tmp_path / "run", run_id=req.run_id, task_id="adder4", sample_id=req.sample_id)
    run.write_manifest(gs.build_manifest(dataclasses.replace(ex.config(), mode=GenerationMode.GENERATE_ONLY), TASK,
                                         req, ex.capabilities(), REV))
    same_id = dataclasses.replace(TASK, description="Different public text with the same task id.")
    with pytest.raises(gs.GenerationStorageError, match="content hash"):
        run.write_public_task(same_id)
    run.write_public_task(TASK)


def test_i4_response_adapter_must_match_the_manifest(tmp_path):
    run, (req, rsp, _, _), _ = start(tmp_path, "reviewed_generation_only")
    run.write_request(req)
    with pytest.raises(gs.GenerationStorageError, match="adapter/kind"):
        run.write_response(dataclasses.replace(rsp, adapter_id="other-mock"))


def test_i4_manifest_must_be_a_build_manifest_document(tmp_path):
    req = ex.request(1)
    run = gs.GenerationRun.create(tmp_path / "run", run_id=req.run_id, task_id="adder4", sample_id=req.sample_id)
    manifest = gs.build_manifest(ex.config(), TASK, req, ex.capabilities(), REV)
    for broken in ({k: v for k, v in manifest.items() if k != "limits"}, {**manifest, "extra": 1},
                   {**manifest, "task": {**manifest["task"], "task_id": "other"}}):
        with pytest.raises(gs.GenerationStorageError, match="build_manifest"):
            run.write_manifest(broken)


def test_i5_digest_comes_from_bytes_and_no_read_follows_publication(tmp_path, monkeypatch):
    """Reproduction: an OSError on the post-publication hash read raised while
    result.json already existed. Now nothing is read after the commit point."""
    run, result = _ready_for_result(tmp_path)
    real = gs.sha256_file

    def failing_after_result(path, *a, **k):
        if Path(path).name == "result.json":
            raise OSError(5, "Input/output error (injected)")
        return real(path, *a, **k)

    monkeypatch.setattr(gs, "sha256_file", failing_after_result)
    ref = run.write_result(result)
    assert (run.root / "result.json").exists()
    assert ref.sha256 == real(run.root / "result.json")  # digest of the published bytes
    monkeypatch.undo()
    assert gs.inspect_run(run.root).complete


def test_i5_rehash_failure_before_publication_leaves_the_run_incomplete(tmp_path, monkeypatch):
    run, result = _ready_for_result(tmp_path)

    def failing(*_a, **_k):
        raise OSError(5, "Input/output error (injected)")

    monkeypatch.setattr(gs, "sha256_file", failing)
    with pytest.raises(gs.GenerationStorageError, match="could not re-hash"):
        run.write_result(result)
    monkeypatch.undo()
    assert not (run.root / "result.json").exists() and not gs.inspect_run(run.root).complete


def test_i5_cleanup_failure_after_publication_is_a_warning(tmp_path, monkeypatch):
    run, result = _ready_for_result(tmp_path)
    real_unlink = os.unlink

    def failing_unlink(path, *a, **k):
        if Path(path).name.startswith(".result.json."):
            raise PermissionError(13, "Permission denied (injected)")
        return real_unlink(path, *a, **k)

    monkeypatch.setattr(os, "unlink", failing_unlink)
    run.write_result(result)  # published: the call does not report failure
    monkeypatch.undo()
    assert (run.root / "result.json").exists()
    assert any("could not remove temporary file" in w for w in run.warnings)
    inspection = gs.inspect_run(run.root)  # the leftover file is still visible
    assert not inspection.complete and any("leftover temporary file" in p for p in inspection.problems)


def test_i1_forged_result_omitting_required_evidence_is_incomplete(tmp_path):
    """A result.json that drops the trajectory reference, with the trajectory file
    also deleted, has no missing *referenced* file: only the required-evidence rule
    catches it."""
    run, _, _ = store(tmp_path, "provider_error")
    traj = gs.trajectory_path("adder4", run.sample_id)
    (run.root / traj).unlink()
    doc = json.loads((run.root / "result.json").read_text())
    doc["artifacts"] = [a for a in doc["artifacts"] if a["path"] != traj]
    (run.root / "result.json").unlink()
    (run.root / "result.json").write_text(json.dumps(doc))
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and f"result.json does not reference required evidence {traj}" in inspection.problems


def test_i3_seal_alone_blocks_late_verification(tmp_path):
    """Candidate stored, trajectory sealed, verification never started: only the
    seal can refuse a late verification directory."""
    run, _, rsp, cand, _, _ = _ready_for_candidate(tmp_path)
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    run.write_trajectory()
    with pytest.raises(gs.GenerationStorageError, match="sealed by trajectory.json"):
        run.create_verification_dir()
    assert not (run.root / run.attempt / "verification").exists()


# --- Review M2D-R2 regressions ---------------------------------------------------------------------


def _rewrite_result(run, keep):
    doc = json.loads((run.root / "result.json").read_text())
    doc["artifacts"] = [a for a in doc["artifacts"] if keep(a)]
    (run.root / "result.json").unlink()
    (run.root / "result.json").write_text(json.dumps(doc))


def test_r2_i1_extracted_rtl_must_be_present_and_referenced(tmp_path):
    """Reproduction: deleting candidate.v and its result reference, with
    candidate.json unchanged, left inspect_run complete."""
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    rtl_rel = f"{run.attempt}/candidate.v"
    (run.root / rtl_rel).unlink()
    _rewrite_result(run, lambda a: a["path"] != rtl_rel)
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete
    assert f"result.json does not reference the extracted RTL {rtl_rel}" in inspection.problems


def test_r2_i1_referenced_rtl_hash_must_match_the_candidate_record(tmp_path):
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    rtl_rel = f"{run.attempt}/candidate.v"
    other = b"module adder4(input [3:0] a, b, output [4:0] sum); endmodule\n"
    (run.root / rtl_rel).unlink()
    (run.root / rtl_rel).write_bytes(other)
    doc = json.loads((run.root / "result.json").read_text())
    for a in doc["artifacts"]:
        if a["path"] == rtl_rel:
            a["sha256"] = sha256_bytes(other)  # internally consistent forgery of the reference
    (run.root / "result.json").unlink()
    (run.root / "result.json").write_text(json.dumps(doc))
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and "the referenced candidate.v sha256 differs from candidate.json" in inspection.problems


def test_r2_i1_candidate_json_must_describe_the_result_candidate(tmp_path):
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    doc = json.loads((run.root / "result.json").read_text())
    doc["candidate_id"] = ex.ids(9)["candidate_id"]
    (run.root / "result.json").unlink()
    (run.root / "result.json").write_text(json.dumps(doc))
    assert "candidate.json does not describe the result's candidate" in gs.inspect_run(run.root).problems


def test_r2_i1_failed_extraction_completes_with_metadata_only(tmp_path):
    run, req, rsp, cand, res, _ = _ready_for_candidate(tmp_path)
    failed = dataclasses.replace(cand, candidate_ref=None, candidate_sha256=None, candidate_size=None,
                                 extraction=ExtractionStatus.EMPTY_RESPONSE, interface=InterfaceStatus.NOT_RUN,
                                 admission=StageStatus.NOT_RUN, origin=None)
    run.write_candidate(failed, None)
    run.write_trajectory()
    stages = ex._stages(GenerationStage.EXTRACTION, StageStatus.FAILED, "extraction_error")
    result = dataclasses.replace(res, mode=GenerationMode.GENERATE_ONLY, stages=stages,
                                 terminal_stage=GenerationStage.EXTRACTION, verdict=res.verdict.__class__.FAIL,
                                 category="extraction_error", artifacts=run.written)
    run.write_result(result)
    inspection = gs.inspect_run(run.root)
    assert inspection.complete, inspection.problems
    assert not (run.root / run.attempt / "candidate.v").exists()


def test_r2_i1_controls_still_complete(tmp_path):
    for name in ex.scenarios():
        run, _, _ = store(tmp_path / name, name)
        assert gs.inspect_run(run.root).complete, (name, gs.inspect_run(run.root).problems)


def test_r2_i4_result_mode_must_match_the_manifest(tmp_path):
    """Reproduction: a 'verify' manifest was finalized with a generate_only result."""
    req, rsp, cand, res = ex.scenarios()["reviewed_generation_only"]
    run = gs.GenerationRun.create(tmp_path / "run", run_id=req.run_id, task_id="adder4", sample_id=req.sample_id)
    run.write_manifest(gs.build_manifest(dataclasses.replace(ex.config(), mode=GenerationMode.VERIFY), TASK, req,
                                         ex.capabilities(), REV))
    run.write_public_task(TASK)
    run.write_request(req)
    run.write_response(rsp)
    run.write_candidate(cand, _candidate_bytes(rsp, cand))
    run.write_trajectory()
    assert res.mode is GenerationMode.GENERATE_ONLY
    with pytest.raises(gs.GenerationStorageError, match="differs from the manifest mode 'verify'"):
        run.write_result(dataclasses.replace(res, artifacts=run.written))
    assert not (run.root / "result.json").exists() and not gs.inspect_run(run.root).complete


# --- Review M2D-R3 regressions ---------------------------------------------------------------------


def test_r3_i1_no_candidate_read_through_a_symlinked_parent(tmp_path, monkeypatch):
    """Reproduction: the attempt directory replaced by a symlink to a sibling copy;
    a read spy saw an attempted read of the out-of-run candidate.json."""
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    attempt = run.root / run.attempt
    sibling = tmp_path / "sibling-attempt"
    attempt.rename(sibling)
    attempt.symlink_to(sibling, target_is_directory=True)
    reads = []
    real = gs._read_bounded

    def spy(path, limit):
        reads.append(Path(path))
        return real(path, limit)

    monkeypatch.setattr(gs, "_read_bounded", spy)
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete
    assert all(p.resolve().is_relative_to(run.root.resolve()) and sibling not in p.resolve().parents
               for p in reads), reads
    assert [p.name for p in reads] == ["result.json"]  # candidate.json was never opened
    assert any("symlink in the run" in p for p in inspection.problems)


def test_r3_i1_no_artifact_hash_through_a_symlinked_parent(tmp_path, monkeypatch):
    run, _, _ = store(tmp_path, "provider_error")
    attempt = run.root / run.attempt
    sibling = tmp_path / "sibling"
    attempt.rename(sibling)
    attempt.symlink_to(sibling, target_is_directory=True)
    hashed = []
    real = gs.sha256_file
    monkeypatch.setattr(gs, "sha256_file", lambda p: hashed.append(Path(p)) or real(p))
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete
    assert not any(sibling in p.resolve().parents for p in hashed), hashed


@pytest.mark.parametrize("bad_path", [["tasks", "x"], {"p": 1}, 7, None, "../escape.json", "/abs.json"])
def test_r3_i2_malformed_artifact_paths_are_reported_not_raised(tmp_path, bad_path):
    """Reproduction: an artifact whose path was a JSON array raised TypeError in a
    run that names a candidate."""
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    doc = json.loads((run.root / "result.json").read_text())
    doc["artifacts"].append({"name": "x", "path": bad_path, "sha256": "0" * 64})
    (run.root / "result.json").unlink()
    (run.root / "result.json").write_text(json.dumps(doc))
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete
    assert any("unsafe or malformed artifact reference" in p for p in inspection.problems), inspection.problems


def test_r3_i2_malformed_verification_ref_is_reported_not_raised(tmp_path):
    run, _, _ = store(tmp_path, "replayed_model_blocked")
    doc = json.loads((run.root / "result.json").read_text())
    doc["verification_ref"] = ["not", "a", "path"]
    (run.root / "result.json").unlink()
    (run.root / "result.json").write_text(json.dumps(doc))
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and any("required evidence" in p for p in inspection.problems)


def test_r3_controls_still_complete(tmp_path):
    for name in ex.scenarios():
        run, _, _ = store(tmp_path / name, name)
        assert gs.inspect_run(run.root).complete, (name, gs.inspect_run(run.root).problems)


def test_r3_i1_parent_symlink_inside_the_run_is_still_refused(tmp_path, monkeypatch):
    """A symlinked parent whose target stays inside the run passes a resolved-path
    containment check; the per-component check must still refuse to read through it."""
    run, _, _ = store(tmp_path, "reviewed_generation_only")
    attempt = run.root / run.attempt
    moved = run.root / "moved-attempt"
    attempt.rename(moved)
    attempt.symlink_to(moved, target_is_directory=True)
    reads = []
    real = gs._read_bounded
    monkeypatch.setattr(gs, "_read_bounded", lambda p, n: reads.append(Path(p).name) or real(p, n))
    inspection = gs.inspect_run(run.root)
    assert not inspection.complete and reads == ["result.json"]
    assert gs._contained_file(run.root, run.root.resolve(), f"{run.attempt}/candidate.json") is None
