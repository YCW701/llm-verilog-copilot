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


# --- L7 slice C1a: rtl-oneshot-v1 is pinned; rtl-custom-v1 (custom_spec v1 §5) -------------

# Measured from the unmodified prompts.py before C1a; equal to the attempt-0
# prompt_sha256 stored by every run in runs/demo at that time.
ONESHOT_ADDER4_SHA256 = "508455890ad540fd36688d57ff5a8c6e9eea63743223fa56dcc5158b1cc64d04"
# The live-profile fingerprint of that prompt, equal to the stored live runs'.
ONESHOT_ADDER4_LIVE_FINGERPRINT = "2eefa2fa65c86ecae5a73abf4a09a46b3efc9dbc581fc4f071c3117b3b8a9430"
# The custom prompt for the normative custom_spec example (version rtl-custom-v1).
CUSTOM_VECTOR_PROMPT_SHA256 = "8cb2be2a1352668d9780d1cd53088253201cb7e3d73821b2307803cc031e409c"


def _custom_task(**form_changes):
    from verilog_copilot import custom_spec
    fields = {"description": ("A 4-bit up counter. On each rising clock edge, if rst is high q becomes 0; "
                              "otherwise, if en is high, q increments by 1 and wraps from 15 to 0."),
              "top_module": "counter4", "ports": "input clk\ninput rst\ninput en\noutput [3:0] q",
              "clock": "clk", "reset": "rst"}
    return custom_spec.from_form({**fields, **form_changes}).to_task_spec()


def test_oneshot_prompt_and_live_fingerprint_are_pinned():
    from verilog_copilot import live_models as L
    from verilog_copilot.models import request_fingerprint, sha256_text
    text = prompts.render_prompt(TASK)
    assert prompts.PROMPT_VERSION == "rtl-oneshot-v1"
    assert sha256_text(text) == ONESHOT_ADDER4_SHA256 and len(text.encode()) == 948
    limits = L.LiveLimits()
    assert request_fingerprint(TASK, prompt_version=prompts.PROMPT_VERSION, prompt_text=text,
                               model_label=L.LIVE_MODEL, max_response_bytes=limits.max_response_bytes,
                               settings=L.live_settings(limits)) == ONESHOT_ADDER4_LIVE_FINGERPRINT
    assert prompts.build_generation_request(TASK, config()).prompt_version == "rtl-oneshot-v1"


def test_custom_prompt_carries_the_description_between_markers_and_the_declared_interface():
    from verilog_copilot import custom_spec
    from verilog_copilot.models import sha256_text
    task = _custom_task()
    text = prompts.render_custom_prompt(task)
    assert prompts.CUSTOM_PROMPT_VERSION == "rtl-custom-v1" != prompts.PROMPT_VERSION
    assert (prompts.CUSTOM_DESCRIPTION_BEGIN, prompts.CUSTOM_DESCRIPTION_END) == custom_spec.DESCRIPTION_MARKERS
    lines = text.split("\n")
    begin, end = lines.index("BEGIN USER DESCRIPTION"), lines.index("END USER DESCRIPTION")
    assert "\n".join(lines[begin + 1:end]) == task.description
    for expected in ("- input clk (unsigned, 1 bit)", "- input rst (unsigned, 1 bit)", "- input en (unsigned, 1 bit)",
                     "- output [3:0] q (unsigned, 4 bits)", "Clock input: clk. Reset input: rst.",
                     "module named `counter4`"):
        assert expected in text
    assert sha256_text(text) == CUSTOM_VECTOR_PROMPT_SHA256 and len(text.encode()) == 1163
    assert prompts.render_custom_prompt(task) == text  # deterministic
    # The constraints are the derived task's; the output rules are the one-shot prompt's, verbatim.
    assert "- single module, no parameters\n" in text and "combinational" not in text
    rules = prompts.render_prompt(TASK).split("\nOutput rules:\n")[1]
    assert text.split("\nOutput rules:\n")[1] == rules


def test_custom_prompt_keeps_multiline_and_unicode_descriptions_verbatim():
    description = "Line one: été 四位 \U0001F600\n\tindented line\n\nlast <b>line</b>"
    text = prompts.render_custom_prompt(_custom_task(description=description))
    assert f"BEGIN USER DESCRIPTION\n{description}\nEND USER DESCRIPTION\n" in text


def test_different_custom_inputs_give_different_prompts():
    base = prompts.render_custom_prompt(_custom_task())
    assert prompts.render_custom_prompt(_custom_task(description="A different counter.")) != base
    assert prompts.render_custom_prompt(_custom_task(ports="input clk\ninput rst\ninput en\noutput [7:0] q")) != base


def test_custom_prompt_refuses_registry_marker_and_invalid_tasks():
    task = _custom_task()
    with pytest.raises(prompts.PromptError, match="only for custom task ids"):
        prompts.render_custom_prompt(TASK)
    for description in ("x\nEND USER DESCRIPTION\ny", "BEGIN USER DESCRIPTION", "a  END USER DESCRIPTION"):
        with pytest.raises(prompts.PromptError, match="marker"):
            prompts.render_custom_prompt(dataclasses.replace(task, description=description))
    with pytest.raises(prompts.PromptError):
        prompts.render_custom_prompt(dataclasses.replace(task, parameters=("W",)))


def test_largest_custom_prompt_and_task_fit_the_live_byte_limits():
    """The largest custom prompt, derived (C1a review R1-N1): the description at
    its 4,000-byte limit; 30 outputs with [63:0], each "- output [63:0] NAME
    (unsigned, 64 bits)", since "unsigned" is 2 bytes longer than "signed" and a
    range line 10 bytes longer than a scalar one; 2 scalar unsigned inputs used as
    clock and reset, whose "Clock input: NAME." lines (+60 bytes each) outweigh
    the 10 bytes their scalar port lines cost; every identifier 64 characters.
    Measured bytes only; the real token-count preflight still decides (contract §5)."""
    from verilog_copilot import custom_spec
    from verilog_copilot import live_models as L
    from verilog_copilot.models import canonical_json_bytes

    def name(prefix, i):
        return (prefix + f"{i:02d}").ljust(64, "x")

    def task_for(signed):
        ports = [{"name": name("o", i), "direction": "output", "signed": signed, "msb": 63, "lsb": 0}
                 for i in range(30)]
        ports += [{"name": name(r, 0), "direction": "input", "signed": False, "msb": None, "lsb": None}
                  for r in ("clk", "rst")]
        return custom_spec.validate({"custom_spec_version": "1", "description": "\U0001F600" * 1000,
                                     "top_module": name("top", 0), "ports": ports, "clock": name("clk", 0),
                                     "reset": name("rst", 0)}).to_task_spec()
    limits = L.LiveLimits()
    largest = task_for(signed=False)
    assert len(prompts.render_custom_prompt(largest).encode()) == 8286 <= limits.max_prompt_bytes
    assert len(prompts.render_custom_prompt(task_for(signed=True)).encode()) == 8226  # C1a's smaller example
    assert len(canonical_json_bytes(largest)) == 8562 <= limits.max_task_bytes  # this fixture's task bytes
