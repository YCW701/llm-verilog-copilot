"""Versioned one-shot generation prompt (M2-B).

``render_prompt(task)`` builds the natural-language-to-RTL prompt from public
``TaskSpec`` fields only. ``build_generation_request(task, config)`` wraps it in a
validated ``GenerationRequest``. This module deliberately imports no
verification bundle, checker, simulator or tool code: the prompt cannot contain
checker source, private paths, expected vectors or verifier diagnostics.
"""

from __future__ import annotations

from datetime import datetime, timezone

from verilog_copilot.config import GenerationConfig, validate_generation_config
from verilog_copilot.models import (
    FINGERPRINT_VERSION,
    GenerationRequest,
    PortSpec,
    TaskSpec,
    canonical_json_bytes,
    check_request,
    check_task_spec,
    new_id,
    request_fingerprint,
    sha256_text,
    task_content_sha256,
)

PROMPT_VERSION = "rtl-oneshot-v1"
_LANGUAGE_NAMES = {"verilog-2005": "Verilog-2005"}


class PromptError(ValueError):
    """The public task or configuration cannot produce a valid request."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def _port_line(port: PortSpec) -> str:
    rng = "" if port.msb is None else f"[{port.msb}:{port.lsb}] "
    kind = "signed" if port.signed else "unsigned"
    return f"- {port.direction.value} {rng}{port.name} ({kind}, {port.width} bit{'s' if port.width > 1 else ''})"


def render_prompt(task: TaskSpec) -> str:
    """Deterministic prompt text for a public task (version PROMPT_VERSION)."""
    problems = check_task_spec(task)
    if problems:
        raise PromptError(problems)
    timing = []
    timing.append(f"Clock input: {task.clock}." if task.clock else "There is no clock.")
    timing.append(f"Reset input: {task.reset}." if task.reset else "There is no reset.")
    lines = [
        "You are writing synthesizable hardware RTL.",
        "",
        f"Task: {task.task_id} (revision {task.revision})",
        task.description,
        "",
        f"Write exactly one {_LANGUAGE_NAMES[task.language_profile]} module named `{task.top_module}`, "
        "declaring its ports in the module header (ANSI style) exactly as follows:",
        *(_port_line(p) for p in task.ports),
        " ".join(timing) + " The module has no parameters.",
    ]
    if task.constraints:
        lines += ["", "Constraints:", *(f"- {c}" for c in task.constraints)]
    lines += [
        "",
        "Output rules:",
        "- Return the complete module in exactly one fenced code block tagged `verilog`.",
        "- Do not include a testbench, other modules, or explanations inside the code block.",
        "- Do not use system tasks or functions other than $signed, $unsigned and $clog2, hierarchical "
        "references, force/release/defparam, or compiler directives other than `timescale.",
    ]
    return "\n".join(lines) + "\n"


def build_generation_request(task: TaskSpec, config: GenerationConfig, *, run_id: str | None = None,
                             sample_id: str | None = None, trajectory_id: str | None = None,
                             request_id: str | None = None, created_at: str | None = None) -> GenerationRequest:
    """Validated attempt-0 request for ``task`` under ``config``.

    IDs are allocated here unless supplied (tests). Config-only values (output
    directory, mock case, replay source, limits, simulation) are not copied into
    the request. Raises ConfigError for an invalid config and PromptError for an
    unusable task or oversize content."""
    validate_generation_config(config)
    problems = check_task_spec(task)
    if not problems and task.task_id != config.task_id:
        problems.append(f"task {task.task_id!r} does not match configured task {config.task_id!r}")
    if problems:
        raise PromptError(problems)
    task_bytes = len(canonical_json_bytes(task))
    if task_bytes > config.limits.max_task_bytes:
        raise PromptError([f"public task is {task_bytes} bytes, above {config.limits.max_task_bytes}"])
    prompt = render_prompt(task)
    prompt_bytes = len(prompt.encode("utf-8"))
    if prompt_bytes > config.limits.max_prompt_bytes:
        raise PromptError([f"prompt is {prompt_bytes} bytes, above {config.limits.max_prompt_bytes}"])
    settings = tuple(sorted(config.settings))
    max_response = config.limits.max_response_bytes
    request = GenerationRequest(
        request_id=request_id or new_id("req"), run_id=run_id or new_id("run"),
        sample_id=sample_id or new_id("smp"), trajectory_id=trajectory_id or new_id("trj"), attempt_index=0,
        task=task, task_sha256=task_content_sha256(task), prompt_version=PROMPT_VERSION, prompt_text=prompt,
        prompt_sha256=sha256_text(prompt), model_label=config.model_label, max_response_bytes=max_response,
        settings=settings, fingerprint_version=FINGERPRINT_VERSION,
        fingerprint=request_fingerprint(task, prompt_version=PROMPT_VERSION, prompt_text=prompt,
                                        model_label=config.model_label, max_response_bytes=max_response,
                                        settings=settings),
        created_at=created_at or datetime.now(timezone.utc).isoformat(),
    )
    problems = check_request(request)
    if problems:
        raise PromptError(problems)
    return request
