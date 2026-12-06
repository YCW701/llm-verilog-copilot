# M3 Live Demo L7 — Custom-Specification Contract Review R2

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** L7 custom-specification generation-only contract; review R2
**Reviewer:** Codex
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — contract revision 2 only**
**Reviewed handoff:** [M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2.md](M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2.md)
**Previous review:** [M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md](M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md)
**Contract:** [custom_spec_v1 revision 2](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

**Original I1–I4 and N1–N2 are corrected.** Revision 2 now agrees with existing admission verdicts, defines strict bounded file/schema/hash handling, clears unsafe/credential-like rejected values, and explicitly binds source/spec/mode combinations and initial-versus-repair request versions. The canonical example is reproducible.

The contract is technically ready for the first bounded implementation slice, **C1a: pure records/parser and custom prompt**. A few non-blocking documentation clarifications below can be resolved in the next appropriately claimed update; no additional contract-only review cycle is required before C1a merely for these points. Runtime behavior is not approved: custom code, CLI and prompt box do not exist yet.

LD-P29–LD-P36 and Q-C dispositions are still labelled proposals/recommendations in DECISIONS. Technical approval does not silently adopt them. Record the user/team's adopted choices when authorizing implementation, rather than rewriting the earlier proposal history as confirmed without evidence. Existing US$1/US$5/US$25 spending and no-custom-execution boundaries remain unchanged.

Read the shared specification/collaboration rules, architecture, decisions, roadmap, roles, preceding review, revised contract and handoff. Compared with the independent R1 snapshot: only contract/DECISIONS/navigation documentation and the new handoff changed. Application/tests, fixtures, gates, original runs and real ledger are preserved. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 2. Independently executed checks

Scratch: `S=/private/tmp/capstone-custom-contract-r2-2bweq1in`.

### Existing interface compatibility

Reran the six unchanged R1 reviewer probes:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -s -rs \
-W error::SyntaxWarning --basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
/private/tmp/capstone-custom-contract-review-0eivwsn1/test_contract_compatibility.py
```

**6 passed, no skips, 2.26 s.** Current usable output remains `unknown/generation_only`; extraction/interface/policy rejections remain inspectable `fail` admission outcomes; registry repair history uses `rtl-oneshot-v1` then `rtl-repair-v1`; escaping alone does not redact credentials. These current behaviors now agree with revision 2's central rules.

One additional SDK/mock-HTTP count probe:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -s -rs \
-W error::SyntaxWarning --basetemp "$S/count-tmp" --junitxml="$S/count.xml" \
"$S/test_count_dispatch.py"
```

**1 passed, no skips, 1.78 s.** A scripted HTTP 401 token-count response gives `token_count_failed`, zero inference calls, but one SDK and one **mock** HTTP count request. This supports the non-blocking wording correction below. It sends nothing to Anthropic.

All seven probes use fake providers/mock HTTP, scratch ledgers and fake worker evidence under network/lookup/HDL guards. No Docker, compiler, simulator, real SDK network request or paid trajectory occurred.

### Canonical vector, bounds and grammar

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
.venv/bin/python "$S/check_vectors.py"
```

Independent results:

- Normative JSON example: **528 canonical bytes**.
- SHA-256 reproduced exactly: **`9c1fc4999e2bd1f60445488a484f4d875f5c82ff5b691e431ed3097c7590cb01`**.
- Task ID reproduced: **`custom-9c1fc4999e2bd1f6`**.
- A separately constructed large semantic example has **2000 code points / 4000 description bytes**, 32 ports with maximum-length names, two legal scalar unsigned clock/reset inputs and the remaining widest signed ports. Its derived `TaskSpec` passes the existing structural validator; the example contains no credential-like patterns.
- That example is **9694 canonical JSON bytes**, **16653 indented/ASCII-escaped bytes**, and **2692 port-text bytes**, within proposed 32 KiB / 4096-byte caps. This is a measured example, not proof of all possible serialized whitespace/escaping representations or a test of an unimplemented parser.
- **5 accepted / 8 rejected port-line syntax cases** agree with the revised regex, including `[0:0]`, `[64:0]`, `[3:1]` and `[03:0]` refusal. Semantic reserved-word checks remain necessary after regex matching.

Validated 7 local links in the revised contract and 4 in the handoff; whitespace clean. Verified original run/ledger hashes unchanged. Final review-document links, allowed-file inventory and Git refs checked before completion.

**Not run:** full application suite or custom feature tests. This is documentation only; there is no custom implementation to execute. Future tests in contract §9 remain planned. No browser rehearsal, actual token-count/inference, installation, image build/pull, hardware action or Git publication.

## 3. Original issue tracking

| R1 issue | Status | Independent basis |
| --- | --- | --- |
| **M3L7-C0-R1-I1 — incompatible persisted verdict rule** | **Fixed** | [Contract §6.4](../contracts/custom_spec_v1/README.md#64-custom-runs) and [§7](../contracts/custom_spec_v1/README.md#7-outcome-matrix-for-custom-runs-i1-normative) preserve existing `fail`/`unknown` admission semantics and prohibit custom PASS. Custom presentation differentiates Generated/not verified, No usable candidate and incomplete evidence. Existing result validators need no global remapping. Six probes agree. |
| **M3L7-C0-R1-I2 — missing strict file/schema boundary** | **Fixed** | [§2.1–§2.4](../contracts/custom_spec_v1/README.md#21-one-semantic-validator-two-adapters), [§4.1](../contracts/custom_spec_v1/README.md#41-reading---spec-i2-normative): exact fields/types/nulls, canonical file versus normalizing form adapters, existing strict reader/JSON helpers, 32 KiB raw cap, early authorization refusal and no pre-validation side effects. Hash vector reproduced. Port-text cap is explicitly separate and raised to 4096 bytes. |
| **M3L7-C0-R1-I3 — unsafe rejected-value reflection** | **Fixed at contract level** | [§8.3](../contracts/custom_spec_v1/README.md#83-error-policy-i3-normative) separates unreflected transport errors, safe semantic redisplay and clearing credential/non-display-safe fields before rendering. No rejected data in URLs/logs/artifacts; fresh nonce specified. Actual HTTP enforcement remains for C2 tests. |
| **M3L7-C0-R1-I4 — source/version/legacy ambiguity** | **Fixed** | [§4.2](../contracts/custom_spec_v1/README.md#42-configuration-cli-and-service-pairing-i4-normative), [§6.2–§6.5](../contracts/custom_spec_v1/README.md#62-reader-rules-i4-normative) reject missing/mismatched spec/source/mode, require full derived-task equality, restrict absent source to legacy registry, bind only attempt 0 to one-shot, and retain repair versions/lineage. Repaired-history probe agrees. |
| **M3L7-C0-R1-N1 — credential-scan dependency** | **Fixed** | §2.1 now permits the existing pure `live_models.secret_like_problems`, without duplicating patterns. The import-description inaccuracy below is minor; the permitted dependency itself is acyclic and pure. |
| **M3L7-C0-R1-N2 — unsupported token maximum** | **Fixed** | [§5](../contracts/custom_spec_v1/README.md#5-prompt-new-version-rtl-custom-v1) removes the hard token claim, schedules actual byte measurement and retains authoritative token-count preflight. |

Q-C1/Q-C4 bounds, modified Q-C2 and deferred Q-C3 are recorded as recommendations pending adoption, consistent with R1. No proposal was silently promoted to a confirmed team decision.

## 4. Non-blocking clarifications

These do not prevent pure C1a implementation. Resolve the relevant text before the affected downstream UI/service claim relies on it, and track disposition in that handoff.

| ID / severity | Verified observation | Recommendation |
| --- | --- | --- |
| **M3L7-C0-R2-N1 — Minor: “request not sent” is too broad** | [Contract:288](../contracts/custom_spec_v1/README.md#L288) uses this headline for failed/over-limit token counts. The additional probe confirms a count request may already have been dispatched while inference remains zero. | Say **“generation request was not sent”** or **“no inference was sent.”** Preserve operation counts and distinguish local preflight from dispatched API token counting. No accounting change needed. |
| **M3L7-C0-R2-N2 — Minor: import graph description omits a pure module** | [Contract:46](../contracts/custom_spec_v1/README.md#L46) and the handoff say `live_models` imports only models/stdlib. Actual source also imports `repair_models`, which in turn imports models/stdlib and has no I/O/SDK/tool boundary. | Correct the graph text. No module move, new abstraction or refactor is required; the proposed dependency remains acyclic. |
| **M3L7-C0-R2-N3 — Minor: measured sizes are overstated as strict maxima** | [§2.5](../contracts/custom_spec_v1/README.md#25-maximum-legal-sizes-measured-see-handoff-r2) calls the illustrated description worst-case. A legal 2000-code-point/4000-byte description can use 1333 quotes, 666 four-byte characters and one three-byte character, yielding one more JSON byte than the stated description mix. Clock/reset ports must also remain scalar/unsigned in any claimed legal measurement fixture. | Label measured fixtures as representative near-maximum cases, or publish the exact legal fixture and a justified bound. Canonical/ordinary pretty serialization is comfortably below 32 KiB in the independent example, so no cap increase is needed. Arbitrarily whitespace-padded files can still be refused by the raw cap. |
| **M3L7-C0-R2-N4 — Minor: field-count checks cannot all precede body reading** | [§8.2:322–325](../contracts/custom_spec_v1/README.md#L322) groups body length, number of fields, duplicates and unknown keys as enforced from Content-Length before reading. Only the byte-length cap can be established from that header; field structure requires bounded parsing. | Specify order: reject excessive Content-Length, read at most the bounded body, strictly decode/parse with the field-count cap, then reject duplicate/unknown keys before semantic validation or side effects. Apply this wording consistently to LD-P36/C2 tests. |

Preserve the result/inspection-driven display rule if an interruption occurs after a complete result was already published; incomplete evidence is NO VERDICT, while a valid published result must not be discarded merely because a process was interrupted. The existing saved-state handling already provides that distinction.

## 5. Next bounded task and implementation acceptance

**Next is C1a only**, once the proposals are appropriately adopted/assigned: `custom_spec.py`, the custom prompt function/constant, the narrow registry-prefix guard and their tests, under an exact-file claim. No service/CLI/UI implementation, live request or tool execution belongs in that slice.

C1a handoff must show:

1. Both adapters and the shared semantic validator enforce exact structures, canonicalization, Unicode/byte/type/boundary checks and secret-safe errors.
2. Normative vector bytes/hash/ID and equivalent form input reproduce exactly. Added cases cover 4096-byte port-text transport, scalar clock/reset, malformed ranges, booleans and credentials.
3. `render_custom_prompt(TaskSpec)` preserves the canonical description and declared interface, uses the new version, stays bounded, and records measured byte sizes. Existing one-shot prompt/fingerprint remain unchanged.
4. No SDK, network, ledger, tool, fixture/checker dependency or execution path is introduced by the pure parser/prompt slice. The existing allowed pure scan helper can be reused.
5. Appropriate offline tests, exact changed files and released ownership are recorded in a new handoff; reviewers distinguish source/tests from future planned behavior.

Then C1b service/storage/inspection, C1c CLI and C2 webpage follow separately. C3 paid rehearsal still requires explicit authorization. Custom output remains generation-only, model-generated and not functionally verified; current fixed-task one-shot approval, actual live-repair limitations and physical FPGA/full-M3 requirements remain unchanged.

**Review edits / ownership:** this new report, index current L7 status/new row and roadmap next-work/ownership entry only. Ownership released on completion. Application/tests, original runs/real ledger, fixtures, personal instructions, historical reports/handoffs and Git refs preserved. No API call, custom implementation, install/build/pull, generated-RTL execution, commit, push or tag change.
