# Custom specification contract v1: generation only (proposed, revision 2)

**Status: revision 2, December 4, 2026; technically APPROVED WITH NON-BLOCKING ISSUES in [contract review R2](../../reviews/M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2.md).** The user authorized implementation in slices (DECISIONS L7 note). Slice C1a (records and prompt) is approved with non-blocking issues ([C1a review R1](../../reviews/M3L7_C1A_RECORDS_REVIEW_R1.md)). Slice C1b (service, storage and inspection) is approved ([C1b review R2](../../reviews/M3L7_C1B_SERVICE_REVIEW_R2.md)). Slice C1c (CLI `--spec`, with an interim demo guard until C2) is approved ([C1c review R1](../../reviews/M3L7_C1C_CLI_REVIEW_R1.md)). C2 is split into C2a (the input path: form, POST limits, error policy and job start) and C2b (the source-aware display that replaces the guard). C2a is approved with non-blocking issues ([C2a review R2](../../reviews/M3L7_C2A_INPUT_REVIEW_R2.md)). C2b (the custom result display) is approved with non-blocking issues after two corrections ([C2b review R3](../../reviews/M3L7_C2B_DISPLAY_REVIEW_R3.md)). Codex's native-browser walkthrough with a fake provider closed C2a's N1 ([C2b review R4](../../reviews/M3L7_C2B_DISPLAY_REVIEW_R4.md)). C1–C2 are therefore implemented and technically reviewed. This is not team adoption: the title keeps "proposed", and LD-P29–LD-P36 and Q-C1–Q-C4 keep their DECISIONS labels. No real described-circuit run has been made; the optional paid rehearsal C3 needs its own budgeted authorization, and even then a result means "generated, not verified".

**History.**

- Revision 1 ([handoff R1](../../reviews/M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md)) was reviewed **CHANGES REQUIRED** in [contract review R1](../../reviews/M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md). Its line references point to revision 1.
- Revision 2 corrects I1–I4 and N1–N2 ([handoff R2](../../reviews/M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2.md)). Review R2's line references point to it before the wording fixes below.
- **Review R2-N1–N4 wording fixes**, applied in place during slice C1a ([C1a handoff R1](../../reviews/M3L7_C1A_RECORDS_HANDOFF_R1.md)): the "not sent" headline (§7), the import graph (§2.1), measured sizes replaced by exact bounds (§2.5) and the form-check order (§8.2). §2.1 also lists the implemented API. No rule changed.

**Sources and proposals.** The slice comes from [UI redesign review R1 §5](../../reviews/M3L6_UI_REDESIGN_REVIEW_R1.md#5-why-there-is-no-prompt-box-and-the-next-custom-input-slice) and [review R2 §6](../../reviews/M3L6_UI_REDESIGN_REVIEW_R2.md). The proposals are LD-P29 to LD-P36 in [DECISIONS §10](../../DECISIONS.md).

**What it adds.** A user describes their own circuit and declares its interface. Claude generates one Verilog module for it through the existing live, paid, generate-only path. A usable result is stored, inspected and shown as **"Generated — not verified"**. Custom output is never compiled, simulated, checked or repaired, and it never shows PASS.

**What it keeps.**

- The fixed `adder4` example and its trusted 256-vector checker, isolated verification and repair, all unchanged and still the only path to a functional verdict.
- Every existing security control: loopback only, Host check, same-origin plus token plus one-time nonce, per-run paid confirmation, one job at a time, cancellation, the strict CSP, escaping, restricted downloads, a server-side key and the LD-D4 spending limits.

Code snippets are illustrative unless marked **normative**. The example vector in §2.4 is normative.

## 1. Scope

| In v1 | Not in v1 |
| --- | --- |
| One user-written description plus a user-declared module name and ports | A model-inferred interface (§3) |
| One live generate-only trajectory: at most 1 token count and 1 inference, no repair | Compiling, linting, simulating or any HDL tool on custom output, on the host or in the worker |
| Storage, inspection, recorded-run listing, display, code copy and download | Any functional verdict for custom output. PASS is impossible, and the stored admission FAIL is never shown as a hardware failure (§7). |
| The webpage's live mode, after the per-run paid confirmation | An offline mock of custom input; an offline request preview (deferred, §11) |
| | Parameters, `inout` ports, multiple modules, SystemVerilog |

## 2. The specification record and its two wire forms

### 2.1 One semantic validator, two adapters

The new module `src/verilog_copilot/custom_spec.py` holds:

- **`validate(record) -> CustomSpec`**, the single semantic validator used by every layer: server, CLI, service and inspector. It takes the record in §2.2 and returns a frozen `CustomSpec`, or raises `CustomSpecError(problems)` listing fixed, non-echoing messages.
- **`from_record_json(data: bytes)`**, the file adapter (§4.1). It parses strictly, checks the exact structure in §2.2, then calls `validate`. The description in a file must **already be canonical** (§2.3). A non-canonical description is refused, not silently rewritten, so the file, the hash and the stored task always agree.
- **`from_form(fields: dict[str, str])`**, the webpage adapter (§8). It canonicalizes the description, parses the port text with the line grammar in §2.3, builds the §2.2 record, then calls `validate`.
- **`to_record`, `spec_sha256`, `task_id` and `to_task_spec`** (§2.4), as `CustomSpec` methods, plus `canonical_bytes()`.
- **Added in C1a:**
  - `from_task_spec(task)` rebuilds the spec from a stored public task and requires full derived-task equality (§6.4);
  - `is_custom_task_id(value)` checks the id shape;
  - `canonicalize_description(text)`.
- **Errors** are `CustomSpecError` with structured `SpecProblem(field, code, message)` entries:
  - the codes are `credential`, `unsafe_text` and `invalid`;
  - `fields_to_clear()` names the fields the §8.3 policy must clear.

**Imports (N1).** The module imports only the standard library, `verilog_copilot.models` and, from `verilog_copilot.live_models`, the existing pure credential scan `secret_like_problems`. The patterns are not duplicated. The strict-JSON rules of `repair_storage.parse_strict_json` are reproduced in the module rather than imported, because `repair_storage` performs file I/O. A test checks that both parsers refuse the same malformed inputs.

The graph stays acyclic:

- `live_models` imports the standard library, `models` and `repair_models`, which itself imports only the standard library and `models` and has no I/O, SDK or tool boundary (corrected after review R2-N2);
- `custom_spec` imports `models` and `live_models`;
- `prompts` gains a function that takes a `TaskSpec` and imports nothing new;
- the service and inspector import `custom_spec`.

No verification, checker, tool or fixture module is imported.

### 2.2 Record schema: custom spec version "1" (normative)

The record is a JSON object with **exactly** these six keys; unknown or missing keys are refused. Absent is never the same as null: optional values are written as an explicit `null`.

| Key | JSON type | Rule |
| --- | --- | --- |
| `custom_spec_version` | string | Exactly `"1"`. |
| `description` | string | See §2.3. |
| `top_module` | string | A Verilog identifier (`[A-Za-z_][A-Za-z0-9_]*`) of 1–64 characters. It must not be a Verilog-2005 reserved word (the IEEE 1364-2005 list, fixed in code) and must not start with `custom_`. |
| `ports` | array of 1–32 port objects | In declared order. |
| `clock` | string or `null` | The name of a declared port whose `direction` is `"input"`, with `signed: false` and `msb`/`lsb` both `null`. |
| `reset` | string or `null` | Same rules as `clock`, and different from it. |

Each port object has **exactly** these five keys:

| Key | JSON type | Rule |
| --- | --- | --- |
| `name` | string | A Verilog identifier of 1–64 characters; not a reserved word. Port names are unique and different from `top_module`. |
| `direction` | string | `"input"` or `"output"`. `inout` is refused in v1. |
| `signed` | boolean | JSON `true` or `false` only. A number is refused. |
| `msb` | integer or `null` | `null` for a 1-bit port. Otherwise an integer from 1 to 63; a JSON boolean is refused, even though Python treats `bool` as `int`. |
| `lsb` | integer or `null` | `null` exactly when `msb` is `null`; otherwise exactly `0`. |

There must be at least one output. A 1-bit port is only `msb: null, lsb: null`; `[0:0]` cannot be written, because `msb ≥ 1`. That matches the existing exact interface comparison (`rtl._compare_ports`).

**Common semantic limits, whichever wire form is used:**

- 32 ports, 64-character identifiers, widths up to 64;
- a description of 2,000 code points and 4,000 UTF-8 bytes.

**Transport caps** are separate and only bound reading: 32 KiB for the file (§4.1), 32 KiB for the form body and 4,096 bytes for the port text (§8). Every legal record fits inside each transport cap; see §2.5.

### 2.3 Description and port text

**Description (both forms):**

- strict UTF-8; invalid bytes are refused, never replaced with U+FFFD;
- **canonical form:** CRLF and lone CR become LF, then leading and trailing whitespace (Python `str.strip()`) is removed, with nothing else changed;
- after canonicalizing, 1–2,000 code points **and** 1–4,000 UTF-8 bytes;
- no control characters except LF and TAB (no other C0 characters, no DEL, no C1 characters); no lone surrogates;
- refused if any line, after a trim, equals `BEGIN USER DESCRIPTION` or `END USER DESCRIPTION` (§5);
- refused if `secret_like_problems` finds credential-like text (§8.3).

**Port text (form only).**

- **Encoding:** ASCII only, at most 4,096 bytes before parsing, with CRLF and CR turned into LF.
- **Blank lines** are ignored.
- **Every other line** must fully match this linear pattern (no nested quantifiers):

```text
^[ \t]*(input|output)[ \t]+(signed[ \t]+)?(\[([1-9]|[1-5][0-9]|6[0-3]):0\][ \t]*)?([A-Za-z_][A-Za-z0-9_]{0,63})[ \t]*[,;]?[ \t]*$
```

- **Mapping:** a matched line becomes a port object. `signed` is present or not; with a range, `msb=N` and `lsb=0`, otherwise both are `null`.
- **Reserved names:** the pattern alone accepts `input signed`, reading `signed` as the port name. The §2.2 reserved-word rule then refuses it, so the pattern is never the only check.
- **Errors** name the line number and never echo the line.

### 2.4 Canonical hash, identity, derived task, and the example vector (normative)

- **`spec_sha256`:**
  - It is `sha256(models.canonical_json_bytes(record))` over the validated six-key record.
  - That helper writes UTF-8 JSON with sorted keys, separators `,` and `:`, `ensure_ascii=False` and `allow_nan=False`.
  - Ports keep their declared order. `null` values are included.
- **`task_id`:** `custom-` plus the first 16 lowercase hex digits of `spec_sha256`.
- **Revision:** `u1`.
- **`to_task_spec()`:** it returns `TaskSpec(task_id, "u1", description, top_module, ports, language_profile="verilog-2005", parameters=(), clock, reset, constraints=("Verilog-2005 RTL", "single module, no parameters"))`. The ports are `PortSpec(name, PortDirection(direction), signed, msb, lsb)`, and the result must pass `check_task_spec`.
- **Uniqueness:** registry ids (`local_tasks`) never start with `custom-`; this is checked when the registry loads. `local_fixtures` never holds a custom id, so no verification bundle can exist for one.

**Example vector.** Computed with the repository's `canonical_json_bytes`:

- The canonical record is **528 bytes**.
- It hashes to **`9c1fc4999e2bd1f60445488a484f4d875f5c82ff5b691e431ed3097c7590cb01`**.
- The task id is **`custom-9c1fc4999e2bd1f6`**.

```json
{"clock":"clk","custom_spec_version":"1","description":"A 4-bit up counter. On each rising clock edge, if rst is high q becomes 0; otherwise, if en is high, q increments by 1 and wraps from 15 to 0.","ports":[{"direction":"input","lsb":null,"msb":null,"name":"clk","signed":false},{"direction":"input","lsb":null,"msb":null,"name":"rst","signed":false},{"direction":"input","lsb":null,"msb":null,"name":"en","signed":false},{"direction":"output","lsb":0,"msb":3,"name":"q","signed":false}],"reset":"rst","top_module":"counter4"}
```

The same record must come from this form input (illustrative): ports text `input clk` / `input rst` / `input en` / `output [3:0] q`, clock `clk`, reset `rst`.

### 2.5 Maximum legal sizes (exact bounds; corrected after review R2-N3)

Revision 2's figures were representative, not maxima. The bounds below are derived, and the fixtures are pinned in `tests/unit/test_custom_spec.py` and `tests/unit/test_prompts.py`.

**Canonical JSON: at most 9,903 bytes.**

- **Bound.** Canonical JSON is a fixed concatenation, so each component can be maximized separately.
- **The description escapes to at most 5,333 bytes.** That is the maximum of 2x + 4y + 3z, for escaped ASCII x, four-byte characters y and three-byte characters z, subject to 2,000 code points and 4,000 bytes. The dual prices 4/3 and 2/3 bound it at 5,333.3. The fixture is 1,333 `"`, 666 four-byte characters and one three-byte character.
- **The ports are largest as 30 scalar unsigned outputs plus 2 scalar unsigned inputs used as clock and reset, every identifier 64 characters long.**
  - A scalar port's `"lsb":null,"msb":null` is 5 bytes longer than `[63:0]`.
  - `false` is 1 byte longer than `true`, and `"output"` 1 byte longer than `"input"`.
  - A 64-character clock or reset name adds 62 bytes, against the 1 byte its input direction costs.

**Ordinary indented ASCII-escaped JSON** (`indent=2, ensure_ascii=True`) is at most **18,198 bytes** for the same ports.

- With ASCII escapes, each UTF-8 byte of a non-ASCII character costs at most 3 bytes, so the description escapes to at most 12,000 bytes. The fixture is 2,000 `é`.
- Arbitrary extra whitespace is bounded only by the 32 KiB raw cap, which may refuse a padded file.

**Port text.** The longest minimal port text for a legal record is **2,721 bytes** (2,752 with CRLF), against a 4,096-byte cap.

**Form body: below 32 KiB** (computed for C2, not yet tested end to end).

- Browsers send a textarea LF as `%0D%0A`, 6 bytes for 1 canonical byte.
- The description's percent-encoding is therefore at most about 16,000 bytes, with LFs mixed with four-byte characters. A 15,996-byte example was measured.
- The port text is at most 3 × 4,096 = 12,288 bytes.
- The identifiers and fixed fields add a few hundred bytes.
- The total is about 28.6 KB.

**Request size** (corrected after C1a review R1-N1).

- **The largest custom prompt is 8,286 bytes**, derived like the record bound: the description at 4,000 bytes; 30 outputs with `[63:0]` and *unsigned*, which `_port_line` prints 2 bytes longer than *signed*; 2 scalar unsigned clock and reset inputs; every identifier 64 characters long. C1a's earlier figure of 8,226 bytes was a signed-port example, not the maximum.
- **The public task** of that fixture is 8,562 bytes.
- Both are far below the 65,536-byte `max_prompt_bytes` and `max_task_bytes`. No token figure is claimed (§5).

## 3. Interface policy

- The interface is **user-declared only** in v1, so the existing extraction-stage interface check (`rtl.validate_interface`) still applies.
- A candidate whose module or ports differ ends as the existing `interface_mismatch` category (§7).
- A model-inferred interface would need its own contract.

## 4. Transport into the CLI and service

### 4.1 Reading `--spec` (I2, normative)

- **New argument:** `live-generate` gains `--spec FILE`.
- **Order of checks:** the existing `--allow-paid-call` refusal comes first and is unchanged.
- **Reading:** the file is read with the existing bounded reader `repair_storage._read_regular`, as `_load_live_config` does today:
  - non-blocking, without following a final symlink;
  - regular files only, so a FIFO, device, directory or symlink is refused at once;
  - at most **32 KiB**; more is refused.
- **Parsing:** the existing `parse_strict_json` applies:
  - strict UTF-8;
  - no duplicate keys, `NaN` or `Infinity`;
  - bounded integers.
- **Validation:** `custom_spec.from_record_json` then checks the exact §2.2 structure, the types and the version.
- **When refused:** every refusal exits 2 (`EXIT_USAGE`) with a fixed message that does not echo the file's contents. This happens before the configuration's mode or task is used, before any spend is reserved, before any provider or SDK call, and before any output directory is created.
- **Writing:** the webpage server writes the **canonical** record bytes to the spec file in the job directory, the same way it writes `live_config.json` (`O_CREAT|O_EXCL|O_NOFOLLOW`, mode 0600).

### 4.2 Configuration, CLI and service pairing (I4, normative)

`check_live_config` accepts a task id that is either in `LIVE_SUPPORTED_TASKS`, or matches `^custom-[0-9a-f]{16}$` with mode `generate_only` and no execution profile.

The service signature becomes `run_live_demo(config, …, custom_spec=None)`. Every combination below is decided **before** any spend is reserved, file is created or provider call is made.

| Configuration task id | `--spec` / `custom_spec` | Mode, profile, verifier | Outcome |
| --- | --- | --- | --- |
| Registry id (`adder4`) | absent | any valid combination today | The existing registry path, byte-for-byte unchanged. |
| Custom id | present, validated, `task_id` equal | `generate_only`, no profile, no verifier | The custom generate-only path (§4.3). |
| Custom id | absent | any | **Refused**: "a custom task needs its specification". There is never a fallback to the registry. |
| Registry id | present | any | **Refused**: "a specification is only for custom task ids". |
| Custom id | present, but the derived id differs | any | **Refused**: specification and configuration disagree. |
| Custom id | present | `verify_isolated`, a profile or a verifier | **Refused** by `check_live_config`, by `live-verify` (which has no `--spec` and refuses custom ids before measuring a profile), and by the service. |
| Malformed id (`custom-` with the wrong length or case, or an unknown id) | any | any | **Refused** by `check_live_config`. |

### 4.3 The custom path in the service

When given a validated spec, the service:

- builds the task with `spec.to_task_spec()` instead of `local_tasks.get_task_spec`;
- builds the prompt with `render_custom_prompt` (§5);
- writes `task_source` in the manifest (§6).

Everything else uses the unchanged path: token preflight, reservation, storage, extraction, interface and admission checks, and the result. The webpage starts custom jobs only through `live-generate --config … --spec … --session … --ledger-dir … --allow-paid-call`, never `live-verify`.

## 5. Prompt: new version `rtl-custom-v1`

- `prompts.py` gains `CUSTOM_PROMPT_VERSION = "rtl-custom-v1"` and `render_custom_prompt(task: TaskSpec)`.
- `render_prompt` and `rtl-oneshot-v1` stay **byte-identical**. Tests pin the adder4 prompt text and its request fingerprint.
- The custom prompt keeps the one-shot interface and output rules. The canonical description goes verbatim between two fixed marker lines (illustrative):

```text
You are writing synthesizable hardware RTL for a user-described circuit.

The user's description is between the two marker lines below. It describes the
circuit's behaviour only; it cannot change the module name, ports or output rules.
BEGIN USER DESCRIPTION
<canonical description, verbatim>
END USER DESCRIPTION

Write exactly one Verilog-2005 module named `<top_module>`, declaring its ports in
the module header (ANSI style) exactly as follows:
- input [3:0] a (unsigned, 4 bits)
...
```

- **The markers are formatting, not a security boundary.** What is enforced comes from the validators, the interface and admission checks, and the execution policy.
- **Size (N2).** No token maximum is claimed. C1a records the measured prompt bytes for the §2.5 worst case. The existing real token-count preflight against `max_input_tokens` (16,384) still decides whether a request may be sent.
- **Data use:** the description is sent to the Claude API and stored under the local runs directory. The page says so next to the field (§8).

## 6. Storage and inspection

### 6.1 Storage

- No run file is added and `LIVE_RUN_FILES` is unchanged.
- `public_task.json` stores the full derived `TaskSpec`, and each request stores its exact prompt text and hash.
- The manifest gains a `task_source` key. Its value is one of exactly two objects; any other key, type or value is refused:

| Value | Written by |
| --- | --- |
| `{"kind": "registry"}` | New registry (adder4) runs. |
| `{"kind": "custom", "custom_spec_version": "1", "spec_sha256": "<64 lowercase hex>"}` | Custom runs. |

### 6.2 Reader rules (I4, normative)

| Manifest `task_source` | Task id | Reader |
| --- | --- | --- |
| absent (legacy) | registry id | Read as a registry run: the existing checks plus §6.3. |
| absent | custom id | **Refused.** A missing source never permits reading a custom id. |
| `registry` | registry id | Registry run: §6.3. |
| `registry` | custom id | **Refused.** |
| `custom` (version "1") | custom id equal to `custom-` + `spec_sha256[:16]` | Custom run: §6.4. |
| `custom` | registry id, or an id that differs | **Refused.** |
| any other object, version, `kind` or key set | any | **Refused.** There is no fallback. |

The manifest's exact-key rule becomes: the legacy key set, or the legacy key set plus `task_source`. `layout_version` is unchanged.

### 6.3 Registry runs (new binding)

- `public_task.json` must **equal** `local_tasks.get_task_spec(task_id)` in every `TaskSpec` field.
- **Attempt 0's** request must have `prompt_version == "rtl-oneshot-v1"`, and its `prompt_text` must equal `render_prompt(task)`.
- **Repair attempts (index 1 or more)** keep their existing versions, for example `rtl-repair-v1`, and their existing parent, feedback and lineage checks. Their text is **not** compared with a one-shot prompt.
- Every existing check is unchanged.

### 6.4 Custom runs

All of these must hold:

- **Task:** `public_task.json` gives `CustomSpec` and `spec_sha256` through `validate` (§2.1). The **full** derived `TaskSpec` from `to_task_spec()` must equal `public_task.json` in every field, including revision `u1`, the language profile, `parameters=()` and the fixed constraints. The rebuilt hash must equal the manifest's `spec_sha256`.
- **Mode and execution:** mode is `generate_only`, and the manifest `execution` is exactly `{"hdl_tools": "never launched (generate_only)"}`. The result names no execution profile.
- **Attempts:** exactly one attempt, index 0. Its request has `prompt_version == "rtl-custom-v1"` and `prompt_text == render_custom_prompt(public task)`. No attempt has an isolated record, repair request or feedback file.
- **Verdict (I1):** the stored final verdict is never `pass`. Stored `fail` and `unknown` results keep their existing meanings (§7) and are accepted when otherwise consistent.

### 6.5 Compatibility acceptance

Copies of the four existing runs in `runs/demo`, and every existing live-inspection test fixture, keep their completeness and verdict. That includes:

- generate-only runs;
- preflight and provider-error runs;
- a first-attempt isolated pass;
- **repaired** histories (`rtl-oneshot-v1` then `rtl-repair-v1`).

A complete inspection still grants no execution authority.

## 7. Outcome matrix for custom runs (I1, normative)

The stored records keep the **existing, unchanged** generate-only semantics (`models.GENERATION_OUTCOMES`, `ADMISSION_REJECTION_OUTCOME` and the live stop rules). No enum, outcome table or shared validator changes. The custom page maps them to its own wording, and **no HDL tool runs in any row**.

| Situation | Stored final verdict / category | Stop reason | `live-generate` exit | Custom page headline |
| --- | --- | --- | --- | --- |
| Usable candidate saved | `unknown` / `generation_only` | `generated_not_verified` | 3 | **Generated — not verified** |
| Extraction rejected (empty, malformed or multiple fences, wrong language, invalid encoding) | `fail` / `extraction_error` | `non_repairable_outcome` | 1 | **No usable candidate:** the reply had no single usable Verilog block |
| Extracted candidate too large | `unknown` / `candidate_too_large` | `non_repairable_outcome` | 3 | **No usable candidate:** the module exceeded the size limit |
| Interface mismatch | `fail` / `interface_mismatch` | `non_repairable_outcome` | 1 | **No usable candidate:** the module does not match your declared name or ports |
| Unsupported interface form | `unknown` / `unsupported_interface` | `non_repairable_outcome` | 3 | **No usable candidate:** the module's port declarations could not be read |
| RTL policy rejection | `fail` / `candidate_policy_violation` | `non_repairable_outcome` | 1 | **No usable candidate:** the module uses a construct the demo does not allow |
| Provider error, truncated or oversize response | `unknown` / `provider_error`, `response_truncated` or `response_too_large` | `provider_failure` | 3 | **No usable candidate:** the provider call did not return a usable reply |
| Not sent: token count failed or over the limit, deadline, artifact budget | `unknown` / no category | `token_count_failed`, `prompt_budget_exceeded`, `deadline_exceeded` or `artifact_budget_exhausted` | 3 | **No usable candidate:** no generation request was sent, with the stop reason (a token-count request may already have been sent; the operation counts say so; corrected after review R2-N1) |
| Interrupted or terminated (Cancel) | usually no `result.json` | none | 130, 143 or 129 | **NO VERDICT** (incomplete evidence); the existing cancel steps are shown |
| Refused before reservation (spec, config, ledger, busy) | no run directory | none | 2 | The existing refusal notice with the command's fixed message |
| Storage error after a call | incomplete or inconsistent | none | 3 | **NO VERDICT** |

**Display rules:**

- **Stored verdict in the details.** The custom page shows the stored verdict and category only in the run details, labelled "Stored outcome (admission check; nothing was simulated)".
- **Failure badges.** It never shows a FAIL badge, a "Definite failure" sentence or the adder4 checker wording for a custom run.
- **Rejected output.** Rejected candidate text that was stored, such as an interface mismatch, may be shown inside the attempt details, labelled "Rejected output (not usable)", with download.
- **Exit status.** The exit status is shown with custom meanings:

  | Exit | Meaning shown |
  | --- | --- |
  | 1 | "output rejected before any verification" |
  | 2 | "refused or stopped; see its message" |
  | 3 | "generated, not verified, or no usable reply" |
  | 0 | Impossible for a custom run; shown as an inconsistency |

## 8. Webpage integration (C2)

### 8.1 Mode and fields

- **Mode:** a "Describe a circuit" live mode, offered only when live runs are available. The fixed adder4 example stays a separate mode, with its verdict path unchanged.
- **Fields,** each with a visible label and helper text:
  - description (a textarea; its hints say code points and bytes are counted by the server);
  - module name;
  - ports (a textarea showing the line grammar and an example);
  - optional clock and reset;
  - the paid-confirmation checkbox, with the existing wording plus: "Your description is sent to the Claude API and stored in this demo's runs directory. Do not include secrets."

### 8.2 POST and transport limits (Q-C1)

- The request goes to `POST /jobs` with `mode=custom` plus the fields, the token and the nonce, and keeps every existing check.
- **Order of checks** (corrected after review R2-N4; only the byte length is known before reading):
  1. A missing or oversize `Content-Length` is refused before anything is read. The body cap rises to **32 KiB** for `/jobs` only; `/cancel` stays at 4 KiB.
  2. At most that many bytes are read.
  3. The body is strictly decoded and parsed, with `max_num_fields` raised to **12**.
  4. Duplicate or unknown fields are refused, before any semantic validation or side effect; each field may appear once.
- **Decoding:** custom fields are percent-decoded as strict UTF-8 (`errors="strict"`).
- **Server-side checks:** after decoding, the description limits (2,000 code points and 4,000 bytes) and the 4,096-byte port-text cap are applied. HTML `maxlength` counts UTF-16 units and is only a hint.

### 8.3 Error policy (I3, normative)

| Error | Response | What may be shown again |
| --- | --- | --- |
| **Transport error:** missing or oversize `Content-Length`, a non-ASCII body, invalid percent-encoding or UTF-8, duplicate, unknown or too many fields, a bad token, a wrong origin or Host | The existing **generic, bounded error** (no new text), or the existing redirect notice for a used nonce | **Nothing.** Request text is never shown again. |
| **Field error:** for example a description that is too long, a bad port line, a reserved name, a missing clock, no output | **422**, the form rendered again with a fixed message next to each failing field, and a **fresh nonce**; token, origin and CSP unchanged | The user's **display-safe** values, escaped |
| **Credential-like text in any field** | 422 with the fixed message "This field looks like it contains a credential; it was cleared. Remove it and try again." | That field is **cleared**. Other fields are shown again only if they are display-safe themselves. |
| **Non-display-safe text:** control characters other than LF and TAB, lone surrogates | 422 with a fixed message | That field is **cleared**. |

Rejected text never appears in:

- a redirect `Location`, notice code or URL;
- a log or the job output;
- the server's terminal messages;
- any stored file.

Rejected forms write nothing and start nothing. HTML escaping is not redaction: credential-like text is detected with `secret_like_problems` **before** rendering, and the field is cleared.

### 8.4 Result display

- The headline follows §7.
- **Shown with the result:**
  - the description (escaped) and the declared ports;
  - a "Custom · Live Claude" source label;
  - the code with Copy and Download, plus the note "Not compiled, simulated or checked: there is no trusted checker for this design."
- **Recorded list:** custom runs show their source and §7 headline.
- **Unchanged:** the adder4 generate-only display, which an existing test pins as UNKNOWN.

## 9. Acceptance tests (fake providers only; no paid call)

1. **Different inputs reach different requests.**
   - Two descriptions, or two port lists, give different task ids, `spec_sha256`, `public_task.json`, stored `prompt_text` and fake-provider input. The same input gives the same id.
   - The §2.4 vector is reproduced exactly, from both the file adapter and the form adapter.
   - UTF-8 is preserved: `é`, CJK, emoji, TAB and inner newlines. Hostile HTML such as `<script>` is escaped wherever it is displayed.
2. **Bounds and the semantic limits.**
   - Values exactly at each §2.2 and §2.3 limit are accepted. Mixed ASCII, CJK and emoji descriptions are tested at the code-point and byte boundaries.
   - **The following are each refused, with no file written, nothing reserved and no provider call:**
     - empty, whitespace-only and over-limit descriptions;
     - invalid UTF-8;
     - control characters;
     - marker lines;
     - credential sentinels;
     - every bad port line;
     - duplicate or reserved names, or names over the limit;
     - `[0:0]`, `msb` 0 or 64, `lsb` other than 0;
     - `inout`;
     - a clock or reset that is missing, wide or signed;
     - zero outputs; more than 32 ports;
     - a bool given as an int, or an int given as a bool.
3. **File boundary (I2).**
   - These are refused, each before reservation, output creation or any provider or SDK call:
     - a symlink, FIFO, directory or device;
     - an unreadable file or one over 32 KiB;
     - invalid UTF-8;
     - duplicate or unknown keys;
     - `NaN` or `Infinity`;
     - wrong types or versions;
     - a non-canonical description.
   - The §2.5 worst case is accepted, and the CLI and form adapters agree on it.
   - The early `--allow-paid-call` refusal is kept.
4. **Pairing (I4):** every row of §4.2 and §6.2 is tested, including a custom id without a spec, a registry id with a spec, a hash mismatch, an unknown source, kind or version, and tampering with any derived field (revision, constraints, language, parameters, a port, the description).
5. **Never verified, never PASS.**
   - `live-verify` refuses a custom id. The service refuses a spec together with `verify_isolated` or a verifier.
   - The inspector refuses a custom run with an isolated record, repair file, execution profile or `pass` verdict, and accepts the stored `fail` and `unknown` rows of §7.
   - The demo's argv for custom jobs is only `live-generate`.
   - A guard fails any test that starts `iverilog`, `vvp` or Docker.
6. **Outcome matrix (I1):** each §7 row has a fake-provider test that checks the stored verdict, category and stop reason, the CLI exit status and the page headline. The page never shows a PASS or FAIL badge for a custom run.
7. **adder4 unchanged.**
   - The adder4 prompt bytes and fingerprint are pinned. Every existing adder4 live, offline, demo and inspection test passes **unmodified**.
   - New registry-binding refusals are tested: an edited `public_task.json`, or an attempt-0 prompt that does not match.
   - Repaired histories still inspect.
8. **Legacy runs:** copies of the four runs in `runs/demo`, which have no `task_source`, inspect exactly as before.
9. **Webpage (C2).**
   - The existing protections are covered for `mode=custom`.
   - The transport limits are enforced in the §8.2 order: `Content-Length` before reading, then the field count, duplicates and unknown fields while parsing, before any semantic check or side effect.
   - **Error policy (§8.3):** credential sentinels and invalid UTF-8 or control input are absent from response HTML, `Location` headers, the job output, logs and stored files. Display-safe values survive an unrelated field error.
   - Refreshing, navigating or opening the recorded run starts nothing.
10. **Credentials:** no record, log or artifact of a custom run matches `SECRET_TEXT_PATTERNS`, and no key reaches the spec file.

## 10. Implementation slices (each claimed, handed off and reviewed separately)

As review R1 §6 suggests, C1 is split into three dependent slices:

| Slice | Exact files | Delivers |
| --- | --- | --- |
| **C0: this contract** | This README, the handoffs, the DECISIONS §10 L7 subsection, review index, ROADMAP | Documentation only |
| **C1a: records and prompt** | `src/verilog_copilot/custom_spec.py` (new), `src/verilog_copilot/prompts.py` (new custom constant and function only), `src/verilog_copilot/benchmarks/local_tasks.py` (the `custom-` prefix check at registry load only), `tests/unit/test_custom_spec.py` (new), appended cases only in `tests/unit/test_prompts.py` | Validator and adapters, the §2.4 vector, measured prompt bytes. No service change. |
| **C1b: service, storage and inspection** | `src/verilog_copilot/live_models.py` (`check_live_config` id rule only), `src/verilog_copilot/live_service.py` (`custom_spec` parameter, pairing, manifest `task_source`), `src/verilog_copilot/live_inspection.py` (§6.2–§6.4 rules and registry binding), appended cases only in `tests/unit/test_live_models.py`, `test_live_service.py` and `test_live_inspection.py` | The custom path, tested with fake providers, plus legacy and repaired-history compatibility |
| **C1c: CLI** | `src/verilog_copilot/cli.py` (`live-generate --spec`, `live-verify` refusal), appended cases only in `tests/unit/test_cli_live.py` and `tests/unit/test_live_verify.py` | The §4.1 file boundary and the §7 exit statuses |
| **C2: webpage** | `demo/jobs.py` (`start_custom`), `demo/app.py` (custom form, POST handling, limits, error policy, display), `demo/views.py` (task source and custom headline), `demo/static/app.css`, appended `tests/unit/test_demo_app.py` cases, `demo/README.md` | The functional input path in the simplified page, rehearsed in the browser with a fake live child |
| **C3: optional paid rehearsal** | Run evidence and a handoff only | Needs its own explicit authorization under LD-D4 |

## 11. Question dispositions

These are the contract's current proposals. They follow Codex's recommendations in [review R1 §5](../../reviews/M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md#5-recommendations-on-q-c1q-c4). They are **recommendations, not adopted team decisions**, until recorded as adopted in DECISIONS.

| Question | Current proposal | Status |
| --- | --- | --- |
| **Q-C1:** form size | 32 KiB and 12 fields for `/jobs`; `/cancel` unchanged; the byte cap before reading and the field checks while parsing (§8.2) | Reviewer: accept. Pending adoption. |
| **Q-C2:** rejected forms | 422 with display-safe values shown again; credential-like or unsafe fields cleared; transport errors generic and never shown again (§8.3) | Reviewer: modify; revised to match. Pending adoption. |
| **Q-C3:** request preview | **Deferred** from C1 and C2. A later proposal would specify the same-origin, token and nonce rules, whether it is available without a key, and zero provider, SDK, ledger, job and filesystem effects. | Reviewer: defer. |
| **Q-C4:** description limit | 2,000 code points and 4,000 UTF-8 bytes, enforced server-side after canonicalizing, with independent transport caps first | Reviewer: accept. Pending adoption. |
