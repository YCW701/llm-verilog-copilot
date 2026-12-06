"""User-described circuit specifications, version 1 (L7 slice C1a).

Contract: ``docs/contracts/custom_spec_v1/README.md`` §2. A ``CustomSpec`` is a
user-written description plus a user-declared module name and ports. It becomes
a public ``TaskSpec`` with the id ``custom-<16 hex>`` for the live
**generate-only** path. No checker exists for such a task, so nothing derived
from it is ever compiled, simulated or verified.

One semantic validator, two adapters:

- ``validate(record)`` checks the exact six-key record (§2.2, §2.3) and returns
  a frozen ``CustomSpec``;
- ``from_record_json(data)`` is the spec-file adapter: strict JSON, the
  description must already be canonical;
- ``from_form(fields)`` is the webpage adapter: it canonicalizes the
  description and parses the port text with the fixed line grammar.

``from_task_spec(task)`` rebuilds and re-checks a spec from a stored public
task (contract §6.4).

Errors are ``CustomSpecError`` with structured ``SpecProblem`` entries
``(field, code, message)``. Messages are fixed text plus indexes and line
numbers; they never repeat the rejected value. Code ``credential`` or
``unsafe_text`` tells a caller that the field must be cleared, not shown again
(contract §8.3).

Imports are limited to the standard library, ``models`` and the pure credential
scan ``live_models.secret_like_problems`` (contract §2.1). No verification,
checker, tool, storage, fixture or SDK module is imported. The strict JSON rules
of ``repair_storage.parse_strict_json`` are reproduced here, because that
module performs file I/O and is outside this boundary.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping

from verilog_copilot.live_models import secret_like_problems
from verilog_copilot.models import (
    CUSTOM_TASK_ID_RE,
    CUSTOM_V2_TASK_REVISION,
    VERILOG_2005_KEYWORDS,
    PortDirection,
    PortSpec,
    TaskSpec,
    canonical_json_bytes,
    check_task_spec,
    is_custom_task_id,
    sha256_bytes,
)

CUSTOM_SPEC_VERSION = "1"
CUSTOM_TASK_PREFIX = "custom-"
CUSTOM_TASK_REVISION = "u1"
CUSTOM_LANGUAGE_PROFILE = "verilog-2005"
CUSTOM_CONSTRAINTS = ("Verilog-2005 RTL", "single module, no parameters")

# Common semantic limits (§2.2, §2.3), whichever wire form is used.
MAX_PORTS = 32
MAX_IDENTIFIER_CHARS = 64
MAX_MSB = 63
MAX_DESCRIPTION_CHARS = 2000
MAX_DESCRIPTION_BYTES = 4000
# Transport caps (§2.2, §4.1, §8.2); they only bound reading.
MAX_SPEC_FILE_BYTES = 32 * 1024
MAX_PORT_TEXT_BYTES = 4096

# The custom prompt's marker lines (§5). prompts.py holds the same two strings;
# a test pins that they are equal.
DESCRIPTION_MARKERS = ("BEGIN USER DESCRIPTION", "END USER DESCRIPTION")

RECORD_KEYS = frozenset({"custom_spec_version", "description", "top_module", "ports", "clock", "reset"})
PORT_KEYS = frozenset({"name", "direction", "signed", "msb", "lsb"})
FORM_FIELDS = ("description", "top_module", "ports", "clock", "reset")

# The IEEE 1364-2005 keyword set now lives in ``models`` (shared with ``rtl``); the name is re-exported.

_IDENT_RE = re.compile(rf"[A-Za-z_][A-Za-z0-9_]{{0,{MAX_IDENTIFIER_CHARS - 1}}}")
_TASK_ID_RE = CUSTOM_TASK_ID_RE  # the earlier private name; the pattern now lives in models
# The normative port-line grammar (§2.3): linear, no nested quantifiers.
PORT_LINE_RE = re.compile(
    r"^[ \t]*(input|output)[ \t]+(signed[ \t]+)?(\[([1-9]|[1-5][0-9]|6[0-3]):0\][ \t]*)?"
    r"([A-Za-z_][A-Za-z0-9_]{0,63})[ \t]*[,;]?[ \t]*$")
_MAX_INT_DIGITS = 20  # as repair_storage.parse_strict_json
_MAX_LINE_PROBLEMS = 8  # port-text lines reported individually; the rest are counted

# Problem codes. CREDENTIAL and UNSAFE_TEXT mean the field must be cleared, not
# shown again (§8.3); INVALID values are display-safe.
CREDENTIAL = "credential"
UNSAFE_TEXT = "unsafe_text"
INVALID = "invalid"


@dataclass(frozen=True)
class SpecProblem:
    """One refusal reason. ``message`` never contains the rejected value."""

    field: str
    code: str
    message: str


class CustomSpecError(ValueError):
    """The specification is refused. ``problems`` lists every reason found."""

    def __init__(self, problems: list[SpecProblem]) -> None:
        super().__init__("; ".join(p.message for p in problems))
        self.problems = problems

    def fields_to_clear(self) -> frozenset[str]:
        """Fields whose submitted text must not be shown again (§8.3)."""
        return frozenset(p.field for p in self.problems if p.code in (CREDENTIAL, UNSAFE_TEXT))


@dataclass(frozen=True)
class CustomSpec:
    """A validated custom specification. Build it only through ``validate`` or
    one of the adapters; the methods derive the record, hash, id and task."""

    description: str
    top_module: str
    ports: tuple[PortSpec, ...]
    clock: str | None
    reset: str | None

    def to_record(self) -> dict[str, Any]:
        """The six-key record of §2.2, ports in declared order, nulls explicit."""
        return {
            "custom_spec_version": CUSTOM_SPEC_VERSION,
            "description": self.description,
            "top_module": self.top_module,
            "ports": [{"name": p.name, "direction": p.direction.value, "signed": p.signed,
                       "msb": p.msb, "lsb": p.lsb} for p in self.ports],
            "clock": self.clock,
            "reset": self.reset,
        }

    def canonical_bytes(self) -> bytes:
        """The canonical record bytes: hashed, and written to a spec file (§4.1)."""
        return canonical_json_bytes(self.to_record())

    def spec_sha256(self) -> str:
        return sha256_bytes(self.canonical_bytes())

    def task_id(self) -> str:
        return CUSTOM_TASK_PREFIX + self.spec_sha256()[:16]

    def to_task_spec(self) -> TaskSpec:
        """The derived public task (§2.4)."""
        task = TaskSpec(task_id=self.task_id(), revision=CUSTOM_TASK_REVISION, description=self.description,
                        top_module=self.top_module, ports=self.ports, language_profile=CUSTOM_LANGUAGE_PROFILE,
                        parameters=(), clock=self.clock, reset=self.reset, constraints=CUSTOM_CONSTRAINTS)
        if check_task_spec(task):  # unreachable for a validated spec; never return a bad task
            raise CustomSpecError([SpecProblem("record", INVALID, "the derived task is not a valid public task")])
        return task


def canonicalize_description(text: str) -> str:
    """CRLF and lone CR become LF, then ``str.strip()``; nothing else changes."""
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


# --- field checks ---------------------------------------------------------------


def _is_unsafe(text: str, allowed: str) -> bool:
    """A lone surrogate or a control character (C0, DEL, C1) outside ``allowed``."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return True
    return any((ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F) and c not in allowed for c in text)


def _safety_problems(field: str, label: str, text: str, allowed: str) -> list[SpecProblem]:
    if secret_like_problems(text):
        return [SpecProblem(field, CREDENTIAL, f"{label} looks like it contains a credential")]
    if _is_unsafe(text, allowed):
        return [SpecProblem(field, UNSAFE_TEXT, f"{label} contains control characters or invalid Unicode")]
    return []


def _description_problems(value: object) -> list[SpecProblem]:
    field = "description"
    if not isinstance(value, str):
        return [SpecProblem(field, INVALID, "description must be a string")]
    problems = _safety_problems(field, "description", value, "\n\r\t")
    if problems:
        return problems
    if canonicalize_description(value) != value:
        return [SpecProblem(field, INVALID, "description is not canonical: use LF line endings and no "
                                            "leading or trailing whitespace")]
    if not value:
        return [SpecProblem(field, INVALID, "description is empty")]
    if len(value) > MAX_DESCRIPTION_CHARS:
        problems.append(SpecProblem(field, INVALID, f"description is longer than {MAX_DESCRIPTION_CHARS} "
                                                    "characters"))
    if len(value.encode("utf-8")) > MAX_DESCRIPTION_BYTES:
        problems.append(SpecProblem(field, INVALID, f"description is longer than {MAX_DESCRIPTION_BYTES} "
                                                    "UTF-8 bytes"))
    # splitlines() also splits on U+2028/U+2029 and the other Unicode line breaks,
    # so a marker cannot hide between characters that pass the control check.
    if any(line.strip() in DESCRIPTION_MARKERS for line in value.splitlines()):
        problems.append(SpecProblem(field, INVALID, "description contains a reserved marker line "
                                                    "(BEGIN/END USER DESCRIPTION)"))
    return problems


def _identifier_problems(field: str, label: str, value: object) -> list[SpecProblem]:
    if not isinstance(value, str):
        return [SpecProblem(field, INVALID, f"{label} must be a string")]
    problems = _safety_problems(field, label, value, "")
    if problems:
        return problems
    if not _IDENT_RE.fullmatch(value):
        return [SpecProblem(field, INVALID, f"{label} must be a Verilog identifier of 1-{MAX_IDENTIFIER_CHARS} "
                                            "characters (letters, digits, _; not starting with a digit)")]
    if value in VERILOG_2005_KEYWORDS:
        return [SpecProblem(field, INVALID, f"{label} is a reserved Verilog-2005 word")]
    return []


def _is_int(value: object) -> bool:
    return type(value) is int  # a JSON boolean is never an integer here


def _port_problems(index: int, port: object) -> list[SpecProblem]:
    where = f"port {index + 1}"
    if not isinstance(port, dict):
        return [SpecProblem("ports", INVALID, f"{where} must be an object")]
    if set(port) != PORT_KEYS:
        return [SpecProblem("ports", INVALID, f"{where} must have exactly the keys "
                                              "direction, lsb, msb, name, signed")]
    problems = _identifier_problems("ports", f"{where} name", port["name"])
    if port["direction"] not in ("input", "output") or not isinstance(port["direction"], str):
        problems.append(SpecProblem("ports", INVALID, f"{where} direction must be \"input\" or \"output\""))
    if type(port["signed"]) is not bool:
        problems.append(SpecProblem("ports", INVALID, f"{where} signed must be true or false"))
    msb, lsb = port["msb"], port["lsb"]
    if msb is None:
        if lsb is not None:
            problems.append(SpecProblem("ports", INVALID, f"{where} lsb must be null when msb is null"))
    elif not _is_int(msb) or not 1 <= msb <= MAX_MSB:
        problems.append(SpecProblem("ports", INVALID, f"{where} msb must be null or an integer from 1 to {MAX_MSB}"))
    elif not _is_int(lsb) or lsb != 0:
        problems.append(SpecProblem("ports", INVALID, f"{where} lsb must be 0 when msb is set"))
    return problems


def _ports_problems(ports: object, top_module: object) -> list[SpecProblem]:
    if not isinstance(ports, list):
        return [SpecProblem("ports", INVALID, "ports must be a list")]
    if not 1 <= len(ports) <= MAX_PORTS:
        return [SpecProblem("ports", INVALID, f"declare between 1 and {MAX_PORTS} ports")]
    problems = [p for i, port in enumerate(ports) for p in _port_problems(i, port)]
    if problems:
        return problems
    names = [p["name"] for p in ports]
    if len(set(names)) != len(names):
        problems.append(SpecProblem("ports", INVALID, "port names must be unique"))
    if isinstance(top_module, str) and top_module in names:
        problems.append(SpecProblem("ports", INVALID, "a port cannot have the module's name"))
    if not any(p["direction"] == "output" for p in ports):
        problems.append(SpecProblem("ports", INVALID, "declare at least one output"))
    return problems


def _role_problems(role: str, value: object, ports: list[dict] | None) -> list[SpecProblem]:
    """``ports`` is None when the port list is itself invalid; then only the
    name's own form is checked."""
    if value is None:
        return []
    problems = _identifier_problems(role, role, value)
    if problems or ports is None:
        return problems
    match = [p for p in ports if p["name"] == value]
    if not match or match[0]["direction"] != "input" or match[0]["signed"] or match[0]["msb"] is not None:
        problems.append(SpecProblem(role, INVALID, f"{role} must name a declared 1-bit unsigned input"))
    return problems


def _top_module_problems(top: object) -> list[SpecProblem]:
    problems = _identifier_problems("top_module", "module name", top)
    if not problems and top.startswith("custom_"):
        problems.append(SpecProblem("top_module", INVALID, "module name cannot start with custom_"))
    return problems


def _semantic_problems(record: dict) -> list[SpecProblem]:
    problems = []
    if record["custom_spec_version"] != CUSTOM_SPEC_VERSION or not isinstance(record["custom_spec_version"], str):
        problems.append(SpecProblem("custom_spec_version", INVALID, "custom_spec_version must be \"1\""))
    problems += _description_problems(record["description"])
    top = record["top_module"]
    problems += _top_module_problems(top)
    port_problems = _ports_problems(record["ports"], top)
    problems += port_problems
    ports = None if port_problems else record["ports"]
    problems += _role_problems("clock", record["clock"], ports)
    problems += _role_problems("reset", record["reset"], ports)
    if record["clock"] is not None and record["clock"] == record["reset"]:
        problems.append(SpecProblem("reset", INVALID, "reset must be a different port from clock"))
    return problems


# --- the validator and its adapters ------------------------------------------------


def validate(record: object) -> CustomSpec:
    """The single semantic validator (§2.1). Raises ``CustomSpecError``."""
    if not isinstance(record, dict) or set(record) != RECORD_KEYS:
        raise CustomSpecError([SpecProblem("record", INVALID, "the specification must be an object with exactly "
                                                              "the keys clock, custom_spec_version, description, "
                                                              "ports, reset, top_module")])
    problems = _semantic_problems(record)
    if problems:
        raise CustomSpecError(problems)
    ports = tuple(PortSpec(p["name"], PortDirection(p["direction"]), p["signed"], p["msb"], p["lsb"])
                  for p in record["ports"])
    return CustomSpec(record["description"], record["top_module"], ports, record["clock"], record["reset"])


class _JsonRefusal(ValueError):
    pass


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise _JsonRefusal("the specification repeats a JSON key")
        out[key] = value
    return out


def _bounded_int(text: str) -> int:
    if len(text.lstrip("-")) > _MAX_INT_DIGITS:
        raise _JsonRefusal("the specification has an integer with too many digits")
    return int(text)


def _reject_constant(text: str) -> None:
    raise _JsonRefusal("the specification uses NaN or Infinity, which JSON does not allow")


def _record_error(message: str) -> CustomSpecError:
    return CustomSpecError([SpecProblem("record", INVALID, message)])


def from_record_json(data: bytes) -> CustomSpec | CustomSpecV2:
    """The spec-file adapter (§2.1, §4.1): at most 32 KiB of strict UTF-8 JSON
    (no BOM, no duplicate keys, no NaN/Infinity, bounded integers), then
    ``validate``. The description must already be canonical."""
    if not isinstance(data, (bytes, bytearray)):
        raise _record_error("the specification must be bytes")
    if len(data) > MAX_SPEC_FILE_BYTES:
        raise _record_error(f"the specification is larger than {MAX_SPEC_FILE_BYTES} bytes")
    try:
        text = bytes(data).decode("utf-8")
    except UnicodeDecodeError:
        raise _record_error("the specification is not valid UTF-8") from None
    try:
        record = json.loads(text, object_pairs_hook=_pairs, parse_constant=_reject_constant,
                            parse_int=_bounded_int)
    except _JsonRefusal as exc:
        raise _record_error(str(exc)) from None
    except RecursionError:
        raise _record_error("the specification is nested too deeply") from None
    except json.JSONDecodeError as exc:  # its position only; the text is never repeated
        raise _record_error(f"the specification is not valid JSON (line {exc.lineno}, column {exc.colno})") \
            from None
    # demo_v1 §2.6: version "2" goes to its own validator; everything else keeps the unchanged v1 path,
    # which refuses any other version or key set.
    if isinstance(record, dict) and record.get("custom_spec_version") == CUSTOM_SPEC_V2_VERSION:
        return validate_v2(record)
    return validate(record)


def _parse_port_text(text: str) -> tuple[list[dict] | None, list[SpecProblem]]:
    """Port text to port objects with the §2.3 grammar. Errors name line numbers
    and never repeat a line."""
    if not text.isascii():
        return None, [SpecProblem("ports", INVALID, "ports must use ASCII characters only")]
    if len(text) > MAX_PORT_TEXT_BYTES:  # the raw text, before CR conversion
        return None, [SpecProblem("ports", INVALID, f"ports text is longer than {MAX_PORT_TEXT_BYTES} bytes")]
    ports, bad = [], []
    for number, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), start=1):
        if not line.strip(" \t"):
            continue
        match = PORT_LINE_RE.fullmatch(line)
        if match is None:
            bad.append(number)
            continue
        width = match.group(4)
        ports.append({"name": match.group(5), "direction": match.group(1), "signed": match.group(2) is not None,
                      "msb": int(width) if width else None, "lsb": 0 if width else None})
    problems = [SpecProblem("ports", INVALID, f"ports line {n} does not match: input|output [signed] "
                                              "[[N:0]] name, with N from 1 to 63")
                for n in bad[:_MAX_LINE_PROBLEMS]]
    if len(bad) > _MAX_LINE_PROBLEMS:
        problems.append(SpecProblem("ports", INVALID, f"{len(bad) - _MAX_LINE_PROBLEMS} more ports lines "
                                                      "do not match"))
    if not problems and not ports:
        problems.append(SpecProblem("ports", INVALID, "declare at least one port"))
    return (None if problems else ports), problems


def from_form(fields: Mapping[str, str]) -> CustomSpec:
    """The webpage adapter (§2.1, §8). ``fields`` holds already-decoded form
    values for some of ``FORM_FIELDS``; a missing field counts as empty, and an
    empty clock or reset means none. Identifier fields are not trimmed."""
    if not isinstance(fields, Mapping) or not set(fields) <= set(FORM_FIELDS) \
            or not all(isinstance(v, str) for v in fields.values()):
        raise _record_error("the form has unexpected fields or values")
    raw = {name: fields.get(name, "") for name in FORM_FIELDS}
    labels = {"description": "description", "top_module": "module name", "ports": "ports",
              "clock": "clock", "reset": "reset"}
    allowed = {"description": "\n\r\t", "ports": "\n\r\t"}
    problems, cleared = [], set()
    for name in FORM_FIELDS:
        found = _safety_problems(name, labels[name], raw[name], allowed.get(name, ""))
        problems += found
        if found:
            cleared.add(name)
    description = canonicalize_description(raw["description"])
    top = raw["top_module"]
    ports = None
    if "ports" not in cleared:
        ports, port_problems = _parse_port_text(raw["ports"])
        problems += port_problems
    clock = raw["clock"] or None
    reset = raw["reset"] or None
    record = {"custom_spec_version": CUSTOM_SPEC_VERSION, "description": description, "top_module": top,
              "ports": ports, "clock": clock, "reset": reset}
    if problems:
        # Report the remaining fields' own problems too, without re-reporting a
        # cleared field or judging roles against an unreadable port list.
        if "description" not in cleared:
            problems += _description_problems(description)
        if "top_module" not in cleared:
            problems += _identifier_problems("top_module", "module name", top)
        if ports is not None:
            problems += _ports_problems(ports, top)
        for role, value in (("clock", clock), ("reset", reset)):
            if role not in cleared:
                problems += _role_problems(role, value, None)
        raise CustomSpecError(problems)
    return validate(record)


def from_task_spec(task: object) -> CustomSpec:
    """Rebuild the spec from a stored public task and require that the task is
    exactly the one the spec derives (§6.4): id, revision, language profile,
    parameters and constraints included."""
    if not isinstance(task, TaskSpec) or not isinstance(task.ports, tuple) \
            or not all(isinstance(p, PortSpec) for p in task.ports):
        raise _record_error("expected a public task with port records")
    record = {
        "custom_spec_version": CUSTOM_SPEC_VERSION,
        "description": task.description,
        "top_module": task.top_module,
        "ports": [{"name": p.name, "direction": getattr(p.direction, "value", None), "signed": p.signed,
                   "msb": p.msb, "lsb": p.lsb} for p in task.ports],
        "clock": task.clock,
        "reset": task.reset,
    }
    spec = validate(record)
    if spec.to_task_spec() != task:
        raise _record_error("the task differs from the task its specification derives")
    return spec


# --- custom specification version "2" (contract demo_v1 §2) -------------------------
# A human-readable label, a declared or derived module identifier, and a declared or
# model-selected interface. Version "1" above is unchanged and still accepted.

CUSTOM_SPEC_V2_VERSION = "2"
DERIVE_VERSION = "derive-1"
MAX_LABEL_CHARS = 80
MAX_LABEL_BYTES = 256
MAX_DERIVED_BASE_CHARS = 48
DERIVED_FALLBACK = "circuit"  # "design" is itself a Verilog-2005 keyword
ORIGIN_DECLARED, ORIGIN_DERIVED = "declared", "derived"
INTERFACE_DECLARED, INTERFACE_MODEL_SELECTED = "declared", "model_selected"
RECORD_V2_KEYS = frozenset({"custom_spec_version", "label", "description", "top_module", "top_module_origin",
                            "interface", "ports", "clock", "reset"})
# The Describe form's fields (demo_v1 §8.3); confirm is the page's own concern.
DESCRIBE_FORM_FIELDS = ("label", "description", "top_module", "ports", "clock", "reset")
# Bidirectional controls that could make an escaped label display misleadingly (§2.2).
_BIDI_CONTROLS = frozenset("؜‎‏‪‫‬‭‮⁦⁧⁨⁩")
_NOT_KEPT_RE = re.compile(r"[^A-Za-z0-9]+")


def derive_module_name(label: str, port_names: tuple[str, ...] | list[str] = ()) -> str:
    """``derive-1`` (demo_v1 §2.3): a valid v1 module identifier from a label, different
    from every declared port name. Never depends on model output."""
    base = "_".join(part for part in _NOT_KEPT_RE.split(label) if part).lower()  # step 1
    if not base:
        base = DERIVED_FALLBACK  # step 2
    if base[0].isdigit():
        base = "m_" + base  # step 3
    if base.startswith("custom_"):
        base = "design_" + base  # step 4
    base = base[:MAX_DERIVED_BASE_CHARS].rstrip("_")  # step 5
    if base in VERILOG_2005_KEYWORDS:
        base += "_design"  # step 6
    taken = set(port_names)
    if base not in taken:
        return base
    candidate, n = base + "_top", 1  # step 7
    while candidate in taken:
        n += 1
        candidate = f"{base}_top{n}"
    return candidate


def _label_problems(value: object) -> list[SpecProblem]:
    """§2.2. The label is a one-line display name: messages call it "name"."""
    field = "label"
    if not isinstance(value, str):
        return [SpecProblem(field, INVALID, "name must be a string")]
    problems = _safety_problems(field, "name", value, "")
    if problems:
        return problems
    # Every Unicode Cc character (C0, DEL, C1, which is exactly what _is_unsafe refuses) is already refused
    # above, TAB and LF included; the bidirectional controls are refused here.
    if any(c in _BIDI_CONTROLS for c in value):
        return [SpecProblem(field, UNSAFE_TEXT, "name contains control characters or invalid Unicode")]
    if value.strip() != value:
        return [SpecProblem(field, INVALID, "name must not start or end with spaces")]
    if not value:
        return [SpecProblem(field, INVALID, "name is empty")]
    if len(value) > MAX_LABEL_CHARS:
        problems.append(SpecProblem(field, INVALID, f"name is longer than {MAX_LABEL_CHARS} characters"))
    if len(value.encode("utf-8")) > MAX_LABEL_BYTES:
        problems.append(SpecProblem(field, INVALID, f"name is longer than {MAX_LABEL_BYTES} UTF-8 bytes"))
    return problems


@dataclass(frozen=True)
class CustomSpecV2:
    """A validated version "2" specification. Deliberately not a ``CustomSpec``: code
    written for version "1" refuses it rather than treating it as one. Build it only
    through ``validate_v2`` or ``from_describe_form``."""

    label: str
    description: str
    top_module: str
    top_module_origin: str
    interface: str
    ports: tuple[PortSpec, ...]  # () when the model selects the interface
    clock: str | None
    reset: str | None

    @property
    def model_selected(self) -> bool:
        return self.interface == INTERFACE_MODEL_SELECTED

    def to_record(self) -> dict[str, Any]:
        """The nine-key record of §2.1, nulls explicit."""
        return {
            "custom_spec_version": CUSTOM_SPEC_V2_VERSION,
            "label": self.label,
            "description": self.description,
            "top_module": self.top_module,
            "top_module_origin": self.top_module_origin,
            "interface": self.interface,
            "ports": None if self.model_selected else [
                {"name": p.name, "direction": p.direction.value, "signed": p.signed, "msb": p.msb, "lsb": p.lsb}
                for p in self.ports],
            "clock": self.clock,
            "reset": self.reset,
        }

    def canonical_bytes(self) -> bytes:
        return canonical_json_bytes(self.to_record())

    def spec_sha256(self) -> str:
        """The request identity (§2.4), frozen before any inference."""
        return sha256_bytes(self.canonical_bytes())

    def task_id(self) -> str:
        return CUSTOM_TASK_PREFIX + self.spec_sha256()[:16]

    def to_task_spec(self) -> TaskSpec:
        """The derived public task at revision ``u2`` (§3.1). The label and origins are
        not task fields."""
        task = TaskSpec(task_id=self.task_id(), revision=CUSTOM_V2_TASK_REVISION, description=self.description,
                        top_module=self.top_module, ports=self.ports, language_profile=CUSTOM_LANGUAGE_PROFILE,
                        parameters=(), clock=self.clock, reset=self.reset, constraints=CUSTOM_CONSTRAINTS)
        if check_task_spec(task):  # unreachable for a validated spec; never return a bad task
            raise CustomSpecError([SpecProblem("record", INVALID, "the derived task is not a valid public task")])
        return task


def _no_ports_role_problems(role: str, value: object) -> list[SpecProblem]:
    if value is None:
        return []
    return [SpecProblem(role, INVALID, f"{role} needs declared ports: declare the ports under Advanced, or leave "
                                       f"{role} empty and describe the timing in the description")]


def _semantic_v2_problems(record: dict) -> list[SpecProblem]:
    problems = []
    if not isinstance(record["custom_spec_version"], str) or record["custom_spec_version"] != CUSTOM_SPEC_V2_VERSION:
        problems.append(SpecProblem("custom_spec_version", INVALID, "custom_spec_version must be \"2\""))
    label_problems = _label_problems(record["label"])
    problems += label_problems + _description_problems(record["description"])
    top = record["top_module"]
    problems += _top_module_problems(top)
    origin, interface = record["top_module_origin"], record["interface"]
    if origin not in (ORIGIN_DECLARED, ORIGIN_DERIVED) or not isinstance(origin, str):
        problems.append(SpecProblem("top_module_origin", INVALID, "top_module_origin must be \"declared\" or "
                                                                  "\"derived\""))
    ports = None
    if interface == INTERFACE_DECLARED and isinstance(interface, str):
        port_problems = _ports_problems(record["ports"], top)
        problems += port_problems
        ports = None if port_problems else record["ports"]
        problems += _role_problems("clock", record["clock"], ports)
        problems += _role_problems("reset", record["reset"], ports)
        if record["clock"] is not None and record["clock"] == record["reset"]:
            problems.append(SpecProblem("reset", INVALID, "reset must be a different port from clock"))
    elif interface == INTERFACE_MODEL_SELECTED and isinstance(interface, str):
        if record["ports"] is not None:
            problems.append(SpecProblem("ports", INVALID, "ports must be null when the model selects the "
                                                          "interface"))
        ports = []
        problems += _no_ports_role_problems("clock", record["clock"])
        problems += _no_ports_role_problems("reset", record["reset"])
    else:
        problems.append(SpecProblem("interface", INVALID, "interface must be \"declared\" or \"model_selected\""))
    if origin == ORIGIN_DERIVED and not label_problems and ports is not None and isinstance(top, str) \
            and top != derive_module_name(record["label"], [p["name"] for p in ports]):
        problems.append(SpecProblem("top_module", INVALID, f"module name is not the name {DERIVE_VERSION} derives "
                                                           "from the label"))
    return problems


def validate_v2(record: object) -> CustomSpecV2:
    """The version "2" semantic validator (§2.1). Raises ``CustomSpecError``."""
    if not isinstance(record, dict) or set(record) != RECORD_V2_KEYS:
        raise _record_error("the specification must be an object with exactly the keys clock, custom_spec_version, "
                            "description, interface, label, ports, reset, top_module, top_module_origin")
    problems = _semantic_v2_problems(record)
    if problems:
        raise CustomSpecError(problems)
    ports = () if record["interface"] == INTERFACE_MODEL_SELECTED else tuple(
        PortSpec(p["name"], PortDirection(p["direction"]), p["signed"], p["msb"], p["lsb"]) for p in record["ports"])
    return CustomSpecV2(record["label"], record["description"], record["top_module"], record["top_module_origin"],
                        record["interface"], ports, record["clock"], record["reset"])


def from_describe_form(fields: Mapping[str, str]) -> CustomSpecV2:
    """The Describe form adapter (§2.6). ``fields`` holds already-decoded values for some
    of ``DESCRIBE_FORM_FIELDS``; a missing field counts as empty. The label is stripped
    once and the description canonicalized as in v1. An empty module name is derived
    (``derive-1``); empty (or blank) port text means the model selects the interface.
    Identifier fields are not trimmed."""
    if not isinstance(fields, Mapping) or not set(fields) <= set(DESCRIBE_FORM_FIELDS) \
            or not all(isinstance(v, str) for v in fields.values()):
        raise _record_error("the form has unexpected fields or values")
    raw = {name: fields.get(name, "") for name in DESCRIBE_FORM_FIELDS}
    names = {"label": "name", "description": "description", "top_module": "module name", "ports": "ports",
             "clock": "clock", "reset": "reset"}
    allowed = {"description": "\n\r\t", "ports": "\n\r\t"}
    problems, cleared = [], set()
    for name in DESCRIBE_FORM_FIELDS:
        found = _safety_problems(name, names[name], raw[name], allowed.get(name, ""))
        problems += found
        if found:
            cleared.add(name)
    label = raw["label"].strip()
    if "label" not in cleared:
        found = _label_problems(label)
        problems += found
        if any(p.code != INVALID for p in found):
            cleared.add("label")
    description = canonicalize_description(raw["description"])
    if "description" not in cleared:
        problems += _description_problems(description)
    model_selected = not raw["ports"].strip(" \t\r\n")
    ports: list[dict] | None = [] if model_selected else None
    if not model_selected and "ports" not in cleared:
        ports, port_problems = _parse_port_text(raw["ports"])
        problems += port_problems
    clock, reset = raw["clock"] or None, raw["reset"] or None
    if model_selected:
        problems += [p for role, value in (("clock", clock), ("reset", reset)) if role not in cleared
                     for p in _no_ports_role_problems(role, value)]
    origin = ORIGIN_DECLARED if raw["top_module"] else ORIGIN_DERIVED
    top = raw["top_module"]
    if origin == ORIGIN_DERIVED:
        top = derive_module_name(label, [p["name"] for p in ports or []]) if "label" not in cleared else ""
    if problems:
        # Report the remaining fields' own problems too, without re-reporting a cleared field or judging
        # roles against an unreadable port list.
        if origin == ORIGIN_DECLARED and "top_module" not in cleared:
            problems += _top_module_problems(top)
        if ports:
            problems += _ports_problems(ports, top if origin == ORIGIN_DECLARED else None)
        if not model_selected:
            for role, value in (("clock", clock), ("reset", reset)):
                if role not in cleared:
                    problems += _role_problems(role, value, None)
        raise CustomSpecError(problems)
    record = {"custom_spec_version": CUSTOM_SPEC_V2_VERSION, "label": label, "description": description,
              "top_module": top, "top_module_origin": origin,
              "interface": INTERFACE_MODEL_SELECTED if model_selected else INTERFACE_DECLARED,
              "ports": None if model_selected else ports, "clock": clock, "reset": reset}
    return validate_v2(record)


__all__ = [
    "CREDENTIAL", "CUSTOM_CONSTRAINTS", "CUSTOM_LANGUAGE_PROFILE", "CUSTOM_SPEC_VERSION", "CUSTOM_TASK_PREFIX",
    "CUSTOM_TASK_REVISION", "CustomSpec", "CustomSpecError", "DESCRIPTION_MARKERS", "FORM_FIELDS", "INVALID",
    "MAX_DESCRIPTION_BYTES", "MAX_DESCRIPTION_CHARS", "MAX_IDENTIFIER_CHARS", "MAX_MSB", "MAX_PORTS",
    "MAX_PORT_TEXT_BYTES", "MAX_SPEC_FILE_BYTES", "PORT_KEYS", "PORT_LINE_RE", "RECORD_KEYS", "SpecProblem",
    "UNSAFE_TEXT", "VERILOG_2005_KEYWORDS", "canonicalize_description", "from_form", "from_record_json",
    "from_task_spec", "is_custom_task_id", "validate",
    # version "2" (demo_v1)
    "CUSTOM_SPEC_V2_VERSION", "CUSTOM_V2_TASK_REVISION", "CustomSpecV2", "DERIVE_VERSION", "DERIVED_FALLBACK",
    "DESCRIBE_FORM_FIELDS", "INTERFACE_DECLARED", "INTERFACE_MODEL_SELECTED", "MAX_DERIVED_BASE_CHARS",
    "MAX_LABEL_BYTES", "MAX_LABEL_CHARS", "ORIGIN_DECLARED", "ORIGIN_DERIVED", "RECORD_V2_KEYS",
    "derive_module_name", "from_describe_form", "validate_v2",
]
