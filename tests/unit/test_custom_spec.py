"""Custom specification v1 records and adapters (L7 slice C1a). Offline and pure.

Contract: docs/contracts/custom_spec_v1/README.md §2 and §9.1-§9.3 (the parts
that need no service, CLI or webpage). No provider, ledger, file or tool is used.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import subprocess
import sys

import pytest

import generation_examples as ex
from verilog_copilot import custom_spec as c
from verilog_copilot import repair_storage
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.models import PortDirection, PortSpec, TaskSpec, canonical_json_bytes, check_task_spec

# --- the normative example (contract §2.4) ------------------------------------------

VECTOR_JSON = (
    '{"clock":"clk","custom_spec_version":"1","description":"A 4-bit up counter. On each rising clock edge, '
    'if rst is high q becomes 0; otherwise, if en is high, q increments by 1 and wraps from 15 to 0.",'
    '"ports":[{"direction":"input","lsb":null,"msb":null,"name":"clk","signed":false},'
    '{"direction":"input","lsb":null,"msb":null,"name":"rst","signed":false},'
    '{"direction":"input","lsb":null,"msb":null,"name":"en","signed":false},'
    '{"direction":"output","lsb":0,"msb":3,"name":"q","signed":false}],"reset":"rst","top_module":"counter4"}'
).encode("utf-8")
VECTOR_SHA256 = "9c1fc4999e2bd1f60445488a484f4d875f5c82ff5b691e431ed3097c7590cb01"
VECTOR_ID = "custom-9c1fc4999e2bd1f6"
VECTOR_FORM = {
    "description": ("A 4-bit up counter. On each rising clock edge, if rst is high q becomes 0; otherwise, "
                    "if en is high, q increments by 1 and wraps from 15 to 0."),
    "top_module": "counter4",
    "ports": "input clk\ninput rst\ninput en\noutput [3:0] q",
    "clock": "clk",
    "reset": "rst",
}
SECRET = "sk-ant-" + "A1b2C3d4E5f6G7h8"
SENTINEL = "ZQXSENTINEL"


def record(**changes) -> dict:
    base = json.loads(VECTOR_JSON)
    base.update(changes)
    return base


def port(name="q", direction="output", signed=False, msb=None, lsb=None) -> dict:
    return {"name": name, "direction": direction, "signed": signed, "msb": msb, "lsb": lsb}


def form(**changes) -> dict:
    return {**VECTOR_FORM, **changes}


def refused(fn, *args) -> c.CustomSpecError:
    with pytest.raises(c.CustomSpecError) as info:
        fn(*args)
    assert info.value.problems, "a refusal must list at least one problem"
    return info.value


def test_normative_vector_from_the_file_adapter():
    spec = c.from_record_json(VECTOR_JSON)
    assert spec.canonical_bytes() == VECTOR_JSON and len(VECTOR_JSON) == 528
    assert spec.spec_sha256() == VECTOR_SHA256 and spec.task_id() == VECTOR_ID


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_normative_vector_from_the_form_adapter(newline):
    spec = c.from_form(form(ports=VECTOR_FORM["ports"].replace("\n", newline),
                            description="\r\n  " + VECTOR_FORM["description"] + " \n\t"))
    assert spec.canonical_bytes() == VECTOR_JSON and spec.task_id() == VECTOR_ID


def test_derived_task_is_the_contract_task():
    task = c.from_record_json(VECTOR_JSON).to_task_spec()
    assert task == TaskSpec(
        task_id=VECTOR_ID, revision="u1", description=VECTOR_FORM["description"], top_module="counter4",
        ports=(PortSpec("clk", PortDirection.INPUT, False, None, None),
               PortSpec("rst", PortDirection.INPUT, False, None, None),
               PortSpec("en", PortDirection.INPUT, False, None, None),
               PortSpec("q", PortDirection.OUTPUT, False, 3, 0)),
        language_profile="verilog-2005", parameters=(), clock="clk", reset="rst",
        constraints=("Verilog-2005 RTL", "single module, no parameters"))
    assert check_task_spec(task) == []


def test_different_inputs_give_different_identities_and_same_input_the_same():
    base = c.from_form(form())
    assert c.from_form(form()).task_id() == base.task_id()
    others = [c.from_form(form(description=VECTOR_FORM["description"] + " Also reset to 1.")),
              c.from_form(form(ports="input clk\ninput rst\ninput en\noutput [4:0] q")),
              c.from_form(form(ports="input rst\ninput clk\ninput en\noutput [3:0] q")),  # order matters
              c.from_form(form(ports="input clk\ninput rst\ninput en\noutput signed [3:0] q")),
              c.from_form(form(reset=""))]
    ids = {s.task_id() for s in others} | {base.task_id()}
    assert len(ids) == len(others) + 1
    assert len({s.to_task_spec() for s in others}) == len(others)


@pytest.mark.parametrize("text", ["Café é", "四位加法器：输出和", "emoji \U0001F600 ok", "tab\there",
                                  "line one\nline two\n\nline four", "<script>alert(1)</script> & \"q\""])
def test_utf8_tabs_newlines_and_markup_are_preserved_verbatim(text):
    spec = c.from_form(form(description=text))
    assert spec.description == text and spec.to_task_spec().description == text
    # The same record survives an ASCII-escaped, indented file.
    again = c.from_record_json(json.dumps(spec.to_record(), indent=2, ensure_ascii=True).encode())
    assert again == spec and again.canonical_bytes() == spec.canonical_bytes()


# --- description limits (contract §2.3) --------------------------------------------------


@pytest.mark.parametrize("text", [
    "a" * 2000,                       # code-point limit, ASCII
    "é" * 2000,                  # 2,000 code points and 4,000 bytes
    "\U0001F600" * 1000,              # 4,000 bytes of emoji
    "€" * 1333 + "a",            # 4,000 bytes, three-byte characters
    "x",
])
def test_descriptions_at_the_limits_are_accepted(text):
    assert c.validate(record(description=text)).description == text


@pytest.mark.parametrize("text,needle", [
    ("a" * 2001, "2000 characters"),
    ("\U0001F600" * 1001, "4000 UTF-8 bytes"),
    ("€" * 1334, "4000 UTF-8 bytes"),
    ("é" * 2001, "2000 characters"),
])
def test_descriptions_over_the_limits_are_refused(text, needle):
    error = refused(c.validate, record(description=text))
    assert any(needle in p.message for p in error.problems) and error.fields_to_clear() == frozenset()


@pytest.mark.parametrize("text", ["", "   ", "\r\n\t \n"])
def test_empty_descriptions_are_refused_in_the_form(text):
    error = refused(c.from_form, form(description=text))
    assert [p.field for p in error.problems] == ["description"]


@pytest.mark.parametrize("text", ["", " leading", "trailing ", "crlf\r\ninside", "lone\rcr", "\nx"])
def test_a_file_description_must_already_be_canonical(text):
    error = refused(c.validate, record(description=text))
    assert error.problems[0].field == "description" and error.problems[0].code == c.INVALID


@pytest.mark.parametrize("char", ["\x00", "\x07", "\x0b", "\x0c", "\x1b", "\x7f", "\x85", "\x9f", "\ud800"])
def test_control_characters_and_lone_surrogates_are_unsafe(char):
    for fn, arg in ((c.validate, record(description=f"a{char}b")), (c.from_form, form(description=f"a{char}b"))):
        error = refused(fn, arg)
        assert error.fields_to_clear() == {"description"}


def test_a_json_lone_surrogate_is_refused_from_a_file():
    data = VECTOR_JSON.replace(b"A 4-bit", b"\\ud800A 4-bit")
    assert refused(c.from_record_json, data).fields_to_clear() == {"description"}


@pytest.mark.parametrize("text", [
    "BEGIN USER DESCRIPTION",
    "first\n  END USER DESCRIPTION  \nlast",
    "first BEGIN USER DESCRIPTION last",  # Unicode line separators also split lines
    "first END USER DESCRIPTION",
    "first\n\tBEGIN USER DESCRIPTION\t\nlast",
])
def test_marker_lines_are_refused(text):
    error = refused(c.validate, record(description=text))
    assert any("marker" in p.message for p in error.problems)


def test_marker_words_inside_a_line_are_allowed():
    text = "This text mentions BEGIN USER DESCRIPTION inside a sentence."
    assert c.validate(record(description=text)).description == text


# --- credentials and no echo (contract §2.3, §8.3) ---------------------------------------


@pytest.mark.parametrize("field,value", [
    ("description", f"my key is {SECRET}"),
    ("description", "send X-API-Key: something"),
    ("description", "Authorization: Bearer abc"),
    ("top_module", SECRET),
    ("ports", f"input a\noutput {SECRET}"),
    ("clock", SECRET),
    ("reset", "x-api-key=1"),
])
def test_credential_like_text_is_refused_and_marked_for_clearing(field, value):
    error = refused(c.from_form, form(**{field: value}))
    assert field in error.fields_to_clear()
    assert any(p.field == field and p.code == c.CREDENTIAL for p in error.problems)
    assert SECRET not in str(error) and all(SECRET not in p.message for p in error.problems)


def test_credential_in_a_file_description_is_refused():
    error = refused(c.validate, record(description=f"key {SECRET}"))
    assert error.fields_to_clear() == {"description"} and SECRET not in str(error)


@pytest.mark.parametrize("fn,arg", [
    (c.from_form, form(ports=f"input {SENTINEL}[\noutput q")),
    (c.from_form, form(ports=f"inout {SENTINEL}")),
    (c.from_form, form(top_module=f"9{SENTINEL}")),
    (c.from_form, form(clock=f"{SENTINEL}")),
    (c.from_form, form(description=SENTINEL * 300)),
    (c.from_form, form(description=f"x\nBEGIN USER DESCRIPTION\n{SENTINEL}")),
    (c.validate, record(top_module=f"{SENTINEL}-x")),
    (c.validate, record(ports=[port(name=f"{SENTINEL}!")])),
    (c.validate, {**record(), SENTINEL: 1}),
    (c.from_record_json, b'{"' + SENTINEL.encode() + b'":1,"' + SENTINEL.encode() + b'":2}'),
    (c.from_record_json, b'{"description":"' + SENTINEL.encode() + b'" nonsense}'),
    (c.from_form, {"description": "x", SENTINEL: "y"}),
])
def test_refusals_never_repeat_the_rejected_text(fn, arg):
    error = refused(fn, arg)
    assert SENTINEL not in str(error) and all(SENTINEL not in p.message for p in error.problems)


# --- port text grammar (contract §2.3) -----------------------------------------------------


@pytest.mark.parametrize("line,expected", [
    ("input clk", port("clk", "input")),
    ("output [3:0] q", port("q", msb=3, lsb=0)),
    ("output signed [63:0] x;", port("x", signed=True, msb=63, lsb=0)),
    ("   input [1:0] a,", port("a", "input", msb=1, lsb=0)),
    ("input\tb", port("b", "input")),
    ("output signed z", port("z", signed=True)),
    ("output [9:0]q", port("q", msb=9, lsb=0)),
])
def test_accepted_port_lines(line, expected):
    spec = c.from_form(form(ports=f"{line}\noutput keep_out", clock="", reset=""))
    assert spec.to_record()["ports"][0] == expected


@pytest.mark.parametrize("line", [
    "output [0:0] q", "output [64:0] q", "inout q", "output [3:1] q", "output [03:0] q", "output a b",
    "output 9q", "Input q", "output [3:0] q extra", "output [3:0]", "output q,,",
    "wire q", "output reg q",
])
def test_refused_port_lines_name_their_line_number(line):
    error = refused(c.from_form, form(ports=f"input clk\n\n{line}", clock="clk", reset=""))
    assert any(p.field == "ports" and "line 3" in p.message for p in error.problems)
    assert error.fields_to_clear() == frozenset()


@pytest.mark.parametrize("ports", ["input signed\noutput q", "input a\noutput signed", "input a\noutput wire"])
def test_lines_that_match_the_grammar_can_still_use_a_reserved_name(ports):
    assert all(c.PORT_LINE_RE.fullmatch(line) for line in ports.split("\n"))
    error = refused(c.from_form, form(ports=ports, clock="", reset=""))
    assert any("reserved" in p.message for p in error.problems)


def test_many_bad_port_lines_are_summarised():
    error = refused(c.from_form, form(ports="\n".join(["bad line"] * 20)))
    port_messages = [p.message for p in error.problems if p.field == "ports"]
    assert len(port_messages) == 9 and "12 more ports lines" in port_messages[-1]


def test_port_text_must_be_ascii():
    error = refused(c.from_form, form(ports="input clé\noutput q"))
    assert any("ASCII" in p.message for p in error.problems)


def test_port_text_cap_is_on_the_raw_text():
    base = "input clk\r\ninput rst\r\ninput en\r\noutput [3:0] q"
    at_cap = base + "\r\n" + " " * (c.MAX_PORT_TEXT_BYTES - len(base) - 2)
    assert len(at_cap) == 4096 and c.from_form(form(ports=at_cap)).task_id() == VECTOR_ID
    error = refused(c.from_form, form(ports=at_cap + " "))
    assert any("4096" in p.message for p in error.problems)


def test_blank_or_empty_port_text_is_refused():
    for text in ("", "\n \t\n"):
        assert refused(c.from_form, form(ports=text, clock="", reset="")).problems[0].field == "ports"


def test_form_fields_are_strict():
    assert refused(c.from_form, {"description": "x", "mode": "custom"}).problems[0].field == "record"
    assert refused(c.from_form, {"description": 1}).problems[0].field == "record"
    spec = c.from_form({"description": "an inverter", "top_module": "inv", "ports": "input a\noutput y"})
    assert spec.clock is None and spec.reset is None


def test_identifier_fields_are_not_trimmed():
    error = refused(c.from_form, form(top_module=" counter4"))
    assert [p.field for p in error.problems] == ["top_module"]


def test_form_reports_problems_in_several_fields():
    error = refused(c.from_form, form(description="a" * 2001, top_module="module", ports="bad"))
    assert {p.field for p in error.problems} == {"description", "top_module", "ports"}


# --- record schema (contract §2.2) -----------------------------------------------------------


def test_the_record_must_have_exactly_six_keys():
    for bad in ({k: v for k, v in record().items() if k != "clock"}, {**record(), "extra": None}, [], "x", None):
        assert refused(c.validate, bad).problems[0].field == "record"


@pytest.mark.parametrize("changes", [
    {"custom_spec_version": "2"}, {"custom_spec_version": 1}, {"custom_spec_version": None},
    {"description": 5}, {"top_module": None}, {"ports": {}}, {"ports": "input a"}, {"clock": 1},
])
def test_wrong_top_level_types_or_versions_are_refused(changes):
    refused(c.validate, record(**changes))


@pytest.mark.parametrize("bad_port", [
    port(signed=1), port(signed="false"), port(signed=None),
    port(msb=True, lsb=0), port(msb=3.0, lsb=0), port(msb="3", lsb=0), port(msb=0, lsb=0), port(msb=64, lsb=0),
    port(msb=-1, lsb=0), port(msb=3, lsb=1), port(msb=3, lsb=None), port(msb=None, lsb=0), port(msb=3, lsb=False),
    port(direction="inout"), port(direction="Input"), port(direction=None),
    port(name=""), port(name="9q"), port(name="q-x"), port(name="a" * 65), port(name="wire"), port(name=5),
    {"name": "q", "direction": "output", "signed": False, "msb": None},
    {**port(), "width": 1},
    ["q"],
])
def test_bad_ports_are_refused(bad_port):
    error = refused(c.validate, record(ports=[port("clk", "input"), port("rst", "input"), bad_port]))
    assert all(p.field == "ports" for p in error.problems)


def test_port_list_rules():
    inputs = [port("clk", "input"), port("rst", "input")]
    for ports in ([], [port(f"o{i}") for i in range(33)], inputs,  # zero, 33, or no output
                  inputs + [port("q"), port("q")], inputs + [port("counter4")]):
        refused(c.validate, record(ports=ports, clock=None, reset=None))
    assert len(c.validate(record(ports=[port(f"o{i}") for i in range(32)], clock=None, reset=None)).ports) == 32


def test_identifier_length_and_reserved_words():
    assert c.validate(record(top_module="m" * 64, ports=[port("p" * 64)], clock=None, reset=None))
    for top in ("m" * 65, "module", "uwire", "custom_adder", "1top", "top$"):
        refused(c.validate, record(top_module=top))
    assert c.validate(record(top_module="Module", ports=[port("Wire")], clock=None, reset=None))  # case-sensitive


def test_reserved_word_list_is_pinned():
    assert len(c.VERILOG_2005_KEYWORDS) == 124
    assert {"signed", "unsigned", "uwire", "config", "endconfig", "liblist", "localparam", "genvar",
            "automatic", "pulsestyle_onevent", "noshowcancelled"} <= c.VERILOG_2005_KEYWORDS
    assert not {"logic", "bit", "always_ff", "Module"} & c.VERILOG_2005_KEYWORDS  # SystemVerilog only, or case


@pytest.mark.parametrize("clock,reset,ports", [
    ("nope", None, None),                                  # not declared
    ("q", None, None),                                     # an output
    ("w", None, [port("w", "input", msb=1, lsb=0)]),       # wide
    ("s", None, [port("s", "input", signed=True)]),        # signed
    ("clk", "clk", None),                                  # same port
])
def test_clock_and_reset_rules(clock, reset, ports):
    base = [port("clk", "input"), port("rst", "input"), port("q", msb=3, lsb=0)]
    error = refused(c.validate, record(clock=clock, reset=reset, ports=base + (ports or [])))
    assert {p.field for p in error.problems} <= {"clock", "reset"}
    if reset is None:  # the same rule applies to reset
        refused(c.validate, record(clock=None, reset=clock, ports=base + (ports or [])))


def test_clock_and_reset_may_both_be_null():
    spec = c.validate(record(clock=None, reset=None))
    assert spec.to_task_spec().clock is None and spec.to_record()["reset"] is None


# --- the file adapter's strict JSON (contract §4.1) -------------------------------------


STRICT_JSON_REFUSALS = [
    b"\xff\xfe{}",                                     # invalid UTF-8
    b"\xef\xbb\xbf" + VECTOR_JSON,                     # UTF-8 BOM
    VECTOR_JSON[:-1] + b',"clock":"clk"}',             # duplicate key
    VECTOR_JSON.replace(b'"msb":3', b'"msb":NaN'),
    VECTOR_JSON.replace(b'"msb":3', b'"msb":Infinity'),
    VECTOR_JSON.replace(b'"msb":3', b'"msb":-Infinity'),
    VECTOR_JSON.replace(b'"msb":3', b'"msb":' + b"9" * 21),
    b"[" * 30000 + b"]" * 2,                           # far too deep, unbalanced
    VECTOR_JSON + b" x",
]


@pytest.mark.parametrize("data", STRICT_JSON_REFUSALS)
def test_strict_json_refusals_match_the_repository_parser(data):
    error = refused(c.from_record_json, data[:c.MAX_SPEC_FILE_BYTES])
    assert error.problems[0].field == "record"
    with pytest.raises(repair_storage.RecordLoadError):  # parity with parse_strict_json
        repair_storage.parse_strict_json(data[:c.MAX_SPEC_FILE_BYTES])


def test_spec_file_size_cap():
    padded = VECTOR_JSON + b" " * (c.MAX_SPEC_FILE_BYTES - len(VECTOR_JSON))
    assert c.from_record_json(padded).task_id() == VECTOR_ID
    assert "32768" in str(refused(c.from_record_json, padded + b" "))


def test_file_adapter_refuses_non_objects_and_wrong_types():
    for data in (b"[]", b"null", b'"x"', VECTOR_JSON.replace(b'"signed":false}]', b'"signed":0}]')):
        refused(c.from_record_json, data)
    refused(c.from_record_json, "not bytes")


# --- rebuilding from a stored task (contract §6.4) -----------------------------------------


def test_from_task_spec_round_trip_and_tampering():
    spec = c.from_record_json(VECTOR_JSON)
    task = spec.to_task_spec()
    assert c.from_task_spec(task) == spec
    first = task.ports[0]
    for tampered in (
            dataclasses.replace(task, task_id="custom-0000000000000000"),
            dataclasses.replace(task, revision="u2"),
            dataclasses.replace(task, constraints=("Verilog-2005 RTL",)),
            dataclasses.replace(task, parameters=("W",)),
            dataclasses.replace(task, description=task.description + "!"),
            dataclasses.replace(task, ports=(dataclasses.replace(first, name="clk2"),) + task.ports[1:]),
            dataclasses.replace(task, reset=None),
            dataclasses.replace(task, language_profile="systemverilog"),
            local_tasks.get_task_spec("adder4"),
            "not a task"):
        refused(c.from_task_spec, tampered)


def test_custom_task_id_shape():
    assert c.is_custom_task_id(VECTOR_ID)
    for bad in ("custom-9C1FC4999E2BD1F6", "custom-9c1fc4999e2bd1f", "custom-9c1fc4999e2bd1f60", "adder4",
                "custom-", VECTOR_ID + "\n", None, 7):
        assert not c.is_custom_task_id(bad)


def test_registry_ids_never_use_the_custom_prefix():
    assert not [t for t in local_tasks.task_ids() if t.startswith(c.CUSTOM_TASK_PREFIX)]
    assert local_tasks.RESERVED_TASK_PREFIX == c.CUSTOM_TASK_PREFIX
    local_tasks.check_registry_task_id("adder4")
    with pytest.raises(RuntimeError, match="reserved prefix"):
        local_tasks.check_registry_task_id(VECTOR_ID)


# --- the largest legal records (contract §2.5; review R2-N3) --------------------------------


def _name(prefix: str, i: int) -> str:
    return (prefix + f"{i:02d}").ljust(64, "x")


def largest_record(description: str) -> dict:
    """Every canonical-JSON component at its maximum. A scalar port is 5 bytes
    longer than [63:0], false 1 byte longer than true and "output" 1 byte longer
    than "input"; 64-character clock and reset names (+62 bytes each) outweigh the
    1 byte their input direction costs. So: 30 scalar unsigned outputs and 2 scalar
    unsigned inputs used as clock and reset, every identifier 64 characters."""
    ports = [port(_name("o", i)) for i in range(30)]
    ports += [port(_name("clk", 0), "input"), port(_name("rst", 0), "input")]
    return {"custom_spec_version": "1", "description": description, "top_module": _name("top", 0),
            "ports": ports, "clock": _name("clk", 0), "reset": _name("rst", 0)}


# The canonical description escape is at most 5,333 bytes: maximize 2x + 4y + 3z over
# escaped ASCII x, four-byte y and three-byte z with x+y+z <= 2000 code points and
# x+4y+3z <= 4000 bytes (dual prices 4/3 and 2/3 bound it by 5333.3).
CANONICAL_MAX_DESCRIPTION = '"' * 1333 + "\U0001F600" * 666 + "€"
# With ensure_ascii=True every UTF-8 byte of a non-ASCII character costs at most 3
# escaped bytes, so 4,000 bytes give at most 12,000; 2,000 "é" reach it.
ASCII_ESCAPED_MAX_DESCRIPTION = "é" * 2000


def test_largest_canonical_record_fits_every_transport():
    description = CANONICAL_MAX_DESCRIPTION
    assert len(description) == 2000 and len(description.encode()) == 4000
    assert len(json.dumps(description, ensure_ascii=False).encode()) == 5333 + 2
    spec = c.validate(largest_record(description))
    assert len(spec.canonical_bytes()) == 9903 <= c.MAX_SPEC_FILE_BYTES
    assert c.from_record_json(spec.canonical_bytes()) == spec
    for desc in (description, ASCII_ESCAPED_MAX_DESCRIPTION):
        pretty = json.dumps(largest_record(desc), indent=2, ensure_ascii=True).encode()
        assert len(pretty) <= 18198 <= c.MAX_SPEC_FILE_BYTES
        assert c.from_record_json(pretty).description == desc
    # The same ports as minimal port text, with CRLF, fit the port-text cap.
    lines = [f"output {_name('o', i)}" for i in range(30)] + [f"input {_name('clk', 0)}", f"input {_name('rst', 0)}"]
    text = "\r\n".join(lines)
    assert len(text) <= c.MAX_PORT_TEXT_BYTES
    from_form = c.from_form({"description": description, "top_module": _name("top", 0), "ports": text,
                             "clock": _name("clk", 0), "reset": _name("rst", 0)})
    assert from_form == spec


def test_longest_minimal_port_text_fits_the_cap():
    lines = [f"output signed [63:0] {_name('o', i)}" for i in range(30)]
    lines += [f"input {_name('clk', 0)}", f"input {_name('rst', 0)}"]
    assert len("\n".join(lines)) == 2721 and len("\r\n".join(lines)) == 2752 <= c.MAX_PORT_TEXT_BYTES
    spec = c.from_form({"description": "x", "top_module": "top", "ports": "\r\n".join(lines),
                        "clock": _name("clk", 0), "reset": _name("rst", 0)})
    assert len(spec.ports) == 32 and spec.ports[0].msb == 63 and spec.ports[0].signed


def test_task_bytes_of_the_largest_record_are_bounded():
    task = c.validate(largest_record(CANONICAL_MAX_DESCRIPTION)).to_task_spec()
    assert len(canonical_json_bytes(task)) < 16 * 1024


# --- import boundary (contract §2.1) -----------------------------------------------------------


ALLOWED_IMPORTS = {"__future__", "json", "re", "dataclasses", "typing", "verilog_copilot.live_models",
                   "verilog_copilot.models"}


def test_custom_spec_imports_only_the_allowed_modules():
    tree = ast.parse((ex.REPO_ROOT / "src" / "verilog_copilot" / "custom_spec.py").read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert imported <= ALLOWED_IMPORTS, imported - ALLOWED_IMPORTS


def test_importing_custom_spec_loads_no_tool_storage_service_or_sdk_module():
    forbidden = ["verilog_copilot.repair_storage", "verilog_copilot.storage", "verilog_copilot.rtl",
                 "verilog_copilot.tools", "verilog_copilot.live_service", "verilog_copilot.live_inspection",
                 "verilog_copilot.benchmarks.local_fixtures", "verilog_copilot.providers", "anthropic",
                 "subprocess", "socket", "http.client", "urllib.request"]
    code = ("import sys, verilog_copilot.custom_spec; "
            f"print(sorted(m for m in {forbidden!r} if m in sys.modules or "
            "any(k.startswith(m + '.') for k in sys.modules)))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True,
                         env={"PYTHONPATH": str(ex.REPO_ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"})
    assert out.stdout.strip() == "[]", out.stdout


def test_from_task_spec_accepts_a_task_loaded_by_the_stored_record_loader():
    """The inspector (C1b) reads public_task.json with repair_storage.load_record."""
    for spec in (c.from_record_json(VECTOR_JSON),
                 c.from_form(form(description="été 四 \U0001F600\n\tx", ports="input signed [63:0] a\noutput y",
                                  clock="", reset=""))):
        loaded, problems = repair_storage.load_record(
            TaskSpec, repair_storage.parse_strict_json(canonical_json_bytes(spec.to_task_spec())))
        assert problems == [] and loaded == spec.to_task_spec()
        assert c.from_task_spec(loaded) == spec
