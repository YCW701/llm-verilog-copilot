"""Demo v1 slice V1-C1: custom specification version "2", ``derive-1``, the ``u2`` task
predicate, the ``rtl-custom-v2`` prompt and the ``observe-1`` interface reader
(contract ``docs/contracts/demo_v1/README.md`` §2-§5).

Pure records and rules only: no provider, network, ledger, HDL tool or paid call. The
service, storage, inspection and CLI wiring of version "2" is slice V1-C2
(``test_custom_v2_runs.py``); the last test here only pins that the service now rebuilds
a version "2" specification instead of refusing it (declared change, V1-C2 handoff R1).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import pytest

from verilog_copilot import custom_spec as CS
from verilog_copilot import live_models as L
from verilog_copilot import models as m
from verilog_copilot import prompts as P
from verilog_copilot import rtl

REPO = Path(__file__).resolve().parents[2]
V2 = REPO / "docs/contracts/demo_v1"
R = dataclasses.replace
IN, OUT = m.PortDirection.INPUT, m.PortDirection.OUTPUT
SECRET = "sk-ant-0123456789abcdef0123456789"

MS_BYTES = (V2 / "custom_spec_v2.model_selected.json").read_bytes()
DECL_BYTES = (V2 / "custom_spec_v2.declared.json").read_bytes()
MS_SHA = "3183b7fc04e14a6592ebbc523162c6110dea9f375b3be94afc1e4b388c9e0218"
DECL_SHA = "cddd5c6a46c37481d298e9334ef1cf6d926115f6321ff3f2909a458279264eef"
V1_VECTOR_SHA = "9c1fc4999e2bd1f60445488a484f4d875f5c82ff5b691e431ed3097c7590cb01"


def ms_spec() -> CS.CustomSpecV2:
    return CS.from_record_json(MS_BYTES)


def decl_spec() -> CS.CustomSpecV2:
    return CS.from_record_json(DECL_BYTES)


def ms_record(**changes) -> dict:
    return {**json.loads(MS_BYTES), **changes}


def decl_record(**changes) -> dict:
    return {**json.loads(DECL_BYTES), **changes}


def problems_of(record) -> list[CS.SpecProblem]:
    with pytest.raises(CS.CustomSpecError) as err:
        CS.validate_v2(record)
    return err.value.problems


def open_task(**changes) -> m.TaskSpec:
    return R(ms_spec().to_task_spec(), **changes)


# --- shared definitions -----------------------------------------------------------------------


@pytest.mark.parametrize("value, ok", [
    ("custom-0123456789abcdef", True), ("custom-3183b7fc04e14a65", True),
    ("custom-0123456789ABCDEF", False), ("custom-0123456789abcde", False), ("custom-0123456789abcdef0", False),
    ("xcustom-0123456789abcdef", False), ("custom-0123456789abcdeg", False), ("adder4", False), (None, False),
    ("custom-0123456789abcdef\n", False),
])
def test_one_custom_id_pattern_under_three_names(value, ok):
    assert m.is_custom_task_id(value) is ok
    assert L.is_custom_live_task_id(value) is ok
    assert CS.is_custom_task_id(value) is ok
    assert L.CUSTOM_TASK_ID_RE is m.CUSTOM_TASK_ID_RE


def test_the_keyword_set_is_shared_and_the_observer_limits_equal_the_declared_limits():
    assert CS.VERILOG_2005_KEYWORDS is m.VERILOG_2005_KEYWORDS and "design" in m.VERILOG_2005_KEYWORDS
    assert (rtl.OBSERVE_MAX_PORTS, rtl.OBSERVE_MAX_MSB, rtl.OBSERVE_MAX_NAME_CHARS) == (
        CS.MAX_PORTS, CS.MAX_MSB, CS.MAX_IDENTIFIER_CHARS)


# --- check_task_spec: the one narrow relaxation (§3.2) ------------------------------------------


def test_an_open_u2_custom_task_is_a_valid_public_task():
    task = open_task()
    assert task.ports == () and task.revision == "u2" and m.is_open_interface_task(task)
    assert m.check_task_spec(task) == []


@pytest.mark.parametrize("changes", [
    dict(task_id="adder4"),                                   # a registry id
    dict(task_id="custom-0123456789ABCDEF"),                  # uppercase hex
    dict(task_id="custom-0123456789abcde"),                   # 15 digits
    dict(task_id="custom-0123456789abcdef0"),                 # 17 digits
    dict(revision="u1"),                                      # version "1" always declares ports
    dict(revision="U2"),
    dict(clock="clk"),                                        # roles need declared ports (V1A-P3)
    dict(reset="rst"),
    dict(ports=[]),                                           # a list is not the empty tuple
], ids=["registry", "upper-hex", "15-hex", "17-hex", "u1", "U2", "clock", "reset", "list"])
def test_every_other_empty_port_task_keeps_todays_refusal(changes):
    task = open_task(**changes)
    assert not m.is_open_interface_task(task)
    assert "ports must be a non-empty tuple" in m.check_task_spec(task)


def test_a_declared_u2_task_is_checked_exactly_as_today():
    task = decl_spec().to_task_spec()
    assert task.revision == "u2" and m.check_task_spec(task) == []
    twice = R(task, ports=task.ports + task.ports[:1])
    assert "duplicate port names" in m.check_task_spec(twice)


def test_check_request_accepts_an_open_task():
    task = open_task()
    prompt = P.render_custom_v2_prompt(task)
    fields = dict(prompt_version=P.CUSTOM_V2_PROMPT_VERSION, prompt_text=prompt, model_label="claude-opus-5-5",
                  max_response_bytes=65536, settings=())
    request = m.GenerationRequest(
        request_id="req-1", run_id="run-1", sample_id="smp-1", trajectory_id="trj-1", attempt_index=0, task=task,
        task_sha256=m.task_content_sha256(task), prompt_sha256=m.sha256_text(prompt),
        fingerprint_version=m.FINGERPRINT_VERSION, fingerprint=m.request_fingerprint(task, **fields),
        created_at="2026-12-05T00:00:00+00:00", **fields)
    assert m.check_request(request) == []


# --- derive-1 (§2.3) ------------------------------------------------------------------------------

VECTORS = [
    ("Traffic light controller", (), "traffic_light_controller"),
    ("4-bit up counter", (), "m_4_bit_up_counter"),
    ("UART TX (9600 baud)", (), "uart_tx_9600_baud"),
    ("café latte", (), "caf_latte"),
    ("交通灯控制器", (), "circuit"),
    ("Module", (), "module_design"),
    ("Design", (), "design_design"),
    ("custom_fifo", (), "design_custom_fifo"),
    ("A deliberately long design name that runs past the forty-eight character cap", (),
     "a_deliberately_long_design_name_that_runs_past_t"),
    ("Enable", ("enable",), "enable_top"),
    ("Enable", ("enable", "enable_top"), "enable_top2"),
]


@pytest.mark.parametrize("label, ports, expected", VECTORS)
def test_the_contract_vectors(label, ports, expected):
    assert CS.derive_module_name(label, ports) == expected


@pytest.mark.parametrize("label", [
    "", "   ", "___", "9", "9lives", "custom", "custom_", "CUSTOM_x", "Custom fifo", "x" * 200, "a" * 47 + "_b",
    "always", "Signed", "input", "_leading", "trailing_", "a--b__c", "Ω", "aéb", "tri0", "pull1",
])
def test_every_derived_name_is_a_valid_v1_identifier(label):
    name = CS.derive_module_name(label)
    assert len(name) <= CS.MAX_DERIVED_BASE_CHARS + len("_design")
    assert not CS._top_module_problems(name), name
    assert name not in CS.VERILOG_2005_KEYWORDS and not name.startswith("custom_")


def test_thirty_two_colliding_ports_give_top32_within_54_characters():
    label = "x" * 60
    base = "x" * 48
    ports = [base] + [f"{base}_top"] + [f"{base}_top{n}" for n in range(2, 32)]
    assert len(ports) == 32
    name = CS.derive_module_name(label, ports)
    assert name == f"{base}_top32" and len(name) == 54 and name not in ports


# --- the label (§2.2) ------------------------------------------------------------------------------


@pytest.mark.parametrize("label, ok", [
    ("x", True), ("x" * 80, True), ("x" * 81, False),
    ("\U0001F600" * 64, True),                      # 64 code points, 256 bytes
    ("é" * 80, True),                               # 160 bytes
    ("\U0001F600" * 65, False),                     # 260 bytes
    ("", False), (" x", False), ("x ", False),
])
def test_label_lengths_and_canonical_form(label, ok):
    record = ms_record(label=label, top_module_origin="declared")  # the name stays as typed
    if ok:
        assert CS.validate_v2(record).label == label
    else:
        assert all(p.field == "label" and p.code == CS.INVALID for p in problems_of(record))


@pytest.mark.parametrize("char", ["\t", "\n", "\r", "\x00", "\x1f", "\x7f", "\x85", "\x9f", "\ud800",
                                  "؜", "‎", "‏", "‪", "‮", "⁦", "⁩"])
def test_control_bidi_and_surrogate_characters_clear_the_label(char):
    found = problems_of(ms_record(label=f"Traffic{char}light"))
    assert [(p.field, p.code) for p in found] == [("label", CS.UNSAFE_TEXT)]
    assert "Traffic" not in found[0].message


def test_a_credential_like_label_is_cleared_and_never_repeated():
    found = problems_of(ms_record(label=f"key {SECRET}"))
    assert [(p.field, p.code) for p in found] == [("label", CS.CREDENTIAL)] and SECRET not in found[0].message


def test_repeated_labels_are_allowed_and_the_label_is_hashed():
    a, b = ms_spec(), CS.validate_v2(ms_record(label="Another name", top_module="another_name"))
    assert a.spec_sha256() != b.spec_sha256() and a.task_id() != b.task_id()
    assert CS.validate_v2(ms_record()) == a


# --- the record and its hash (§2.1, §2.4, §2.5) ----------------------------------------------------


def test_the_example_files_are_canonical_and_hash_to_their_vectors():
    for data, sha, size in ((MS_BYTES, MS_SHA, 438), (DECL_BYTES, DECL_SHA, 609)):
        spec = CS.from_record_json(data)
        assert isinstance(spec, CS.CustomSpecV2) and not isinstance(spec, CS.CustomSpec)
        assert spec.canonical_bytes() == data and len(data) == size
        assert hashlib.sha256(data).hexdigest() == spec.spec_sha256() == sha
        assert spec.task_id() == "custom-" + sha[:16]
        assert CS.validate_v2(spec.to_record()) == spec


def test_the_model_selected_example_has_no_interface_and_a_derived_name():
    spec = ms_spec()
    assert (spec.interface, spec.ports, spec.clock, spec.reset) == ("model_selected", (), None, None)
    assert spec.top_module_origin == "derived" and spec.top_module == CS.derive_module_name(spec.label)
    assert spec.to_record()["ports"] is None


def test_the_v1_vector_and_v1_files_are_unchanged():
    v1 = CS.validate({k: v for k, v in decl_spec().to_record().items() if k in CS.RECORD_KEYS}
                     | {"custom_spec_version": "1"})
    assert isinstance(v1, CS.CustomSpec) and v1.spec_sha256() == V1_VECTOR_SHA
    assert isinstance(CS.from_record_json(v1.canonical_bytes()), CS.CustomSpec)


@pytest.mark.parametrize("record, field", [
    ({**json.loads(MS_BYTES), "extra": 1}, "record"),
    ({k: v for k, v in json.loads(MS_BYTES).items() if k != "label"}, "record"),
    (ms_record(custom_spec_version=2), "custom_spec_version"),
    (ms_record(top_module_origin="typed"), "top_module_origin"),
    (ms_record(interface="inferred"), "interface"),
    (ms_record(interface=None), "interface"),
    (ms_record(ports=[]), "ports"),
    (ms_record(clock="clk"), "clock"),
    (ms_record(reset="rst"), "reset"),
    (ms_record(top_module="something_else"), "top_module"),          # derived, but not derive-1's name
    (ms_record(top_module="custom_x", top_module_origin="declared"), "top_module"),
    (ms_record(top_module="module", top_module_origin="declared"), "top_module"),
    (decl_record(ports=None), "ports"),
    (decl_record(clock="q"), "clock"),                                 # not a 1-bit input
    (decl_record(reset="clk"), "reset"),
    (decl_record(ports=[p for p in json.loads(DECL_BYTES)["ports"] if p["direction"] == "input"],
                 clock=None, reset=None), "ports"),                    # no output
])
def test_record_rules(record, field):
    assert field in {p.field for p in problems_of(record)}


def test_a_declared_name_is_used_as_typed_and_a_derived_one_is_recomputed():
    declared = CS.validate_v2(ms_record(top_module="tlc", top_module_origin="declared"))
    assert declared.top_module == "tlc"
    record = decl_record()
    assert record["top_module_origin"] == "declared"
    derived = CS.validate_v2(decl_record(top_module=CS.derive_module_name(record["label"],
                                                                         [p["name"] for p in record["ports"]]),
                                         top_module_origin="derived"))
    assert derived.top_module_origin == "derived"


@pytest.mark.parametrize("data, needle", [
    (json.dumps({**json.loads(MS_BYTES), "custom_spec_version": "3"}).encode(), "exactly the keys"),
    (json.dumps({**json.loads(MS_BYTES), "custom_spec_version": "1"}).encode(), "exactly the keys"),
    (json.dumps({"custom_spec_version": "3", "description": "x", "top_module": "a", "ports": [], "clock": None,
                 "reset": None}).encode(), 'custom_spec_version must be "1"'),
])
def test_only_versions_1_and_2_are_read(data, needle):
    with pytest.raises(CS.CustomSpecError) as err:
        CS.from_record_json(data)
    assert needle in str(err.value)


# --- the Describe form adapter (§2.6) --------------------------------------------------------------


def test_name_and_description_alone_give_a_model_selected_spec_with_a_derived_name():
    record = json.loads(MS_BYTES)
    spec = CS.from_describe_form({"label": "  " + record["label"] + " ", "description": record["description"],
                                  "top_module": "", "ports": " \n", "clock": "", "reset": ""})
    assert spec == ms_spec() and spec.canonical_bytes() == MS_BYTES


def test_advanced_fields_give_a_declared_spec():
    record = json.loads(DECL_BYTES)
    ports = "\n".join(("input " + ("signed " if p["signed"] else "") + (f"[{p['msb']}:0] " if p["msb"] else "")
                       + p["name"]).replace("input ", p["direction"] + " ", 1) for p in record["ports"])
    spec = CS.from_describe_form({"label": record["label"], "description": record["description"],
                                  "top_module": record["top_module"], "ports": ports, "clock": record["clock"],
                                  "reset": record["reset"]})
    assert spec == decl_spec() and spec.canonical_bytes() == DECL_BYTES


def test_ports_without_a_module_name_derive_one_that_avoids_every_port():
    spec = CS.from_describe_form({"label": "Enable", "description": "Drive q from enable.",
                                  "ports": "input enable\noutput q"})
    assert (spec.top_module, spec.top_module_origin, spec.interface) == ("enable_top", "derived", "declared")


@pytest.mark.parametrize("role", ["clock", "reset"])
def test_a_clock_or_reset_without_ports_is_a_field_error(role):
    with pytest.raises(CS.CustomSpecError) as err:
        CS.from_describe_form({"label": "Counter", "description": "Counts.", role: "clk"})
    assert [(p.field, p.code) for p in err.value.problems] == [(role, CS.INVALID)]
    assert "needs declared ports" in err.value.problems[0].message


def test_an_invalid_typed_module_name_is_an_error_and_never_replaced():
    with pytest.raises(CS.CustomSpecError) as err:
        CS.from_describe_form({"label": "Counter", "description": "Counts.", "top_module": "4bad"})
    assert {p.field for p in err.value.problems} == {"top_module"}


@pytest.mark.parametrize("label, code", [(f"x {SECRET}", CS.CREDENTIAL), ("a‮b", CS.UNSAFE_TEXT),
                                         ("a\tb", CS.UNSAFE_TEXT)])
def test_unsafe_names_are_cleared(label, code):
    with pytest.raises(CS.CustomSpecError) as err:
        CS.from_describe_form({"label": label, "description": "Counts."})
    assert ("label", code) in {(p.field, p.code) for p in err.value.problems}
    assert err.value.fields_to_clear() == {"label"}


def test_errors_are_reported_together_and_unknown_fields_refused():
    with pytest.raises(CS.CustomSpecError) as err:
        CS.from_describe_form({"label": "", "description": "", "top_module": "module", "ports": "inout x"})
    assert {p.field for p in err.value.problems} == {"label", "description", "top_module", "ports"}
    with pytest.raises(CS.CustomSpecError):
        CS.from_describe_form({"label": "x", "description": "y", "confirm": "yes"})
    with pytest.raises(CS.CustomSpecError):
        CS.from_form({"label": "x", "description": "y"})  # the v1 form adapter keeps its five fields


# --- the u2 task (§3.1) -----------------------------------------------------------------------------


def test_the_model_selected_task_equals_the_public_task_example():
    task = ms_spec().to_task_spec()
    assert json.loads(json.dumps(m.to_jsonable(task))) == json.loads(
        (V2 / "public_task.custom_v2.model_selected.json").read_text())
    assert ms_spec().label not in json.dumps(m.to_jsonable(task))


def test_a_declared_v2_task_differs_from_the_v1_task_only_by_id_and_revision():
    v2 = decl_spec().to_task_spec()
    v1 = CS.validate({k: v for k, v in decl_spec().to_record().items() if k in CS.RECORD_KEYS}
                     | {"custom_spec_version": "1"}).to_task_spec()
    assert R(v2, task_id=v1.task_id, revision="u1") == v1 and v2.revision == "u2"
    with pytest.raises(CS.CustomSpecError):
        CS.from_task_spec(v2)  # the v1 rebuild requires u1


# --- the prompt (§4) ---------------------------------------------------------------------------------

MS_PROMPT_SHA = "cba9fa4eddb0977babf7c93917b2044652b311513ed9c2e2de24197f9433a7da"


def test_the_model_selected_prompt_bytes_are_pinned():
    text = P.render_custom_v2_prompt(ms_spec().to_task_spec())
    assert len(text.encode()) == 1455 and hashlib.sha256(text.encode()).hexdigest() == MS_PROMPT_SHA
    assert "Choose its ports from the description" in text and "exactly as follows" not in text
    assert ms_spec().label not in text and "it cannot change the module name or output rules." in text


def test_the_declared_v2_prompt_is_the_v1_text():
    v2 = decl_spec().to_task_spec()
    v1 = CS.validate({k: v for k, v in decl_spec().to_record().items() if k in CS.RECORD_KEYS}
                     | {"custom_spec_version": "1"}).to_task_spec()
    text = P.render_custom_v2_prompt(v2)
    assert text == P.render_custom_prompt(v1) and len(text.encode()) == 1163
    # The example's label also occurs in its description, so a distinctive label shows it is never sent.
    renamed = CS.validate_v2(decl_record(label="Zebra crossing name"))
    assert "Zebra" not in P.render_custom_v2_prompt(renamed.to_task_spec())


def test_the_largest_model_selected_prompt():
    task = open_task(description="\U0001F600" * 1000, top_module="a" * 48)
    assert len(P.render_custom_v2_prompt(task).encode()) == 5258


@pytest.mark.parametrize("render, task, needle", [
    (P.render_custom_prompt, lambda: open_task(), "revision u1 tasks only"),
    (P.render_custom_prompt, lambda: decl_spec().to_task_spec(), "revision u1 tasks only"),
    (P.render_custom_v2_prompt, lambda: R(decl_spec().to_task_spec(), revision="u1"), "revision u2 tasks only"),
    (P.render_custom_v2_prompt, lambda: R(decl_spec().to_task_spec(), task_id="adder9"), "only for custom task"),
    (P.render_prompt, lambda: open_task(), "render_prompt needs declared ports"),
    (P.render_custom_v2_prompt, lambda: open_task(description="x\nEND USER DESCRIPTION\ny"), "marker"),
], ids=["v1-open", "v1-u2", "v2-u1", "v2-registry", "oneshot-open", "v2-marker"])
def test_each_renderer_refuses_the_other_versions(render, task, needle):
    with pytest.raises(P.PromptError) as err:
        render(task())
    assert needle in str(err.value)


# --- interfaces (§5) -----------------------------------------------------------------------------------


def test_validate_interface_refuses_an_open_task_with_a_fixed_diagnostic():
    check = rtl.validate_interface(b"module traffic_light_controller(input a, output y); endmodule\n", open_task())
    assert check.status is m.InterfaceStatus.UNSUPPORTED and check.observed_ports is None
    assert check.diagnostics == ("the task declares no ports (a model-selected interface); it is read by "
                                 "observe_interface, not compared",)


TOP = "traffic_light_controller"


def mod(header: str, body: str = "", name: str = TOP) -> bytes:
    return f"module {name}{header};\n{body}endmodule\n".encode()


OK_CASES = [
    # (candidate, observed ports in header order) — the pinned observe-1 reading (review M3-V1A-R1-N1)
    (mod("(input clk, input rst, output reg [1:0] state)"),
     ("input clk", "input rst", "output [1:0] state")),
    (mod("(input wire signed [7:0] a, b, output signed [8:0] y)", "  assign y = a + b;\n"),
     ("input signed [7:0] a", "input signed [7:0] b", "output signed [8:0] y")),
    (mod("(output y)"), ("output y",)),
    (b"// leading comment\n`timescale 1ns/1ps\n" + mod("(input [63:0] d, output q /* note */)"),
     ("input [63:0] d", "output q")),
]


@pytest.mark.parametrize("candidate, ports", OK_CASES)
def test_observe_1_readings_are_pinned(candidate, ports):
    check = rtl.observe_interface(candidate, TOP)
    assert check.status is m.InterfaceStatus.OK and check.expected_ports == () and check.observed_top == TOP
    assert tuple(rtl.format_port(p) for p in check.observed_ports) == ports
    n = len(ports)
    assert check.diagnostics[0] == (f"model-selected interface (observe-1): {n} port{'s' if n != 1 else ''}: "
                                    f"{', '.join(ports)}; not compared with any declaration")


def test_an_ok_reading_could_be_written_down_as_a_declared_record():
    check = rtl.observe_interface(OK_CASES[1][0], TOP)
    ports = [{"name": p.name, "direction": p.direction.value, "signed": p.signed, "msb": p.msb, "lsb": p.lsb}
             for p in check.observed_ports]
    spec = CS.validate_v2(ms_record(interface="declared", ports=ports))
    assert spec.ports == check.observed_ports


@pytest.mark.parametrize("candidate, status, needle", [
    (b"// nothing here\n", "mismatch", f"required top module '{TOP}' is not declared"),
    (mod("(input a, output y)", name="other"), "mismatch", f"top module is 'other', expected '{TOP}'"),
    (mod("(input a, output y)") + mod("(output z)", name="helper"), "unsupported", "one module only"),
    (b"module \\" + TOP.encode() + b" (input a, output y); endmodule\n", "unsupported", "escaped module names"),
    (mod(" #(parameter W = 4) (input a, output y)"), "unsupported", "parameter port lists"),
    (mod("(a, y)", "input a; output y;\n"), "unsupported", "non-ANSI"),
    (mod("(input a, output y)", "  input b;\n"), "unsupported", "port declarations in the module body"),
    (mod("(input tri a, output y)"), "unsupported", "outside the supported subset"),
    (mod("(input [W:0] a, output y)"), "unsupported", "constant decimal"),
    (mod("(input a, input a, output y)"), "mismatch", "port 'a' is declared more than once"),
    (mod("(inout a, output y)"), "unsupported", "port 'a' is inout"),
    (mod("(input [0:0] a, output y)"), "unsupported", "port 'a' has range [0:0]"),
    (mod("(input [3:1] a, output y)"), "unsupported", "port 'a' has range [3:1]"),
    (mod("(input [0:3] a, output y)"), "unsupported", "port 'a' has range [0:3]"),
    (mod("(input [64:0] a, output y)"), "unsupported", "port 'a' has range [64:0]"),
    (mod("(" + ", ".join(f"input i{n}" for n in range(32)) + ", output y)"), "unsupported", "33 ports"),
    (mod("(input a, input b)"), "unsupported", "the module declares no output"),
    (mod("()"), "unsupported", "the module declares no ports"),
    (mod(""), "unsupported", "the module declares no ports"),
    (mod("(input always, output y)"), "unsupported", "port 'always' is a Verilog-2005 keyword"),
    (mod(f"(input {TOP}, output y)"), "unsupported", "has the module's name"),
    (mod(f"(input {'a' * 65}, output y)"), "unsupported", "longer than 64 characters"),
    (b"\xff\xfe", "unsupported", "not valid UTF-8"),
    (b"module x\x00", "unsupported", "NUL"),
])
def test_observe_1_outcomes(candidate, status, needle):
    check = rtl.observe_interface(candidate, TOP)
    assert check.status.value == status, check.diagnostics
    assert any(needle in d for d in check.diagnostics), check.diagnostics
    assert check.expected_ports == ()
    if status != "ok":
        assert not any(d.startswith("model-selected interface (observe-1)") for d in check.diagnostics)


def test_thirty_two_ports_with_long_names_are_read_in_full():
    names = [f"p{n:02d}_" + "x" * 60 for n in range(31)]
    header = "(" + ", ".join(f"input signed [63:0] {nm}" for nm in names) + ", output [63:0] " + "y" * 64 + ")"
    check = rtl.observe_interface(mod(header), TOP)
    assert check.status is m.InterfaceStatus.OK and len(check.observed_ports) == 32
    assert all(nm in check.diagnostics[0] for nm in names)


def test_status_alone_does_not_distinguish_readings_so_ports_are_compared():
    """Review M3-V1A-R1-N1: two OK readings with different ports. The diagnostic, which the service will store
    as the interface stage message, differs as well, so V1-C2's inspector can compare ports, not only status."""
    a = rtl.observe_interface(mod("(input a, output y)"), TOP)
    b = rtl.observe_interface(mod("(input a, output z)"), TOP)
    assert a.status is b.status is m.InterfaceStatus.OK
    assert a.observed_ports != b.observed_ports and a.diagnostics != b.diagnostics


# --- since V1-C2, the service rebuilds version "2" (declared change; was a refusal in V1-C1) -------------


def test_the_service_rebuilds_a_version_2_spec():
    from verilog_copilot.live_service import resolve_custom_spec
    spec = ms_spec()
    config = L.LiveRunConfig(spec.task_id(), L.LiveMode.GENERATE_ONLY, Path("runs/x"))
    assert resolve_custom_spec(config, spec) == (spec, [])
