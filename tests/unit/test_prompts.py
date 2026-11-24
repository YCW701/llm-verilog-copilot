"""Versioned public-only prompt and request builder (M2-B). Offline.

Contract support for M2-AC2: the prompt is built from TaskSpec fields only; the
module cannot reach private verification code; config-only values never enter
the request. (Full M2-AC2 also needs the controller, M2-E.)
"""

from __future__ import annotations

import ast
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import pytest

import generation_examples as ex
from verilog_copilot import prompts
from verilog_copilot.benchmarks import local_fixtures, local_tasks
from verilog_copilot.config import ConfigError, GenerationConfig, GenerationLimits
from verilog_copilot.models import (
    PROVIDER_VISIBLE_REQUEST_FIELDS,
    GenerationMode,
    PortDirection,
    PortSpec,
    check_request,
    to_jsonable,
)

TASK = local_tasks.get_task_spec("adder4")
SENTINEL_OUT = "runs/SENTINEL-output-dir"


def config(**changes) -> GenerationConfig:
    base = GenerationConfig(task_id="adder4", provider="mock", model_label="offline-mock",
                            mode=GenerationMode.GENERATE_ONLY, output_dir=Path(SENTINEL_OUT),
                            mock_case_id="SENTINEL-case")
    return dataclasses.replace(base, **changes)


def build(**kw):
    return prompts.build_generation_request(TASK, config(), created_at="2026-11-16T00:00:00+00:00", **kw)


def test_prompt_version_and_golden_hashes():
    assert prompts.PROMPT_VERSION == "rtl-oneshot-v1"
    request = build()
    assert request.prompt_sha256 == "508455890ad540fd36688d57ff5a8c6e9eea63743223fa56dcc5158b1cc64d04"
    assert request.fingerprint == "440c006fc71c3d5ae33ef55d46c6c2dcafd8b27169ef646c41b49477dc180879"


def test_prompt_states_the_public_interface():
    text = prompts.render_prompt(TASK)
    for line in ("Task: adder4 (revision r1)", TASK.description, "module named `adder4`",
                 "- input [3:0] a (unsigned, 4 bits)", "- input [3:0] b (unsigned, 4 bits)",
                 "- output [4:0] sum (unsigned, 5 bits)", "ANSI style", "There is no clock. There is no reset.",
                 "exactly one fenced code block tagged `verilog`"):
        assert line in text, line


def test_prompt_follows_the_task_not_a_template_constant():
    changed = dataclasses.replace(TASK, task_id="mac8", top_module="mac8", ports=(
        PortSpec("clk", PortDirection.INPUT), PortSpec("x", PortDirection.INPUT, True, 7, 0),
        PortSpec("y", PortDirection.OUTPUT, True, 15, 0)), clock="clk")
    text = prompts.render_prompt(changed)
    assert "module named `mac8`" in text and "- input [7:0] x (signed, 8 bits)" in text
    assert "- input clk (unsigned, 1 bit)" in text and "Clock input: clk." in text and "adder4" not in text


def test_requests_are_deterministic_and_ids_do_not_change_the_fingerprint():
    a, b = build(), build()
    assert a.prompt_text == b.prompt_text and a.fingerprint == b.fingerprint
    assert a.request_id != b.request_id and a.run_id != b.run_id
    fixed = build(run_id="run-x", sample_id="smp-x", trajectory_id="trj-x", request_id="req-x")
    assert (fixed.run_id, fixed.sample_id, fixed.trajectory_id, fixed.request_id) == ("run-x", "smp-x", "trj-x", "req-x")
    assert fixed.fingerprint == a.fingerprint and check_request(fixed) == []
    assert fixed.attempt_index == 0 and fixed.max_response_bytes == 1024 * 1024 and fixed.settings == ()


def test_request_carries_no_private_or_config_only_values():
    bundle = local_fixtures.get_bundle("adder4")
    checker = bundle.trusted_files[0]
    checker_source = checker.path.read_text()
    request = build()
    view = request.provider_view()
    assert set(view) == PROVIDER_VISIBLE_REQUEST_FIELDS
    for text in (request.prompt_text, json.dumps(view), json.dumps(to_jsonable(request))):
        for secret in (str(checker.path), checker.sha256, bundle.testbench_top, bundle.nonce_plusarg,
                       "CHECKER_RESULT", "CHECKER_MISMATCH", checker_source[:120], SENTINEL_OUT, "SENTINEL-case",
                       str(ex.REPO_ROOT)):
            assert secret not in text, secret


@pytest.mark.parametrize("change,error,needle", [
    ({"task_id": "other"}, prompts.PromptError, "does not match configured task"),
    ({"provider": "live"}, ConfigError, "not allowed"),
    ({"limits": GenerationLimits(max_prompt_bytes=200)}, prompts.PromptError, "prompt is"),
    ({"limits": GenerationLimits(max_task_bytes=100)}, prompts.PromptError, "public task is"),
    ({"settings": (("temperature", 0.2),)}, ConfigError, "unsupported settings"),
])
def test_invalid_inputs_are_rejected(change, error, needle):
    with pytest.raises(error, match=needle):
        prompts.build_generation_request(TASK, config(**change))


def test_invalid_task_is_rejected():
    with pytest.raises(prompts.PromptError):
        prompts.build_generation_request(dataclasses.replace(TASK, parameters=("W",)), config())
    with pytest.raises(prompts.PromptError):
        prompts.render_prompt(local_fixtures.get_bundle("adder4"))


def test_lowered_response_limit_is_carried_into_the_request():
    request = prompts.build_generation_request(
        TASK, config(limits=GenerationLimits(max_response_bytes=4096, max_candidate_bytes=4096)))
    assert request.max_response_bytes == 4096 and request.provider_view()["max_response_bytes"] == 4096


FORBIDDEN_FOR_PROMPTS = ("verilog_copilot.benchmarks.local_fixtures", "verilog_copilot.tools",
                         "verilog_copilot.rtl", "verilog_copilot.storage", "subprocess", "socket")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    return {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}


def test_prompts_module_import_boundary():
    imported = _imports(ex.REPO_ROOT / "src" / "verilog_copilot" / "prompts.py")
    assert not {m for m in imported for f in FORBIDDEN_FOR_PROMPTS if m == f or m.startswith(f + ".")}, imported


def test_importing_prompts_does_not_load_the_private_bundle():
    code = ("import sys, verilog_copilot.prompts; "
            "print('verilog_copilot.benchmarks.local_fixtures' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True,
                         env={"PYTHONPATH": str(ex.REPO_ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.stdout.strip() == "False"
