"""Candidate RTL admission screen (checker-interference restrictions).

The candidate is simulated in the same Icarus process as the trusted checker, so
it can, in principle, print a forged result line or write the checker's state.
Review finding M1-C1 showed a nonce-aware ``$display`` forgery; an upward
hierarchical reference (``tb_adder4.errors = 0``) forges a pass with no system
task at all. This screen rejects the constructs that give a design access to
anything outside its own ports:

* system tasks/functions other than ``$signed``, ``$unsigned`` and ``$clog2``,
  and any other use of ``$`` (so ``$`` inside identifiers is not supported);
* hierarchical (dotted) references, including generate-scope references;
* escaped identifiers (they can hide dots and comment markers);
* ``force``, ``release`` and ``defparam``;
* every compiler directive except ```timescale``.

Restricted supported subset (review M1-R2-N1). These rules define the RTL subset
the M1 harness admits. Some rejected constructs are legal, synthesizable Verilog
(for example a local generate-scope reference, ```default_nettype``, a ``$`` inside
an identifier, or an identifier such as ``enforce`` that ends in a forbidden
keyword). Rejection is a policy decision reported as
``candidate_policy_violation`` before compilation; it is not evidence of a
functional defect. The team must revisit this subset before benchmark evaluation.

Lexical alignment with Icarus (review M1-R2 C1). The screen must never treat as
comment or string text that Icarus compiles as code. Verified against Icarus
Verilog 13.0 (see docs/reviews/M1_HANDOFF_R2.md):

* a ``//`` comment ends at LF or CR (a lone CR, as well as CRLF); VT, FF, NEL and
  U+2028/U+2029 do not end it, so the screen does not treat them as line ends;
* a string literal must close on its own line. A raw CR/LF inside a string, or a
  backslash immediately followed by CR/LF (Icarus continues the string across
  LF, CR and CRLF), is rejected rather than emulated;
* ``$``, keyword and hierarchical-reference rules do not exempt a match because
  it follows a digit or identifier character: ``#0$display`` and
  ``#0tb.errors = 0`` lex as a number followed by the construct.

This is a conservative lexical screen for trusted team-authored fixtures. It is
NOT a sandbox and is not proven complete against every interference vector; it
does not restrict filesystem, network, CPU or memory use.
"""

from __future__ import annotations

import bisect
import itertools
import re
from typing import Callable, Iterator

ALLOWED_SYSTEM_FUNCTIONS = frozenset({"$signed", "$unsigned", "$clog2"})
ALLOWED_DIRECTIVES = frozenset({"timescale"})
FORBIDDEN_KEYWORDS = ("force", "release", "defparam")
MAX_REPORTED_VIOLATIONS = 20

# Characters Icarus 13.0 treats as ending a line (and a // comment).
_LINE_END_CHARS = "\r\n"
_IDENT_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_$")

_LINE_BREAK_RE = re.compile(r"\r\n|\r|\n")
_LINE_END_RE = re.compile(r"[\r\n]")
_DOLLAR_RE = re.compile(r"\$")
_SYSTEM_TOKEN_RE = re.compile(r"\$[A-Za-z0-9_]*")
_DIRECTIVE_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_$]*)?")
# A run of identifier/number characters (or ']') followed by a dot and a name.
# The run may start with a digit so "#0tb.errors" is caught; the lookbehind only
# anchors the run at its first character to keep the scan linear.
_HIER_RE = re.compile(r"(?:(?<![A-Za-z0-9_$])[A-Za-z0-9_$]+|\])\s*\.\s*[A-Za-z_$\\]")
_NAME_TAIL_RE = re.compile(r"[A-Za-z0-9_$.\[\]]*")
# No lookbehind: "#1force" lexes as a number followed by the keyword. This also
# rejects identifiers that merely end in a keyword (e.g. "enforce"); see above.
_KEYWORD_RE = re.compile(rf"({'|'.join(FORBIDDEN_KEYWORDS)})(?![A-Za-z0-9_$])")


def _line_lookup(text: str) -> Callable[[int], int]:
    """Map an offset to a 1-based line number; LF, CRLF and lone CR each end a line."""
    starts = [0] + [m.end() for m in _LINE_BREAK_RE.finditer(text)]
    return lambda pos: bisect.bisect_right(starts, pos)


def _blank_comments_and_strings(text: str, line: Callable[[int], int]) -> tuple[str, list[str]]:
    """Return ``text`` with comment and string contents replaced by spaces (CR
    and LF kept, so offsets and line numbers are preserved), plus lexical
    problems. One left-to-right pass, so comment markers inside strings and
    quotes inside comments are treated the way the Icarus lexer treats them."""
    out = list(text)
    problems: list[str] = []
    i, n = 0, len(text)

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] not in _LINE_END_CHARS:
                out[k] = " "

    def report(problem: str) -> None:
        # Keep one more than the cap so the caller knows more exist; the list
        # (and memory) stays bounded however many problems the input contains.
        if len(problems) <= MAX_REPORTED_VIOLATIONS:
            problems.append(problem)

    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            m = _LINE_END_RE.search(text, i)
            end = n if m is None else m.start()
            blank(i, end)
            i = end
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                report(f"line {line(i)}: unterminated block comment")
                blank(i, n)
                i = n
            else:
                blank(i, end + 2)
                i = end + 2
        elif c == '"':
            stop, problem = _scan_string(text, i)
            if problem:
                report(f"line {line(i)}: {problem}")
            blank(i, stop)
            i = stop
        else:
            i += 1
    return "".join(out), problems


def _scan_string(text: str, i: int) -> tuple[int, str | None]:
    """Scan the string literal opening at ``text[i]``. Return the offset after
    the part to blank, and a problem when the literal is unsupported. On a
    problem, scanning resumes at the line end, which is screened as code."""
    j, n = i + 1, len(text)
    while j < n:
        ch = text[j]
        if ch == '"':
            return j + 1, None
        if ch in _LINE_END_CHARS:
            return j, "string literal is not closed on its line"
        if ch == "\\" and j + 1 < n and text[j + 1] in _LINE_END_CHARS:
            return j + 1, "line continuation inside a string literal is not supported"
        j += 2 if ch == "\\" else 1
    return n, "string literal is not closed before end of file"


def _iter_violations(code: str, line: Callable[[int], int]) -> Iterator[str]:
    """Lazily yield violations so scanning stops once the reporting cap is hit."""
    for m in _DOLLAR_RE.finditer(code):
        p = m.start()
        token = _SYSTEM_TOKEN_RE.match(code, p).group(0)
        if p > 0 and code[p - 1] in _IDENT_CHARS:
            start = p - 1
            while start > 0 and code[start - 1] in _IDENT_CHARS:
                start -= 1
            yield (f"line {line(p)}: {token!r} directly after an identifier character or number "
                   f"({code[start:p] + token!r}) is not allowed; '$' is not supported inside identifiers")
        elif token not in ALLOWED_SYSTEM_FUNCTIONS:
            yield f"line {line(p)}: system task/function {token!r} is not allowed"
    for m in _DIRECTIVE_RE.finditer(code):
        name = m.group(1)
        if name not in ALLOWED_DIRECTIVES:
            yield f"line {line(m.start())}: compiler directive `{name or ''} is not allowed"
    for m in _HIER_RE.finditer(code):
        name = re.sub(r"\s+", "", m.group(0)) + _NAME_TAIL_RE.match(code, m.end()).group(0)
        yield f"line {line(m.start())}: hierarchical reference {name!r} is not allowed"
    for m in _KEYWORD_RE.finditer(code):
        yield f"line {line(m.start())}: '{m.group(1)}' is not allowed"
    if "\\" in code:
        yield f"line {line(code.index(chr(92)))}: escaped identifiers are not allowed"


def screen_candidate_rtl(source: bytes) -> list[str]:
    """Return human-readable policy violations; an empty list means admitted.

    ``source`` must be the exact bytes that will be compiled (no line-ending
    normalization). At most ``MAX_REPORTED_VIOLATIONS`` are listed, followed by
    one marker entry if more exist, so artifacts and CLI output stay bounded."""
    try:
        text = source.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"candidate is not valid UTF-8 ({exc.reason} at byte {exc.start})"]
    if "\x00" in text:
        return ["candidate contains NUL bytes"]

    line = _line_lookup(text)
    code, lexical_problems = _blank_comments_and_strings(text, line)
    violations: list[str] = []
    for violation in itertools.chain(lexical_problems, _iter_violations(code, line)):
        if len(violations) >= MAX_REPORTED_VIOLATIONS:
            violations.append(f"further violations not listed (limit {MAX_REPORTED_VIOLATIONS})")
            break
        violations.append(violation)
    return violations


# =============================================================================
# M2-C: response extraction and ANSI-only interface checks (generation schema "1")
# =============================================================================
#
# Pure functions over provider responses and candidate bytes: no I/O, no tool
# runs, no rewriting. Statuses and category maps are the adopted M2-A contract
# (models.ExtractionStatus / InterfaceStatus, DECISIONS section 7, M2-P3).
# The M1 admission screen above is unchanged and still runs separately on the
# exact candidate bytes; the interface check never takes over its job, so a
# policy violation stays fail / candidate_policy_violation.

import collections  # noqa: E402

from verilog_copilot import models as _m  # noqa: E402  (additive section; models never imports rtl)

EXTRACTOR_VERSION = "m2c-1"
INTERFACE_CHECKER_VERSION = "m2c-1"
SUPPORTED_FENCE_LANGUAGES = frozenset({"", "verilog"})

_LINE_RE_B = re.compile(rb"\r\n|\n|\r")
_FENCE_RE_B = re.compile(rb"```(?P<info>[^\r\n]*)")


def _diagnostics(items: list[str]) -> tuple[str, ...]:
    cap = _m.MAX_GENERATION_DIAGNOSTICS
    if len(items) <= cap:
        return tuple(items)
    return tuple(items[:cap]) + (f"further diagnostics not listed (limit {cap})",)


def _extraction(status: _m.ExtractionStatus, *diagnostics: str, method: _m.ExtractionMethod = None,
                span: tuple[int, int] | None = None, data: bytes | None = None) -> _m.ExtractionResult:
    if span is None:
        return _m.ExtractionResult(status, _m.ExtractionMethod.NONE, EXTRACTOR_VERSION, None, None, None, None,
                                   _diagnostics(list(diagnostics)))
    return _m.ExtractionResult(status, method, EXTRACTOR_VERSION, span[0], span[1], _m.sha256_bytes(data),
                               len(data), _diagnostics(list(diagnostics)))


def _lines(raw: bytes) -> list[tuple[int, int, int]]:
    """(start, content_end, next_start) for each line; LF, CRLF and lone CR end a
    line, consistent with the M1 lexer."""
    out, pos = [], 0
    for m in _LINE_RE_B.finditer(raw):
        out.append((pos, m.start(), m.end()))
        pos = m.end()
    if pos < len(raw):
        out.append((pos, len(raw), len(raw)))
    return out


def extract_rtl(response: _m.GenerationResponse, *, max_response_bytes: int,
                max_candidate_bytes: int) -> _m.ExtractionResult:
    """Locate the candidate RTL inside a provider response without changing it.

    Supported forms (adopted M2-P3): the whole response as raw RTL, or exactly one
    fenced block opened by a column-0 ```` ``` ```` line tagged ``verilog`` or
    untagged and closed by a bare ```` ``` ```` line. The candidate is exactly
    ``raw_text.encode('utf-8')[span_start:span_end]``; surrounding prose is
    excluded only by offsets. Line endings and every other byte are preserved.

    Responses the provider stage must classify (error, truncated by length,
    over ``max_response_bytes``, or internally inconsistent) return ``not_run``
    with no candidate; their category comes from ``models.classify_response``."""
    if response.status is not _m.ResponseStatus.OK or not isinstance(response.raw_text, str):
        return _extraction(_m.ExtractionStatus.NOT_RUN, "provider returned no response text")
    try:
        raw = response.raw_text.encode("utf-8")
    except UnicodeEncodeError as exc:
        return _extraction(_m.ExtractionStatus.INVALID_ENCODING,
                           f"response text is not encodable as UTF-8 ({exc.reason} at {exc.start})")
    problems = _m.check_response(response)
    if problems:
        return _extraction(_m.ExtractionStatus.NOT_RUN, "response record is inconsistent: " + "; ".join(problems))
    category = _m.classify_response(response, max_response_bytes)
    if category is not None:
        return _extraction(_m.ExtractionStatus.NOT_RUN,
                           f"response classified at the provider stage as {category.value}; nothing extracted")
    if b"\x00" in raw:
        return _extraction(_m.ExtractionStatus.INVALID_ENCODING, "response contains NUL bytes")
    if raw.startswith(b"\xef\xbb\xbf"):
        return _extraction(_m.ExtractionStatus.INVALID_ENCODING, "response starts with a UTF-8 byte-order mark")
    if not raw.strip():
        return _extraction(_m.ExtractionStatus.EMPTY_RESPONSE, "response is empty or whitespace only")

    lines = _lines(raw)
    fences = []  # (line index, info string)
    for idx, (start, end, _) in enumerate(lines):
        line = raw[start:end]
        stripped = line.lstrip(b" \t")
        if stripped.startswith((b"```", b"~~~")):
            if stripped != line or not line.startswith(b"```"):  # indented, or a ~~~ fence
                return _extraction(_m.ExtractionStatus.MALFORMED_FENCE,
                                   f"line {idx + 1}: only column-0 ``` fences are supported")
            if line.startswith(b"````"):
                return _extraction(_m.ExtractionStatus.MALFORMED_FENCE,
                                   f"line {idx + 1}: fences of four or more backticks are not supported")
            info = _FENCE_RE_B.match(line).group("info").rstrip(b" \t")
            fences.append((idx, info))

    if not fences:
        if len(raw) > max_candidate_bytes:
            return _extraction(_m.ExtractionStatus.TOO_LARGE,
                               f"raw candidate is {len(raw)} bytes, above the {max_candidate_bytes}-byte limit")
        return _extraction(_m.ExtractionStatus.OK, method=_m.ExtractionMethod.RAW, span=(0, len(raw)), data=raw)
    if len(fences) % 2:
        return _extraction(_m.ExtractionStatus.MALFORMED_FENCE, f"{len(fences)} fence lines: a block is not closed")
    blocks = [(fences[k], fences[k + 1]) for k in range(0, len(fences), 2)]
    for (_, _), (close_idx, close_info) in blocks:
        if close_info:
            return _extraction(_m.ExtractionStatus.MALFORMED_FENCE,
                               f"line {close_idx + 1}: a closing fence cannot carry an info string")
    if len(blocks) > 1:
        return _extraction(_m.ExtractionStatus.MULTIPLE_BLOCKS,
                           f"{len(blocks)} fenced blocks; extraction never picks one")
    (open_idx, info), (close_idx, _) = blocks[0]
    try:
        language = info.decode("ascii")
    except UnicodeDecodeError:
        language = None
    if language not in SUPPORTED_FENCE_LANGUAGES:
        shown = info.decode("utf-8", "replace")[:40]
        return _extraction(_m.ExtractionStatus.UNSUPPORTED_FENCE_LANGUAGE,
                           f"fence language {shown!r} is not supported (use ```verilog or an untagged fence)")
    span = (lines[open_idx][2], lines[close_idx][0])
    body = raw[span[0]:span[1]]
    if not body.strip():
        return _extraction(_m.ExtractionStatus.EMPTY_RESPONSE, "the fenced block is empty")
    if len(body) > max_candidate_bytes:
        return _extraction(_m.ExtractionStatus.TOO_LARGE,
                           f"candidate is {len(body)} bytes, above the {max_candidate_bytes}-byte limit")
    return _extraction(_m.ExtractionStatus.OK, method=_m.ExtractionMethod.FENCED, span=span, data=body)


def extracted_bytes(response: _m.GenerationResponse, result: _m.ExtractionResult) -> bytes:
    """The exact candidate bytes for an ``ok`` extraction, re-verified against the
    recorded span and hash. Raises ValueError otherwise."""
    if result.status is not _m.ExtractionStatus.OK or not isinstance(response.raw_text, str):
        raise ValueError("no extracted candidate")
    problems = _m.check_extraction(result, response.raw_text)
    if problems:
        raise ValueError("; ".join(problems))
    return response.raw_text.encode("utf-8")[result.span_start:result.span_end]


# --- ANSI-only interface check ------------------------------------------------------

_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<directive>`[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<escaped>\\\S+)
  | (?P<system>\$[A-Za-z0-9_$]*)
  | (?P<ident>[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<number>\d[\d_]*(?:\.\d+)?(?:'[sS]?[bBoOdDhH][0-9a-fA-FxXzZ?_]+)?|'[sS]?[bBoOdDhH][0-9a-fA-FxXzZ?_]+)
  | (?P<attr>\(\*)
  | (?P<punct>.)
""", re.X | re.S)
_DIRECTIONS = {"input": _m.PortDirection.INPUT, "output": _m.PortDirection.OUTPUT, "inout": _m.PortDirection.INOUT}
_SUPPORTED_NET_TYPES = frozenset({"wire", "reg"})
_OTHER_TYPES = frozenset({"tri", "tri0", "tri1", "wand", "wor", "triand", "trior", "trireg", "supply0", "supply1",
                          "uwire", "integer", "real", "realtime", "time", "logic", "bit", "var", "unsigned",
                          "byte", "shortint", "int", "longint"})
_SIMPLE_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# Range bounds: plain decimal, at most 9 digits, checked before int() so a huge
# literal can never reach integer conversion (review M2C-R1-I1).
MAX_RANGE_DIGITS = 9
_DECIMAL_RE = re.compile(r"\d{1,%d}" % MAX_RANGE_DIGITS)


class _Unsupported(Exception):
    pass


def _tokens(code: str) -> list[tuple[str, str, int]]:
    out = []
    for m in _TOKEN_RE.finditer(code):
        if m.lastgroup != "ws":
            out.append((m.lastgroup, m.group(), m.start()))
    return out


def _parse_port_item(item: list[tuple[str, str, int]], previous: _m.PortSpec | None) -> _m.PortSpec:
    texts = [t for _, t, _ in item]
    if not texts:
        raise _Unsupported("empty entry in the port list")
    if any(kind == "attr" for kind, _, _ in item):
        raise _Unsupported("attributes in the port list are not supported")
    if texts[0] not in _DIRECTIONS:
        if len(item) == 1 and item[0][0] == "ident":
            if previous is None:
                raise _Unsupported("non-ANSI port list (ports declared outside the header) is not supported")
            return _check_name(texts[0], _m.PortSpec(texts[0], previous.direction, previous.signed,
                                                    previous.msb, previous.lsb))
        raise _Unsupported(f"cannot read port entry {' '.join(texts)[:60]!r}")
    direction, k, signed, msb, lsb = _DIRECTIONS[texts[0]], 1, False, None, None
    if k < len(texts) and texts[k] in _SUPPORTED_NET_TYPES:
        k += 1
    if k < len(texts) and texts[k] in _OTHER_TYPES:
        raise _Unsupported(f"port type {texts[k]!r} is outside the supported subset (wire or reg)")
    if k < len(texts) and texts[k] == "signed":
        signed, k = True, k + 1
    if k < len(texts) and texts[k] == "[":
        if k + 4 >= len(texts) or texts[k + 2] != ":" or texts[k + 4] != "]" \
                or not _DECIMAL_RE.fullmatch(texts[k + 1]) or not _DECIMAL_RE.fullmatch(texts[k + 3]):
            raise _Unsupported(f"port ranges must be constant decimal [msb:lsb] with at most "
                               f"{MAX_RANGE_DIGITS} digits per bound")
        msb, lsb, k = int(texts[k + 1]), int(texts[k + 3]), k + 5
        if k < len(texts) and texts[k] == "[":
            raise _Unsupported("multiple packed dimensions are not supported")
    if k != len(texts) - 1:
        raise _Unsupported(f"cannot read port declaration {' '.join(texts)[:60]!r}")
    return _check_name(texts[k], _m.PortSpec(texts[k], direction, signed, msb, lsb))


def _check_name(name: str, port: _m.PortSpec) -> _m.PortSpec:
    if not _SIMPLE_NAME_RE.fullmatch(name):
        raise _Unsupported(f"port name {name!r} is not a simple identifier")
    return port


def _split_ports(tokens, start: int) -> tuple[list[list[tuple[str, str, int]]], int]:
    """Split ``( ... )`` starting at ``tokens[start] == '('``; return items and the
    index after the closing parenthesis."""
    items, current, depth, i = [], [], 0, start + 1
    while i < len(tokens):
        kind, text, _ = tokens[i]
        if text == "(":
            depth += 1
        elif text == ")":
            if depth == 0:
                if current or items:
                    items.append(current)
                return items, i + 1
            depth -= 1
        elif text == "," and depth == 0:
            items.append(current)
            current = []
            i += 1
            continue
        if kind == "directive":
            raise _Unsupported(f"compiler directive {text} in the module header is not supported")
        current.append(tokens[i])
        i += 1
    raise _Unsupported("the port list is not closed")


def _parse_module(tokens, i: int, notes: list[str]) -> tuple[dict, int]:
    """Parse the module starting at ``tokens[i]`` (``module``). Returns a record
    and the index after its ``endmodule`` (or the end of input)."""
    rec = {"name": tokens[i + 1][1], "ports": None, "unsupported": []}
    if tokens[i][1] == "macromodule":
        rec["unsupported"].append("macromodule is not supported")
    j = i + 2
    try:
        if tokens[j][1] == "#":
            raise _Unsupported("parameter port lists are not supported (unparameterized modules only)")
        if tokens[j][1] == ";":
            rec["ports"], j = [], j + 1
        else:
            items, j = _split_ports(tokens, j)
            ports, previous = [], None
            for item in items:
                previous = _parse_port_item(item, previous)
                ports.append(previous)
            rec["ports"] = ports
            if j >= len(tokens) or tokens[j][1] != ";":
                raise _Unsupported("expected ';' after the port list")
            j += 1
    except _Unsupported as exc:
        rec["unsupported"].append(str(exc))
        while j < len(tokens) and tokens[j][1] != ";":
            j += 1
        j += 1
    except IndexError:
        rec["unsupported"].append("the module header is incomplete")
        return rec, len(tokens)
    depth = 0  # function/task nesting, where input/output declarations are legal
    while j < len(tokens):
        text = tokens[j][1]
        if text == "endmodule":
            return rec, j + 1
        if text in ("module", "macromodule"):
            rec["unsupported"].append("a nested or second module declaration is not supported")
        elif text in ("function", "task"):
            depth += 1
        elif text in ("endfunction", "endtask"):
            depth = max(0, depth - 1)
        elif text == "parameter":
            rec["unsupported"].append("body 'parameter' makes the module parameterized (use localparam)")
        elif text in _DIRECTIONS and depth == 0:
            rec["unsupported"].append("port declarations in the module body (non-ANSI style) are not supported")
        j += 1
    notes.append("no endmodule found; left to the compiler")
    return rec, j


def _compare_ports(expected: tuple[_m.PortSpec, ...], observed: list[_m.PortSpec]) -> list[str]:
    problems = []
    names = [p.name for p in observed]
    counts = collections.Counter(names)  # single pass (review M2C-R1-I3)
    for name in sorted(n for n, c in counts.items() if c > 1):
        problems.append(f"port {name!r} is declared more than once")
    by_name = {p.name: p for p in observed}
    want = {p.name: p for p in expected}
    for name in [p.name for p in expected if p.name not in by_name]:
        problems.append(f"missing port {name!r}")
    for name in [p.name for p in observed if p.name not in want]:
        problems.append(f"unexpected port {name!r}")
    for exp in expected:
        got = by_name.get(exp.name)
        if got is None:
            continue
        if got.direction is not exp.direction:
            problems.append(f"port {exp.name!r}: direction {got.direction.value}, expected {exp.direction.value}")
        if (got.msb, got.lsb) != (exp.msb, exp.lsb):
            problems.append(f"port {exp.name!r}: range {_range(got)}, expected {_range(exp)}")
        if got.signed is not exp.signed:
            problems.append(f"port {exp.name!r}: {'signed' if got.signed else 'unsigned'}, expected "
                            f"{'signed' if exp.signed else 'unsigned'}")
    return list(dict.fromkeys(problems))


def _range(port: _m.PortSpec) -> str:
    return "scalar" if port.msb is None else f"[{port.msb}:{port.lsb}]"


def _scan_modules(candidate: object) -> tuple[list[str] | None, list[dict], list[str]]:
    """The module declarations of a candidate, shared by ``validate_interface`` and
    ``observe_interface``. Returns ``(refusal, modules, notes)``: ``refusal`` is the
    diagnostic list when the bytes cannot be read at all (then nothing was parsed)."""
    if not isinstance(candidate, bytes):
        return ["candidate must be bytes"], [], []
    try:
        text = candidate.decode("utf-8")
    except UnicodeDecodeError:
        return ["candidate is not valid UTF-8"], [], []
    if "\x00" in text:
        return ["candidate contains NUL bytes"], [], []
    notes: list[str] = []
    code, lexical = _blank_comments_and_strings(text, _line_lookup(text))
    notes.extend(lexical)
    tokens = _tokens(code)

    modules, i, stray = [], 0, False
    while i < len(tokens):
        kind, value, pos = tokens[i]
        if kind == "directive":
            end = _LINE_END_RE.search(code, pos)
            stop = len(code) if end is None else end.start()
            while i < len(tokens) and tokens[i][2] < stop:
                i += 1
            continue
        is_decl = (value in ("module", "macromodule") and i + 2 < len(tokens) and tokens[i + 1][0] == "ident"
                   and tokens[i + 2][1] in ("(", ";", "#"))
        if is_decl:
            rec, i = _parse_module(tokens, i, notes)
            modules.append(rec)
            continue
        if value in ("module", "macromodule") and i + 1 < len(tokens) and tokens[i + 1][0] == "escaped":
            # An escaped name (e.g. "\adder4 ") may denote the required top module, so
            # it is a declaration outside the subset, never "missing" (review M2C-R1-I2).
            modules.append({"name": tokens[i + 1][1], "ports": None, "escaped": True,
                            "unsupported": ["escaped module names are not supported"]})
            i += 2
            while i < len(tokens) and tokens[i][1] != "endmodule":
                i += 1
            i += 1
            continue
        if not stray:
            notes.append(f"text outside a module declaration near {value[:20]!r}; left to the compiler")
            stray = True
        i += 1

    return None, modules, notes


def validate_interface(candidate: bytes, task: _m.TaskSpec) -> _m.InterfaceCheck:
    """Compare the candidate's declared module interface with the public task.

    ``ok``: exactly one module named ``task.top_module`` whose ANSI header declares
    exactly the task's ports (direction, range orientation, signedness). It says
    nothing about behavior or synthesizability. ``mismatch``: a definite
    difference, including no module declaration at all. ``unsupported``: a legal
    form outside the adopted subset (parameters, non-ANSI or mixed ports,
    non-constant ranges, other port types, multiple modules, ...).

    Body contents are not parsed: body syntax errors stay for the compiler, and
    constructs the M1 admission screen rejects (system tasks, directives other
    than `timescale, force/defparam, ...) are left to that screen."""
    expected_ports = tuple(task.ports)

    def result(status, diagnostics, observed_top=None, observed_ports=None):
        return _m.InterfaceCheck(status, task.top_module, expected_ports, observed_top, observed_ports,
                                 _diagnostics(diagnostics))

    if _m.is_open_interface_task(task):
        # demo_v1 §3.2: nothing to compare with; the model-selected reading is observe_interface's.
        return result(_m.InterfaceStatus.UNSUPPORTED,
                      ["the task declares no ports (a model-selected interface); it is read by observe_interface, "
                       "not compared"])
    refusal, modules, notes = _scan_modules(candidate)
    if refusal is not None:
        return result(_m.InterfaceStatus.UNSUPPORTED, refusal)

    if not modules:
        return result(_m.InterfaceStatus.MISMATCH, [f"required top module {task.top_module!r} is not declared"] + notes)
    if len(modules) > 1:
        names = ", ".join(repr(r["name"]) for r in modules[:5])
        return result(_m.InterfaceStatus.UNSUPPORTED,
                      [f"{len(modules)} module declarations ({names}); one module only"] + notes)
    rec = modules[0]
    ports = tuple(rec["ports"]) if rec["ports"] is not None and not rec["unsupported"] else None
    if rec.get("escaped"):
        return result(_m.InterfaceStatus.UNSUPPORTED, rec["unsupported"] + notes, None, None)
    if rec["name"] != task.top_module:
        return result(_m.InterfaceStatus.MISMATCH,
                      [f"top module is {rec['name']!r}, expected {task.top_module!r}"] + rec["unsupported"] + notes,
                      rec["name"], ports)
    if rec["unsupported"]:
        return result(_m.InterfaceStatus.UNSUPPORTED, rec["unsupported"] + notes, rec["name"], None)
    problems = _compare_ports(expected_ports, rec["ports"])
    if problems:
        return result(_m.InterfaceStatus.MISMATCH, problems + notes, rec["name"], ports)
    if [p.name for p in rec["ports"]] != [p.name for p in expected_ports]:
        notes.append("port order differs from the task (ports are connected by name)")
    return result(_m.InterfaceStatus.OK, notes, rec["name"], ports)


# --- Model-selected interfaces (contract demo_v1 §5.2; slice V1-C1) -----------------------------
# observe-1 reads the interface the model chose for a task that declares no ports. It
# shares validate_interface's scan and accepts exactly what a user could have declared
# in a custom specification (custom_spec v1 §2.3), so an ``ok`` reading could be written
# down as a valid declared record. Any change to its results is a new checker version.
OBSERVE_CHECKER_VERSION = "observe-1"
OBSERVE_MAX_PORTS = 32            # = custom_spec.MAX_PORTS (pinned by test)
OBSERVE_MAX_MSB = 63              # = custom_spec.MAX_MSB
OBSERVE_MAX_NAME_CHARS = 64       # = custom_spec.MAX_IDENTIFIER_CHARS


def format_port(port: _m.PortSpec) -> str:
    """One port as a header declaration would read: ``output signed [7:0] y``."""
    rng = "" if port.msb is None else f"[{port.msb}:{port.lsb}] "
    return f"{port.direction.value} {'signed ' if port.signed else ''}{rng}{port.name}"


def _outside_subset(top_module: str, ports: list[_m.PortSpec]) -> list[str]:
    problems = []
    if not ports:
        problems.append("the module declares no ports")
    if len(ports) > OBSERVE_MAX_PORTS:
        problems.append(f"{len(ports)} ports (at most {OBSERVE_MAX_PORTS})")
    for port in ports:
        if port.direction is _m.PortDirection.INOUT:
            problems.append(f"port {port.name!r} is inout")
        if port.msb is not None and not (port.lsb == 0 and 1 <= port.msb <= OBSERVE_MAX_MSB):
            problems.append(f"port {port.name!r} has range {_range(port)} (only [N:0] with N from 1 to "
                            f"{OBSERVE_MAX_MSB})")
        if len(port.name) > OBSERVE_MAX_NAME_CHARS:
            problems.append(f"a port name is longer than {OBSERVE_MAX_NAME_CHARS} characters")
        elif port.name in _m.VERILOG_2005_KEYWORDS:
            problems.append(f"port {port.name!r} is a Verilog-2005 keyword")
        elif port.name == top_module:
            problems.append(f"port {port.name!r} has the module's name")
    if ports and not any(p.direction is _m.PortDirection.OUTPUT for p in ports):
        problems.append("the module declares no output")
    return list(dict.fromkeys(problems))


def observe_interface(candidate: bytes, top_module: str) -> _m.InterfaceCheck:
    """Read the interface a model chose (checker ``observe-1``) for a task with no
    declared ports. ``expected_ports`` is always ``()``.

    ``ok``: exactly one module named ``top_module`` whose ANSI header declares 1-32
    input/output ports, each scalar or ``[N:0]`` with 1 <= N <= 63, with simple,
    non-keyword names (at most 64 characters) other than the module's, and at least
    one output. Its diagnostic names every observed port in header order, so a stored
    stage message records exactly what was read. ``mismatch``: no module, another
    module name, or a port declared twice. ``unsupported``: anything outside that
    form, including everything ``validate_interface`` calls unsupported.

    An ``ok`` reading is a readable interface the model chose: never a user-approved
    interface and never evidence of correct behavior."""

    def result(status, diagnostics, observed_top=None, observed_ports=None):
        return _m.InterfaceCheck(status, top_module, (), observed_top, observed_ports, _diagnostics(diagnostics))

    refusal, modules, notes = _scan_modules(candidate)
    if refusal is not None:
        return result(_m.InterfaceStatus.UNSUPPORTED, refusal)
    if not modules:
        return result(_m.InterfaceStatus.MISMATCH, [f"required top module {top_module!r} is not declared"] + notes)
    if len(modules) > 1:
        names = ", ".join(repr(r["name"]) for r in modules[:5])
        return result(_m.InterfaceStatus.UNSUPPORTED,
                      [f"{len(modules)} module declarations ({names}); one module only"] + notes)
    rec = modules[0]
    if rec.get("escaped"):
        return result(_m.InterfaceStatus.UNSUPPORTED, rec["unsupported"] + notes)
    ports = tuple(rec["ports"]) if rec["ports"] is not None and not rec["unsupported"] else None
    if rec["name"] != top_module:
        return result(_m.InterfaceStatus.MISMATCH,
                      [f"top module is {rec['name']!r}, expected {top_module!r}"] + rec["unsupported"] + notes,
                      rec["name"], ports)
    if rec["unsupported"]:
        return result(_m.InterfaceStatus.UNSUPPORTED, rec["unsupported"] + notes, rec["name"], None)
    counts = collections.Counter(p.name for p in ports)
    repeated = [f"port {name!r} is declared more than once" for name in sorted(n for n, c in counts.items() if c > 1)]
    if repeated:
        return result(_m.InterfaceStatus.MISMATCH, repeated + notes, rec["name"], ports)
    outside = _outside_subset(top_module, list(ports))
    if outside:
        return result(_m.InterfaceStatus.UNSUPPORTED,
                      ["the model-selected interface is outside the supported port form: " + "; ".join(outside[:8])
                       + (f"; and {len(outside) - 8} more" if len(outside) > 8 else "")] + notes,
                      rec["name"], ports)
    listed = ", ".join(format_port(p) for p in ports)
    return result(_m.InterfaceStatus.OK,
                  [f"model-selected interface ({OBSERVE_CHECKER_VERSION}): {len(ports)} "
                   f"port{'s' if len(ports) != 1 else ''}: {listed}; not compared with any declaration"] + notes,
                  rec["name"], ports)


def read_interface(candidate: bytes, task: _m.TaskSpec) -> _m.InterfaceCheck:
    """The interface reading a live task calls for (demo_v1 §5, slice V1-C2): a model-selected
    task (``models.is_open_interface_task``) is read by ``observe_interface`` (``observe-1``);
    every other task is compared by ``validate_interface``, exactly as before. The live
    service and the live inspector both use this one dispatcher, so a stored reading is
    re-derived by the same rule that produced it. The offline controllers keep calling
    ``validate_interface`` directly: they only run registry tasks."""
    if _m.is_open_interface_task(task):
        return observe_interface(candidate, task.top_module)
    return validate_interface(candidate, task)
