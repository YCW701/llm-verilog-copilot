"""M2-C response extraction and ANSI-only interface checks. Offline; no tools run.

Statuses/categories are the adopted M2-A contract (M2-P3). The M1 admission
screen in the same module is unchanged and is exercised by test_rtl_policy.py.
"""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import pytest

import generation_examples as ex
from verilog_copilot import rtl
from verilog_copilot.benchmarks import generation_registry as reg
from verilog_copilot.benchmarks import local_tasks
from verilog_copilot.config import GenerationConfig
from verilog_copilot.models import (
    EXTRACTION_FAILURE_CATEGORIES,
    INTERFACE_FAILURE_CATEGORIES,
    ExtractionMethod,
    ExtractionStatus,
    FinishReason,
    GenerationCategory,
    GenerationMode,
    GenerationResponse,
    InterfaceStatus,
    PortDirection,
    PortSpec,
    ProviderError,
    ProviderErrorCode,
    ProviderKind,
    ResponseStatus,
    check_extraction,
    classify_response,
    sha256_bytes,
    sha256_text,
)
from verilog_copilot.prompts import build_generation_request
from verilog_copilot.providers.mock import MockProvider

TASK = local_tasks.get_task_spec("adder4")
MiB = 1024 * 1024
CANDIDATES = ex.REPO_ROOT / "tests" / "fixtures" / "adder4" / "candidates"
CORRECT = (CANDIDATES / "correct.v").read_bytes()
HEADER = "module adder4 (input wire [3:0] a, input wire [3:0] b, output wire [4:0] sum);\n"


def resp(text: str, *, finish: FinishReason = FinishReason.STOP, sha: str | None = None) -> GenerationResponse:
    return GenerationResponse(
        response_id="rsp-test", request_id="req-test", adapter_id="mock", adapter_version="1",
        provider_kind=ProviderKind.OFFLINE_MOCK, model_label="offline-mock", status=ResponseStatus.OK,
        finish_reason=finish, raw_text=text, raw_sha256=sha if sha is not None else sha256_text(text),
        raw_bytes=len(text.encode("utf-8", "surrogatepass")), error=None, latency_s=0.0, provider_request_id=None,
        usage=None, source=None, created_at="2026-11-22T00:00:00+00:00")


def extract(text: str, **limits):
    response = resp(text)
    result = rtl.extract_rtl(response, max_response_bytes=limits.get("max_response_bytes", MiB),
                             max_candidate_bytes=limits.get("max_candidate_bytes", MiB))
    return response, result


def ok_bytes(text: str) -> bytes:
    response, result = extract(text)
    assert result.status is ExtractionStatus.OK, result
    assert check_extraction(result, text) == []
    return rtl.extracted_bytes(response, result)


def iface(src: str | bytes):
    return rtl.validate_interface(src.encode() if isinstance(src, str) else src, TASK)


# --- M1 screen preserved ------------------------------------------------------------------


def test_existing_m1_definitions_are_unchanged():
    """Every pre-existing top-level definition in rtl.py is AST-identical to the M1
    baseline version committed at HEAD (the M2-C code is additive only)."""
    import subprocess

    head = subprocess.run(["git", "show", "HEAD:src/verilog_copilot/rtl.py"], cwd=ex.REPO_ROOT,
                          capture_output=True, text=True, timeout=30)
    if head.returncode != 0:
        pytest.skip("SKIPPED: git checkout not available")
    old = {getattr(n, "name", None) or ast.dump(n.targets[0] if isinstance(n, ast.Assign) else n): ast.dump(n)
           for n in ast.parse(head.stdout).body if not isinstance(n, (ast.Import, ast.ImportFrom, ast.Expr))}
    new_nodes = ast.parse((ex.REPO_ROOT / "src" / "verilog_copilot" / "rtl.py").read_text()).body
    new = {getattr(n, "name", None) or ast.dump(n.targets[0] if isinstance(n, ast.Assign) else n): ast.dump(n)
           for n in new_nodes if not isinstance(n, (ast.Import, ast.ImportFrom, ast.Expr))}
    # Demo v1 V1-C1 (declared change): validate_interface gained the open-task refusal required by contract
    # demo_v1 §3.2 and shares its module scan with observe_interface (_scan_modules). Its results were compared
    # on 912 inputs before and after (M3_DEMO_V1C1_RECORDS_HANDOFF_R1 §3) and the interface tests are unchanged.
    changed_by_design = {"validate_interface"}
    for key, dump in old.items():
        if key in changed_by_design:
            assert key in new, key
            continue
        assert new.get(key) == dump, key


# --- Registry cases match their reviewed expectations ---------------------------------------


@pytest.mark.parametrize("case_id", reg.case_ids())
def test_registered_cases_match_reviewed_expectations(case_id):
    case = reg.REGISTRY[case_id]
    cfg = GenerationConfig(task_id="adder4", provider="mock", model_label="offline-mock", mode=GenerationMode.VERIFY,
                           output_dir=Path("runs/unused"), mock_case_id=case_id)
    response = MockProvider(case_id).generate(build_generation_request(TASK, cfg))
    result = rtl.extract_rtl(response, max_response_bytes=MiB, max_candidate_bytes=MiB)
    assert result.status is case.expected_extraction
    assert result.candidate_sha256 == case.expected_candidate_sha256
    if result.status is ExtractionStatus.OK:
        assert check_extraction(result, response.raw_text) == []
        body = rtl.extracted_bytes(response, result)
        assert reg.reviewed_evidence(case_id, body) is not None  # exact reviewed bytes
        check = rtl.validate_interface(body, TASK)
        expected = InterfaceStatus.MISMATCH if case.expected_outcome == "interface_mismatch" else InterfaceStatus.OK
        assert check.status is expected, check.diagnostics
        if case.reviewed_fixture_ref:
            assert body == (ex.REPO_ROOT / case.reviewed_fixture_ref).read_bytes()
        # The M1 screen stays the authority for admission: only the policy case is rejected.
        assert bool(rtl.screen_candidate_rtl(body)) is (case.expected_outcome == "candidate_policy_violation")
    elif result.status is not ExtractionStatus.NOT_RUN:
        assert EXTRACTION_FAILURE_CATEGORIES[result.status].value == case.expected_outcome


# --- Extraction: supported forms and exact bytes ---------------------------------------------


def test_raw_response_is_the_whole_candidate():
    _, result = extract(CORRECT.decode())
    assert (result.method, result.span_start, result.span_end) == (ExtractionMethod.RAW, 0, len(CORRECT))
    assert result.candidate_sha256 == sha256_bytes(CORRECT) and result.extractor_version == rtl.EXTRACTOR_VERSION


@pytest.mark.parametrize("info", ["verilog", "", "verilog  "], ids=["verilog", "untagged", "trailing-space"])
def test_single_fenced_block(info):
    text = f"Here you go:\n```{info}\n{CORRECT.decode()}```\nThanks.\n"
    assert ok_bytes(text) == CORRECT


def test_offsets_are_bytes_not_characters():
    text = "Voilà — the design (ünïcode prose):\n```verilog\n" + CORRECT.decode() + "```\n"
    response, result = extract(text)
    assert result.span_start == len("Voilà — the design (ünïcode prose):\n```verilog\n".encode("utf-8"))
    assert result.span_start != len("Voilà — the design (ünïcode prose):\n```verilog\n")
    assert rtl.extracted_bytes(response, result) == CORRECT


@pytest.mark.parametrize("eol", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
def test_line_endings_are_preserved_byte_for_byte(eol):
    body = CORRECT.decode().replace("\n", eol)
    for text in (body, f"Answer:{eol}```verilog{eol}{body}```{eol}"):
        data = ok_bytes(text)
        assert data == body.encode() and sha256_bytes(data) == sha256_bytes(body.encode())
        if eol != "\n":
            assert eol.encode() in data


def test_closing_fence_at_end_without_newline():
    assert ok_bytes(f"```verilog\n{CORRECT.decode()}```") == CORRECT


def test_mid_line_backticks_are_prose_not_fences():
    text = "Use ```verilog fences when asked.\n" + CORRECT.decode()
    _, result = extract(text)
    assert result.method is ExtractionMethod.RAW and result.span_start == 0


# --- Extraction: rejections ------------------------------------------------------------------


@pytest.mark.parametrize("text", ["", "   \n\t\r\n", "```verilog\n```\n", "```verilog\n  \n\n```\n"],
                         ids=["empty", "whitespace", "empty-block", "blank-block"])
def test_empty(text):
    _, result = extract(text)
    assert result.status is ExtractionStatus.EMPTY_RESPONSE and result.candidate_sha256 is None
    assert EXTRACTION_FAILURE_CATEGORIES[result.status] is GenerationCategory.EXTRACTION_ERROR


@pytest.mark.parametrize("text,needle", [
    ("```verilog\n" + CORRECT.decode(), "not closed"),
    ("  ```verilog\n" + CORRECT.decode() + "  ```\n", "column-0"),
    ("~~~verilog\n" + CORRECT.decode() + "~~~\n", "column-0"),
    ("````verilog\n" + CORRECT.decode() + "````\n", "four or more"),
    ("```verilog\n" + CORRECT.decode() + "```verilog\n", "closing fence"),
], ids=["unclosed", "indented", "tilde", "four-backticks", "closing-with-info"])
def test_malformed_fences(text, needle):
    _, result = extract(text)
    assert result.status is ExtractionStatus.MALFORMED_FENCE and any(needle in d for d in result.diagnostics)
    assert result.span_start is None


@pytest.mark.parametrize("second", ["verilog", "", "text"])
def test_multiple_blocks_are_never_resolved_by_picking_one(second):
    text = f"```verilog\n{CORRECT.decode()}```\nor\n```{second}\nmodule x; endmodule\n```\n"
    _, result = extract(text)
    assert result.status is ExtractionStatus.MULTIPLE_BLOCKS and result.candidate_sha256 is None


@pytest.mark.parametrize("info", ["systemverilog", "Verilog", "v", "python", "verilog title=x", "vérilog"])
def test_unsupported_fence_language(info):
    _, result = extract(f"```{info}\n{CORRECT.decode()}```\n")
    assert result.status is ExtractionStatus.UNSUPPORTED_FENCE_LANGUAGE


@pytest.mark.parametrize("text,needle", [
    ("module adder4;\x00 endmodule\n", "NUL"),
    ("﻿" + CORRECT.decode(), "byte-order mark"),
], ids=["nul", "bom"])
def test_invalid_encoding(text, needle):
    _, result = extract(text)
    assert result.status is ExtractionStatus.INVALID_ENCODING and any(needle in d for d in result.diagnostics)


def test_lone_surrogate_is_invalid_encoding_not_an_exception():
    """check_response itself raises on this input (pre-existing models.py
    behavior, recorded in the handoff); extract_rtl encodes first."""
    response = resp("module adder4;\ud800 endmodule\n", sha="0" * 64)
    result = rtl.extract_rtl(response, max_response_bytes=MiB, max_candidate_bytes=MiB)
    assert result.status is ExtractionStatus.INVALID_ENCODING


def test_oversized_candidate_is_too_large():
    _, result = extract(f"```verilog\n{CORRECT.decode()}```\n", max_candidate_bytes=len(CORRECT) - 1)
    assert result.status is ExtractionStatus.TOO_LARGE and result.candidate_sha256 is None
    assert EXTRACTION_FAILURE_CATEGORIES[result.status] is GenerationCategory.CANDIDATE_TOO_LARGE


def test_raw_candidate_over_the_candidate_limit_is_too_large():
    """Raw mode: the whole response is the candidate, so the candidate limit
    applies to it too (a response can be within its own limit and still too big)."""
    _, result = extract(CORRECT.decode(), max_candidate_bytes=len(CORRECT) - 1)
    assert result.status is ExtractionStatus.TOO_LARGE and result.candidate_sha256 is None
    _, at_limit = extract(CORRECT.decode(), max_candidate_bytes=len(CORRECT))
    assert at_limit.status is ExtractionStatus.OK


@pytest.mark.parametrize("response,category", [
    (resp(CORRECT.decode(), finish=FinishReason.LENGTH), GenerationCategory.RESPONSE_TRUNCATED),
    (resp("x" * 100), GenerationCategory.RESPONSE_TOO_LARGE),
], ids=["truncated", "oversized-response"])
def test_provider_stage_responses_are_not_extracted(response, category):
    result = rtl.extract_rtl(response, max_response_bytes=50 if category.value == "response_too_large" else MiB,
                             max_candidate_bytes=MiB)
    assert result.status is ExtractionStatus.NOT_RUN and result.candidate_sha256 is None
    assert classify_response(response, 50 if category.value == "response_too_large" else MiB) is category
    assert any(category.value in d for d in result.diagnostics)


def test_error_and_inconsistent_responses_are_not_extracted():
    error = dataclasses.replace(resp("x"), status=ResponseStatus.ERROR, finish_reason=FinishReason.ERROR,
                                raw_text=None, raw_sha256=None, raw_bytes=None,
                                error=ProviderError(ProviderErrorCode.SERVICE_UNAVAILABLE, "down"))
    assert rtl.extract_rtl(error, max_response_bytes=MiB, max_candidate_bytes=MiB).status is ExtractionStatus.NOT_RUN
    forged = resp(CORRECT.decode(), sha="0" * 64)
    result = rtl.extract_rtl(forged, max_response_bytes=MiB, max_candidate_bytes=MiB)
    assert result.status is ExtractionStatus.NOT_RUN and any("inconsistent" in d for d in result.diagnostics)


def test_extracted_bytes_refuses_failed_or_tampered_results():
    response, result = extract(f"```verilog\n{CORRECT.decode()}```\n")
    with pytest.raises(ValueError):
        rtl.extracted_bytes(response, dataclasses.replace(result, span_start=result.span_start + 1,
                                                          candidate_size=result.candidate_size - 1))
    _, failed = extract("")
    with pytest.raises(ValueError):
        rtl.extracted_bytes(response, failed)


def test_extraction_never_rewrites_content():
    text = "```verilog\nmodule adder4(input [3:0] a, input [3:0] b, output [4:0] sum) // missing semicolon\n```\n"
    data = ok_bytes(text)
    assert data == b"module adder4(input [3:0] a, input [3:0] b, output [4:0] sum) // missing semicolon\n"


# --- Interface: supported forms ------------------------------------------------------------------


@pytest.mark.parametrize("header", [
    "module adder4 (input [3:0] a, input [3:0] b, output [4:0] sum);",
    "module adder4(input wire [3:0] a, b, output reg [4:0] sum);",           # inherited declaration
    "module adder4 (\n  input  wire [3:0] a, // first\n  input  wire [3:0] b,\n  output wire [4:0] sum\n);",
    "module adder4 (output [4:0] sum, input [3:0] b, input [3:0] a);",       # order differs: ok
    "module   adder4\n(input [3:0] a, input [3:0] b, output [4:0] sum)\n;",
])
def test_supported_ansi_headers(header):
    check = iface(f"`timescale 1ns/1ps\n{header}\n  assign sum = a + b;\nendmodule\n")
    assert check.status is InterfaceStatus.OK, check.diagnostics
    assert {p.name for p in check.observed_ports} == {"a", "b", "sum"} and check.observed_top == "adder4"


def test_port_order_difference_is_only_a_diagnostic():
    check = iface("module adder4 (output [4:0] sum, input [3:0] a, input [3:0] b);\nendmodule\n")
    assert check.status is InterfaceStatus.OK and any("order" in d for d in check.diagnostics)


@pytest.mark.parametrize("body", [
    "  always @(*) begin end\n",
    "  always @* begin end\n",
    "  localparam W = 4;\n",
    "  function [4:0] add; input [3:0] x; input [3:0] y; add = x + y; endfunction\n",
    "  task t; input x; begin end endtask\n",
    "  wire [4:0] module_sum = a + b; // the word module in a comment\n",
    '  initial $display("module output input");\n',          # M1 screen's job, not the interface's
    "  assign sum = a + b\n",                                 # body syntax error: left to the compiler
])
def test_body_contents_do_not_change_a_valid_header(body):
    check = iface(HEADER + body + "endmodule\n")
    assert check.status is InterfaceStatus.OK, check.diagnostics


def test_policy_constructs_stay_with_the_m1_screen():
    src = "`define W 4\n" + HEADER + "  initial $finish;\nendmodule\n"
    assert iface(src).status is InterfaceStatus.OK
    assert rtl.screen_candidate_rtl(src.encode())  # admission still rejects it


def test_signed_ports():
    signed_task = dataclasses.replace(TASK, ports=(
        PortSpec("a", PortDirection.INPUT, True, 3, 0), PortSpec("b", PortDirection.INPUT, True, 3, 0),
        PortSpec("sum", PortDirection.OUTPUT, True, 4, 0)))
    src = b"module adder4(input wire signed [3:0] a, b, output reg signed [4:0] sum);\nendmodule\n"
    assert rtl.validate_interface(src, signed_task).status is InterfaceStatus.OK


# --- Interface: definite mismatches --------------------------------------------------------------


@pytest.mark.parametrize("src,needle", [
    ("module adder5 (input [3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "top module is 'adder5'"),
    ("module adder4 (input [3:0] a, input [3:0] b, output [3:0] sum);\nendmodule\n", "range [3:0], expected [4:0]"),
    ("module adder4 (input [0:3] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "range [0:3], expected [3:0]"),
    ("module adder4 (input [3:0] a, input [3:0] b, input [4:0] sum);\nendmodule\n", "direction input"),
    ("module adder4 (input signed [3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "signed, expected unsigned"),
    ("module adder4 (input [3:0] a, output [4:0] sum);\nendmodule\n", "missing port 'b'"),
    ("module adder4 (input [3:0] a, input [3:0] b, input c, output [4:0] sum);\nendmodule\n", "unexpected port 'c'"),
    ("module adder4 (input [3:0] a, input [3:0] a, output [4:0] sum);\nendmodule\n", "more than once"),
    ("module adder4 (input a, input [3:0] b, output [4:0] sum);\nendmodule\n", "range scalar"),
    ("module adder4;\nendmodule\n", "missing port 'a'"),
    ("module adder4 ();\nendmodule\n", "missing port 'a'"),
    ("Sorry, I cannot help with that.\n", "is not declared"),
    ("This module adds two numbers.\n", "is not declared"),
    ("", "is not declared"),
])
def test_definite_mismatches(src, needle):
    check = iface(src)
    assert check.status is InterfaceStatus.MISMATCH, check.diagnostics
    assert any(needle in d for d in check.diagnostics), check.diagnostics
    assert INTERFACE_FAILURE_CATEGORIES[check.status] is GenerationCategory.INTERFACE_MISMATCH


def test_wrong_top_name_is_a_mismatch_even_when_the_header_is_unsupported():
    check = iface("module other #(parameter W = 4) (input [W-1:0] a);\nendmodule\n")
    assert check.status is InterfaceStatus.MISMATCH


# --- Interface: unsupported legal forms ----------------------------------------------------------


@pytest.mark.parametrize("src,needle", [
    ("module adder4 #(parameter W = 4) (input [W-1:0] a, input [W-1:0] b, output [W:0] sum);\nendmodule\n",
     "parameter port lists"),
    ("module adder4 (a, b, sum);\n  input [3:0] a; input [3:0] b; output [4:0] sum;\nendmodule\n", "non-ANSI"),
    # Header-only non-ANSI list (no body declarations to trip the body check).
    ("module adder4 (a, b, sum);\nendmodule\n", "non-ANSI port list (ports declared outside the header)"),
    ("module adder4 (input [3:0] a, input [3:0] b, output [4:0] sum);\n  output [4:0] sum;\nendmodule\n",
     "module body"),
    ("module adder4 (input [3:0] a, input [3:0] b, output [4:0] sum);\n  parameter W = 4;\nendmodule\n",
     "body 'parameter'"),
    ("module adder4 (input [WIDTH-1:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "constant decimal"),
    ("module adder4 (input [4'd3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "constant decimal"),
    ("module adder4 (input [3:0][1:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "multiple packed"),
    ("module adder4 (input [3:0] a [0:1], input [3:0] b, output [4:0] sum);\nendmodule\n", "cannot read port"),
    ("module adder4 (input logic [3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "'logic'"),
    ("module adder4 (input integer a, input [3:0] b, output [4:0] sum);\nendmodule\n", "'integer'"),
    ("module adder4 (input [3:0] a, input [3:0] b, output tri [4:0] sum);\nendmodule\n", "'tri'"),
    ("module adder4 ((* keep *) input [3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "attributes"),
    ("module adder4 (input [3:0] \\a+ , input [3:0] b, output [4:0] sum);\nendmodule\n", "simple identifier"),
    ("module adder4 (input [3:0] a$x, input [3:0] b, output [4:0] sum);\nendmodule\n", "simple identifier"),
    ("module adder4 (input [`W:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "directive"),
    ("module adder4 (.a(x), input [3:0] b, output [4:0] sum);\nendmodule\n", "cannot read port"),
    (HEADER + "endmodule\nmodule helper; endmodule\n", "2 module declarations"),
    (HEADER + "  module inner; endmodule\nendmodule\n", "nested or second module"),
    ("macromodule adder4 (input [3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n", "macromodule"),
])
def test_unsupported_legal_forms(src, needle):
    check = iface(src)
    assert check.status is InterfaceStatus.UNSUPPORTED, (check.status, check.diagnostics)
    assert any(needle in d for d in check.diagnostics), check.diagnostics
    assert check.observed_ports is None
    assert INTERFACE_FAILURE_CATEGORIES[check.status] is GenerationCategory.UNSUPPORTED_INTERFACE


# --- Interface: robustness ------------------------------------------------------------------------


def test_comments_and_strings_cannot_fake_a_header():
    src = ('// module adder4 (input [3:0] a, input [3:0] b, output [4:0] sum);\n'
           '/* module adder4 (input [3:0] a); */\n'
           'module adder4 (input [3:0] a, input [3:0] b, output [3:0] sum);\nendmodule\n')
    assert iface(src).status is InterfaceStatus.MISMATCH  # the real header has the wrong range


def test_stray_text_and_missing_endmodule_are_left_to_the_compiler():
    prose = iface("Here is the module:\n" + HEADER + "assign sum = a + b;\nendmodule\n")
    assert prose.status is InterfaceStatus.OK and any("outside a module" in d for d in prose.diagnostics)
    no_end = iface(HEADER + "assign sum = a + b;\n")
    assert no_end.status is InterfaceStatus.OK and any("no endmodule" in d for d in no_end.diagnostics)


@pytest.mark.parametrize("data", [b"\xff\xfe", b"module adder4;\x00", "module".encode() + b"\xc3"])
def test_undecodable_candidates_are_unsupported_not_exceptions(data):
    assert rtl.validate_interface(data, TASK).status is InterfaceStatus.UNSUPPORTED


@pytest.mark.parametrize("src", ["module", "module adder4", "module adder4 (", "module adder4 (input [3:0",
                                 "module adder4 (input [3:0] a,", "module adder4 #", "endmodule", "(*", "`"])
def test_truncated_headers_never_raise(src):
    assert rtl.validate_interface(src.encode(), TASK).status in set(InterfaceStatus)


def test_diagnostics_are_bounded():
    ports = ", ".join(f"input x{i}" for i in range(60))
    check = iface(f"module adder4 ({ports});\nendmodule\n")
    assert check.status is InterfaceStatus.MISMATCH and len(check.diagnostics) <= 21
    assert check.diagnostics[-1].startswith("further diagnostics")


def test_interface_ok_does_not_imply_admission_or_correctness():
    body = (CANDIDATES / "wrong_behavior.v").read_bytes()
    assert rtl.validate_interface(body, TASK).status is InterfaceStatus.OK  # behavior is M1's job


# --- Review M2C-R1 regressions -------------------------------------------------------------------


@pytest.mark.parametrize("digits", [10, 4301, 5000, 100_000])
def test_long_range_literals_are_unsupported_not_exceptions(digits):
    """M2C-R1-I1 reproduction: a 5,000-digit bound raised ValueError from int()."""
    src = b"module adder4(input [" + b"9" * digits + b":0] a, b, output [4:0] sum); endmodule\n"
    assert len(src) < MiB
    check = rtl.validate_interface(src, TASK)
    assert check.status is InterfaceStatus.UNSUPPORTED and check.observed_ports is None
    assert any("at most 9 digits" in d for d in check.diagnostics)


def test_nine_digit_bounds_are_still_read_and_compared():
    big = "module adder4(input [999999999:0] a, input [3:0] b, output [4:0] sum); endmodule\n"
    check = iface(big)
    assert check.status is InterfaceStatus.MISMATCH  # a definite range mismatch, not unsupported
    assert any("range [999999999:0], expected [3:0]" in d for d in check.diagnostics)


@pytest.mark.parametrize("src", [
    rb"module \adder4 (input [3:0] a, b, output [4:0] sum); assign sum = a + b; endmodule" + b"\n",
    rb"module \adder4(input [3:0] a, b, output [4:0] sum); endmodule" + b"\n",     # no space before '('
    rb"module \other (input [3:0] a); endmodule" + b"\n",
    rb"macromodule \adder4 ; endmodule" + b"\n",
], ids=["escaped-top", "escaped-no-space", "escaped-other-name", "escaped-macromodule"])
def test_escaped_module_names_are_unsupported_not_missing(src):
    """M2C-R1-I2 reproduction: '\\adder4' was reported as 'not declared' (mismatch)."""
    check = rtl.validate_interface(src, TASK)
    assert check.status is InterfaceStatus.UNSUPPORTED, check.diagnostics
    assert any("escaped module names" in d for d in check.diagnostics)
    assert not any("is not declared" in d for d in check.diagnostics)


def test_escaped_module_plus_another_module_is_still_multiple_modules():
    src = rb"module \adder4 (input a); endmodule" + b"\n" + HEADER.encode() + b"endmodule\n"
    assert rtl.validate_interface(src, TASK).status is InterfaceStatus.UNSUPPORTED


def test_no_module_and_wrong_top_controls_after_the_escape_fix():
    assert iface("This module adds a and b.\n").status is InterfaceStatus.MISMATCH
    assert iface("module adder5 (input [3:0] a, input [3:0] b, output [4:0] sum);\nendmodule\n").status \
        is InterfaceStatus.MISMATCH


def test_duplicate_detection_is_single_pass_and_correct_on_large_lists():
    """M2C-R1-I3: the check counted each name with list.count (quadratic). Assert
    correctness on a large list and that 4x the ports costs far less than the 16x a
    quadratic scan would (generous ratio, not a machine-specific time limit)."""
    import time

    def source(n, dupes=()):
        names = [f"p{i}" for i in range(n)] + list(dupes)
        return ("module adder4(input " + ", ".join(names) + "); endmodule\n").encode()

    check = rtl.validate_interface(source(20_000, dupes=("p7", "p19999", "p7")), TASK)
    dup = [d for d in check.diagnostics if "more than once" in d]
    assert check.status is InterfaceStatus.MISMATCH and dup == ["port 'p19999' is declared more than once",
                                                                "port 'p7' is declared more than once"]

    def timed(n):
        start = time.perf_counter()
        rtl.validate_interface(source(n), TASK)
        return time.perf_counter() - start

    timed(1000)  # warm up
    small, large = min(timed(10_000) for _ in range(3)), min(timed(40_000) for _ in range(3))
    assert large < 10 * max(small, 1e-3), (small, large)
