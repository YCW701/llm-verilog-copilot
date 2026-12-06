# M3 Live Demo L7 — C1a Records and Prompt Review R1

**Report date:** December 5, 2026 (America/New_York)
**Review period:** December 4–5, 2026
**Milestone / scope:** L7 C1a pure custom-specification records, adapters, prompt and registry guard
**Reviewer:** Codex
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — C1a only**
**Reviewed handoff:** [M3L7_C1A_RECORDS_HANDOFF_R1.md](M3L7_C1A_RECORDS_HANDOFF_R1.md)
**Contract approval:** [M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2.md](M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2.md)
**Contract:** [custom_spec_v1](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

C1a implements the approved pure-record/parser/prompt slice without opening a custom runtime path. The exact schema, canonicalization, strict adapters, secret-safe structured refusals, task reconstruction and deterministic identity are consistent with the contract. Original one-shot prompt functions and public adder4 data are preserved. The reported **2502-pass full suite is independently reproduced**, with no skips and no worker leftovers.

Two **Minor** reporting issues remain: the stated largest prompt is a signed-port example with a larger valid unsigned variant, and the handoff's “no Docker/Icarus” statement needs to distinguish standalone work from full-suite fixture execution. Neither blocks C1b; no functional/spend/execution defect was established.

**Next is C1b service/storage/inspection binding**, under a new exact-file claim. The custom service path, `--spec` CLI option and webpage prompt box are not implemented by C1a. No live provider behavior, token count, actual repair or FPGA result is established here.

Read the applicable shared specification/collaboration rules, architecture, decisions, roadmap, roles, contract, authorization note and handoff. The DECISIONS note records the user's implementation authorization while explicitly avoiding a claim of a separate team vote; prior proposals/history remain labelled. This review does not invent another authorization or permit paid calls.

## 2. Scope and preservation

Compared against the independent contract R2 inventory. Added `custom_spec.py`, its tests and the handoff; changed only the allowed prompt/registry modules and appended prompt tests, plus contract/authorization/navigation documentation. No files were removed.

Compared HEAD-identical baseline module bytes to the independently saved inventory, then compared actual function source:

- `render_prompt`, `_port_line` and `build_generation_request` are unchanged. Existing prompt version and adder4 behavior remain pinned.
- `_TASKS` public data and `task_ids`/`get_task_spec` are unchanged; registry changes add the narrow `custom-` namespace guard.
- All prior `test_prompts.py` bytes remain an exact prefix.
- `live_models`, service/storage/inspection, CLI, demo, trusted fixtures, worker/isolation gates and real run evidence are unchanged from the previous review snapshot.
- Original/current run and real-ledger hashes are unchanged; no key or server process environment was read.

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; review covers the working tree. Review edits are limited to the report/index/roadmap listed at the end.

## 3. Independently executed tests

Existing local Python environment, optional SDK and qualified Docker/Icarus setup. Scratch: `S=/private/tmp/capstone-custom-c1a-review-1j0xxogo`. All test commands remove `ANTHROPIC_API_KEY` and suppress bytecode/cache writes.

### Focused parser and prompt suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_custom_spec.py tests/unit/test_prompts.py
```

**179 passed, no skips, 0.50 s** (159 custom-spec and 20 prompt cases).

### Full regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2502 passed, no skips, 209.84 s**, matching the final handoff count. This includes existing real-tool/worker integration with reviewed fixtures and mocked providers; it is not a new actual-model trajectory. The suite used sandbox escalation for localhost/process/Docker access. No dependency installation or image build/pull occurred.

Afterwards:

```sh
docker ps --all --filter label=verilog-copilot.isolated-worker --quiet
```

**Exit 0, empty output: no labelled worker containers remain.**

### Independent reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/probes-final-tmp" --junitxml="$S/probes.xml" \
"$S/test_independent_parser.py"
```

**28 passed, no skips, 0.13 s.** Coverage includes:

- normative vector and independent mutation of input/export dictionaries without changing the frozen returned spec;
- credential/control/surrogate fields marked for clearing, with no rejected value in error text;
- malformed port types, integer/bool distinctions and illegal bounds;
- tampering with task identity/revision/description/constraints/clock/reset/language/parameters refused by `from_task_spec`;
- 100 deterministic generated valid records, checking file/form/task round trips, identities against a separate stdlib JSON/hash oracle and verbatim Unicode/multiline prompt text (these 100 examples are inside one pytest case);
- exact task-namespace matching, including refusal of uppercase hex and trailing newlines.

**Reviewer-harness correction:** the first probe run had 27 passes and one incorrect reviewer expectation: it classified `msb=1` as invalid. `[1:0]` is legal under the contract. Corrected that scratch case to the actual illegal bound `msb=0`; repository code/tests were not changed. Initial log/XML retained as `$S/probes.initial.*`. This was not an implementation failure.

Logs/JUnit remain in `$S/focused.*`, `$S/full.*` and `$S/probes.*`.

## 4. Additional independent checks

### Identity and prompt preservation

Reproduced the normative vector using the actual parser:

```text
canonical bytes: 528
spec sha256:     9c1fc4999e2bd1f60445488a484f4d875f5c82ff5b691e431ed3097c7590cb01
task id:         custom-9c1fc4999e2bd1f6
```

Existing prompt bytes/fingerprint match their pinned values and prior stored evidence. New prompts preserve the canonical description between markers and declared ports. Description markers remain formatting; validators and execution policy carry the enforcement.

### Keyword list

The handoff says its 124-keyword list was transcribed from memory. Independently cross-checked the list against the Icarus project's [primary keyword table](https://raw.githubusercontent.com/steveicarus/iverilog/master/lexor_keyword.gperf), selecting the IEEE-1364 keyword groups. Its only additional entry is `wone`, explicitly marked there as the deprecated former name of `uwire`; excluding that compiler alias leaves an exact 124-entry match. This is a primary compiler-source cross-check, **not direct certification against IEEE Annex B**. No missing standard keyword or extra local keyword was established by that comparison.

### Size and dependency checks

The actual validator reproduces the **9903-byte canonical-record** fixture. Added tests enforce byte/code-point limits, raw port text before CR normalization, JSON/deep/type failures, canonical stored-task reconstruction, pure import boundaries and prompt pins.

The new module imports only stdlib/models and the existing pure credential helper through `live_models`; no storage, SDK, network or tool path is introduced. The handoff's duplicate strict-JSON rules are covered by malformed-input parity tests; this duplication is small and necessary under the chosen pure-module import boundary. Avoid expanding it into a second general-purpose storage parser.

Checked the contract's 9 local links and handoff's 5 local links, whitespace, run/ledger preservation and Git refs. Final review-document links and allowed-file changes are checked before completion.

**Not independently repeated:** Claude's twelve-mutation campaign or brute-force size derivation; full no-host-Icarus/SDK-hidden/isolation-disabled matrices. Current full suite passes on the available environment. No browser, real API/token-count, model-generated RTL execution, synthesis or FPGA test was performed by the reviewer.

## 5. Findings and issue disposition

### M3L7-C1A-R1-N1 — Minor: the declared largest prompt is only a measured signed-port fixture

**References:** [contract:169](../contracts/custom_spec_v1/README.md#L169), [test_prompts.py](../../tests/unit/test_prompts.py), handoff's size claims.

The test's 30 maximum-width output ports are signed. `_port_line` prints `signed` for them, but `unsigned` is two characters longer. Independently kept all other fields identical and changed those outputs to valid unsigned ports:

```text
signed-port prompt:   8226 bytes
unsigned-port prompt: 8286 bytes
```

Both pass the validator and remain far below the **65,536-byte** live prompt limit. The exact 8226 pin is valid for its fixture; the word **largest** is not. This affects measurement accuracy, not token/spend enforcement or generated-code execution.

**Recommendation:** relabel the fixture/contract text as a measured large example or add the unsigned case to the size check and correct the stated bound. Keep existing example-specific pins where useful. No parser architecture or byte-limit increase is required. Resolve under the next relevant documentation/test claim; no separate blocking C1a correction round is required.

### M3L7-C1A-R1-N2 — Minor: handoff execution disclaimer excludes tools exercised by its full suite

**Reference:** [handoff:117](M3L7_C1A_RECORDS_HANDOFF_R1.md#L117) says “no paid call, Docker, Icarus or HDL execution,” while reporting a full suite without skips. The independent full JUnit includes **33 worker integration cases** (28 isolated-Icarus and 5 live-service/real-worker cases), including real tool execution of reviewed fixtures. Some cases test refusal rather than launching tools; the suite as a whole does use Docker/Icarus.

**Recommendation:** clarify in the next handoff that there was **no standalone or new real-model RTL execution outside regression tests**, while the full suite ran existing reviewed fixture/tool integrations. This does not imply a paid call or real model operation occurred. Preserve the historical handoff and correct its blanket wording through a new dated note. No source change or extra test campaign is required.

| Previous contract R2 follow-up | Status | Evidence |
| --- | --- | --- |
| **M3L7-C0-R2-N1 — broad request-not-sent wording** | **Fixed** | Contract now says **generation request** and notes that a token-count operation may already have been dispatched. |
| **M3L7-C0-R2-N2 — pure import graph** | **Fixed** | Active contract includes `repair_models` in the `live_models` dependency graph; historical handoff remains unchanged. |
| **M3L7-C0-R2-N3 — size examples versus strict maxima** | **Addressed for canonical record and transport bounds; prompt-size caveat above** | Actual canonical extreme is 9903 bytes with valid scalar clock/reset; representative/derived transport checks fit caps. The separate signed/unsigned prompt-size issue is tracked as C1A-R1-N1. |
| **M3L7-C0-R2-N4 — form validation order** | **Fixed in contract; runtime implementation pending C2** | Length cap precedes bounded reading; field count/duplicates/unknown names follow strict bounded parsing. No HTTP handler changed in C1a. |
| Original contract R1 I1–I4 and N1–N2 | **Prior closures retained** | C1a does not reopen the outcome/source/file/error policy. C1b/C1c/C2 must implement and test those boundaries. |

No Critical or Important C1a defect was established. Unicode format characters/bidi controls outside the explicitly forbidden set remain accepted per the contract; this is a disclosed limitation, not an unreported validation change. Rendering/containment should be considered during C2 without silently altering accepted input semantics.

## 6. Next bounded task: C1b

C1b may begin under its own exact-file claim and the recorded user implementation authorization. It must implement only the approved custom service/storage/inspection binding, including:

1. Full-match custom-ID rules and all registry/custom-spec/mode/profile/verifier pairings, rejecting invalid combinations before reservation or dispatch.
2. Obtain/revalidate the canonical specification at the service boundary; a directly constructed frozen dataclass or a low-level prompt renderer is not validation authority. Use existing public validation helpers rather than trusting only `isinstance` or a `custom-` prefix.
3. Correct request version, exact input/task/prompt linkage, source discriminator and immutable artifacts. Custom runs perform no HDL launch or repair and never claim verified PASS.
4. Preserve admission failure categories and generated-not-verified semantics; do not globally remap old adder4 results or enums.
5. Inspector full derived-task/hash equality and custom source/version checks; legacy absent-source registry handling, attempt-0 one-shot binding and repaired histories preserved.
6. Fake-provider coverage for success, failures, source/identity tampering, no tool dispatch, spend/cancellation behavior and legacy compatibility; new handoff with exact files/tests and released ownership.

The optional measurement clarification can be included in a suitably expanded exact-file claim. C1c adds the actual spec-file CLI path, and C2 then adds the user's functional prompt form; those features remain **not implemented**. No paid rehearsal, model repair demonstration or FPGA work is authorized by this review. M1/M2/offline M3, the simplified fixed-task UI and real one-shot LD-AC11 evidence retain their existing scoped approvals; full M3 hardware and later M4–M6 work remain separate.

**Review edits / ownership:** this new report, index current C1a status/new row and roadmap current-next-work/ownership entry only. Ownership released on completion. Application/tests, current run evidence/real ledger, fixtures, personal instructions, historical reports/handoffs and Git refs preserved. No install, image build/pull, real API request, model RTL execution, commit, push or tag change.
