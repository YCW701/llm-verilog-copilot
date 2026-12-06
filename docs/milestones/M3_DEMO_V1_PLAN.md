# M3 Demo v1 — Describe, Generate, History and US$20 Budget

**Date:** December 5, 2026 (America/New_York)  
**Project:** Rutgers ECE Group 62, An LLM Copilot for Verilog Design  
**Requested by:** user, consolidating the next Claude Code implementation task  
**Author:** Codex, architecture and planning  
**Status:** work order only; no application or test implementation by this document. User requirements are confirmed below; engineering choices are recommendations for the contract/implementation review.

Read [PROJECT_SPEC](../PROJECT_SPEC.md), [ARCHITECTURE](../ARCHITECTURE.md), [DECISIONS LD-D7](../DECISIONS.md#ld-d7--demo-v1-workflow-and-us20-local-development-ceiling-december-5-2026), the ownership ledger and latest [History review R2](../reviews/M3_DEMO_HISTORY_REVIEW_R2.md) before work. Preserve the original M0–M7 definitions and previous records. This is a bounded v1 demo follow-up within M3.

## 1. Confirmed user-facing requirements

1. Exactly three primary tabs: **Describe**, **Mock**, **History**. Describe is the default. Remove Live Claude as a separate top-level tab.
2. Describe requires only two design inputs: **Name** and **Description**. Hardware controls go in a collapsed **Advanced options** section and are optional. Existing explicit paid confirmation remains a separate meaningful cost decision.
3. Pressing **Generate** leaves the description form for a dedicated generation/progress view, then shows the generated result. The result has **Back to Describe**, code Copy/Download and access to History. The result is a detail view, not a fourth primary tab.
4. Back returns to Describe and never generates again. Workspace pages do not embed the previous result or a large Last job card.
5. History primarily displays readable **design names**, not opaque run IDs. Each entry opens its existing result. Keep IDs internally and in folded technical details.
6. A fresh local project ledger starts with **US$20 total budget**, replacing US$25. This must be enforced, not just a display substitution. Existing charges/reservations remain counted. Keep **US$5/session** and **US$1/run reservation** unchanged; record the amendment in LD-D7.
7. Keep the simple existing visual style. No framework, public hosting, sign-in system, database, extra primary tab or FPGA work in this batch.

## 2. Required page flow

```text
Describe: Name + Description + optional Advanced + paid confirmation
  -> Generate POST, validated once
  -> read-only job/progress view: status + Cancel + Back to Describe
  -> generated-result view: name + honest outcome + code + Copy/Download
       -> Back to Describe
       -> History -> any saved result

Mock -> existing free fixture demonstration -> progress/result
History -> saved designs by name -> result
```

Reuse `/runs/<internal-id>` for stored results and `?mode=recorded` as a compatible History URL. Existing `?mode=custom` / `?mode=mock` links should continue to resolve. A legacy Live page URL may redirect to Describe with the reviewed example selected; GET navigation must not launch anything.

An active job may need a small read-only job-status route before a run directory exists. Specify its identity/lifetime in the contract; reuse the existing single-job manager and status endpoint. Do not build a persistent job database. If no result is created, keep the error/refusal and navigation on the job view rather than sending users to a nonexistent run. Incomplete evidence retains NO VERDICT, visible attention and conditional ledger guidance.

Back/browser Back/refresh must not resubmit POST or repeat a paid call. Use Post/Redirect/Get and existing one-time nonce rules. Back while running does not implicitly cancel; show that the job remains active and keep Cancel available. Describe cannot start a second job. Return with a fresh nonce and unchecked paid confirmation. Draft retention, if included, must use only validated display-safe input and never put descriptions or credentials in URLs; it is not permission for new persistent browser storage.

## 3. Two-input generation needs a real backend extension

The existing custom v1 record requires a complete user-declared interface, and `rtl.validate_interface` compares the output against it. Hiding those inputs does not make them optional. Implement and review a versioned successor before wiring the new form to it.

**Recommended approach:** one generation request produces the RTL and selects any unspecified interface. The host extracts the observed module/ports with a bounded deterministic parser using the supported RTL subset. Reuse or narrowly expose the existing parser in `rtl.py`; avoid a compiler subprocess or a large new parsing dependency.

- Keep **Name** as a human-readable design label. Propose a bounded UTF-8 label (for example 1–80 characters, at most 256 bytes), with existing control/credential safeguards and escaping. Users should not need to understand Verilog identifier syntax to label a design.
- Keep that label distinct from the actual module identifier. Derive a deterministic valid identifier when omitted; Advanced may explicitly override it. Record the mapping and inferred/declared origin. A friendly label must never become an output path or a URL identity.
- Advanced options: optional module identifier, explicit port declarations, clock and reset constraints. Empty controls mean **automatic/unspecified**. Invalid provided constraints are rejected before reservation/API work. Clock/reset semantic correctness must not be inferred from port names alone.
- With no explicit ports, record the extracted interface as **model-selected**, not as a user-approved interface or independent evidence of intended behavior. With explicit ports, retain exact structural comparison.
- Freeze request identity from the user's accepted input **before** inference. Store observed output/interface separately, bound to candidate hashes. Do not replace the original task/spec hash with a hash derived from the answer, insert fictional ports into `TaskSpec`, or treat self-consistency as functional verification.
- Version the new input/prompt/source metadata and inspector rules explicitly, preserving old v1 prompts, hash vectors, CLI `--spec` records and stored-run inspection. Choose the narrow compatible representation in the first contract slice; do not silently change v1's meaning.
- Keep one token-count operation and at most one inference for custom generation. Do not add a hidden interface-planning API call. Ambiguous/unsupported/unparseable output gets an honest result with bounded diagnostics, rather than an invented usable interface.

Custom output remains **Generated — not verified**: no automatic custom compilation, simulation or repair is authorized by this UI change. The page can give a short description hint about relevant widths/timing/reset behavior; it should not recreate the old mandatory technical form.

### Preserve the existing verified demonstration

Removing the Live Claude tab must not remove the reviewed `adder4` generation/isolated-verification/repair capability. Offer a small **Try verified adder example** action within Describe; keep the existing backend/CLI path and paid confirmation.

The example's semantic specification/interface must stay bound to the registered public task and trusted checker. A friendly display name may differ, but an edited description/interface must become custom generation-only or be refused; a browser flag must never grant the fixed example's verification authority to an arbitrary circuit. No extra primary tab is needed. Mock remains free, labelled fixture output; History navigation remains read-only.

## 4. Human-readable History

Each row should show, for example:

```text
Traffic light controller     Generated — not verified     Dec 5, 10:30
4-bit adder                 PASS · trusted adder4 checker Dec 5, 10:20
```

Those rows are illustrative, not new run evidence. Use validated stored display metadata, then a readable legacy fallback such as the old module name or registered task title. An incomplete/older record can show “Saved design” or “Incomplete run” with its timestamp until inspected. Names must survive refresh and server restart, so a job-manager-only label is insufficient.

Allow repeated names, distinguishing them by date/time and outcome. Preserve generated unique run IDs, directories, hashes, lineage and URLs; do not rename existing folders or overwrite a run to reuse its name. Keep IDs available in technical details. Escape all labels. Preserve bounded listing/inspection costs; do not fully inspect an unbounded archive just to populate labels, and do not show unvalidated metadata as trusted evidence.

Persist the new label/source metadata through the versioned storage and reader contract. Keep existing `adder4`, custom-v1, mock and cancelled/incomplete records inspectable with honest fallbacks. New public summaries may include a validated label without silently changing historical records.

## 5. US$20 budget: behavior and compatibility

**User decision:** local aggregate development ceiling US$20; session US$5; reservation US$1. Keep the same ledger and session accounting. Opening pages, Back, navigation, changing names and restarting the server do not reset or reserve anything.

- A genuinely empty ledger displays US$20 initial project budget. With prior usage/open reservations, display the calculated remaining amount, not a fresh US$20 balance.
- `remaining = current ceiling - existing committed estimates/reservations`, respecting existing unknown/ambiguous accounting. Preserve exact sub-cent display and no-reservation/no-API refusal when another US$1 cannot fit.
- If existing commitments exceed the lowered cap, show budget exhausted and block new paid work. Never erase usage, change charge estimates, reduce open reservations, invent refunds or create another ledger/session to appear under budget.
- Enforce the new ceiling for **every new paid service invocation**, including CLI/old configuration inputs, before any provider/token-count operation. Reject a new invocation requesting a larger cap; a label-only change is insufficient.
- Preserve read-only inspection of historical records containing the original US$25 policy. **Important coupling:** `check_spend_policy` currently compares against the default `PROPOSED_SPEND_POLICY`. Merely lowering that default may invalidate old records. Separate historical record validation from current new-run enforcement and test both. Readable historical policy is not permission to spend under it now.
- Name this a **local project budget/remaining estimate**. It is not an Anthropic account balance, invoice or cross-machine spending guarantee. No provider billing setting is changed by this work order.

## 6. Implementation slices for Claude Code

Keep each slice reviewable, claim exact files and release them at handoff. These are work slices, not renamed capstone milestones. Paths below are starting points, not ownership claims or permission to edit entire directories.

| Slice | Delivery / boundaries | Suggested responsibility |
| --- | --- | --- |
| **V1-A — Contract** | Save a versioned input/inference/metadata/navigation contract and examples. Define label/module identity, declared versus inferred interface, request/result hashes, job/result navigation, $20 operational versus historical policy and legacy compatibility. Link current review evidence. Codex reviews before dependent implementation. | Role 1 coordinates; Roles 2/3 review inference/integrity; Role 4 reviews persistence. |
| **V1-B — Budget** | Implement enforced $20 defaults/new-run cap and UI accounting, preserving $25 historical inspection and the ledger. Likely `live_models.py`, service/ledger validation boundaries and budget view/config helpers; only claim files actually needed. | Roles 1/4; Role 2 cross-reviews call-before-reservation prevention. |
| **V1-C — Inputs, inference and storage** | Implement optional Advanced, deterministic module naming/observed-interface parsing, versioned prompt/provider request, stored names and inspector/CLI compatibility. Keep SDK in its adapter and custom mode generate-only. Split further if the service/storage patch becomes large. | Role 2 leads generation; Role 4 persistence; Role 3 reviews RTL/interface safety. |
| **V1-D — Pages and History** | Three primary tabs; Describe two-input form; dedicated progress/result views; Back; named History. Likely `demo/app.py`, `jobs.py`, `views.py`, existing JS/CSS only as needed, plus affected tests/docs. Preserve reviewed active-job and warning behavior. | Role 1 leads UI/integration; Roles 3/4 cross-review. |
| **V1-E — Acceptance/handoff** | Offline regression, old-run/ledger compatibility, fake-child end-to-end/native walkthrough, documentation and a unique handoff. Codex independently verifies. No actual API test unless separately assigned and budgeted. | All four roles; named student assignments remain Q01. |

Keep M1/M2/offline M3 and trusted fixtures unchanged. Record important implementation decisions without turning recommendations into claimed team/faculty approvals. Preserve historical reviews and the existing baseline tag. No commits/pushes are requested by this task.

## 7. Acceptance criteria

1. Only **Describe, Mock, History** are primary tabs. Legacy URLs resolve safely; no GET starts paid work.
2. Name + Description, with Advanced untouched, starts a valid supported custom generation request. Advanced is optional and collapsed; explicitly supplied constraints are validated. Empty controls are not replaced with hidden adder defaults.
3. Custom inference uses at most one count and one generation operation; parsed interface metadata is bound to the candidate and labelled inferred. Invalid/unsupported output is not presented as verified. No private checker material is sent.
4. Generate navigates to progress/result; a completed view has name, honest outcome, code Copy/Download, Back to Describe and History. No form remains below an old embedded result. No-run, refused, interrupted and incomplete outcomes have useful read-only views rather than broken links.
5. Back/browser Back/refresh/double submit/history traversal start no additional job/request/reservation. One-job locking, Cancel, consent, nonces, origin checks, escaping and safe downloads retain their tested behavior.
6. The reviewed verified example remains reachable without a fourth tab; only its matching registered task can use its checker/isolated repair path. Editing it cannot silently retain verification authority.
7. History shows readable validated names and date/outcome, including repeat names, legacy v1/mock/registry records and incomplete records. Internal IDs remain stable and available only as secondary technical detail. Labels persist across server restart without run-folder migration.
8. Fresh ledger = US$20 total; prior commitments reduce it; US$5/session and US$1 reservation remain. Check exact boundary, insufficient reservation, ambiguous/open entries, lower-cap exhaustion and an old $25 config submitted for a **new** run. Assert zero provider calls on refusal. Existing ledger and old run hashes are unchanged.
9. Existing $25-policy records still inspect/replay read-only under their original meaning; they cannot authorize new spending at $25. Existing custom-v1 prompts/hash vectors and inspector rejection controls remain valid. The new model-inferred interface never counts as independent behavioral verification.
10. Run appropriate unit/integration tests per slice. Because budget/record validators are shared, execute full with/without-host-Icarus regressions at the relevant integration gate; disclose skips and actual totals. Do not add tests that only mirror classes/markup when behavior is already covered.
11. Complete a **fake-provider native browser** flow through Describe → Generate → result → Back → History → result, plus Mock and refused/incomplete/cancel cases. Check keyboard focus, loading/error feedback and mobile-width reflow. Separate native observations, mocked HTTP and actual API evidence; normal tests must never discover a key and spend.
12. Update the current README/demo/runbook/contract status to the actual implementation. Include the two deferred closeout wording clarifications in the appropriate documentation claim. Save a unique implementation handoff and review reports; release ownership before Codex edits. Restart the server for the final rehearsal.

## 8. Handoff prompt

> Implement `docs/milestones/M3_DEMO_V1_PLAN.md`. Start with V1-A's versioned contract and examples, then hand it to Codex for review before changing dependent code. Claim exact files in ROADMAP. The confirmed user goals are three primary tabs (Describe, Mock, History), Name + Description with optional Advanced, a separate generated-result view with Back, readable named History, and a US$20 local project ceiling preserving prior usage. Keep the existing verified adder example accessible inside Describe, and preserve custom generation-only semantics and old records. Use bounded implementation slices and offline/fake-provider tests. Do not call the real API, reset a ledger, alter trusted fixtures, start FPGA work or publish anything. Save a unique handoff and release ownership after each slice.

**Planning validation:** inspected current form/task/interface, page/job/result and spend/ledger boundaries; no application change, test execution, new benchmark result, browser walkthrough or paid request by this planning task. UI/UX Pro Max's targeted forms guidance supports clearly marking required fields and showing loading/success/error feedback; reuse the existing styling rather than creating another design system.
