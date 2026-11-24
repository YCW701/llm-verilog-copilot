"""M2-A validated generation configuration. Offline; no I/O beyond imports.

M2-P1 (providers) and M2-P5 (limits and settings) were adopted November 16, 2026; DECISIONS section 7.
The pinned tables make any change a visible, reviewed edit.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from verilog_copilot import config as c
from verilog_copilot.models import GenerationMode, ProviderKind, to_jsonable
from verilog_copilot.tools.simulation import SimulationLimits


def mock_mapping(**changes):
    data = {"task_id": "adder4", "provider": "mock", "model_label": "offline-mock", "mode": "verify",
            "output_dir": "runs/m2-mock", "mock_case_id": "fenced-correct"}
    data.update(changes)
    return {k: v for k, v in data.items() if v is not ...}


def replay_mapping(**changes):
    base = {"provider": "replay", "mock_case_id": ..., "replay_source": "records/r1.json"}
    base.update(changes)
    return mock_mapping(**base)


def problems_for(mapping) -> list[str]:
    with pytest.raises(c.ConfigError) as exc:
        c.load_generation_config(mapping)
    return exc.value.problems


# --- Pinned adopted tables ---------------------------------------------------------------


def test_m2_p1_allowed_providers():
    assert c.ALLOWED_PROVIDERS == {"mock": ProviderKind.OFFLINE_MOCK, "replay": ProviderKind.OFFLINE_REPLAY}


def test_m2_p5_limits_settings_and_fixed_policy():
    assert dataclasses.asdict(c.DEFAULT_LIMITS) == {
        "max_task_bytes": 65536, "max_prompt_bytes": 65536, "max_response_bytes": 1048576,
        "max_candidate_bytes": 1048576, "max_diagnostics": 20, "provider_calls": 1, "transport_retries": 0,
        "repair_attempts": 0, "samples": 1}
    assert c.SUPPORTED_SETTINGS == {"mock": (), "replay": ()}
    assert c.FIXED_RUN_POLICY == {"provider_calls": 1, "transport_retries": 0, "repair_attempts": 0, "samples": 1}
    assert dataclasses.asdict(SimulationLimits()) == {  # M1 defaults reused unchanged
        "compile_timeout_s": 30.0, "simulation_timeout_s": 10.0, "max_log_bytes": 1048576,
        "max_candidate_bytes": 1048576}


def test_config_has_no_credential_fields():
    names = {f.name for f in dataclasses.fields(c.GenerationConfig)}
    assert names == {"task_id", "provider", "model_label", "mode", "output_dir", "mock_case_id", "replay_source",
                     "settings", "limits", "simulation"}
    assert not any(word in name for name in names for word in ("key", "token", "secret", "password", "credential"))


# --- Valid configurations ---------------------------------------------------------------------


def test_valid_mock_config():
    cfg = c.load_generation_config(mock_mapping())
    assert cfg.provider_kind is ProviderKind.OFFLINE_MOCK and cfg.mode is GenerationMode.VERIFY
    assert cfg.output_dir == Path("runs/m2-mock") and cfg.limits == c.DEFAULT_LIMITS
    assert json.loads(json.dumps(to_jsonable(cfg)))["limits"]["provider_calls"] == 1


def test_valid_replay_config_with_lowered_limits():
    cfg = c.load_generation_config(replay_mapping(mode="generate_only",
                                                  limits={"max_response_bytes": 4096, "max_candidate_bytes": 2048}))
    assert cfg.provider_kind is ProviderKind.OFFLINE_REPLAY and cfg.replay_source == Path("records/r1.json")
    assert cfg.limits.max_response_bytes == 4096 and cfg.limits.max_task_bytes == 65536


def test_environment_is_never_consulted(monkeypatch):
    sentinel = "SENTINEL-not-a-real-key"
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "VERILOG_COPILOT_PROVIDER", "VERILOG_COPILOT_MODE"):
        monkeypatch.setenv(name, sentinel if "KEY" in name else "live")
    with_env = c.load_generation_config(mock_mapping())
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert with_env == c.load_generation_config(mock_mapping())
    assert with_env.provider == "mock" and sentinel not in json.dumps(to_jsonable(with_env))


# --- Rejections ----------------------------------------------------------------------------------


@pytest.mark.parametrize("mapping,needle", [
    (mock_mapping(api_key="sk-x"), "unknown config key(s): api_key"),
    (mock_mapping(provider="live"), "not allowed in M2"),
    (mock_mapping(provider="anthropic"), "not allowed in M2"),
    (mock_mapping(settings={"temperature": 0.2}), "unsupported settings for mock: temperature"),
    (mock_mapping(settings={"seed": 1}), "never silently dropped"),
    (mock_mapping(mock_case_id=...), "requires a safe mock_case_id"),
    (mock_mapping(mock_case_id="../escape"), "requires a safe mock_case_id"),
    (mock_mapping(replay_source="r.json"), "does not take replay_source"),
    (replay_mapping(replay_source=...), "requires replay_source"),
    (replay_mapping(mock_case_id="x"), "does not take mock_case_id"),
    (mock_mapping(model_label="bad\nlabel"), "model_label"),
    (mock_mapping(model_label=""), "model_label"),
    (mock_mapping(task_id="../adder4"), "task_id"),
    (mock_mapping(output_dir=""), "output_dir"),
    (mock_mapping(limits={"max_response_bytes": 2 * 1024 * 1024}), "max_response_bytes must be an integer in"),
    (mock_mapping(limits={"max_prompt_bytes": 0}), "max_prompt_bytes"),
    (mock_mapping(limits={"max_task_bytes": True}), "max_task_bytes"),
    (mock_mapping(limits={"provider_calls": 2}), "provider_calls is fixed at 1"),
    (mock_mapping(limits={"transport_retries": 1}), "transport_retries is fixed at 0"),
    (mock_mapping(limits={"repair_attempts": 3}), "repair_attempts is fixed at 0"),
    (mock_mapping(limits={"samples": 5}), "samples is fixed at 1"),
    (mock_mapping(limits={"max_diagnostics": 100}), "max_diagnostics is fixed"),
    (mock_mapping(limits={"max_response_bytes": 1000, "max_candidate_bytes": 2000}), "cannot exceed limits.max_response"),
    (mock_mapping(limits={"retries": 1}), "unknown limits key(s): retries"),
    (mock_mapping(simulation={"compile_timeout_s": 0}), "compile_timeout_s"),
    (mock_mapping(simulation={"simulation_timeout_s": 7200}), "simulation_timeout_s"),
    (mock_mapping(simulation={"max_log_bytes": 10}), "max_log_bytes"),
    (mock_mapping(simulation={"max_candidate_bytes": 1000}), "cannot exceed simulation.max_candidate_bytes"),
    (mock_mapping(simulation={"unsafe": True}), "unknown simulation key(s): unsafe"),
])
def test_invalid_configs_are_rejected(mapping, needle):
    problems = problems_for(mapping)
    assert any(needle in p for p in problems), problems


@pytest.mark.parametrize("mapping,needle", [
    (mock_mapping(mode="interactive"), "mode must be one of"),
    (mock_mapping(output_dir=Path("x")), "output_dir must be a string path"),
    (mock_mapping(settings=["temperature"]), "settings must be a mapping"),
    ({"provider": "mock"}, "missing required key: task_id"),
    ([("provider", "mock")], "config must be a mapping"),
])
def test_malformed_input_is_rejected(mapping, needle):
    assert any(needle in p for p in problems_for(mapping))


def test_all_problems_are_reported_together():
    problems = problems_for(mock_mapping(provider="live", model_label="", limits={"provider_calls": 2}))
    assert len(problems) >= 3


def test_dataclass_config_is_validated_too():
    cfg = c.GenerationConfig(task_id="adder4", provider="mock", model_label="m", mode=GenerationMode.VERIFY,
                             output_dir=Path("runs/x"), mock_case_id="case",
                             limits=c.GenerationLimits(repair_attempts=1))
    with pytest.raises(c.ConfigError, match="repair_attempts is fixed at 0"):
        c.validate_generation_config(cfg)


# --- Review M2A-R1-I1 / N1 regressions ---------------------------------------------------------

MALFORMED_VALUES = [[], {}, None, 1.5, True, -1, "", "x" * 300, ("a",), {"nested": []}]
TOP_LEVEL_KEYS = ["task_id", "provider", "model_label", "mode", "output_dir", "mock_case_id", "replay_source",
                  "settings", "limits", "simulation"]


@pytest.mark.parametrize("bad", [[], {}], ids=["list", "dict"])
def test_unhashable_provider_is_a_config_error(bad):
    """M2A-R1-I1 reproduction: these raised TypeError before the fix."""
    assert any("provider" in p for p in problems_for(mock_mapping(provider=bad)))


@pytest.mark.parametrize("key", TOP_LEVEL_KEYS)
def test_malformed_top_level_values_raise_only_config_error(key):
    """Every malformed JSON-like value is either valid or a ConfigError; never
    TypeError/AttributeError leaking out of validation."""
    for value in MALFORMED_VALUES:
        try:
            c.load_generation_config(mock_mapping(**{key: value}))
        except c.ConfigError:
            pass


@pytest.mark.parametrize("section,keys", [
    ("limits", [f.name for f in dataclasses.fields(c.GenerationLimits)]),
    ("simulation", [f.name for f in dataclasses.fields(SimulationLimits)]),
])
def test_malformed_nested_values_raise_only_config_error(section, keys):
    for key in keys:
        for value in MALFORMED_VALUES:
            try:
                c.load_generation_config(mock_mapping(**{section: {key: value}}))
            except c.ConfigError:
                pass


def test_non_string_setting_names_are_a_config_error():
    assert any("string names" in p for p in problems_for(mock_mapping(settings={1: "x", "a": 2})))


@pytest.mark.parametrize("value", [20.0, True, "20", None], ids=repr)
def test_max_diagnostics_must_be_the_integer_20(value):
    """M2A-R1-N1 reproduction: 20.0 was accepted before the fix."""
    assert any("max_diagnostics" in p for p in problems_for(mock_mapping(limits={"max_diagnostics": value})))


@pytest.mark.parametrize("name", list(c.FIXED_RUN_POLICY))
def test_fixed_policy_counts_reject_float_and_bool(name):
    required = c.FIXED_RUN_POLICY[name]
    for value in (float(required), bool(required) if required in (0, 1) else None):
        if value is not None:
            assert any(name in p for p in problems_for(mock_mapping(limits={name: value})))


def test_valid_configs_still_load_after_fixes():
    assert c.load_generation_config(mock_mapping()).provider == "mock"
    assert c.load_generation_config(replay_mapping()).provider == "replay"
    assert c.load_generation_config(mock_mapping(limits={"max_diagnostics": 20})).limits.max_diagnostics == 20
