"""Demo v1 slice V1-C2: version "2" custom specifications through the live service,
the manifest ``task_source``, the inspector's §5.4/§6 rules, History's validated
label, the job spec file and the maximum-size fixtures (contract
``docs/contracts/demo_v1/README.md`` §5.4, §6, §9; review V1-C1 R1 §6).

Evidence types: FAKE PROVIDER (``test_live_service.FakeProvider``) through the real
service, writer and inspector; FAKE CHILD COMMANDS for the job manager. The autouse
guard from ``test_live_service`` blocks the network, the name lookup, the Icarus entry
points (``find_tools``, ``simulation.verify``) and any ``iverilog``/``vvp`` process, and
removes the Anthropic variables, so no test can make a paid call or run Icarus. It only
records the names of other started processes: Docker is excluded by the service tests'
assertions on that record, not blocked by the guard (review V1-C2 R1, N1). Tampering is
applied to stored runs afterwards, with hashes rewritten so only cross-bindings can
catch it.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import time
import urllib.parse
from pathlib import Path

import pytest

import live_examples as ex
from verilog_copilot import cli
from verilog_copilot import custom_spec as CS
from verilog_copilot import live_inspection as LI
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot import rtl
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.live_inspection import inspect_live_run, manifest_custom_spec_v2
from verilog_copilot.live_ledger import EntryStatus, SpendLedger
from verilog_copilot.live_service import resolve_custom_spec, run_live_demo
from verilog_copilot.prompts import render_custom_prompt, render_custom_v2_prompt
from verilog_copilot.repair_storage import MAX_INSPECT_JSON_BYTES, load_record, parse_strict_json

from test_live_service import COUNTER, TWO_FENCES, FakeProvider, config, guard, pre_send_error  # noqa: F401
from test_live_inspection import edit_json, has, rewrite

REPO = Path(__file__).resolve().parents[2]
V2 = REPO / "docs/contracts/demo_v1"
R = dataclasses.replace
MS_SPEC = CS.from_record_json((V2 / "custom_spec_v2.model_selected.json").read_bytes())
DECL_SPEC = CS.from_record_json((V2 / "custom_spec_v2.declared.json").read_bytes())
TRAFFIC = """```verilog
module traffic_light_controller (
    input clk,
    input rst,
    output reg [1:0] ns_light,
    output reg [1:0] ew_light
);
    reg [3:0] count;
    always @(posedge clk) begin
        if (rst) begin
            count <= 4'd0;
            ns_light <= 2'd0;
            ew_light <= 2'd2;
        end else begin
            count <= count + 4'd1;
        end
    end
endmodule
```
"""
TRAFFIC_PORTS = ("model-selected interface (observe-1): 4 ports: input clk, input rst, output [1:0] ns_light, "
                 "output [1:0] ew_light; not compared with any declaration")


def run_v2(tmp_path, provider, spec=MS_SPEC, **cfg):
    return run_live_demo(config(tmp_path, task_id=spec.task_id(), **cfg), session_id="rehearsal-1",
                         provider=provider, ledger_dir=tmp_path / "ledger", custom_spec=spec)


def attempt_file(outcome, name):
    return f"{L.live_attempt_dir(outcome.result.task_id, outcome.result.sample_id, 0)}/{name}"


def stage(result, which):
    [record] = [s for s in result.attempts[0].stages if s.stage is which]
    return record


def problems_of(root):
    inspection = inspect_live_run(root)
    assert not inspection.complete and inspection.result is None
    return inspection.problems


def complete(root):
    inspection = inspect_live_run(root)
    assert inspection.complete, inspection.problems
    return inspection


# --- the service (contract §4-§6; review §6 item 1) --------------------------------------------------


def test_a_model_selected_run_makes_one_count_one_inference_and_stores_the_record(tmp_path, guard):
    p = FakeProvider(text=TRAFFIC)
    outcome = run_v2(tmp_path, p)
    result, root, task = outcome.result, outcome.run_root, MS_SPEC.to_task_spec()
    assert L.check_live_result(result) == []
    assert (result.task_id, result.final_verdict, result.final_category, result.stop_reason) == (
        "custom-3183b7fc04e14a65", m.Verdict.UNKNOWN, "generation_only", L.LiveStopReason.GENERATED_NOT_VERIFIED)
    assert [c.operation for c in p.calls] == ["count_tokens", "generate"]
    assert (result.inference_calls, result.token_count_calls, result.repairs_invoked) == (1, 1, 0)
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["task_source"] == {"kind": "custom", "custom_spec_version": "2",
                                       "spec_sha256": MS_SPEC.spec_sha256(), "record": MS_SPEC.to_record()}
    assert manifest["task_source"]["record"] == json.loads((V2 / "custom_spec_v2.model_selected.json").read_bytes())
    assert manifest["prompt"]["version"] == "rtl-custom-v2"
    assert manifest["execution"] == {"hdl_tools": "never launched (generate_only)"}
    stored, problems = load_record(m.TaskSpec, parse_strict_json((root / "public_task.json").read_bytes()))
    assert problems == [] and stored == task and stored.ports == () and stored.revision == "u2"
    request = json.loads((root / attempt_file(outcome, "request.json")).read_text())
    assert (request["prompt_version"], request["prompt_text"]) == ("rtl-custom-v2", render_custom_v2_prompt(task))
    # The observer's diagnostic, listing every port, is the stored interface stage message (§5.4).
    assert stage(result, m.GenerationStage.INTERFACE).message == TRAFFIC_PORTS
    candidate = json.loads((root / attempt_file(outcome, "candidate.json")).read_text())
    assert (candidate["interface"], candidate["admission"], candidate["origin"]) == ("ok", "ok", "model_generated")
    assert not {"iverilog", "vvp", "docker"} & set(guard) and outcome.ledger_entry.status is EntryStatus.SETTLED
    complete(root)


def test_a_declared_v2_run_uses_the_v2_prompt_version_and_the_declared_comparison(tmp_path):
    outcome = run_v2(tmp_path, FakeProvider(text=COUNTER), spec=DECL_SPEC)
    task = DECL_SPEC.to_task_spec()
    request = json.loads((outcome.run_root / attempt_file(outcome, "request.json")).read_text())
    assert (request["prompt_version"], request["prompt_text"]) == ("rtl-custom-v2", render_custom_v2_prompt(task))
    # The declared v2 prompt text is the v1 text (V1A-P12); only the version differs.
    assert request["prompt_text"] == render_custom_prompt(R(task, revision="u1"))
    assert outcome.result.final_category == "generation_only"
    complete(outcome.run_root)
    other = run_v2(tmp_path / "b", FakeProvider(text=TRAFFIC), spec=DECL_SPEC)
    assert other.result.final_category == "interface_mismatch"  # compared, never observed
    complete(other.run_root)


UNSUPPORTED_TL = TRAFFIC.replace("    output reg [1:0] ew_light", "    inout [1:0] ew_light")
WRONG_NAME_TL = TRAFFIC.replace("module traffic_light_controller", "module lights")
CLAIMS_PASS = TRAFFIC.replace("```verilog", "Verified: PASS (all 256 checks). Run it in simulation.\n```verilog")


@pytest.mark.parametrize("provider_kw, verdict, category, stop", [
    ({"text": TRAFFIC}, m.Verdict.UNKNOWN, "generation_only", L.LiveStopReason.GENERATED_NOT_VERIFIED),
    ({"text": CLAIMS_PASS}, m.Verdict.UNKNOWN, "generation_only", L.LiveStopReason.GENERATED_NOT_VERIFIED),
    ({"text": UNSUPPORTED_TL}, m.Verdict.UNKNOWN, "unsupported_interface", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"text": WRONG_NAME_TL}, m.Verdict.FAIL, "interface_mismatch", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"text": TWO_FENCES}, m.Verdict.FAIL, "extraction_error", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"text": TRAFFIC.replace("    always", '    initial $display("hi");\n    always')}, m.Verdict.FAIL,
     "candidate_policy_violation", L.LiveStopReason.NON_REPAIRABLE_OUTCOME),
    ({"response": pre_send_error}, m.Verdict.UNKNOWN, "provider_error", L.LiveStopReason.PROVIDER_FAILURE),
    ({"counted": None}, m.Verdict.UNKNOWN, None, L.LiveStopReason.TOKEN_COUNT_FAILED),
    ({"counted": 20_000}, m.Verdict.UNKNOWN, None, L.LiveStopReason.PROMPT_BUDGET_EXCEEDED),
])
def test_model_selected_outcomes_stay_generate_only_and_inspect_complete(tmp_path, guard, provider_kw, verdict,
                                                                        category, stop):
    outcome = run_v2(tmp_path, FakeProvider(**provider_kw))
    result = outcome.result
    assert (result.final_verdict, result.final_category, result.stop_reason) == (verdict, category, stop)
    assert len(result.attempts) == 1 and result.attempts[0].isolated is None and result.inference_calls <= 1
    assert result.final_verdict is not m.Verdict.PASS and not {"iverilog", "vvp", "docker"} & set(guard)
    complete(outcome.run_root)


def test_an_unsupported_reading_stores_the_observer_message_as_the_stop_message(tmp_path):
    result = run_v2(tmp_path, FakeProvider(text=UNSUPPORTED_TL)).result
    expected = rtl.observe_interface(rtl.extracted_bytes(
        _response(UNSUPPORTED_TL), rtl.extract_rtl(_response(UNSUPPORTED_TL), max_response_bytes=10**6,
                                                   max_candidate_bytes=10**6)), "traffic_light_controller")
    assert expected.status is m.InterfaceStatus.UNSUPPORTED
    assert stage(result, m.GenerationStage.INTERFACE).message == " | ".join(expected.diagnostics)


def _response(text):
    raw = text.encode()
    return m.GenerationResponse(
        response_id="rsp-x", request_id="req-x", adapter_id="a", adapter_version="1", provider_kind=m.ProviderKind.LIVE,
        model_label=L.LIVE_MODEL, status=m.ResponseStatus.OK, finish_reason=m.FinishReason.STOP, raw_text=text,
        raw_sha256=m.sha256_bytes(raw), raw_bytes=len(raw), error=None, latency_s=1.0, provider_request_id=None,
        usage=None, source=None, created_at=ex.T0)


def test_the_manifest_with_its_record_is_written_before_any_provider_call(tmp_path):
    def interrupt():
        raise KeyboardInterrupt
    p = FakeProvider(text=TRAFFIC, on_count=interrupt)
    with pytest.raises(KeyboardInterrupt):
        run_v2(tmp_path, p)
    root = tmp_path / "run"
    assert p.calls == [] and not (root / "result.json").exists()
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["task_source"]["record"]["label"] == "Traffic light controller"
    assert manifest_custom_spec_v2(root) == MS_SPEC  # History can name the incomplete run (§9)
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        [entry] = held.entries()
    assert entry.status is EntryStatus.RESERVED


def test_a_forged_object_is_rebuilt_and_only_the_rebuilt_spec_is_used(tmp_path):
    """A ``CustomSpecV2`` built directly can disagree with its own record: a
    model-selected one carrying ports drops them in ``to_record``. The service uses
    only the rebuilt spec, so the stored task, record and prompt have no ports."""
    forged = R(MS_SPEC, ports=(m.PortSpec("x", m.PortDirection.INPUT, False, None, None),))
    seen = []

    def capture(request):
        seen.append(request.task)
        return pre_send_error(request)
    outcome = run_v2(tmp_path, FakeProvider(response=capture), spec=forged)
    assert seen == [MS_SPEC.to_task_spec()] and seen[0].ports == ()
    manifest = json.loads((outcome.run_root / "manifest.json").read_text())
    assert manifest["task_source"]["record"] == MS_SPEC.to_record()
    complete(outcome.run_root)


@pytest.mark.parametrize("spec, cfg, needle", [
    (R(DECL_SPEC, ports=("not a port",)), {}, "its ports are not port records"),
    (R(MS_SPEC, label="key sk-ant-" + "A" * 20), None, "custom specification is invalid"),
    (R(MS_SPEC, label=""), None, "custom specification is invalid"),
    (R(MS_SPEC, top_module="lights"), None, "custom specification is invalid"),  # derived name not derive-1's
    (R(MS_SPEC, clock="clk"), None, "custom specification is invalid"),  # a clock needs declared ports
    (R(MS_SPEC, interface="declared"), None, "custom specification is invalid"),
    (MS_SPEC, {"task_id": DECL_SPEC.task_id()}, "name different tasks"),
    (MS_SPEC, {"task_id": "adder4"}, "only for custom task ids"),
    (MS_SPEC, {"mode": L.LiveMode.VERIFY_ISOLATED, "execution_profile_id": "p1"}, "only in generate_only"),
])
def test_v2_pairing_refusals_happen_before_anything_is_reserved(tmp_path, spec, cfg, needle):
    p = FakeProvider(text=TRAFFIC)
    task_id = MS_SPEC.task_id() if cfg is None else DECL_SPEC.task_id()
    cfg = config(tmp_path, **{"task_id": task_id, **(cfg or {})})
    with pytest.raises(L.LiveConfigError) as info:
        run_live_demo(cfg, session_id="s", provider=p, ledger_dir=tmp_path / "ledger", custom_spec=spec)
    assert any(needle in problem for problem in info.value.problems), info.value.problems
    assert "sk-ant-" not in str(info.value)
    assert p.calls == [] and not (tmp_path / "run").exists() and not (tmp_path / "ledger").exists()


def test_resolve_returns_the_rebuilt_v2_spec():
    cfg = L.LiveRunConfig(MS_SPEC.task_id(), L.LiveMode.GENERATE_ONLY, Path("runs/x"))
    spec, problems = resolve_custom_spec(cfg, MS_SPEC)
    assert problems == [] and spec == MS_SPEC and spec is not MS_SPEC


# --- offline isolation and authority (review §6 item 6) ------------------------------------------------


def test_registry_and_offline_paths_refuse_v2_custom_ids(tmp_path, capsys):
    from verilog_copilot.benchmarks import local_fixtures
    for spec in (MS_SPEC, DECL_SPEC):
        with pytest.raises(KeyError):
            local_tasks.get_task_spec(spec.task_id())
        with pytest.raises(KeyError):
            local_fixtures.get_bundle(spec.task_id())  # no trusted checker exists for a custom id
        with pytest.raises(RuntimeError, match="reserved prefix"):
            local_tasks.check_registry_task_id(spec.task_id())
    task_id = MS_SPEC.task_id()
    for argv in (["generate", "--task", task_id, "--provider", "mock", "--case", "correct", "--output",
                  str(tmp_path / "g")],
                 ["repair", "--task", task_id, "--sequence", "x", "--output", str(tmp_path / "r")]):
        with pytest.raises(SystemExit) as stop:
            cli.main(argv)
        assert stop.value.code == cli.EXIT_USAGE
    assert "invalid choice" in capsys.readouterr().err
    assert not (tmp_path / "g").exists() and not (tmp_path / "r").exists()


def test_live_verify_refuses_a_v2_id_before_measuring_anything(tmp_path, monkeypatch, capsys):
    measured = []
    monkeypatch.setattr(cli, "_host_verifier", lambda task_id: measured.append(task_id))
    monkeypatch.setattr(cli, "_live_provider", lambda limits: measured.append("provider"))
    path = tmp_path / "verify.json"
    path.write_text(json.dumps({"task_id": MS_SPEC.task_id(), "mode": "verify_isolated",
                                "output_dir": str(tmp_path / "run"), "execution_profile_id": "p1"}))
    code = cli.main(["live-verify", "--config", str(path), "--session", "s", "--ledger-dir", str(tmp_path / "ledger"),
                     "--allow-paid-call"])
    assert code == cli.EXIT_USAGE and measured == []
    assert "only in generate_only" in capsys.readouterr().err
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "run").exists()


def test_a_description_copying_adder4_gets_the_custom_prompt_without_trusted_text(tmp_path):
    adder = local_tasks.get_task_spec("adder4")
    spec = CS.from_describe_form({"label": "4-bit adder", "description": adder.description})
    seen = []

    def capture(request):
        seen.append(request)
        return pre_send_error(request)
    run_v2(tmp_path, FakeProvider(response=capture), spec=spec)
    [request] = seen
    assert request.prompt_version == "rtl-custom-v2" and request.task.task_id != "adder4"
    assert request.prompt_text == render_custom_v2_prompt(spec.to_task_spec())
    trusted = (REPO / "tests/fixtures/adder4/tb_adder4.v").read_text().splitlines()
    assert not [line for line in trusted if len(line.strip()) > 8 and line.strip() in request.prompt_text]


# --- the inspector: §6.2 reader table and §6.3 bindings (review §6 items 2-3) -------------------------


@pytest.fixture
def ms_run(tmp_path):
    return run_v2(tmp_path, FakeProvider(text=TRAFFIC))


UNSUPPORTED = "not a supported registry or custom (version 1 or 2) source"


@pytest.mark.parametrize("change", [
    lambda s: s.pop("record"),
    lambda s: s.update(extra=1),
    lambda s: s.update(custom_spec_version="1"),  # a version "1" source cannot carry a record
    lambda s: s.update(custom_spec_version="3"),
    lambda s: s.update(kind="registry"),
    lambda s: s.update(spec_sha256=s["spec_sha256"].upper()),
], ids=["no-record", "extra-key", "record-with-v1", "version-3", "kind-registry", "upper-hex"])
def test_unsupported_v2_sources_are_refused_without_fallback(ms_run, change):
    edit_json(ms_run.run_root, "manifest.json", lambda d: change(d["task_source"]))
    problems = problems_of(ms_run.run_root)
    assert has(problems, UNSUPPORTED) or has(problems, "not a supported registry or custom"), problems


@pytest.mark.parametrize("spec, text", [(MS_SPEC, TRAFFIC), (DECL_SPEC, COUNTER)], ids=["model-selected", "declared"])
def test_a_v2_run_cannot_be_downgraded_to_a_version_1_source(tmp_path, spec, text):
    """No fallback (§6.2): a valid-looking three-key version "1" source with the same hash
    and no record is still refused, by the version "1" rebuild of the u2 public task."""
    outcome = run_v2(tmp_path, FakeProvider(text=text), spec=spec)
    edit_json(outcome.run_root, "manifest.json", lambda d: d.update(task_source={
        "kind": "custom", "custom_spec_version": "1", "spec_sha256": spec.spec_sha256()}))
    problems = problems_of(outcome.run_root)
    assert has(problems, "public_task.json is not the task of a valid custom specification"), problems
    assert manifest_custom_spec_v2(outcome.run_root) is None


def test_a_v2_source_on_a_registry_or_another_custom_id_is_refused(tmp_path, ms_run):
    from test_live_service import run as run_registry
    registry = run_registry(tmp_path / "reg", FakeProvider())
    edit_json(registry.run_root, "manifest.json", lambda d: d.update(task_source=json.loads(
        (ms_run.run_root / "manifest.json").read_text())["task_source"]))
    assert has(problems_of(registry.run_root), "does not give the run's task id")
    edit_json(ms_run.run_root, "manifest.json", lambda d: d["task_source"].update(
        spec_sha256=DECL_SPEC.spec_sha256(), record=DECL_SPEC.to_record()))
    assert has(problems_of(ms_run.run_root), "does not give the run's task id")


MARK = "Zebra crossing name"


@pytest.mark.parametrize("change, needle", [
    (lambda r: r.update(label=MARK), "not the name derive-1 derives"),  # the derived name no longer follows
    (lambda r: r.update(top_module_origin="declared"), "does not have the manifest's spec_sha256"),
    (lambda r: r.update(top_module="lights"), "not a valid specification"),  # derive-1 recomputed
    (lambda r: r.update(label=MARK + "‮"), "not a valid specification"),
    (lambda r: r.update(label="sk-ant-" + "A" * 24), "not a valid specification"),
    (lambda r: r.update(clock="clk"), "not a valid specification"),
    (lambda r: r.update(ports=[]), "not a valid specification"),
    (lambda r: r.pop("label"), "not a valid specification"),
], ids=["label", "origin", "derived-name", "bidi", "credential", "clock-without-ports", "empty-ports", "no-label"])
def test_a_tampered_record_is_refused_and_never_echoed(ms_run, change, needle):
    edit_json(ms_run.run_root, "manifest.json", lambda d: change(d["task_source"]["record"]))
    problems = problems_of(ms_run.run_root)
    assert has(problems, needle), problems
    assert not has(problems, MARK) and not has(problems, "sk-ant-") and not has(problems, "Traffic light")
    assert all(len(p) < 400 for p in problems)


def test_a_declared_records_label_edit_fails_on_its_hash(tmp_path):
    outcome = run_v2(tmp_path, FakeProvider(text=COUNTER), spec=DECL_SPEC)
    edit_json(outcome.run_root, "manifest.json", lambda d: d["task_source"]["record"].update(label=MARK))
    problems = problems_of(outcome.run_root)
    assert problems == ("the manifest's version 2 record does not have the manifest's spec_sha256",)
    assert manifest_custom_spec_v2(outcome.run_root) is None


def test_a_relabelled_record_with_its_hash_recomputed_fails_on_the_task_id(ms_run):
    def relabel(d):
        record = {**d["task_source"]["record"], "label": MARK}
        d["task_source"].update(record=record, spec_sha256=m.sha256_bytes(m.canonical_json_bytes(record)))
    edit_json(ms_run.run_root, "manifest.json", relabel)
    assert has(problems_of(ms_run.run_root), "does not give the run's task id")
    assert manifest_custom_spec_v2(ms_run.run_root) is None


def test_the_public_task_and_prompt_are_bound_to_the_record(tmp_path, ms_run):
    edit_json(ms_run.run_root, "public_task.json", lambda d: d.update(description="A different circuit."))
    assert has(problems_of(ms_run.run_root), "public_task.json is not the task derived from the manifest's version 2")
    other = run_v2(tmp_path / "b", FakeProvider(text=TRAFFIC))
    request = attempt_file(other, "request.json")
    edit_json(other.run_root, request, lambda d: d.update(prompt_text=d["prompt_text"] + "Use 3 ports.\n"))
    assert has(problems_of(other.run_root), "not the rtl-custom-v2 prompt of the manifest's record")
    edit_json(other.run_root, request, lambda d: d.update(prompt_version="rtl-custom-v1"))
    assert has(problems_of(other.run_root), "must use prompt version rtl-custom-v2")


def test_the_custom_generate_only_rules_and_layout_apply_to_v2(ms_run):
    custom = ms_run.result
    forged = R(custom, mode=L.LiveMode.VERIFY_ISOLATED, final_verdict=m.Verdict.PASS,
               attempts=(custom.attempts[0], custom.attempts[0]))
    problems = LI._custom_v2_problems(MS_SPEC, forged, MS_SPEC.to_task_spec(), None)
    for needle in ("must be generate_only", "cannot record a pass", "exactly one attempt"):
        assert has(problems, needle), problems
    assert LI._custom_v2_problems(MS_SPEC, custom, MS_SPEC.to_task_spec(), None) == []
    base = L.live_attempt_dir(custom.task_id, custom.sample_id, 0)
    path = f"{base[:-3]}001/feedback.json"
    (ms_run.run_root / path).parent.mkdir(parents=True)
    (ms_run.run_root / path).write_bytes(b"{}\n")
    result = json.loads((ms_run.run_root / "result.json").read_text())
    result["artifacts"].append({"name": "extra", "path": path, "sha256": hashlib.sha256(b"{}\n").hexdigest()})
    (ms_run.run_root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    assert has(problems_of(ms_run.run_root), "a custom generate-only run cannot hold")


# --- §5.4: the stored interface stage message binds the observed ports (review M3-V1A-R1-N1) --------


def substitute(root: Path, outcome, old: str, new: str) -> None:
    """Replace ``old`` with ``new`` in the stored model text and update every record that
    binds the candidate (response bytes and hash, candidate.v, candidate.json, the
    result's candidate hash and extraction span, inventory hashes), so that only the
    interface stage message can still disagree."""
    resp_path, cand_path = attempt_file(outcome, "response.json"), attempt_file(outcome, "candidate.json")
    response = json.loads((root / resp_path).read_text())
    text = response["raw_text"].replace(old, new, 1)
    assert text != response["raw_text"]
    raw = text.encode()
    response.update(raw_text=text, raw_sha256=hashlib.sha256(raw).hexdigest(), raw_bytes=len(raw))
    rewrite(root, resp_path, (json.dumps(response, indent=2) + "\n").encode())
    loaded, problems = load_record(m.GenerationResponse, response)
    assert problems == []
    limits = outcome.result.limits
    extraction = rtl.extract_rtl(loaded, max_response_bytes=limits.max_response_bytes,
                                 max_candidate_bytes=limits.max_candidate_bytes)
    data = rtl.extracted_bytes(loaded, extraction)
    candidate = json.loads((root / cand_path).read_text())
    rewrite(root, candidate["candidate_ref"], data)
    candidate.update(candidate_sha256=extraction.candidate_sha256, candidate_size=extraction.candidate_size)
    rewrite(root, cand_path, (json.dumps(candidate, indent=2) + "\n").encode())
    result = json.loads((root / "result.json").read_text())
    attempt = result["attempts"][0]
    attempt["candidate_sha256"] = extraction.candidate_sha256
    for record in attempt["stages"]:
        if record["stage"] == "extraction":
            record["message"] = (f"{extraction.method.value} {extraction.extractor_version} "
                                 f"bytes [{extraction.span_start}, {extraction.span_end})")
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")


STAGE_MESSAGE = "the stored interface stage message is not the reading the candidate bytes give"
SUBSTITUTIONS = {  # each keeps the observer's ok status; only the observed port list changes
    "name": ("output reg [1:0] ew_light", "output reg [1:0] ew_lamps"),
    "direction": ("    input rst,", "    output rst,"),
    "range": ("output reg [1:0] ns_light", "output reg [2:0] ns_light"),
    "signedness": ("output reg [1:0] ew_light", "output reg signed [1:0] ew_light"),
}


@pytest.mark.parametrize("kind", SUBSTITUTIONS)
def test_a_consistent_port_substitution_with_an_unchanged_ok_status_is_caught(ms_run, kind):
    old, new = SUBSTITUTIONS[kind]
    substitute(ms_run.run_root, ms_run, old, new)
    candidate = (ms_run.run_root / json.loads((ms_run.run_root / attempt_file(ms_run, "candidate.json")).read_text())[
        "candidate_ref"]).read_bytes()
    reading = rtl.observe_interface(candidate, "traffic_light_controller")
    assert reading.status is m.InterfaceStatus.OK and " | ".join(reading.diagnostics) != TRAFFIC_PORTS
    assert problems_of(ms_run.run_root) == (f"attempt 0: {STAGE_MESSAGE}",)


@pytest.mark.parametrize("kind", SUBSTITUTIONS)
def test_mutation_control_without_the_message_rule_the_substitution_would_pass(ms_run, kind, monkeypatch):
    """Control: with only the §5.4 message comparison disabled, the same substitution
    inspects complete. So that comparison is what catches it, not some other binding."""
    old, new = SUBSTITUTIONS[kind]
    substitute(ms_run.run_root, ms_run, old, new)
    monkeypatch.setattr(LI, "_interface_message_problems", lambda attempt, task, reading: [])
    complete(ms_run.run_root)


def test_editing_only_the_stored_stage_message_is_caught(ms_run):
    result = json.loads((ms_run.run_root / "result.json").read_text())
    for record in result["attempts"][0]["stages"]:
        if record["stage"] == "interface":
            record["message"] = record["message"].replace("ew_light", "ew_lamps")
    (ms_run.run_root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    assert problems_of(ms_run.run_root) == (f"attempt 0: {STAGE_MESSAGE}",)


def test_an_unchanged_substitution_round_trip_still_inspects_complete(ms_run):
    """The helper itself breaks nothing: substituting text that leaves the ports alone
    keeps the run complete."""
    substitute(ms_run.run_root, ms_run, "count + 4'd1", "count + 4'd2")
    complete(ms_run.run_root)


def test_the_message_rule_covers_declared_v2_readings_and_skips_other_tasks(tmp_path):
    outcome = run_v2(tmp_path, FakeProvider(text=TRAFFIC), spec=DECL_SPEC)  # declared: interface_mismatch
    result = json.loads((outcome.run_root / "result.json").read_text())
    for record in result["attempts"][0]["stages"]:
        if record["stage"] == "interface":
            record["message"] += " (edited)"
    (outcome.run_root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    assert problems_of(outcome.run_root) == (f"attempt 0: {STAGE_MESSAGE}",)
    # Registry and version "1" tasks are never revision u2: the rule does not reach them.
    attempt = outcome.result.attempts[0]
    reading = m.InterfaceCheck(m.InterfaceStatus.OK, "adder4", (), None, None, ("anything",))
    for task in (local_tasks.get_task_spec("adder4"), R(DECL_SPEC.to_task_spec(), revision="u1")):
        assert LI._interface_message_problems(attempt, task, reading) == []


# --- History's validated label (contract §9; review §6 item 5) ----------------------------------------


def test_the_label_reader_returns_the_bound_spec_of_complete_and_declared_runs(tmp_path, ms_run):
    assert manifest_custom_spec_v2(ms_run.run_root) == MS_SPEC
    declared = run_v2(tmp_path / "d", FakeProvider(text=COUNTER), spec=DECL_SPEC)
    assert manifest_custom_spec_v2(declared.run_root).label == "4-bit up counter"


def _oversize(root):
    data = (root / "manifest.json").read_bytes()
    (root / "manifest.json").write_bytes(data[:-2] + b" " * MAX_INSPECT_JSON_BYTES + b"}\n")


def _symlink(root):
    real = root.parent / "elsewhere.json"
    (root / "manifest.json").rename(real)
    (root / "manifest.json").symlink_to(real)


@pytest.mark.parametrize("damage", [
    lambda root: edit_json(root, "manifest.json", lambda d: d["task_source"]["record"].update(label=MARK)),
    lambda root: edit_json(root, "manifest.json", lambda d: d.update(task_id="custom-0000000000000000")),
    lambda root: edit_json(root, "manifest.json", lambda d: d.update(task_source={"kind": "registry"})),
    lambda root: edit_json(root, "manifest.json", lambda d: d.pop("live_schema_version")),
    lambda root: (root / "manifest.json").write_text("[1, 2]\n"),
    lambda root: (root / "manifest.json").write_text("{not json"),
    lambda root: (root / "manifest.json").unlink(),
    _oversize,
    _symlink,
], ids=["label", "task-id", "registry-source", "no-family", "non-dict", "malformed", "missing", "oversize",
        "symlink"])
def test_the_label_reader_returns_none_for_anything_unbound(ms_run, damage):
    damage(ms_run.run_root)
    assert manifest_custom_spec_v2(ms_run.run_root) is None


def test_the_label_reader_refuses_v1_registry_missing_and_symlinked_runs(tmp_path):
    from test_live_service import VECTOR_SPEC, run as run_registry, run_custom
    v1 = run_custom(tmp_path / "v1", FakeProvider(text=COUNTER))
    registry = run_registry(tmp_path / "reg", FakeProvider())
    assert manifest_custom_spec_v2(v1.run_root) is None and VECTOR_SPEC.task_id() == v1.result.task_id
    assert manifest_custom_spec_v2(registry.run_root) is None
    assert manifest_custom_spec_v2(tmp_path / "absent") is None
    (tmp_path / "link").symlink_to(v1.run_root)
    assert manifest_custom_spec_v2(tmp_path / "link") is None


# --- maximum-size fixtures (contract §2.6, §6.1; review §6 item 5) -------------------------------------


def _name(prefix: str, i: int) -> str:
    return (prefix + f"{i:02d}").ljust(64, "x")


def _port(name: str, direction: str = "output") -> dict:
    return {"name": name, "direction": direction, "signed": False, "msb": None, "lsb": None}


# Label: maximize the canonical escape 2x + 4y + 3z over escaped ASCII x, four-byte y and
# three-byte z with x + y + z <= 80 code points and x + 4y + 3z <= 256 bytes: 277 bytes at
# (21, 58, 1), found by exhaustive search. Under ensure_ascii each UTF-8 byte of a
# non-ASCII character costs at most 3 escaped bytes, so 256 bytes give at most 768.
LARGEST_LABEL = '"' * 21 + "\U0001F600" * 58 + "€"
ASCII_ESCAPED_MAX_LABEL = "\U0001F600" * 64
# The description bounds of custom_spec v1 (test_custom_spec.CANONICAL_MAX_DESCRIPTION).
CANONICAL_MAX_DESCRIPTION = '"' * 1333 + "\U0001F600" * 666 + "€"
ASCII_ESCAPED_MAX_DESCRIPTION = "é" * 2000


def largest_v2_record(description: str = CANONICAL_MAX_DESCRIPTION, label: str = LARGEST_LABEL) -> dict:
    """Every component at its maximum. A declared interface and a declared origin are
    the long forms (a derived name is at most 48 characters plus a suffix, and a
    model-selected record has no ports, clock or reset); the ports are v1's largest."""
    ports = [_port(_name("o", i)) for i in range(30)]
    ports += [_port(_name("clk", 0), "input"), _port(_name("rst", 0), "input")]
    return {"custom_spec_version": "2", "label": label, "description": description, "top_module": _name("top", 0),
            "top_module_origin": "declared", "interface": "declared", "ports": ports, "clock": _name("clk", 0),
            "reset": _name("rst", 0)}


def test_the_largest_v2_record_fits_the_file_cap():
    assert len(LARGEST_LABEL) == 80 and len(LARGEST_LABEL.encode()) == 256
    assert len(json.dumps(LARGEST_LABEL, ensure_ascii=False).encode()) == 277 + 2
    spec = CS.validate_v2(largest_v2_record())
    assert len(spec.canonical_bytes()) == 10245 <= CS.MAX_SPEC_FILE_BYTES
    assert CS.from_record_json(spec.canonical_bytes()) == spec
    pretty = json.dumps(largest_v2_record(ASCII_ESCAPED_MAX_DESCRIPTION, ASCII_ESCAPED_MAX_LABEL), indent=2,
                        ensure_ascii=True).encode()
    assert len(pretty) == 19043 <= CS.MAX_SPEC_FILE_BYTES
    assert CS.from_record_json(pretty).label == ASCII_ESCAPED_MAX_LABEL


# custom_spec v1 §8.2: a browser sends a textarea LF as %0D%0A (6 bytes for 1 canonical byte) and a
# four-byte character as 12. Maximize 6a + 12b with a + b <= 2000 characters and a + 4b <= 4000 bytes:
# 15,996 bytes at (1334, 666). The text must start and end with a non-space (canonical strip).
WORST_FORM_DESCRIPTION = "\U0001F600" + "".join("\r\n" * (3 if i < 4 else 2) + "\U0001F600" for i in range(665))


# V1-D2 (declared re-pin): the page posts mode=describe, two bytes longer than V1-C2's mode=custom (29,257)
BODY_BYTES = 29259  # 768 + 15,996 + 64 + 12,274 + 157 bytes of fixed fields and keys


def test_the_largest_describe_form_body_fits_the_jobs_limit():
    """The form fields of contract §2.6 at their encoded maximum, with this server's
    token (43 characters) and nonce (22) and the fixed mode and confirm fields. The
    page's own end-to-end check, through the server, is in test_demo_v1_pages.py (V1-D2)."""
    canonical = CS.canonicalize_description(WORST_FORM_DESCRIPTION)
    assert (len(canonical), len(canonical.encode())) == (2000, 3998)
    assert len(urllib.parse.quote_plus(WORST_FORM_DESCRIPTION)) == 15996
    from demo import app as A
    # The largest body with no strippable padding: whitespace around the label or description is
    # legal input of any length that canonicalization removes, so only the 32 KiB transport cap bounds
    # it (as for padded spec files, custom_spec v1 §2.5); such a padded form may be refused.
    # Ports: one minimal legal line, every other character a tab (3 bytes encoded); only "output" and
    # "a" stay unencoded, so 7 + 3 x 4,089 = 12,274 bytes. Clock and reset stay empty: a 64-character
    # control field would need its port in the same 4,096 characters, costing more than it adds.
    ports = "output\ta" + "\t" * (CS.MAX_PORT_TEXT_BYTES - 8)
    assert len(ports) == CS.MAX_PORT_TEXT_BYTES and len(urllib.parse.quote_plus(ports)) == 12274
    fields = {"label": ASCII_ESCAPED_MAX_LABEL, "description": WORST_FORM_DESCRIPTION,
              "top_module": "top".ljust(64, "x"), "ports": ports, "clock": "", "reset": ""}
    spec = CS.from_describe_form(fields)
    assert spec.label == ASCII_ESCAPED_MAX_LABEL and len(spec.ports) == 1 and not spec.model_selected
    body = urllib.parse.urlencode({"token": "t" * 43, "nonce": "n" * 22, "mode": "describe", "confirm": "yes",
                                   **fields})
    assert len(urllib.parse.quote_plus(ASCII_ESCAPED_MAX_LABEL)) == 768
    assert len(body) == BODY_BYTES <= A.MAX_JOBS_BODY_BYTES


def _module_text(top: str, ports: list[str]) -> str:
    return "```verilog\nmodule " + top + " (\n" + ",\n".join(f"    {p}" for p in ports) + "\n);\nendmodule\n```\n"


SOURCE_BYTES = 20163  # what task_source adds to the written manifest; contract §6.1 measured 19,999 on a smaller fixture


def test_the_largest_declared_run_stays_within_its_budgets_and_inspects_complete(tmp_path):
    # The writer's JSON is ASCII-escaped, so the largest manifest uses the ASCII-escape maxima.
    record = largest_v2_record(ASCII_ESCAPED_MAX_DESCRIPTION, ASCII_ESCAPED_MAX_LABEL)
    spec = CS.validate_v2(record)
    text = _module_text(record["top_module"], [f"{p['direction']} {p['name']}" for p in record["ports"]])
    outcome = run_v2(tmp_path, FakeProvider(text=text), spec=spec)
    assert outcome.result.final_category == "generation_only"
    root = outcome.run_root
    manifest = (root / "manifest.json").read_bytes()
    doc = json.loads(manifest)
    assert (json.dumps(doc, indent=2) + "\n").encode() == manifest  # the writer's encoding, reproduced
    doc.pop("task_source")
    added = len(manifest) - len((json.dumps(doc, indent=2) + "\n").encode())
    assert added == SOURCE_BYTES and len(manifest) < MAX_INSPECT_JSON_BYTES // 100
    used = sum((root / ref.path).stat().st_size for ref in outcome.result.artifacts)
    limits = outcome.result.limits
    assert used + (root / "result.json").stat().st_size <= limits.max_artifact_bytes - limits.terminal_reserve_bytes
    assert manifest_custom_spec_v2(root) == spec
    complete(root)


MESSAGE_CHARS = 2865


def test_the_largest_model_selected_reading_is_stored_in_full_and_inspects_complete(tmp_path):
    spec = CS.from_describe_form({"label": LARGEST_LABEL, "description": CANONICAL_MAX_DESCRIPTION,
                                  "top_module": _name("top", 0)})
    assert spec.model_selected and spec.top_module_origin == "declared"
    # The longest port form (output signed [63:0]) on every one of the 32 ports: the observer needs no input.
    ports = [f"output signed [63:0] {_name('o', i)}" for i in range(32)]
    outcome = run_v2(tmp_path, FakeProvider(text=_module_text(_name("top", 0), ports)), spec=spec)
    message = stage(outcome.result, m.GenerationStage.INTERFACE).message
    assert message.startswith("model-selected interface (observe-1): 32 ports: output signed [63:0] o00")
    assert all(port in message for port in ports) and len(message) == MESSAGE_CHARS
    assert outcome.result.final_category == "generation_only"
    complete(outcome.run_root)


# --- the job spec file (review §6 item 4) ------------------------------------------------------------


def test_the_job_manager_writes_a_v2_spec_file_for_the_unchanged_cli_command(tmp_path, monkeypatch):
    from demo import jobs as J
    from test_demo_app import FakePopen
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-SENTINEL-0123456789")
    popen = FakePopen()
    runs = tmp_path / "runs"
    runs.mkdir()
    manager = J.JobManager(runs, tmp_path / "work", repo_root=REPO, ledger_dir=tmp_path / "ledger",
                           live_session="demo-1", popen=popen, grace_s=0.5, sdk_available=lambda: True)
    try:
        manager.start_custom(MS_SPEC)
        end = time.monotonic() + 15
        while manager.snapshot()["state"] != "finished" and time.monotonic() < end:
            time.sleep(0.05)
        [(argv, _)] = popen.calls
        assert list(argv[1:4]) == ["-m", "verilog_copilot", "live-generate"] and "live-verify" not in argv
        spec_path = Path(argv[argv.index("--spec") + 1])
        assert spec_path.read_bytes() == MS_SPEC.canonical_bytes()
        assert CS.from_record_json(spec_path.read_bytes()) == MS_SPEC
        config = json.loads(Path(argv[argv.index("--config") + 1]).read_text())
        assert config["task_id"] == MS_SPEC.task_id() and config["mode"] == "generate_only"
        with pytest.raises(J.JobError):
            manager.start_custom(MS_SPEC.to_record())
    finally:
        manager.shutdown()


# --- the display gap left for V1-D -------------------------------------------------------------------


def test_the_result_view_names_a_complete_v2_run_since_v1_d1(tmp_path, ms_run):
    """Changed in V1-D1 (declared): this test pinned the V1-C2 display gap, where a
    complete v2 run showed nothing claimed. The view now reads it as a version "2"
    custom run named by its label; tests/unit/test_demo_v1_display.py covers the page."""
    from demo import views as V
    runs = tmp_path / "runs"
    runs.mkdir()
    os.rename(ms_run.run_root, runs / "live-20261205-120000-abcdef")
    view = V.load_view(runs, "live-20261205-120000-abcdef")
    assert view is not None and view.complete and view.problems == ()
    assert view.custom is not None and view.custom.version == "2" and view.custom.label == MS_SPEC.label
    assert view.custom.headline == V.CUSTOM_GENERATED and view.custom.interface == "model_selected"
