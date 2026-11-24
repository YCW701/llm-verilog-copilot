import json
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from verilog_copilot import controller, models as m
from verilog_copilot.benchmarks import local_fixtures, local_tasks
from verilog_copilot.config import GenerationConfig, GenerationLimits
from verilog_copilot.generation_storage import inspect_run
from verilog_copilot.providers.mock import MockProvider
from verilog_copilot.tools.icarus import IcarusTools


TASK = local_tasks.get_task_spec("adder4")


def config(tmp_path, case="raw-correct", mode=m.GenerationMode.GENERATE_ONLY, **kw):
    return GenerationConfig(TASK.task_id, "mock", "offline-mock", mode, tmp_path / "run", mock_case_id=case, **kw)


def test_git_snapshot_precedes_run_files(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    captured = {"revision": "a" * 40, "dirty": False, "reason": None}

    def snapshot(source):
        assert source.is_dir()
        assert not cfg.output_dir.exists()
        return captured

    monkeypatch.setattr(controller, "collect_code_revision", snapshot)
    result = controller.run_one_shot(TASK, MockProvider(cfg.mock_case_id), cfg)
    manifest = json.loads((cfg.output_dir / "manifest.json").read_text())
    assert manifest["code_revision"] == captured
    assert manifest["source_sha256"]["controller.py"]
    assert result.verdict is m.Verdict.UNKNOWN and inspect_run(cfg.output_dir).complete


@pytest.mark.skipif(shutil.which("git") is None, reason="Git executable unavailable")
def test_git_revision_clean_dirty_and_unavailable(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = shutil.which("git")

    def invoke(*args):
        return subprocess.check_output([git, *args], cwd=repo, text=True, stderr=subprocess.PIPE).strip()

    invoke("init", "-q")
    package = repo / "src" / "verilog_copilot"
    package.mkdir(parents=True)
    source = package / "__init__.py"
    source.write_text("x = 1\n")
    invoke("add", str(source.relative_to(repo)))
    invoke("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
           "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "fixture")
    revision = invoke("rev-parse", "HEAD")
    assert controller.collect_code_revision(package) == {"revision": revision, "dirty": False, "reason": None}
    source.write_text("x = 2\n")
    assert controller.collect_code_revision(package) == {"revision": revision, "dirty": True, "reason": None}
    for index in range(400):
        (repo / f"untracked-file-{index:04d}").touch()
    assert len(invoke("status", "--porcelain=v1")) > 8192
    assert controller.collect_code_revision(package) == {"revision": revision, "dirty": True, "reason": None}
    installed = repo / "venv" / "site-packages" / "verilog_copilot"
    installed.mkdir(parents=True)
    result = controller.collect_code_revision(installed)
    assert result["revision"] is None and result["dirty"] is None and "checkout layout" in result["reason"]
    result = controller.collect_code_revision(tmp_path)
    assert result["revision"] is None and result["dirty"] is None and result["reason"]


def test_provider_exception_is_saved_with_skipped_stages(tmp_path):
    class BrokenMock(MockProvider):
        def generate(self, request):
            self.calls += 1
            raise RuntimeError("a provider exception can contain private details")

    cfg = config(tmp_path)
    provider = BrokenMock(cfg.mock_case_id)
    result = controller.run_one_shot(TASK, provider, cfg)
    assert provider.calls == result.provider_calls == 1
    assert result.category == "provider_error" and result.candidate_id is None
    assert all(stage.status is m.StageStatus.NOT_RUN for stage in result.stages[1:])
    response_file = next(cfg.output_dir.rglob("response.json"))
    assert json.loads(response_file.read_text())["error"]["message"] == "provider raised RuntimeError"
    assert inspect_run(cfg.output_dir).complete


def test_different_response_with_reviewed_bytes_has_no_execution_authority(tmp_path, monkeypatch):
    class ChangedMock(MockProvider):
        def generate(self, request):
            response = super().generate(request)
            text = "Different envelope\n```verilog\n" + response.raw_text + "```\n"
            return replace(response, raw_text=text, raw_bytes=len(text.encode()), raw_sha256=m.sha256_text(text))

    def forbidden(*args, **kwargs):
        pytest.fail("unreviewed response reached the verifier")

    monkeypatch.setattr(controller, "verify", forbidden)
    cfg = config(tmp_path, mode=m.GenerationMode.VERIFY)
    context = controller.VerificationContext(local_fixtures.get_bundle(TASK.task_id), IcarusTools(None, None))
    result = controller.run_one_shot(TASK, ChangedMock(cfg.mock_case_id), cfg, context)
    assert result.category == "provenance_blocked" and result.verdict is m.Verdict.UNKNOWN
    metadata = json.loads(next(cfg.output_dir.rglob("candidate.json")).read_text())
    assert metadata["admission"] == "ok" and metadata["origin"] is None
    assert inspect_run(cfg.output_dir).complete


@pytest.mark.parametrize("case,limits,expected", [
    ("fenced-correct", GenerationLimits(max_response_bytes=32, max_candidate_bytes=32), "response_too_large"),
    ("fenced-correct", GenerationLimits(max_candidate_bytes=32), "candidate_too_large"),
])
def test_byte_budget_failures_have_terminal_records(tmp_path, case, limits, expected):
    cfg = config(tmp_path, case=case, limits=limits)
    result = controller.run_one_shot(TASK, MockProvider(cfg.mock_case_id), cfg)
    assert result.category == expected and result.verdict is m.Verdict.UNKNOWN
    assert not list(cfg.output_dir.rglob("candidate.v"))
    assert inspect_run(cfg.output_dir).complete


def test_interruption_preserves_request_without_terminal_result(tmp_path):
    class InterruptedMock(MockProvider):
        def generate(self, request):
            raise KeyboardInterrupt

    cfg = config(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        controller.run_one_shot(TASK, InterruptedMock(cfg.mock_case_id), cfg)
    assert list(cfg.output_dir.rglob("request.json"))
    assert not (cfg.output_dir / "result.json").exists()
    assert not inspect_run(cfg.output_dir).complete
