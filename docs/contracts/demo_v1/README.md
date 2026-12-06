# Demo v1 Contract — Named Descriptions, Optional Interface, Job Navigation and the US$20 Budget

**Contract version:** demo v1, revision 1 (slice V1-A)
**Date:** December 5, 2026 (America/New_York)
**Author:** Claude Code (implementation role)
**Work order:** [M3_DEMO_V1_PLAN](../../milestones/M3_DEMO_V1_PLAN.md); user requirements in [DECISIONS LD-D7](../../DECISIONS.md#ld-d7--demo-v1-workflow-and-us20-local-development-ceiling-december-5-2026)
**Builds on:** [custom_spec_v1](../custom_spec_v1/README.md) (unchanged by this document) and [live_demo_v1](../live_demo_v1/README.md)
**Status:** **proposed; awaits Codex review.** Nothing here is implemented. Every engineering choice is a proposal; they are listed together in §13. The user requirements it serves (LD-D7) are confirmed.
**Status update, December 5, 2026:** [review V1-A R1](../../reviews/M3_DEMO_V1A_CONTRACT_REVIEW_R1.md) approved this contract with non-blocking issues; team adoption of §13 remains separate. §10 is implemented ([V1-B handoff](../../reviews/M3_DEMO_V1B_BUDGET_HANDOFF_R1.md), [review](../../reviews/M3_DEMO_V1B_BUDGET_REVIEW_R1.md)). §2–§5's records, `derive-1`, task predicate, prompt and `observe-1` reader are implemented as pure functions in slice V1-C1 ([handoff](../../reviews/M3_DEMO_V1C1_RECORDS_HANDOFF_R1.md); [review](../../reviews/M3_DEMO_V1C1_RECORDS_REVIEW_R1.md)), with §5.2/§5.4 revised for review N1.
**Status update, V1-C2, December 5, 2026:** the service, manifest `task_source`, inspector (§5.4's rule and §6) and the CLI and job spec file are implemented ([handoff](../../reviews/M3_DEMO_V1C2_WIRING_HANDOFF_R1.md); Codex review pending). A version "2" specification now runs generate-only through `live-generate --spec`, with fake providers only so far. §9's validated label is available as `live_inspection.manifest_custom_spec_v2`. The pages (§8, §9 display) are V1-D: until then the existing result page shows a complete v2 run with nothing claimed.
**Status update, V1-D1, December 5, 2026:** §5.3's wording, §8.5's result view (except the "Back to Describe" link, which stays "Back to workspace" until the Describe tab exists in V1-D2) and §9's History names are implemented in `demo/views.py` and `demo/app.py` ([handoff](../../reviews/M3_DEMO_V1D1_DISPLAY_HANDOFF_R1.md); Codex review pending), tested with fake providers only. The tabs, Describe form, routes, job view and optional pre-fill (§8.1–§8.4) remain V1-D2.
**Status update, V1-D2, December 5, 2026:** §7 and §8.1–§8.4 are implemented in `demo/app.py`, `demo/jobs.py` (the job's label, outside `/api/status`) and `demo/static/app.js` ([handoff](../../reviews/M3_DEMO_V1D2_PAGES_HANDOFF_R1.md); Codex review pending), tested over loopback HTTP with fake child commands and fake providers only. The result view's link is now "Back to Describe". `mode=live` is kept as an alias of `mode=example` (§8.3). §8.5's wording is narrowed for review M3-V1A-R1-N2. The optional pre-fill (V1A-P11) is **not** implemented. No native browser walkthrough yet (V1-E).
**Status update, V1-D2 correction R2, December 5, 2026:** review M3-V1D2-R1-I1 (an unused Cancel form from a finished job cancelled the newer job) is addressed in `demo/app.py` and `demo/jobs.py` ([handoff R2](../../reviews/M3_DEMO_V1D2_PAGES_HANDOFF_R2.md); Codex re-review pending): §8.2's `/cancel` row now names its job, tested over loopback HTTP with fake child commands only.
**Status update, V1-E, December 5, 2026:** [V1-D2 review R2](../../reviews/M3_DEMO_V1D2_PAGES_REVIEW_R2.md) approved §7–§8 with non-blocking issues. The acceptance handoff ([V1-E](../../reviews/M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md); Codex review pending) adds a scripted headless-Chrome rehearsal over the real server with a fake provider, and one change it motivated: both paid-confirmation boxes carry `autocomplete="off"`, so a page the browser re-fetches on Back does not come back with consent ticked (§8.5's guarantee itself is unchanged). The optional pre-fill (V1A-P11) remains not implemented. Native, person-operated browser checks remain open.

**Evidence this contract relies on.**
- [History review R2](../../reviews/M3_DEMO_HISTORY_REVIEW_R2.md): approved the current workspace, History and attention behaviour that V1-D keeps.
- [Software closeout review R1](../../reviews/M3_SOFTWARE_CLOSEOUT_REVIEW_R1.md): its deferred N1 and N2 wording items are folded into V1-E (plan §7.12), not here.
- The custom-v1 contract and its reviews: they define the generate-only semantics that v2 keeps.

The JSON files in this directory are examples. The two `custom_spec_v2.*.json` files and the hashes in §2.5 are **normative vectors**. They were computed with the repository's `models.canonical_json_bytes` and `sha256_bytes` from hand-written records, because no v2 validator exists yet. V1-C must reproduce them exactly.

Code and page text below are illustrative unless marked **normative**.

## 1. Scope

| This contract defines | It does not define or change |
| --- | --- |
| Custom specification **version "2"**: a human-readable **label**, a module identifier that is either declared or derived from the label, and an interface that is either **declared** or **model-selected** (§2) | custom_spec v1: its record, hash vector, `rtl-custom-v1` prompt, `--spec` files and stored-run inspection stay valid byte for byte (§11) |
| The derived public task for v2 (revision `u2`), including the one narrow validator relaxation that an empty port list needs (§3) | Any automatic compile, lint, simulation or repair of custom output. Custom output stays **Generated — not verified**. |
| Prompt `rtl-custom-v2` (§4) and the observed-interface reading of model-selected ports (§5) | Any second API call to plan the interface. There is still at most one token count and one inference. |
| The manifest's v2 `task_source` and the reader rules (§6), and History names (§9) | `LIVE_RUN_FILES`, the custom run layout, `layout_version`, the ledger format |
| The verified adder example's authority inside Describe (§7) | The adder4 task, its trusted checker, fixtures or the isolated execution gate |
| The page routes for Describe, the job view, the result view and legacy URLs (§8) | A job database, sign-in, a framework, public hosting, new browser storage |
| The split between the **current US$20** new-run policy and **historical US$25** record validation (§10) | Provider billing settings or any Anthropic account balance |

## 2. Custom specification version "2"

### 2.1 Record (normative)

The record is a JSON object with **exactly** these nine keys; unknown or missing keys are refused, and optional values are an explicit `null`.

| Key | JSON type | Rule |
| --- | --- | --- |
| `custom_spec_version` | string | Exactly `"2"`. |
| `label` | string | The design's display name (§2.2). |
| `description` | string | Exactly the v1 description rules (custom_spec_v1 §2.3): canonical text, 2,000 code points and 4,000 UTF-8 bytes, restricted control characters, no marker lines, no credential-like text. |
| `top_module` | string | The v1 identifier rules: 1–64 characters, not a Verilog-2005 keyword, not starting with `custom_`. With declared ports, it differs from every port name. |
| `top_module_origin` | string | `"declared"` (typed in Advanced) or `"derived"`. When `"derived"`, `top_module` **must equal** `derive_module_name(label, port names)` (§2.3); the validator recomputes it. |
| `interface` | string | `"declared"` or `"model_selected"`. |
| `ports` | array or `null` | `"declared"`: 1–32 port objects with exactly the v1 rules (five keys, `input`/`output`, at least one output, `[N:0]` with 1 ≤ N ≤ 63 or scalar). `"model_selected"`: exactly `null`. |
| `clock` | string or `null` | `"declared"`: the v1 rule (a scalar unsigned input). `"model_selected"`: exactly `null` (proposal V1A-P3). |
| `reset` | string or `null` | Same as `clock`, and different from it. |

A **declared** v2 record carries the same interface information as a v1 record, plus a label and an origin. A **model-selected** record carries no ports at all. Ports are never invented, defaulted or copied from the adder example.

### 2.2 Label (normative)

The label is for people. It never becomes a path, a URL component, a module name by itself or a task identity.

- **Encoding:** strict UTF-8 (invalid bytes refused, never replaced).
- **Canonical form:** Python `str.strip()`. The record must already be canonical; the form adapter strips once and never rewrites anything else.
- **Length:** 1–80 code points **and** at most 256 UTF-8 bytes.
- **Forbidden characters:**
  - every Unicode `Cc` character, TAB and LF included, because a label is one line;
  - lone surrogates;
  - the bidirectional controls U+061C, U+200E, U+200F, U+202A–U+202E and U+2066–U+2069, which could make an escaped label display misleadingly.
- **Credential check:** `live_models.secret_like_problems` must find nothing. This uses the v1 error policy: the field is cleared and a fixed message is shown.
- **Output:** always escaped, in HTML text and in attributes alike.
- **Repeats are allowed.** Runs with the same label are told apart by time and outcome (§9).

### 2.3 Derived module identifier: `derive_module_name` version `derive-1` (normative)

The identifier is a function of the label and, for declared ports, the port names. It never depends on model output.

1. Read the label left to right. Each ASCII letter or digit is kept and lowercased. Any run of other characters, including non-ASCII letters, becomes one `_` separator between kept characters. A separator is never emitted at the start or the end.
2. If nothing was kept, the result is `circuit`. (`design` is itself a Verilog-2005 keyword.)
3. If the result starts with a digit, prefix `m_`.
4. If the result starts with `custom_`, prefix `design_`.
5. Truncate to 48 characters and remove trailing `_`.
6. If the result is a Verilog-2005 keyword (`custom_spec.VERILOG_2005_KEYWORDS`), append `_design`.
7. With declared ports, if the result equals a port name, append `_top`. If that also equals a port name, try `_top2`, `_top3` and so on, appended to the step-6 result, and take the first name that is free.

The result is always a valid v1 identifier that differs from every declared port. It has at most 54 characters: at most 48 after step 5, plus at most `_top32`, because 32 ports can block at most 32 candidates. A keyword grows only to 26 characters with `_design`, since the longest Verilog-2005 keyword has 19. Vectors, computed by the reference script named in the handoff:

| Label | Derived `top_module` |
| --- | --- |
| `Traffic light controller` | `traffic_light_controller` |
| `4-bit up counter` | `m_4_bit_up_counter` |
| `UART TX (9600 baud)` | `uart_tx_9600_baud` |
| `café latte` | `caf_latte` |
| `交通灯控制器` | `circuit` |
| `Module` | `module_design` |
| `Design` | `design_design` |
| `custom_fifo` | `design_custom_fifo` |
| `A deliberately long design name that runs past the forty-eight character cap` (77 characters) | `a_deliberately_long_design_name_that_runs_past_t` (48) |
| `Enable`, with a declared port `enable` | `enable_top` |
| `Enable`, with declared ports `enable` and `enable_top` | `enable_top2` |

If Advanced supplies a module identifier, it is used as typed (after v1 validation) and `top_module_origin` is `"declared"`. An invalid typed identifier is a field error; it is never silently replaced by a derived one.

### 2.4 Hash, identity and derived values (normative)

- **`spec_sha256`:** `sha256(models.canonical_json_bytes(record))` over the validated nine-key record. This is the **request identity**, frozen from the accepted input **before** any inference. It covers the label, both origins and the `null` interface.
- **`task_id`:** `custom-` plus the first 16 lowercase hex digits of `spec_sha256`. It is the same namespace as v1. A v1 and a v2 record cannot share bytes, because `custom_spec_version` is hashed.
- **What is never done:**
  - no hash computed from the model's answer replaces or supplements `spec_sha256`;
  - observed ports are never written into the task, the record or the manifest's record (§5.4).
- **Existing hashes:** the request fingerprint (`models.request_fingerprint`) and the candidate hash are computed exactly as today.

### 2.5 Example vectors (normative)

| File | Canonical bytes | `spec_sha256` | `task_id` |
| --- | --- | --- | --- |
| [custom_spec_v2.model_selected.json](custom_spec_v2.model_selected.json) | 438 | `3183b7fc04e14a6592ebbc523162c6110dea9f375b3be94afc1e4b388c9e0218` | `custom-3183b7fc04e14a65` |
| [custom_spec_v2.declared.json](custom_spec_v2.declared.json) | 609 | `cddd5c6a46c37481d298e9334ef1cf6d926115f6321ff3f2909a458279264eef` | `custom-cddd5c6a46c37481` |

- **The file bytes are canonical**, with no trailing newline, so `shasum -a 256` of each file equals its `spec_sha256`. These are the bytes the server writes as the job's `--spec` file.
- **The declared example** reuses the v1 counter description and ports. Its hash differs from the v1 vector (`9c1fc499…`, re-checked unchanged by the same script) because the version, label and origin are hashed.
- **The model-selected example** mentions a reset only in its description. That is deliberate: the reset's existence and polarity are the model's choice, which §5 reports, not a declared fact.

### 2.6 Wire forms

- **File (`--spec`).** `custom_spec.from_record_json` dispatches on `custom_spec_version`:
  - `"1"` goes to the unchanged v1 validator;
  - `"2"` goes to the v2 validator;
  - anything else is refused.
  The transport rules are unchanged: bounded no-follow read, 32 KiB, strict JSON, exit 2 before any reservation.
- **Form (Describe, §8.3).** A new `from_describe_form` adapter:
  - **Description:** canonicalized as in v1.
  - **Label:** stripped once.
  - **Module identifier:** an empty field means derived; non-empty means declared.
  - **Ports:** an empty field means model-selected. Non-empty port text is parsed with the v1 line grammar and means declared.
  - **Clock and reset:** non-empty clock or reset with empty ports is a **field error** (V1A-P3). Empty controls stay empty: no adder defaults.
- **Size.** The v2 canonical record is at most the v1 bound (9,903 bytes) plus the label and the two new keys: under 10.3 KB, inside the unchanged 32 KiB file cap.
  - The form body adds at most 768 percent-encoded bytes for the label to the v1 estimate of about 28.6 KB, which stays under the unchanged 32 KiB body cap.
  - V1-C pins both bounds with maximum fixtures, as v1 did.

## 3. Derived public task (revision `u2`)

### 3.1 Derivation (normative)

`CustomSpecV2.to_task_spec()` returns:

```text
TaskSpec(task_id, "u2", description, top_module,
         ports = declared ports in order, or () when model-selected,
         language_profile="verilog-2005", parameters=(),
         clock, reset,            # always None when model-selected
         constraints=("Verilog-2005 RTL", "single module, no parameters"))
```

- **Label and origins.** The label and `top_module_origin` are **not** task fields. `TaskSpec` and `TASK_SPEC_PUBLIC_FIELDS` are unchanged, so every existing task hash, request fingerprint and stored task stays identical.
- **Revision.** `u2` keeps the two versions apart:
  - the v1 `from_task_spec` requires `u1`, so a v2 task can never inspect as v1;
  - the v2 rebuild requires `u2`, so a v1 task can never inspect as v2.
- **Example.** [public_task.custom_v2.model_selected.json](public_task.custom_v2.model_selected.json) is the model-selected example's task, in the exact encoding that `live_storage` writes.

### 3.2 The one validator relaxation (V1A-P4)

Today `models.check_task_spec` refuses that example with `ports must be a non-empty tuple`; the reference script confirms this. The proposed change is that `check_task_spec` accepts `ports == ()` **only** when all of these hold:

- the task id fully matches `custom-[0-9a-f]{16}`;
- `revision == "u2"`;
- `clock is None` and `reset is None`.

Every other task keeps today's rule, and a non-empty port list is checked exactly as today.

**Where the id pattern lives.** `models` imports only the standard library, and the custom_spec_v1 §2.1 import graph must stay acyclic, so `models` cannot import `live_models` or `custom_spec`. V1-C moves the pattern into `models` as `CUSTOM_TASK_ID_RE` and `is_custom_task_id`. `live_models.CUSTOM_TASK_ID_RE`, `live_models.is_custom_live_task_id` and `custom_spec.is_custom_task_id` keep their names but use it, so no fourth copy exists. A test pins that all three names accept and refuse the same ids. The table below covers every caller found by `grep "check_task_spec("`: 16 matching lines in 10 modules, grouped.

| Caller | An open (`ports == ()`) `u2` task |
| --- | --- |
| `models.check_request` (generation requests) | Accepted, so the live attempt-0 request can carry the open task. |
| `prompts.render_prompt` (`rtl-oneshot-v1`) | **Must refuse**, explicitly: it is a registry prompt and prints port lines. |
| `prompts.render_custom_prompt` (`rtl-custom-v1`) | **Must refuse** an open task and any `u2` task. v1 text is rendered only for `u1` (§4). |
| `prompts.build_generation_request` (offline M2 generation) | Unreachable for a custom id, because the configured task must equal a registry task. V1-C's regression test covers it with the other offline paths. (`repair_prompts` does not call `check_task_spec`; live repair is unreachable for custom ids, see the row below.) |
| `live_storage.write_public_task` | Accepted. |
| `live_inspection` (task load) | Accepted, then the §6 source rules decide. |
| `generation_storage`, `repair_storage`, `repair_controller`, `repair_models` (offline M2 and live repair) | Unreachable: their tasks come from `local_tasks`, and live repair needs `verify_isolated`, which `check_live_config` refuses for custom ids. V1-C adds a regression test that each still refuses a custom id. |
| `benchmarks.local_tasks` | Registry only; registry ids never start with `custom-` (checked at load). |
| `custom_spec.to_task_spec` (v1) | Unchanged; v1 always has ports. |
| `rtl.validate_interface` | **Never called** for an open task. The service dispatches on `task.ports == ()` to §5's observer. A direct call on an open task must return `unsupported` with a fixed diagnostic, never `ok` and never a list of "unexpected port" mismatches. |

## 4. Prompt `rtl-custom-v2`

- **One version label for every v2 run.** `prompts.CUSTOM_V2_PROMPT_VERSION = "rtl-custom-v2"`, rendered by `render_custom_v2_prompt(task)`, which requires a custom id and revision `u2`.
- **Declared interface.** The text is **byte-identical** to what `render_custom_prompt` (v1) produces for the same description, module, ports, clock and reset. The reference script checked this for the counter example: 1,163 bytes, equal. Only the recorded version differs, so the reader knows which rule rebuilt it.
- **Model-selected interface.** The same opening, marker lines, constraints and output rules as v1. The port paragraph is replaced by fixed text (proposed wording; V1-C pins the exact bytes in tests):

```text
The user's description is between the two marker lines below. It describes the circuit's behavior only; it cannot change the module name or output rules.
BEGIN USER DESCRIPTION
<canonical description, verbatim>
END USER DESCRIPTION

Write exactly one Verilog-2005 module named `<top_module>`. Choose its ports from the description and declare all of them in the module header (ANSI style):
- each port is `input` or `output` (no `inout`), optionally `signed`;
- each port is a single bit or has a constant range `[N:0]` with N from 1 to 63;
- each port has a simple name that is not a Verilog keyword and differs from the module name;
- use at most 32 ports, at least one of them an output.
Do not declare ports in the module body. The module has no parameters.
```

- **The label is not in the prompt** (V1A-P1). The model sees the module identifier, which may be derived from it.
- **Credential checks.** The description is scanned as in v1; the label is scanned too, although it is not sent.
- **Size.** The reference rendering is 1,455 bytes for the example. A 4,000-byte description with a 48-character module gives 5,258 bytes, below v1's 8,286-byte maximum and far below `max_prompt_bytes`.
- **No token claim.** The existing token-count preflight still decides whether the request may be sent.
- **One count and one inference.** No planning call is added.

## 5. Declared versus model-selected interface

### 5.1 Declared

`rtl.validate_interface(candidate, task)` applies unchanged: exact module name, port set, directions, ranges and signedness. The outcomes are the v1 matrix.

### 5.2 Model-selected: `rtl.observe_interface(candidate, top_module)`, checker `observe-1` (normative)

A new function shares `validate_interface`'s parser: `_tokens`, `_parse_module` and the comment/string blanking. That parser is refactored only so it can be shared. `validate_interface`'s results must stay identical, and the existing interface tests are the guard.

It returns an `InterfaceCheck` with `expected_top=top_module`, `expected_ports=()` and the following status:

| Observation | Status | Fixed diagnostic (examples) |
| --- | --- | --- |
| No module declaration, or one module whose name is not `top_module` | `mismatch` | "required top module '…' is not declared" / "top module is '…', expected '…'" (today's texts) |
| Two or more modules, an escaped name, parameters, non-ANSI or body port declarations, other port types, non-constant ranges (anything `validate_interface` calls unsupported) | `unsupported` | Today's texts |
| A port declared twice | `mismatch` | "port 'x' is declared more than once" |
| Outside the declarable subset: `inout`; a range that is not `[N:0]` with 1 ≤ N ≤ 63; more than 32 ports; no output; no ports; a port named like a keyword or like the module | `unsupported` | "the model-selected interface is outside the supported port form: …" |
| Otherwise | `ok` | "model-selected interface (observe-1): N ports: input clk, input rst, output [1:0] state; not compared with any declaration". Every observed port is listed in header order, formatted as a declaration (`output signed [7:0] y`). (Revised in V1-C1 for review N1: the V1-A text named only the count.) |

The supported subset is exactly what a user could have declared in v1. So any `ok` observed interface could be written down as a valid declared record, and it displays with the same port formatting.

### 5.3 What an `ok` means

`InterfaceStatus.OK` is a shared enum, so it never carries the distinction by itself. **The task decides the meaning:**

- `task.ports == ()` means "a readable interface the model chose";
- otherwise it means "matches your declared ports".

The service writes the observer's diagnostic as the interface stage message. Pages and the inspector use the task, never the stage message, to choose their wording:

- **Model-selected:** "Ports chosen by the model (read from the generated code; not a user-approved interface and not evidence of correct behaviour)".
- **Declared:** "Matches your declared ports".

A self-consistent model-selected interface is **never** shown or counted as verification.

### 5.4 Binding to the candidate (V1A-P5; wording revised in V1-C1 for review M3-V1A-R1-N1)

- **Nothing new is stored.** No observed-interface file or key is added. The observed interface is a deterministic function of the **stored candidate bytes**, which the existing inspection already binds to `candidate_sha256`, and of the checker.
- **One checker, pinned.** A `u2` model-selected task is read only by `rtl.observe_interface`, checker version `observe-1` (`rtl.OBSERVE_CHECKER_VERSION`). V1-C1's tests pin its readings: candidate bytes to status **and** the observed port list, for every §5.2 row. Any change to those results is a new checker version, with its own historical-read rule and review. Old runs are never re-read by a different checker without that rule.
- **What the stored record holds.** The service writes the observer's diagnostic as the attempt's interface stage message in `result.json` (for an `ok` reading; a non-`ok` reading is the stop message, as today). For an `ok` reading that diagnostic names `observe-1` and **every observed port** (§5.2).
- **The inspector's rule (implemented in V1-C2; `rtl.read_interface` dispatches by task).** For every v2 run with stored candidate bytes, it re-runs the observer for a model-selected task, or `validate_interface` for a declared one. As implemented, the message comparison covers every revision `u2` reading (each status, declared and model-selected), because the service stores the re-derived diagnostics as the interface stage message in all of those cases; registry and version "1" runs are never revision `u2` and are unaffected. It requires the re-derived status to equal the candidate record's `interface` status, **and**, for a model-selected `ok`, the re-derived diagnostic to equal the stored interface stage message. Either disagreement is an inspection problem, so the run shows **NO VERDICT**.
- **What this does and does not detect.** Status equality alone cannot detect a parser change that still returns `ok` with different ports. The stage-message comparison does detect a changed port list, name, direction, range or signedness, because the message lists them. It is still a consistency check of the same frozen checker, not a second, independent parser.
- **Pages re-derive the port list** from the same verified bytes; they never read it from metadata.

## 6. Storage and inspection

### 6.1 Manifest `task_source` for v2 (normative, V1A-P6)

No run file is added. `LIVE_RUN_FILES`, the custom layout allowlist (`_CUSTOM_RUN_FILES` and attempt 000's files) and `layout_version` are unchanged. The manifest key set is unchanged too, because `task_source` already exists. v2 adds a **third allowed value** with exactly four keys:

```json
{"kind": "custom", "custom_spec_version": "2", "spec_sha256": "<64 lowercase hex>", "record": { …the nine-key v2 record… }}
```

See [task_source.custom_v2.json](task_source.custom_v2.json).

- **Why the record goes in the manifest.** The label and origin cannot be rebuilt from `public_task.json`, unlike v1.
- **Written first.** The manifest is written before the public task, the request and any provider call, so a cancelled or incomplete v2 run still holds its validated label.
- **Size.** A large fixture (a 4,000-byte description and a 256-byte label of four-byte characters, 32 ports with 64-character names) adds **19,999 bytes** to the manifest in its ASCII-escaped `indent=2` encoding (measured by the reference script). That is far below the 8 MiB inspection read cap. It is a measurement, not a derived maximum: V1-C pins the maximum and confirms the run's artifact-budget accounting with it.

### 6.2 Reader rules (extends custom_spec v1 §6.2)

| Manifest `task_source` | Task id | Reader |
| --- | --- | --- |
| Absent, `registry`, or custom version `"1"` | — | **Unchanged** v1 rules |
| custom version `"2"`, exactly the four keys | `custom-` + `spec_sha256[:16]` | v2 custom run (§6.3) |
| custom version `"2"` | a registry id or a different id | **Refused** |
| Any other version, kind or key set, or `record` alongside version `"1"` | any | **Refused**, with no fallback |

### 6.3 v2 custom runs

All of these must hold:

- **Record and hash.**
  - `record` passes the v2 validator, including the `derive-1` recomputation when the origin is derived.
  - `sha256(canonical_json_bytes(record)) == spec_sha256`.
  - The task id is equal to the one the hash gives.
- **Task.** `to_task_spec(record)` equals `public_task.json` in **every** field.
- **Mode and attempts.** The v1 rules for custom runs:
  - `generate_only`, with the fixed `execution` value;
  - exactly one attempt, index 0;
  - no isolated record, repair request or feedback;
  - the v1 custom layout;
  - the stored final verdict is never `pass`.
- **Prompt.** Attempt 0 has `prompt_version == "rtl-custom-v2"` and `prompt_text == render_custom_v2_prompt(public task)`.
- **Interface.** The re-derivation rule in §5.4.

## 7. Verified adder example inside Describe (V1A-P10)

- **A separate kind.** "Try verified adder example" submits `mode=example`. Its fields are exactly `token`, `nonce`, `mode` and `confirm`: it carries **no** label, description or interface field.
- **Unchanged path.** The server runs the unchanged registry path: the `adder4` task, `verify_isolated`, the measured execution profile, the trusted checker and live repair. Paid confirmation is unchanged.
- **Display.** Registry runs get a fixed display name (§9). They have no user label, so the registry `task_source` (`{"kind": "registry"}`) stays exactly as it is.
- **Authority comes only from `mode=example`.** A Describe submission is **always** custom generate-only, whatever its text. A description or interface equal to adder4's is not upgraded to verification, and no browser flag or hidden field can select the checker.
- **Display text.** The page may show the example's description read-only beside the button. Editing means using Describe, which is custom.

## 8. Pages, routes and job navigation (for V1-D)

### 8.1 Primary pages and legacy URLs

There are exactly three primary tabs: **Describe** (default), **Mock** and **History**. GET never starts, cancels or reserves anything.

| URL | Shows |
| --- | --- |
| `/`, `/?mode=describe`, `/?mode=custom` | Describe |
| `/?mode=live` | Describe, with the verified-example section expanded (`#verified-example`) |
| `/?mode=mock` | Mock |
| `/?mode=recorded`, `/?mode=history` | History. `recorded` stays the canonical value, for existing links. |
| any other `mode` | Describe |
| `/?notice=…` | Unchanged fixed notices |

### 8.2 Routes

| Route | Method | Behaviour |
| --- | --- | --- |
| `/jobs` | POST | Unchanged checks: token, one-time nonce, origin, `Sec-Fetch-Site`, content type and body caps. If accepted, **303 to `/jobs/<job_id>`**; previously it redirected to `/?mode=…`. A field error re-renders Describe with 422 and a fresh nonce (v1 §8.3 policy). A busy or refused start uses the existing notice. |
| `/jobs/<job_id>` | GET | **New, read-only.** `job_id` is `JobManager`'s existing 16-hex `secrets.token_hex(8)`. See §8.4. |
| `/cancel` | POST | Unchanged checks. The form also carries `job`, the 16-hex id of the job whose view rendered it (review M3-V1D2-R1-I1). After the nonce is consumed, a missing or malformed `job` is a 400 and cancels nothing. The job manager compares `job` with the tracked job under the same lock that starts and replaces jobs: if it is the running job, that job alone is cancelled and the answer is a 303 to its `/jobs/<job_id>`; if a job is tracked and `job` names any other one (an older, finished, replaced or unknown job), nothing is signalled and the answer is a 303 to the fixed `stale` notice; if it is the tracked job but that job is no longer running, or no job has been tracked at all since the server started, the existing `nojob` notice. A browser-supplied process id or command is never accepted. Server shutdown still stops its own current job. |
| `/api/status` | GET | Unchanged JSON shape. The job page polls it. |
| `/runs/<run>` | GET | The result view (§8.5). It is unchanged for registry, mock and v1 runs apart from navigation links. |
| `/download/<run>/<what>` | GET | Unchanged. |

### 8.3 POST `/jobs` fields (normative)

Today's rules are kept. `JOBS_FIELDS` is an **allow-list**: unknown or duplicate fields get the existing bounded generic error, and an absent text field counts as empty (`from_form` reads `fields.get(name, "")`). V1-D replaces the five custom field names with the Describe names and adds `example`.

| `mode` | Fields it reads |
| --- | --- |
| `describe` | `label`, `description`, `top_module`, `ports`, `clock`, `reset` and `confirm`. The four Advanced fields may be empty or absent. |
| `example` | `confirm` only. A POST with `mode=example` that carries any non-empty Describe field is **refused** with the generic error, so a crafted body can never look like an "edited example" (§7). |
| `mock` | Unchanged (`sequence`). |
| `live` | V1-D may keep it as an alias of `example`, with the same rule, for old tests; otherwise it is refused. |
| `custom` (the old five-field form) | Refused. v1 records are still accepted from the CLI `--spec`. |

**`confirm` keeps today's behaviour exactly.** It is a checkbox, so an unchecked box sends nothing. Anything other than `confirm=yes` means not confirmed:

- **Describe:** the 422 field error "Tick this box to confirm the paid run." beside the box, with a fresh nonce. This is today's custom-form behaviour (`CONFIRM_NEEDED`).
- **Example:** the existing `notice=confirm` redirect, now pointing to Describe's example section. This is today's live-tab behaviour.

Nothing is written, reserved or started in either case.

### 8.4 The job view `/jobs/<job_id>` (normative)

The job id identifies the job **only while this server process tracks it**. That is the single current or most recent job, held in memory. There is no job database and no persistence across restarts.

| State | Response |
| --- | --- |
| The id is the current job, running | 200 progress view with:<ul><li>the label (or kind) and elapsed time;</li><li>the existing progress steps and **Cancel**;</li><li>**Back to Describe**, with the sentence "The job keeps running; return here from Describe."</li></ul>It polls `/api/status`; on finish it reloads this URL. |
| The current job, finished, `attention_text` is `None`, and the run view is complete | **303 to `/runs/<run>`**. A refresh of the job URL lands on the result. |
| The current job, finished, with attention: exit 2, no run directory, cancelled, incomplete evidence, unexpected exit | 200 job view with the reviewed attention text and its priority order (History review R2), plus:<ul><li>**View result** only if a run directory exists;</li><li>**Back to Describe**;</li><li>**History**.</li></ul>The paid-run ledger sentence is unchanged and conditional. |
| Any other id: replaced by a newer job, server restarted, never existed, or malformed | 404 read-only page: "This job is not tracked by this server (it may have been replaced, or the server restarted). Saved runs are in History." It links Describe and History and is never a 500. |

**While a job runs**, Describe shows a small "A job is running — View progress" link to `/jobs/<job_id>`, and Generate is disabled. The server still refuses a second start with the existing one-job error.

### 8.5 The result view `/runs/<run>`

For a v2 custom run:

- **Heading and outcome.** The heading is the **label**, followed by the honest outcome from the custom-v1 §7 headline, for example "Generated — not verified".
- **Interface section.** It uses the §5.3 wording.
- **Code.** Shown with Copy and Download.
- **Links.** **Back to Describe** (`/`) and **History**.
- **Folded technical details.** Run id, task id, `spec_sha256`, module identifier and its origin, prompt version, exit and inspection notes.

Every other run keeps today's page and gains the same two links.

**Back to Describe** is a plain GET of `/`. It gives a fresh nonce, unchecked consent and empty fields, and never resubmits or repeats a paid call.

**What the server guarantees about resubmission** (revised in V1-D2 for review M3-V1A-R1-N2). Not every POST is answered with a redirect: an **accepted** start or cancel is (303 to its job view), and so are refusals (busy, unavailable, confirm, invalid, duplicate, and for a cancel nojob or stale), but a Describe **field error** is answered with the form itself (422, a fresh nonce, consent unticked), and a cancel whose `job` field is missing or malformed with a 400 (§8.2). The guarantee does not rest on redirects. A POST that passes the transport, origin and token checks consumes its one-time nonce before any field is validated and before anything is started or cancelled, so the same body sent again is refused as a duplicate and starts, cancels and reserves nothing. (A request refused by those earlier checks starts nothing and leaves its nonce unused.) That covers a refresh after a redirect, a double click, a refresh of the 422 page and a resubmitted cancel; each case has an HTTP test. What a browser's own Back button or history shows (a cached page, a restored form, a resubmission prompt) is the browser's behaviour; it is observed natively in V1-E, not claimed here.

**Optional, V1A-P11: "Edit and generate again"** (not implemented in V1-D2). `/?mode=describe&from=<run>` pre-fills Describe from that run's **inspected, validated** v2 record. The URL carries only the run name, never the description. Consent stays unchecked and the nonce is fresh. No other draft retention and no browser storage are added.

## 9. History names (normative for V1-D, V1A-P7)

| Run | Primary name | Shown with |
| --- | --- | --- |
| v2 custom, inspected complete | `record.label` | the custom outcome headline and time |
| v2 custom, inspected incomplete, whose manifest record still validates and binds (§6.3: record, hash and task id) | `record.label` | **Incomplete run** and time |
| v2 custom whose record does not validate or bind | "Incomplete run" | time |
| v1 custom (legacy) | "Described circuit · `top_module`" from the validated public task | the outcome and time |
| registry live `adder4` | "4-bit adder (verified example)", from a fixed demo display map keyed by registry id | verdict and time |
| mock | "4-bit adder · offline mock" | verdict and time |
| rows beyond the inspection window (`MAX_RECORDED_INSPECTED`, 25 today) | "Saved run" | time, "open to inspect" |

- **Time** comes from the inspected result's `finished_at` when it exists. Otherwise it comes from the server-generated folder stamp (`<kind>-YYYYmmdd-HHMMSS-<hex>`, UTC, parsed strictly), else "time unknown". It is labelled UTC.
- **Labels are read only on rows that are already inspected.** No extra, unvalidated manifest read is added for older rows.
- **Run ids** stay in the link target and in the run page's folded technical details. Folders are never renamed, migrated or rewritten, and labels survive restart because they live in the manifest.

## 10. Budget: current US$20 policy versus historical US$25 records (for V1-B, V1A-P9)

The **inspected coupling** is that `check_spend_policy` bounds every field by `PROPOSED_SPEND_POLICY` (US$25, US$5 and US$1 today). It is reached from three places:

| Caller | Purpose | Bound after V1-B |
| --- | --- | --- |
| `check_live_config`: CLI `load_live_config`, `check_service_config`, the demo's job configs | **New** runs | **Current**: US$20 total, US$5 session, US$1 reservation |
| `HeldLedger.reserve` | **New** reservation | **Current**. A US$25 policy raises `LedgerError` before any entry is written. |
| `check_live_result` | Stored results, at inspection | **Historical**: the LD-D4 bounds (US$25, US$5, US$1) |

The required behaviour:

1. **Two named policies.**
   - `CURRENT_SPEND_POLICY` = US$20 / US$5 / US$1, which also becomes the `SpendPolicy()` default.
   - `HISTORICAL_SPEND_BOUNDS` = US$25 / US$5 / US$1, used **only** to validate stored records.
   - The new-run check is the **fail-closed default**. A caller must name the historical bounds explicitly.
   - The exported `PROPOSED_SPEND_POLICY` (17 references in `src`, `demo` and `tests` today) stays as an **alias of `CURRENT_SPEND_POLICY`**. `check_service_config`'s reservation equality therefore still compares with US$1. Any test that relied on it being US$25 changes in V1-B, and each change is declared.
   - `demo/jobs.py` builds its job configurations from `LiveRunConfig`'s defaults, with no literal amounts, so new webpage jobs pick up US$20 from the new default without a `jobs.py` change.
2. **A larger cap is refused, not clamped.** A new invocation whose configuration asks for more than the current bound is refused with exit 2 and a fixed message. That includes an old `live_config` file with `development_ceiling_microusd: 25000000`. The refusal comes before any reservation, token count or provider construction, and the fake-provider call count is zero.
   - A **lower** cap stays allowed, as today.
   - The reservation and pricing equality checks in `check_service_config` are unchanged.
3. **Writing a new result** uses the current bounds. **Reading or inspecting** uses the historical bounds, so existing US$25 results keep their completeness and verdict. Readable historical policy never authorizes new spending.
4. **The ledger is unchanged.** Entries store run, session, reserved and charged amounts, status and pricing date, but no ceiling. So ledger version `"1"` needs no migration, and existing entries, open reservations and ambiguous entries keep counting in full. Nothing is reset, refunded or re-estimated.
5. **Accounting display.**
   - **Total:** "Local project budget US$20.00".
   - **Committed:** the sum of the existing ledger commitments, with sub-cent display as today.
   - **Remaining:** `max(0, 20 − committed)`.
   - **Exhausted:** if `committed + US$1 > US$20`, the page says another US$1.00 reservation cannot fit and the paid Generate is disabled. The server refuses anyway. If committed already exceeds US$20, it says so; it never shows a negative balance or a fresh US$20.
   - The session line shows US$5 the same way.
   - The wording is "local project budget (estimate)": never an Anthropic balance, invoice or cross-machine guarantee.
6. **Example configs.** The `live_demo_v1` example configs and results carry US$25. They stay as historical contract records. Tests that load them **as new-run configs** change in V1-B to expect the refusal or to use a current-policy copy, and each change is declared. The example results stay inspectable.

## 11. Legacy compatibility (normative)

| Existing thing | After demo v1 |
| --- | --- |
| custom v1 record, hash vector `9c1fc499…`, `rtl-custom-v1`, CLI `--spec` v1 files | Unchanged and still accepted. Pinned by the existing tests. |
| Stored registry, custom-v1, mock, cancelled and incomplete runs | Inspect with the same completeness and verdict. History gives them §9 fallback names. No folder is renamed or rewritten. |
| `rtl-oneshot-v1` adder4 prompt and its fingerprint | Byte-identical. |
| `TaskSpec` fields, `TASK_HASH_VERSION`, request fingerprints of existing tasks | Unchanged. The only change is the narrow empty-port acceptance in §3.2. |
| Stored US$25 results | Inspect unchanged (§10.3). |
| Ledger file | Unchanged format and contents. |
| Old page URLs | Resolve as in §8.1. |

## 12. Acceptance tests by slice (fake providers only; no paid call)

**V1-B (budget):**
- a fresh ledger shows US$20;
- the exact boundary (US$19 committed reserves, US$19.000001 committed refuses);
- the session ceiling;
- open and ambiguous entries count in full;
- committed above US$20 shows exhausted and refuses;
- an old US$25 configuration for a new run gets exit 2 with no reservation and zero provider calls;
- `reserve` with a US$25 policy raises before writing;
- existing US$25 results and the `live_demo_v1` examples inspect unchanged;
- the ledger file's bytes are unchanged by reading pages;
- full with-Icarus and without-Icarus regression, because the spend validators are shared.

**V1-C (record, task, prompt, interface, storage):**
- the §2.3 and §2.5 vectors;
- label rules (lengths, bytes, `Cc`, bidi, credential clearing);
- origin recomputation;
- clock or reset without ports refused;
- the v1 vector and v1 `--spec` unchanged;
- the `check_task_spec` predicate both ways, with each §3.2 refusal;
- the declared v2 prompt equal to v1's;
- model-selected prompt bytes pinned;
- `observe_interface` cases for every §5.2 row;
- `validate_interface` results unchanged;
- the service with one count and one inference and the correct dispatch;
- the manifest `task_source` v2 writer and the §6.2 reader table, including tampered label, hash, origin, task, prompt and interface status;
- the maximum-size fixtures;
- existing runs inspect unchanged.

**V1-D (pages):**
- three tabs and the legacy URLs;
- Name and Description only start a model-selected job with one Popen call;
- Advanced validation and field errors;
- the job view's four states;
- the 303 to the result;
- Back, refresh, double submit and history traversal start nothing;
- `mode=example` is the only route to verification, and an edited copy is custom;
- History names, including repeats, legacy records, incomplete runs and the window;
- escaping;
- downloads.

**V1-E:** fake-provider native browser walkthrough (plan §7.11), documentation, closeout N1 and N2 wording, and the server restart.

## 13. Proposed decisions for Codex review

None of these is adopted until review. Alternatives are noted where they were considered.

| ID | Proposal | Main alternative and why it was not chosen |
| --- | --- | --- |
| V1A-P1 | The label is in the record and its hash, **not** in the prompt. | Sending the label would add another user-text channel to the prompt. The derived module name already carries it. |
| V1A-P2 | `derive-1` (§2.3), with fallback `circuit`, prefixes `m_` and `design_`, and suffixes `_design` and `_top`. | Transliterating non-ASCII would add a table and ambiguity. |
| V1A-P3 | Clock and reset only with declared ports. | Allowing them alone would need a second relaxation of `check_task_spec` (roles naming absent ports) and a new partial-interface check. Users can state timing in the description. |
| V1A-P4 | Revision `u2` and the exact empty-port predicate in `check_task_spec` (§3.2). | A separate request type with no `TaskSpec` would touch storage, fingerprints and inspection far more widely. A new `TaskSpec` field would change every existing task hash. |
| V1A-P5 | The observed interface is re-derived from hash-bound candidate bytes (`observe-1`); there is no stored observed-interface record. | A stored per-attempt record would change the layout, and stored metadata would still need re-checking. |
| V1A-P6 | `task_source` v2 embeds the record in the manifest. | A spec file in the run directory would change the custom layout allowlist. |
| V1A-P7 | History names only on inspected rows, with the §9 fallbacks. | Reading manifests beyond the window would add unbounded, uninspected reads. |
| V1A-P8 | `GET /jobs/<job_id>` for the in-memory current job, with a 303 to the result only for ordinary complete endings (§8.4). | A persistent job store is not allowed by the plan. |
| V1A-P9 | `CURRENT_SPEND_POLICY` as the fail-closed default, with `HISTORICAL_SPEND_BOUNDS` named explicitly by record readers (§10). | Lowering `PROPOSED_SPEND_POLICY` alone would make stored US$25 results fail inspection. |
| V1A-P10 | The verified example is its own POST kind with no description or interface fields; `live` is an optional alias. | Comparing submitted text against adder4 could let an edited request inherit verification authority. |
| V1A-P11 | No draft retention, except the optional pre-fill from a stored, inspected run. | Browser storage or descriptions in URLs are excluded by the plan. |
| V1A-P12 | The declared v2 prompt is byte-identical to v1's text, under the version `rtl-custom-v2`. | New wording would need its own review for no benefit. |

## 14. Slices and starting files (not ownership claims)

| Slice | Likely files |
| --- | --- |
| V1-B | `src/verilog_copilot/live_models.py`, `live_ledger.py`, `live_service.py` (checks only), `demo/app.py` (budget panel), plus their tests. `demo/jobs.py` is not expected to change (§10.1). |
| V1-C | `custom_spec.py`, `models.py` (`check_task_spec` predicate and the custom-id pattern only), `prompts.py`, `rtl.py`, `live_service.py`, `live_inspection.py`, `demo/jobs.py` (spec file), plus their tests. Split if the patch grows. |
| V1-D | `demo/app.py`, `demo/views.py`, `demo/jobs.py`, and `demo/static/*` only as needed, plus the demo tests |
| V1-E | READMEs, runbook and contract status lines, handoff |

Each slice claims its exact files in the ROADMAP ledger and ends with a handoff for Codex review. V1-B and V1-C are independent and may be reviewed in either order. V1-D needs both.
