# M3 Live Demo L6 — Successful Live-Run Evidence Review R2

**Date:** December 4, 2026 (America/New_York)
**Milestone / round:** M3 live demo L6; live-run evidence R2
**Reviewer:** Codex
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — one real one-shot generation and isolated verification**
**Acceptance:** **LD-AC11 MET for its stated real-generation/qualified-verification requirement. Actual live repair remains undemonstrated; full M3/FPGA acceptance is not granted.**
**Reviewed handoff:** [M3L6_LIVE_RUN_HANDOFF_R2.md](M3L6_LIVE_RUN_HANDOFF_R2.md)
**Previous review:** [M3L6_LIVE_RUN_REVIEW_R1.md](M3L6_LIVE_RUN_REVIEW_R1.md)

## 1. Conclusion and scope

The first successful real-model trajectory is supported by complete, linked stored evidence. The record identifies one `claude-opus-5-5` generation, 379 input / 78 output tokens, a 130-byte `model_generated` candidate, and a qualified isolated checker pass on all **256/256 vectors with zero errors**. The real ledger settles the US$1 reservation at **3076 microusd = US$0.003076**, calculated from recorded usage and the configured pricing snapshot. This is an estimate, not a verified provider invoice.

**Independently recompiled and simulated the exact saved candidate in a fresh isolated worker**, using a newly measured host profile that matched the adopted qualified profile. It passed again, with no authority-validation problems and no workers left over. No further model/API request was made.

This satisfies [LD-AC11](../milestones/M3_LIVE_DEMO_PLAN.md#8-test-matrix-and-final-software-acceptance)'s explicit requirement for at least one actual generation verified under the qualified isolated backend with complete linked evidence. **Zero repair requests occurred**, so this supplies no actual live-repair evidence. A first-attempt pass is valid and must not be converted into a fabricated repair demonstration. One sample on `adder4` establishes no benchmark pass@1/pass@k or general reliability result.

Read the applicable shared contract, specification, architecture, decisions, roadmap, roles, runbook, live acceptance definition and handoff. Compared files against the last independent R1 snapshot: Claude changed only `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/reviews/README.md` and added handoff R2. Application/tests, trusted fixtures, worker/image setup, personal instructions and historical reports are unchanged. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; review covers the working tree.

## 2. Independently checked original evidence

**Successful run:** `runs/demo/live-20261204-233813-f68b8f` (Git-ignored).

| Evidence | Independently checked facts |
| --- | --- |
| Inspection and inventory | `inspect_live_run()` reports complete with no problems; all recorded artifacts and hashes bind consistently. |
| Request | Public registered `adder4` task and `render_prompt()` match saved bytes/content; `rtl-oneshot-v1`, selected model/effort, no private checker/reference material in the prompt. |
| Calls | Exactly one `count_tokens` and one `generate`, each `sdk_calls: 1`, outcome `ok`; no retry or repair. Generation identifies message `msg_011ChhZobfYw9DPfgza5q4Qz`, served model `claude-opus-5-5`, `end_turn`, usage 379/78. |
| Response | 144 bytes, SHA-256 `12c97a5827f9a9c93487155a2acc626553041cd5cb88114d999731e5148896f6`; live adapter, usage `simulated: false`; response/message IDs match calls. |
| Candidate | 130 bytes, SHA-256 `8a73f642d74fedf3568d8f12005801e9e61099eb8eb5999e74d4d064828fd080`; deterministic extraction/interface/admission accepted; `origin: model_generated`, `source: live_response`, no reviewed-fixture or replay authority. |
| Original isolated result | Compile and simulation exit zero; checker confirms 256 checks, 0 errors, matching nonce; model-generated origin retained. Receipt links candidate/staged hashes, imported log hashes, trusted checker before/after hashes and qualified profile/image. |
| Original enforcement | Network disabled, read-only root, non-root, dropped capabilities, no-new-privileges and bounded CPU/memory/PIDs/deadline; receipt records cleanup success. |
| Trusted checker | Receipt hash `0436fdfb…8774` matches the repository's hash-pinned `tests/fixtures/adder4/tb_adder4.v`; no checker modification. |
| Real ledger | Four entries in `demo-2026-12-03`: three prior settled-zero failures retained and one matching successful-run entry settled at 3076 microusd. No open reservations. |

The successful run is `run-59a7639b72c14c389b2ab1e2991be6a6`. Its service result records `passed`, PASS, one inference, one token count, zero repairs/retries and 3076 microusd estimate. Recomputed **379 × 4 + 78 × 20 = 3076 microusd** using the configured per-token prices. The local remaining ceilings are **US$4.996924 session / US$24.996924 aggregate**. This ledger is local; it is not a cross-machine team-spend audit.

Also inspected new keyless preflight `runs/preflight/run-2026-12-04b`: complete UNKNOWN, `token_count_failed`, zero inference and `sdk_calls: 0`. This is intentionally different from the real model trajectory.

Scanned both new saved runs for `sk-ant` and the project's secret-like patterns: no matches. Public task/prompt matches are exact. This is a bounded heuristic check, not a universal guarantee against every possible secret encoding. Did not read the real key or server process environment. Saved files and the real ledger were hashed before checking and preserved unchanged.

**Evidence limits:** original provider statuses, usage and message ID were checked from stored records under the unchanged reviewed adapter. No second inference, external message lookup or billing-console audit occurred. The historical page POST/restart and wall-clock figures are handoff-reported; the fresh independent worker run below directly establishes candidate behavior and current host qualification.

## 3. Independently executed checks

Scratch: `S=/private/tmp/capstone-l6-next-review-imw0_q3h`.

### Stored evidence and fresh isolated verification

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
.venv/bin/python "$S/inspect_evidence.py"

env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
.venv/bin/python "$S/reverify.py"
```

The evidence reader has connection/DNS tripwires and records **zero network attempts**. It does no execution. The second script strips all Anthropic environment variables, blocks in-process network/DNS, and measures the Docker runtime, daemon, local worker image and tool versions through the existing bounded tool layer. It checks the gate against the host's own freshly measured profile, never treating stored profile JSON as execution authority. Only then does it call `verify_isolated()` with **MODEL_GENERATED** origin and the exact saved candidate bytes.

**Fresh result:**

```text
profile digest:      f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952
candidate digest:    8a73f642d74fedf3568d8f12005801e9e61099eb8eb5999e74d4d064828fd080
compile exit:        0
simulation exit:     0
checker:             PASS, 256 checks, 0 errors
origin:              model_generated
authority problems:  []
receipt cleanup:     true
worker leftovers:    []
verification time:   0.5081 s
```

Used the adopted image `bfe3fe1360fa…` and **worker Icarus 11.0**, not host Icarus 13.0. `isolated_authority_problems()` binds the new receipt to independently read candidate/trusted bytes and the newly measured qualified host profile. Scratch `fresh_result.json` and `fresh_profile.json` retain the new evidence. The Docker operation used sandbox escalation because the daemon socket is outside ordinary access. No image was built/pulled, no gate changed and no API call occurred.

### Inspection regressions

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
-W error::SyntaxWarning --basetemp "$S/tests-tmp" --junitxml="$S/tests.xml" \
tests/unit/test_live_inspection.py
```

**84 passed, no skips, 12.03 s.** These are offline inspection/SDK-mock/scripted-worker regressions. They are separate from the one actual worker verification above. Full suite and alternate dependency/tool matrices were not rerun: no source changed. Prior dated suite evidence remains prior evidence, not a new test result.

### Additional controls

- Evaluated `_usd(0)`, `_usd(3076)` and `_usd(4996924)`: respectively `US$0.00`, `US$0.00`, `US$5.00`; confirms the pre-existing display limitation below.
- In a **scratch copy only**, redacted the two absolute manifest paths exactly as suggested in the handoff. Inspection correctly becomes incomplete: `artifact manifest.json changed: it does not match its recorded sha256`. The original run was never changed. Share a public summary/candidate or explicitly labelled derivative rather than altering the authoritative run.
- Review-document links/whitespace, allowed-file changes, saved-run/real-ledger hashes and Git refs checked before completion.

**Not performed:** another API request, actual live repair, new browser rehearsal, full test suite, SDK/tool-disabled matrices, installation, image build/pull, synthesis, FPGA programming or Git publication.

## 4. Findings and previous-issue disposition

No blocking code defect was established. Three non-blocking follow-ups are bounded and need no new paid trajectory.

| ID / severity | Evidence and consequence | Concrete recommendation |
| --- | --- | --- |
| **M3L6-LIVE-R2-N1 — Minor: sub-cent charges display as zero** | [demo/views.py:310](../../demo/views.py#L310) formats to two decimals. The real nonzero 3076-microusd estimate displays `US$0.00`, indistinguishable from true zero. The ledger is exact and enforcement is unaffected. | Under a small source/test claim, show sufficient precision or `< US$0.01` for nonzero sub-cent values. Cover zero, this charge and normal cent values; do not change ledger arithmetic. |
| **M3L6-LIVE-R2-N2 — Minor: active documentation predates the successful run** | [README.md:11](../../README.md#L11), line 18/46/66, [demo/README.md:89](../../demo/README.md#L89), and [LIVE_DEMO.md:12](../demo/LIVE_DEMO.md#L12) still state no real run/model output exists. They no longer describe current evidence after this approval. | Update current status sections under exact-file claims with a dated link to this review: one real one-shot `adder4` pass; real repair, benchmark results and FPGA acceptance remain pending. Preserve historical reports and dated claims. No broad documentation rewrite is needed. |
| **M3L6-LIVE-R2-N3 — Minor: raw-run redaction guidance needs an integrity caveat** | [handoff R2:168](M3L6_LIVE_RUN_HANDOFF_R2.md#L168) suggests redacting manifest paths before sharing. Direct edits invalidate the hash inventory, as the scratch control confirms. It must not be done to the authoritative evidence. | Clarify in the next handoff/active sharing instructions: keep originals immutable; use existing public candidate/summary exports, or share a clearly labelled sanitized derivative that is not presented as the original inspectable run. Do not rewrite this historical handoff or add an export framework just for this. |

| Previous issue / gate | Status | Supporting evidence |
| --- | --- | --- |
| **M3L6-LIVE-R1-N1 — token count is not prompt-free** | **Fixed** | [handoff R2:158](M3L6_LIVE_RUN_HANDOFF_R2.md#L158) explicitly distinguishes sending the public prompt from generation, and the keyless preflight from a dispatched count. Historical R1 remains unchanged. |
| Q02 authentication/account-access blocker | **Resolved for this observed model/task trajectory** | Count and actual generation succeeded under the recorded profile; this does not establish future balance, quota or other models/accounts. |
| LD-AC11 real generation + qualified isolated verification | **Met for its explicit one-generation requirement** | Complete linked live response, candidate/receipt and accounting; independent fresh qualified worker also passes exact candidate bytes. |
| Actual live-repair evidence | **Unresolved / not demonstrated** | Zero repair requests. No fake failure or artificial repair substituted for a first-attempt pass. |
| Earlier readiness caption/notice/runbook findings | **Fixed; closures retained** | Source/runbook unchanged since scoped approval; no regressions established in this evidence review. |
| Cleanup exception notes not printed | **Deferred documented limitation** | Unchanged; successful settlement here supplies no new failed-close evidence. |
| Full L6 closeout and full M3/physical FPGA G1/AC13–AC14 | **Not approved by this scoped review** | This is one successful live-evidence review, not a fresh audit of all final software gates; active documentation needs its bounded refresh. Physical FPGA evidence is still absent. |

## 5. Next bounded tasks and follow-up acceptance

1. Refresh the active live-status/sharing documentation (N2/N3), then optionally improve sub-cent display (N1) under a separate exact-file claim and focused tests. No further API call is needed to close these follow-ups.
2. If the team wants a **real live-repair demonstration**, obtain a new explicit trajectory assignment. Use a legitimately failing supported task/candidate, or separately plan/contract an honestly labelled seeded-repair mode; never weaken a trusted checker or manufacture evidence. The existing first-pass sample must retain zero repair calls.
3. Retain the same ledger and the adopted US$1 reservation / US$5 session / US$25 aggregate limits. Account/credits for future runs still need operator readiness; do not rotate sessions or edit the ledger to evade spending limits.
4. Maintain an offline/recorded backup clearly labelled as such. Replaying today's evidence is not a new model sample. One `adder4` pass is not benchmark performance.
5. Physical FPGA qualification and a simulation-passing copilot candidate demonstrated on the board remain required for fall M3. This review does not qualify synthesis/FPGA tools or another host, and does not establish advisor/checkpoint approval.

**Follow-up acceptance:** active documentation cites the verified one-shot scope and does not claim real repair/benchmarks/FPGA completion; any sub-cent UI change preserves exact accounting with focused boundary tests; shared derivatives preserve original evidence and disclose sanitization. Subsequent live work records actual operations/usage/lineage and stays inside the unchanged gates and budgets.

**Review edits / ownership:** created this report; updated only review-index current live-run status/new row and roadmap current-next-work/ownership entry. Ownership released on completion. Application/tests, original run outputs, real ledger, trusted assets, personal instructions, historical reports/handoffs and Git refs preserved. No paid request, install, image build/pull, commit, push or tag change.
