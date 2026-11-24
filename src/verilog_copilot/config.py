"""Validated configuration for one M2 offline generation run (generation schema "1").

M2-A contract: M2-P1 (allowed providers) and M2-P5 (limits and settings) were
adopted November 16, 2026; DECISIONS section 7. Defaults live in the tagged tables below, so a recorded
change edits one table and its test.

Configuration is explicit: nothing is read from the environment, there is no
implicit live fallback, and there is no field for credentials. Unknown keys are
rejected, never ignored. This module performs no I/O; output-directory
collision and replay-source containment are checked by storage (M2-D) and the
replay adapter (M2-F) when they touch the filesystem.
"""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from verilog_copilot.models import GenerationMode, ProviderKind, is_safe_id
from verilog_copilot.rtl import MAX_REPORTED_VIOLATIONS
from verilog_copilot.tools.simulation import SimulationLimits

# M2-P1 (adopted): the only adapters an M2 configuration may select. A live
# adapter (DECISIONS C16) needs its own assignment and access decision first.
ALLOWED_PROVIDERS: dict[str, ProviderKind] = {
    "mock": ProviderKind.OFFLINE_MOCK,
    "replay": ProviderKind.OFFLINE_REPLAY,
}

# M2-P5 (adopted): generation settings each built-in adapter supports. None:
# no implicit temperature/seed support and no fake sampling controls.
SUPPORTED_SETTINGS: dict[str, tuple[str, ...]] = {"mock": (), "replay": ()}

# M2-P5 (adopted): the one-shot policy is fixed in M2, not tunable.
FIXED_RUN_POLICY: dict[str, int] = {
    "provider_calls": 1,
    "transport_retries": 0,
    "repair_attempts": 0,
    "samples": 1,
}

# Upper bounds for M1 simulation limits, matching the M1 CLI validators.
_MAX_TOOL_TIMEOUT_S = 3600.0
_MIN_LOG_BYTES, _MAX_LOG_BYTES = 1024, 256 * 1024 * 1024
_MODEL_LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/+-]{0,127}")


@dataclass(frozen=True)
class GenerationLimits:
    """M2-P5 (adopted) byte and count budgets. Size limits may be lowered but
    not raised above these defaults without a recorded decision."""

    max_task_bytes: int = 64 * 1024
    max_prompt_bytes: int = 64 * 1024
    max_response_bytes: int = 1024 * 1024
    max_candidate_bytes: int = 1024 * 1024
    max_diagnostics: int = MAX_REPORTED_VIOLATIONS
    provider_calls: int = 1
    transport_retries: int = 0
    repair_attempts: int = 0
    samples: int = 1


DEFAULT_LIMITS = GenerationLimits()
_SIZE_LIMITS = ("max_task_bytes", "max_prompt_bytes", "max_response_bytes", "max_candidate_bytes")


@dataclass(frozen=True)
class GenerationConfig:
    """Private application configuration. Never part of a provider request."""

    task_id: str
    provider: str
    model_label: str
    mode: GenerationMode
    output_dir: Path
    mock_case_id: str | None = None
    replay_source: Path | None = None
    settings: tuple[tuple[str, Any], ...] = ()
    limits: GenerationLimits = field(default_factory=GenerationLimits)
    simulation: SimulationLimits = field(default_factory=SimulationLimits)

    @property
    def provider_kind(self) -> ProviderKind:
        return ALLOWED_PROVIDERS[self.provider]


class ConfigError(ValueError):
    """Invalid generation configuration; ``problems`` lists every reason."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_limits(limits: GenerationLimits) -> list[str]:
    problems = []
    for name in _SIZE_LIMITS:
        value, ceiling = getattr(limits, name), getattr(DEFAULT_LIMITS, name)
        if not _is_int(value) or not 0 < value <= ceiling:
            problems.append(f"limits.{name} must be an integer in [1, {ceiling}]")
    if limits.max_diagnostics != MAX_REPORTED_VIOLATIONS or not _is_int(limits.max_diagnostics):
        problems.append(f"limits.max_diagnostics is fixed at {MAX_REPORTED_VIOLATIONS}")
    for name, required in FIXED_RUN_POLICY.items():
        if getattr(limits, name) != required or not _is_int(getattr(limits, name)):
            problems.append(f"limits.{name} is fixed at {required} in M2")
    if _is_int(limits.max_candidate_bytes) and _is_int(limits.max_response_bytes) \
            and limits.max_candidate_bytes > limits.max_response_bytes:
        problems.append("limits.max_candidate_bytes cannot exceed limits.max_response_bytes")
    return problems


def _check_simulation(sim: SimulationLimits, limits: GenerationLimits) -> list[str]:
    problems = []
    for name in ("compile_timeout_s", "simulation_timeout_s"):
        value = getattr(sim, name)
        if not _is_number(value) or not 0 < value <= _MAX_TOOL_TIMEOUT_S:
            problems.append(f"simulation.{name} must be in (0, {_MAX_TOOL_TIMEOUT_S:g}] seconds")
    if not _is_int(sim.max_log_bytes) or not _MIN_LOG_BYTES <= sim.max_log_bytes <= _MAX_LOG_BYTES:
        problems.append(f"simulation.max_log_bytes must be in [{_MIN_LOG_BYTES}, {_MAX_LOG_BYTES}]")
    if not _is_int(sim.max_candidate_bytes) or sim.max_candidate_bytes <= 0:
        problems.append("simulation.max_candidate_bytes must be a positive integer")
    elif _is_int(limits.max_candidate_bytes) and limits.max_candidate_bytes > sim.max_candidate_bytes:
        problems.append("limits.max_candidate_bytes cannot exceed simulation.max_candidate_bytes")
    return problems


def check_generation_config(config: GenerationConfig) -> list[str]:
    """Every reason ``config`` is invalid; empty means valid."""
    problems = []
    if not is_safe_id(config.task_id):
        problems.append(f"task_id {config.task_id!r} is not a safe identifier")
    # Type-check before membership tests: an unhashable value (e.g. a JSON list)
    # must become a ConfigError, not a TypeError (review M2A-R1-I1).
    provider = config.provider if isinstance(config.provider, str) else None
    if provider not in ALLOWED_PROVIDERS:
        problems.append(f"provider {config.provider!r} is not allowed in M2 "
                        f"(allowed: {', '.join(sorted(ALLOWED_PROVIDERS))})")
    if not isinstance(config.model_label, str) or not _MODEL_LABEL_RE.fullmatch(config.model_label):
        problems.append("model_label must be 1-128 printable label characters")
    if not isinstance(config.mode, GenerationMode):
        problems.append("mode must be a GenerationMode")
    if not isinstance(config.output_dir, Path) or config.output_dir == Path():
        problems.append("output_dir must be a non-empty path")
    if provider == "mock":
        if not is_safe_id(config.mock_case_id):
            problems.append("mock provider requires a safe mock_case_id")
        if config.replay_source is not None:
            problems.append("mock provider does not take replay_source")
    elif provider == "replay":
        if not isinstance(config.replay_source, Path) or config.replay_source == Path():
            problems.append("replay provider requires replay_source")
        if config.mock_case_id is not None:
            problems.append("replay provider does not take mock_case_id")
    if not isinstance(config.settings, tuple) or not all(
            isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], str) for item in config.settings):
        problems.append("settings must be a tuple of (name, value) pairs")
    elif provider in SUPPORTED_SETTINGS:
        supported = SUPPORTED_SETTINGS[provider]
        rejected = sorted(name for name, _ in config.settings if name not in supported)
        if rejected:
            problems.append(f"unsupported settings for {config.provider}: {', '.join(rejected)} "
                            "(settings are rejected, never silently dropped)")
    if not isinstance(config.limits, GenerationLimits):
        problems.append("limits must be GenerationLimits")
    else:
        problems.extend(_check_limits(config.limits))
        if isinstance(config.simulation, SimulationLimits):
            problems.extend(_check_simulation(config.simulation, config.limits))
        else:
            problems.append("simulation must be SimulationLimits")
    return problems


def validate_generation_config(config: GenerationConfig) -> GenerationConfig:
    problems = check_generation_config(config)
    if problems:
        raise ConfigError(problems)
    return config


def _strict_fields(mapping: Mapping[str, Any], cls: type, where: str, problems: list[str]) -> dict[str, Any]:
    if not isinstance(mapping, Mapping):
        problems.append(f"{where} must be a mapping")
        return {}
    allowed = {f.name for f in dataclasses.fields(cls)}
    unknown = sorted(str(k) for k in mapping if k not in allowed)
    if unknown:
        problems.append(f"unknown {where} key(s): {', '.join(unknown)}")
    return {k: v for k, v in mapping.items() if k in allowed}


def load_generation_config(mapping: Mapping[str, Any]) -> GenerationConfig:
    """Build and validate a config from plain data (e.g. parsed JSON or CLI
    arguments). Unknown keys, wrong types and unsupported values raise ConfigError."""
    problems: list[str] = []
    values = _strict_fields(mapping, GenerationConfig, "config", problems)
    for name in ("task_id", "provider", "model_label", "mode", "output_dir"):
        if name not in values:
            problems.append(f"missing required key: {name}")
    if problems:
        raise ConfigError(problems)

    try:
        values["mode"] = GenerationMode(values["mode"])
    except ValueError:
        raise ConfigError([f"mode must be one of: {', '.join(m.value for m in GenerationMode)}"]) from None
    for name in ("output_dir", "replay_source"):
        if values.get(name) is not None:
            if not isinstance(values[name], str):
                raise ConfigError([f"{name} must be a string path"])
            values[name] = Path(values[name])
    settings = values.get("settings", {})
    if not isinstance(settings, Mapping) or not all(isinstance(k, str) for k in settings):
        raise ConfigError(["settings must be a mapping with string names"])
    values["settings"] = tuple(sorted(settings.items()))
    if "limits" in values:
        values["limits"] = GenerationLimits(**_strict_fields(values["limits"], GenerationLimits, "limits", problems))
    if "simulation" in values:
        values["simulation"] = SimulationLimits(
            **_strict_fields(values["simulation"], SimulationLimits, "simulation", problems))
    if problems:
        raise ConfigError(problems)
    return validate_generation_config(GenerationConfig(**values))
