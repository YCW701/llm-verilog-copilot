# M3 Live Demo L7 — Slice C1a (Custom-Spec Records and Prompt) Handoff R1

**Date:** December 4, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:**
- [M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2.md](M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2.md): §5's C1a acceptance list and the non-blocking R2-N1–N4;
- [custom_spec_v1](../contracts/custom_spec_v1/README.md) §2, §5 and §10 (C1a row).

**Earlier handoffs (unchanged):** [contract R1](M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md) and [contract R2](M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2.md).
**Authorization:** the user's December 4, 2026 instruction to implement in small slices after contract approval. It is recorded as an implementation authorization, **not** team adoption, in the DECISIONS L7 note.
**Status:** implemented and tested offline, and awaiting independent Codex review. This handoff is not an approval.

## 1. What this slice delivers

| Item | Where | Notes |
| --- | --- | --- |
| Semantic validator `validate(record) -> CustomSpec` | `src/verilog_copilot/custom_spec.py` (new) | Applies the exact six-key and five-port-key schema, strict `type(...) is bool` and `type(...) is int`, the §2.2 limits, the IEEE 1364-2005 reserved words, the `custom_` module-name prefix rule, scalar unsigned input clock and reset, and at least one output. The description must already be canonical. |
| File adapter `from_record_json(bytes)` | same | Refuses more than 32 KiB, and anything that is not strict UTF-8 (a BOM included), and repeated keys, NaN/Infinity and integers over 20 digits. It also refuses too-deep nesting and non-objects. Then it calls `validate`. |
| Form adapter `from_form(fields)` | same | Canonicalizes the description, then parses the port text with the normative line grammar. The port text must be ASCII, with the 4,096-byte cap applied to the **raw** text before CR conversion. Errors give line numbers, and more than 8 bad lines are counted rather than listed. An empty clock or reset means none. Identifier fields are **not** trimmed. |
| `CustomSpec` methods | same | `to_record`, `canonical_bytes`, `spec_sha256`, `task_id` and `to_task_spec`. The id is `custom-` plus 16 hex digits, with revision `u1`, the fixed constraints and `parameters=()`. |
| Added API (beyond the §2.1 list) | same | `from_task_spec(task)` rebuilds the spec and requires full derived-task equality, as C1b's inspector (§6.4) needs; C1b cannot edit this file. Also `is_custom_task_id` and `canonicalize_description`. |
| Structured errors | same | `CustomSpecError.problems` is a list of `SpecProblem(field, code, message)`, with code `credential`, `unsafe_text` or `invalid`. `fields_to_clear()` gives §8.3 the fields to clear, so C2 needs no change to this module. Messages are fixed text with indexes and line numbers only. |
| Custom prompt | `src/verilog_copilot/prompts.py` | Adds `CUSTOM_PROMPT_VERSION = "rtl-custom-v1"`, the two marker constants and `render_custom_prompt(task)`. The description goes verbatim between `BEGIN USER DESCRIPTION` and `END USER DESCRIPTION`. The interface lines and output rules are the one-shot prompt's. It refuses non-custom ids, marker lines (split with `splitlines()`) and invalid tasks. **`render_prompt`, `build_generation_request` and `PROMPT_VERSION` are untouched**: the diff only inserts lines. |
| Registry guard | `src/verilog_copilot/benchmarks/local_tasks.py` | `check_registry_task_id`, called at load for each registry key and task id, refuses the `custom-` prefix. |
| Contract wording | `docs/contracts/custom_spec_v1/README.md` | Fixes R2-N1–N4 in place, adds a history line, lists the implemented §2.1 API and gives exact §2.5 bounds. No rule changed. |
| DECISIONS | `docs/DECISIONS.md` (L7 only) | An implementation-authorization note quoting the user, plus the LD-P36 form-order wording (R2-N4). The proposals keep their labels. |

**Strict JSON is reproduced, not imported.** `repair_storage.parse_strict_json` lives in a module that does file I/O, which is outside the §2.1 import rule. `custom_spec` therefore reproduces its rules: the duplicate-key hook, the NaN/Infinity refusal, the 20-digit integer cap, strict UTF-8 and the `RecursionError` catch. A parity test feeds the same 9 malformed inputs to both parsers, and both refuse every one. C1c can still use `_read_regular` for reading the file.

## 2. Review R2 acceptance items (§5) — claimed status

| # | Requirement | Claimed | Evidence (tests in `tests/unit/test_custom_spec.py` unless noted) |
| --- | --- | --- | --- |
| 1 | Both adapters and the validator enforce structure, canonicalization, Unicode/byte/type/boundary checks and secret-safe errors | **Done** | Schema: `test_the_record_must_have_exactly_six_keys`, `test_wrong_top_level_types_or_versions_are_refused`, 25 cases of `test_bad_ports_are_refused` (`signed=1`, `msb=True`, `msb=3.0`, `lsb=False`, `inout`, …). Limits: the `test_descriptions_*` boundaries for ASCII, `é`, emoji and `€`. Safety: `test_control_characters_and_lone_surrogates_are_unsafe` (C0, DEL, C1, `\ud800`), `test_a_json_lone_surrogate_is_refused_from_a_file`, `test_marker_lines_are_refused` (U+2028 and U+2029 included), `test_credential_like_text_*`. No echo: `test_refusals_never_repeat_the_rejected_text`, 12 inputs carrying a sentinel. |
| 2 | Normative vector bytes/hash/ID reproduced from file and form; 4,096-byte port-text transport, scalar clock/reset, malformed ranges, booleans, credentials | **Done** | `test_normative_vector_from_the_file_adapter` (528 bytes, `9c1fc499…cb01`, `custom-9c1fc4999e2bd1f6`). `test_normative_vector_from_the_form_adapter` with LF, CRLF and CR. `test_port_text_cap_is_on_the_raw_text` (4,096 accepted, 4,097 refused). `test_clock_and_reset_rules`. `test_refused_port_lines_name_their_line_number` (13 lines: `[0:0]`, `[64:0]`, `[3:1]`, `[03:0]`, …). `test_lines_that_match_the_grammar_can_still_use_a_reserved_name` (`input signed`, `output signed`, `output wire`). |
| 3 | `render_custom_prompt` keeps the description and interface, uses the new version, stays bounded, has measured bytes; one-shot prompt and fingerprint unchanged | **Done** | Appended `tests/unit/test_prompts.py` cases. See the pins after this table. |
| 4 | No SDK, network, ledger, tool, fixture/checker or execution path | **Done** | `test_custom_spec_imports_only_the_allowed_modules` (AST: `__future__`, `json`, `re`, `dataclasses`, `typing`, `models`, `live_models`). `test_importing_custom_spec_loads_no_tool_storage_service_or_sdk_module`: a subprocess shows that none of these are loaded: `repair_storage`, `storage`, `rtl`, `tools`, `live_service`, `live_inspection`, `local_fixtures`, `providers`, `anthropic`, `subprocess`, `socket`, `http.client`, `urllib.request`. The existing prompts import-boundary tests pass unchanged. |
| 5 | Offline tests, exact changed files and released ownership in a new handoff | **Done** | This file, §3 and §6. |

**Prompt pins (item 3):**

- **The one-shot prompt** is pinned by `test_oneshot_prompt_and_live_fingerprint_are_pinned`:
  - its hash is `50845589…4d04` (948 bytes);
  - its live-profile fingerprint is `2eefa2fa…9430`.
- **When each pin was measured:**
  - The prompt hash was measured **before** `prompts.py` was edited, from the HEAD-identical file. All four `runs/demo` runs store that attempt-0 `prompt_sha256`.
  - The fingerprint was computed **after** the edit (by `sizes.py`). It is still sound, because it equals the fingerprint the three earlier live runs stored.
- **The custom prompt** for the vector is pinned at `8cb2be2a…409c` (1,163 bytes). Its output rules equal the one-shot prompt's byte for byte.
- **Size:** the largest custom prompt is 8,226 bytes and its task 8,532 bytes, against the 65,536-byte live limits. No token figure is claimed.

### Review R2 non-blocking items

| ID | Claimed status | Change |
| --- | --- | --- |
| M3L7-C0-R2-N1 | **Corrected** (wording) | The §7 not-sent headline now reads "no generation request was sent", noting that a token-count request may already have been sent. |
| M3L7-C0-R2-N2 | **Corrected** (wording) | §2.1 now says `live_models` imports `repair_models` too, which is itself pure. The same mistake in [contract handoff R2](M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2.md) §3 is left there, because historical handoffs are immutable; this line is the correction. |
| M3L7-C0-R2-N3 | **Corrected**, with exact bounds | §2.5 now gives derived maxima with pinned fixtures (§3 below). The canonical maximum is **9,903 bytes**, so revision 2's 9,722 and the reviewer's 9,694 were representative cases. Revision 2's form-body estimate (about 24.7 KB) ignored the textarea's LF→`%0D%0A` expansion; the corrected bound is about 28.6 KB, still under 32 KiB. |
| M3L7-C0-R2-N4 | **Corrected** (wording) | §8.2 now gives the order of checks: `Content-Length` before reading, then a bounded read, then strict parsing with the field cap, then duplicate and unknown fields before any semantic check or side effect. §9.9, §11 Q-C1 and LD-P36 match. C2 implements and tests it. |

## 3. Executed evidence

All runs were offline, with `ANTHROPIC_API_KEY` removed from the environment. Scratch directory: `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c1a`.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit .venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_prompts.py tests/unit/test_custom_spec.py` | **179 passed** (159 in `test_custom_spec.py`; 20 in `test_prompts.py`, which is the earlier 14 plus 6 appended). The earlier 141 lines of `test_prompts.py` are byte-identical to HEAD (`diff` against `git show HEAD:…`). |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp "$S/full-tmp" --junitxml="$S/full.xml" tests/unit` | **2365 passed**, 0 failures, errors or skips, according to the junit file (112.9 s); run before the 159th test was added. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$S/full2-tmp" --junitxml="$S/full2.xml"` (the default full suite, the same form as UI handoff R2's 2337) | First run (`full2.xml`): **2501 passed**, 0 failures, errors or skips (211.5 s), before the 159th test was added. Final rerun (`--basetemp "$S/full3-tmp" --junitxml="$S/full3.xml"`, otherwise identical): **2502 passed**, 0 failures, errors or skips, exit 0 (222.0 s), per the junit file. That is UI R2's 2337 plus the 165 new tests. |
| `.venv/bin/python $S/sizes.py` (scratch) | Results listed below this table. |
| `.venv/bin/python $S/mutate.py "$PWD" "$S"` (scratch) | Results listed below this table. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python $S/roundtrip.py $S/vector.json` (scratch) | Results listed below this table. |
| A hash comparison over `runs/demo/*/…/attempts/*/request.json` (scratch one-liner) | Every attempt-0 is `rtl-oneshot-v1` with `prompt_sha256` `50845589…`, matching its text. The one repair attempt (mock run, attempt 1) is `rtl-repair-v1`. |

**`sizes.py` results:**

- A brute-force check of the LP gives a canonical description-escape maximum of 5,333.
- Canonical record: **9,903** bytes. Indented with ASCII escapes: 16,862, or 18,198 with the 2,000-`é` description.
- Alternative layouts are smaller: ranged signed outputs give 9,723, and no clock or reset gives 9,781.
- Port text: 2,721 bytes with LF, 2,752 with CRLF.
- Form description at most about 16,000 bytes; a 15,996-byte example was measured.
- Largest prompt 8,226 bytes; task 8,532 bytes; vector prompt 1,163 bytes, `8cb2be2a…`.
- The live fingerprint `2eefa2fa…` equals the fingerprint stored by all 3 live runs.

**`mutate.py` results.** The script makes a scratch copy of `src`, `tests/unit`, `tests/conftest.py` and `pyproject.toml`, applies one mutation at a time, and runs the two test files.

- **Each of the 12 mutations is caught by at least one new test:**
  - `signed` accepting ints;
  - `msb` accepting bools;
  - marker lines split on LF only;
  - no credential scan;
  - the port-text cap measured after CR conversion;
  - a non-canonical file description accepted;
  - duplicate keys allowed;
  - `from_task_spec` skipping the equality check;
  - the `custom_` prefix allowed;
  - the registry guard removed;
  - the custom-prompt marker check removed;
  - the one-shot prompt text changed.
- **The unmutated control has one failure,** `test_request_carries_no_private_or_config_only_values`. It is a copy artifact: that pre-existing test reads the trusted checker from `tests/fixtures`, which was deliberately not copied. It passes in the repository (full suite above).

**`roundtrip.py` results** (the stored-record loader, ahead of C1b):

- **Custom tasks survive the loader.** The vector task, and a Unicode task with a signed 64-bit port, go through `canonical_json_bytes`, `repair_storage.parse_strict_json` and `load_record(TaskSpec, …)` with no problems. The loader returns tuples and `PortDirection` values, so `from_task_spec` accepts the loaded task and returns the same spec. `test_from_task_spec_accepts_a_task_loaded_by_the_stored_record_loader` pins this.
- **The stored adder4 records match the registry.** All 4 `runs/demo/*/public_task.json` files load with no problems and equal `local_tasks.get_task_spec("adder4")`, and so does each attempt-0 request's task. With the prompt-hash check, this retires the §6.3 registry-binding risk listed in contract handoff R2 §4, for the current runs.

**Preservation.**

- **Unchanged files.** The following were not edited:
  - `demo/app.py` (`763d881c…`), `demo/jobs.py` (`0bd485cc…`) and `demo/views.py` (`ff1a5ef3…`): their hashes equal the UI R2 handoff values;
  - `live_models.py` (`263e11b7…`), `live_service.py` (`94a2e03d…`), `live_inspection.py` (`efcb7103…`) and `cli.py` (`daba05a9…`): these already differ from HEAD from earlier rounds, and their modification times (December 1, 2026) predate review R2 and this slice;
  - fixtures, checker files, gates and the ledger.
- **`runs/demo`** still holds the same 4 run directories, which were only read.

**Not done:**

- no API, token-count or SDK request;
- no paid call, Docker, Icarus or HDL execution;
- no browser run;
- no install, FPGA work, commit or push;
- the C1b, C1c and C2 behaviors in contract §9.3–§9.10 (file-system boundary, pairing, storage, inspection, CLI exits and webpage) are **not implemented and not tested**.

## 4. Files changed (exact)

| File | Change | SHA-256 (final) |
| --- | --- | --- |
| `src/verilog_copilot/custom_spec.py` | New (489 lines) | `46ba1d0f7b781d5f0cc8dc7eb101ff49204eba5f462a2a15000a7ab98193b757` |
| `src/verilog_copilot/prompts.py` | 50 lines inserted after `render_prompt`; nothing removed | `8a7c6d4a3ac6ee8fcaf80f0a016c4353a833090d04142d695a09c610c657ca76` |
| `src/verilog_copilot/benchmarks/local_tasks.py` | `RESERVED_TASK_PREFIX`, `check_registry_task_id` and the load loop now iterating items (+13/−1) | `e511345b10e6e6004a513b2b59799d89d7eba45add566671baa4256844571bff` |
| `tests/unit/test_custom_spec.py` | New (159 tests) | `6989329b7feaaa05f027342c7dbebd3959016e5d655bd19ec917a6f84e358f19` |
| `tests/unit/test_prompts.py` | 6 tests appended; the earlier lines are unchanged | `a742f422eb8b0b23ebab2521b2bc5973c16c59fa50309c5100a702d7c0e65dde` |
| `docs/contracts/custom_spec_v1/README.md` | Status, a history line, the §2.1 API and imports, §2.5 bounds, §7 N1, §8.2 N4, §9.9 and §11 Q-C1 wording | `198aa748389fb4b294b100d84dacb49970f95d0ef389ba21e98719a891524d8c`. The pre-edit snapshot in scratch (`README.R2-approved.md`, `bc9fce0f…`) is the approved revision 2. |
| `docs/DECISIONS.md` | L7: the LD-P36 N4 wording and the implementation-authorization note | — |
| `docs/reviews/M3L7_C1A_RECORDS_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md` | One status line and one handoff row | — |
| `docs/ROADMAP.md` | The ledger row and one dated sentence | — |

## 5. Limitations and decisions for the reviewer

- **Reserved-word list.** It has 124 entries, transcribed from IEEE 1364-2005 Annex B from memory; it was **not checked against a copy of the standard**. An extra entry only refuses a name, so it is the safe direction. SystemVerilog keywords such as `logic` are not reserved in v1.
- **Unicode beyond the contract.** Format characters such as U+202E (bidirectional override) and the line separators U+2028/U+2029 are **accepted** in descriptions, because the contract refuses only C0, DEL, C1 and lone surrogates. Marker detection still splits on them. They are escaped when displayed (C2), but could reorder displayed text. Refusing them would be a contract change.
- **Form adapter choices.**
  - Identifier fields are not trimmed, because the contract states no such normalization; a stray space is refused with a message.
  - The port-text cap counts raw bytes, CRs included.
  - A missing form field counts as empty. Unknown fields or non-string values are refused as a `record` problem; C2's transport layer is expected to refuse them first.
- **`from_task_spec` and `fields_to_clear`** are additions to the §2.1 API, made so that C1b and C2 do not need to re-claim this module.
- **Not yet used.** Nothing in the service, CLI, inspector or demo calls these functions yet, so no runtime path changed. The adder4 behavior is unchanged except for the registry-load guard, which accepts the existing id.

## 6. Ownership

- **Claimed and edited:** the 10 files in §4, per the ROADMAP ledger row.
- **Ownership is released.** No active editing claim remains.

**Next bounded task:** an independent Codex review of C1a. For C1b, `check_live_config` should test the custom id with `fullmatch`, as `is_custom_task_id` does, not with `re.match` on `^…$`, because Python's `$` also matches before a trailing newline. After approval, **C1b** (`live_models` id rule, `live_service` custom path, `live_inspection` §6.2–§6.4 and the registry binding) goes under its own exact-file claim, then C1c (CLI) and C2 (webpage), each reviewed separately. C3, a paid rehearsal, still needs its own authorization.
