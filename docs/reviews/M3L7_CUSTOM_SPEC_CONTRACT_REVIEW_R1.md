# M3 Live Demo L7 — Custom-Specification Contract Review R1

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** L7 custom-specification generation-only contract; review R1
**Reviewer:** Codex
**Verdict:** **CHANGES REQUIRED — contract corrections before C1 implementation**
**Reviewed handoff:** [M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md](M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md)
**Proposed contract:** [custom_spec_v1](../contracts/custom_spec_v1/README.md)

## 1. Conclusion and scope

The proposed direction is appropriate: user-declared descriptions/interfaces, one bounded live generation-only call, immutable evidence, and a clearly not-verified custom result. It correctly preserves the separate qualified adder4 verification/repair example and does not claim a custom feature already exists.

The contract is **not yet implementation-ready**. It conflicts with existing generation-only rejection verdicts, leaves the new spec file's bounded/strict loading unspecified, recommends reflecting rejected values without excluding credential-like input, and needs explicit task-source/legacy-prompt acceptance rules. Correct these in a new documentation handoff before C1. No new runtime defect is claimed: the feature is not implemented.

Read the shared contract, architecture, decisions, roadmap, roles, preceding UI reviews, new proposal and handoff. File-inventory comparison with the last independent UI R2 snapshot shows only proposed DECISIONS text, roadmap/index updates and the new contract/handoff. No application, tests, fixture, gate, live evidence or ledger changed. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 2. Independently executed evidence

This is a documentation contract review. A full application suite is unnecessary for unchanged code and was **not run**. Instead, executed six narrowly targeted offline compatibility probes against the actual existing interfaces:

```sh
S=/private/tmp/capstone-custom-contract-review-0eivwsn1
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -s -rs \
-W error::SyntaxWarning --basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
"$S/test_contract_compatibility.py"
```

**6 passed, no skips, 2.36 s.** This means the following current behaviors were reproduced; it does not test or approve an unimplemented custom path:

| Probe | Independently observed current behavior |
| --- | --- |
| Usable generate-only candidate | Complete inspected result: `unknown`, `generation_only`, `generated_not_verified`. |
| Generate-only interface mismatch | Complete inspected result: **`fail`**, `interface_mismatch`, `non_repairable_outcome`. |
| Generate-only extraction rejection | Complete inspected result: **`fail`**, `extraction_error`, `non_repairable_outcome`. |
| Generate-only RTL-policy rejection | Complete inspected result: **`fail`**, `candidate_policy_violation`, `non_repairable_outcome`. |
| Existing registry-backed repair history | Complete inspected trajectory with request versions **`rtl-oneshot-v1` then `rtl-repair-v1`**. |
| Escaped credential-like text | A synthetic credential sentinel still matches the project's credential scanner after `html.escape()`. Escaping is not redaction. |

Probes use fake providers, scratch ledgers and a fake worker with the approved profile test context. Network/name-lookup/HDL-launch guards are active. **No API, Docker, compiler or simulator call occurred**, and synthetic usage is not real spend. Logs/JUnit: `$S/probes.log`, `$S/probes.xml`.

Also checked the new contract's 4 relative links and handoff's 4 relative links, whitespace, actual source definitions, and original run/ledger hashes. All links resolve; documents are whitespace-clean; saved evidence and real ledger match the previous independent snapshot. Review-doc links, allowed-file changes and Git refs are checked at completion.

**Untested:** future custom parser, custom CLI/service/inspector/UI, actual tokenization of the proposed prompt, browser behavior and any new live inference. No custom implementation exists to run. No install/build/pull, FPGA action, commit or push.

## 3. Findings and concrete corrections

### M3L7-C0-R1-I1 — Important: stored no-FAIL rule conflicts with unchanged result semantics

**References:** [contract:82](../contracts/custom_spec_v1/README.md#L82), [108](../contracts/custom_spec_v1/README.md#L108), [167](../contracts/custom_spec_v1/README.md#L167); [DECISIONS:561](../DECISIONS.md#L561); [models.py:426](../../src/verilog_copilot/models.py#L426).

The contract reuses existing extraction/interface/admission behavior and names existing `interface_mismatch`, but requires custom stored outcomes to be neither pass nor fail. Current valid generate-only records legitimately use **FAIL for admission outcomes**, without any HDL execution. The probes reproduce three such complete, validator-accepted results. A literal custom inspector prohibition would reject legitimate failed generations or require an unplanned change to shared result validators.

**Recommendation:** preserve the existing stored stage/category/verdict and CLI-exit semantics for generation admission failures. Require **no functional verification pass and no HDL execution**, rather than forbidding every persisted FAIL. In the custom UI, map usable `unknown/generation_only` to **Generated — not verified**, and rejected/unusable output to **No usable candidate** with its admission category. Do not present an admission failure as hardware simulation FAIL. Incomplete/inconsistent evidence stays NO VERDICT. If all-UNKNOWN storage is preferred instead, explicitly contract a separate mapping and validator changes; do not silently change the global enums/outcome table.

**Acceptance:** add a stored-result/CLI/UI outcome matrix for success, extraction rejection, interface mismatch, policy rejection, provider error, budget/time stop and interruption. All retain inspectable evidence, honest categories, no custom PASS and zero tool dispatch. Update LD-P34/35 wording consistently.

### M3L7-C0-R1-I2 — Important: bound and strictly define the `--spec` loading boundary

**References:** [contract:89–94](../contracts/custom_spec_v1/README.md#L89), [26](../contracts/custom_spec_v1/README.md#L26), [68](../contracts/custom_spec_v1/README.md#L68); existing [cli.py:397](../../src/verilog_copilot/cli.py#L397).

Semantic description/port limits are applied after input is available; they do not bound reading a huge file or prevent blocking on a FIFO. The proposed writer's `O_EXCL|O_NOFOLLOW` does not specify what the CLI reader must accept. Current config reading already uses a bounded regular-file reader and strict JSON; the new path must not regress that boundary.

The web wire form has ports as text, while the CLI file and hashed record have structured ports. Specify their shared semantic validation rather than leaving “same parser” to imply that their wire shapes are identical.

**Recommendation:** explicitly require a bounded, nonblocking, no-final-symlink **regular file** for `--spec`, using the existing `_read_regular` / `parse_strict_json` pattern. A **32 KiB raw spec-file cap** is a reasonable proposed starting value; verify maximum serialized legal records fit before adopting it. Refuse symlinks, FIFOs, directories/devices, unreadable/oversized data, invalid UTF-8, duplicate/unknown JSON keys, non-finite numbers, wrong types and invalid versions before any reservation/provider call/output publication. Preserve the existing no-`--allow-paid-call` early refusal.

Define one semantic validator with a text-form adapter and a canonical-record adapter. Pin exact fields/types, null/absent handling, structured port fields, range/type checks (including bool-versus-int), canonical JSON helper and the full-hash calculation. State whether the 2048-byte ports bound applies to source text only or to a canonical rendering as well; do not accidentally bypass a promised common limit through structured JSON.

**Acceptance:** include one canonical example with expected full hash/task ID, a maximum-size accepted serialization, and future tests for all file/type/encoding refusals plus CLI/form semantic equivalence. No new filesystem utility framework is needed.

### M3L7-C0-R1-I3 — Important: rejected-value reflection must exclude secrets and undecodable input

**References:** [contract:44](../contracts/custom_spec_v1/README.md#L44), [249–251](../contracts/custom_spec_v1/README.md#L249).

The parser refuses credential-pattern matches with a message that never echoes the match. Q-C2 then recommends re-rendering rejected values escaped. A user who accidentally pasted a credential would receive it back in a response field. The independent sentinel probe confirms HTML escaping leaves that credential pattern intact. This is a **conflict in the proposed error policy**, not an exploit of the unchanged current application.

**Recommendation:** use 422 and escaped redisplay for ordinary semantic errors, but **clear/redact fields containing credential-like or otherwise non-display-safe input**. Fixed error messages, command output, logs, URLs and artifacts must not contain rejected matches. Invalid UTF-8/form decoding and oversized bodies should yield bounded, generic errors with no raw-body reflection. Keep valid non-sensitive fields where possible and issue a fresh nonce; preserve origin/token/CSP controls. Document that malformed transport errors differ from ordinary field-validation errors.

**Acceptance:** future tests use synthetic credential sentinels and invalid UTF-8/control input, asserting their absence from response HTML, redirect locations, logs and stored files. Separate tests confirm safe description/ports survive an unrelated ordinary validation error. No real key is needed.

### M3L7-C0-R1-I4 — Important: make task-source pairing and version-aware inspection explicit

**References:** [contract:99–110](../contracts/custom_spec_v1/README.md#L99), [149–175](../contracts/custom_spec_v1/README.md#L149).

The proposal widens `check_live_config` to accept custom IDs, but the no-spec service path still says today's behavior is unchanged. A custom ID without `--spec` must receive a deliberate pre-reservation validation error, rather than falling through to a registry lookup. The source discriminator needs equally explicit reader behavior.

The registry paragraph says “the request's prompt must be rtl-oneshot-v1.” Existing valid repair histories use **rtl-repair-v1 after attempt 0**, as independently reproduced. Applying that phrase to every request would break the promised legacy compatibility. Scope it clearly rather than relying on implementation inference.

**Recommendation:** add a small acceptance matrix:

- Registered ID with no custom spec/source: existing registry path.
- Custom ID with matching fully validated spec: generate-only, no verifier/profile.
- Custom ID without spec, registered ID with a custom spec, mismatched hash/ID, unsupported source/version or wrong-mode/profile combinations: reject deliberately before reservation, file creation or dispatch.
- Absent `task_source` means legacy registry **only**, never permission to interpret a custom ID. Present source dictionaries have exact key/type sets; unknown values refuse inspection rather than falling back.
- Rebuild the full derived `TaskSpec` and require equality, including fixed revision/language/parameters/constraints, not just a matching hash over a subset.
- Registry **attempt 0** binds to the supported version of the one-shot renderer/task revision. Existing repair attempts retain their repair-prompt versions and parent/feedback checks. Do not require repair text to equal a fresh one-shot prompt.

**Acceptance:** retain legacy generate-only, preflight/provider-error, first-pass verification and **repaired** histories; add wrong-source/missing-spec/version/derived-field tampering cases. No stored inspection result grants execution authority.

## 4. Smaller clarifications

| ID / severity | Issue | Recommendation |
| --- | --- | --- |
| **M3L7-C0-R1-N1 — Minor** | Contract line 26 permits imports only from `models`/stdlib, but the required existing `SECRET_TEXT_PATTERNS` and scan helper reside in `live_models`. | Name the approved acyclic dependency, e.g. permit the existing pure scan helper, or explicitly locate a shared helper. Do not silently duplicate credential patterns or start a broad module refactor. |
| **M3L7-C0-R1-N2 — Minor** | Line 140 claims the illustrative prompt is “about 3000 tokens at most,” although no complete renderer/tokenization measurement exists and the spec allows arbitrary UTF-8. | Remove the unsupported hard token maximum. Record byte measurements once the renderer is fixed; the existing real token-count preflight remains authoritative. |

## 5. Recommendations on Q-C1–Q-C4

These are reviewer recommendations, **not adopted team decisions**. LD-P29–LD-P36 remain proposals.

| Question | Recommendation | Reason / condition |
| --- | --- | --- |
| **Q-C1: HTTP form limits** | **Accept** 32 KiB / 12 fields for `/jobs`; leave `/cancel` unchanged. | Bounded envelope fits proposed percent-encoded fields. Keep duplicate/unknown-field checks and strict decoding, test encoded worst cases and enforce limits before reading/normalizing. This is distinct from the raw CLI file cap in I2. |
| **Q-C2: rejected forms** | **Modify** | 422 + safe field preservation for normal validation errors; credential/non-display-safe values never reflected; malformed transport gets a generic unreflected error. See I3. |
| **Q-C3: request preview** | **Defer** from the first working slice | Not required for custom generation and would add an action/route/reflection policy. If included later, specify same-origin/token/nonce behavior, visibility without a key and zero provider/SDK/ledger/job/filesystem effects; current “mode offered only when live available” otherwise undermines an offline preview. |
| **Q-C4: description bounds** | **Accept** 2000 code points and 4000 UTF-8 bytes | Enforce both server-side after canonicalization, with independent raw transport/file caps before it. Do not equate HTML UTF-16 `maxlength` with Unicode code-point/UTF-8 limits; test mixed ASCII/CJK/emoji boundaries. |

User-declared interface, no custom tool execution, existing spend limits and a distinct not-verified display are sensible starting choices. Delimiters are formatting, not a security boundary; enforcement stays in validators and execution policy.

## 6. Next action and re-review acceptance

**Claude should revise the contract and relevant proposed decision text, then save a uniquely named R2 handoff. Do not implement C1 or the prompt box yet.** Preserve this review and R1 handoff unchanged.

For re-review:

1. I1 outcome/CLI/UI matrix agrees with actual validators or explicitly contracts a narrowly scoped new mapping; admission failures are not mistaken for verified hardware failures.
2. I2 freezes strict wire/schema/hash/read boundaries, with a canonical vector and realistic raw-size tests planned.
3. I3 redaction/transport-error exceptions are explicit and consistent with no-secret/no-reflection rules.
4. I4 pins source/spec/mode/version combinations, exact derived-task binding and initial-versus-repair compatibility.
5. N1/N2 and Q-C dispositions are recorded clearly as corrected proposal text/recommendations/adoptions as applicable; no reviewer recommendation is silently promoted to a team decision.
6. No application/tests/fixtures/gates/runs/ledger change during this contract correction; links/whitespace and preservation checks executed.

After approval, consider splitting C1 into pure parser/prompt records, service/storage/inspection binding, and CLI integration, with dependent reviews and exact-file claims. C2 then connects the real input path to the already simplified page. This avoids one large cross-boundary implementation batch. Any paid rehearsal still needs its own explicit assignment. Previous fixed-task UI, offline M1/M2/M3 and one-shot LD-AC11 approvals remain valid; custom input, actual live repair and physical FPGA evidence remain pending.

**Review edits / ownership:** this new report, index current L7 status/new review row and roadmap next-work/ownership entry only. Ownership released on completion. Application/tests, current runs/real ledger, fixtures, personal instructions, historical reports/handoffs and Git refs preserved. No API call, install, image build/pull, generated-RTL execution, commit, push or tag change.
