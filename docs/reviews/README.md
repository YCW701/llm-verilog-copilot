# Code Review History

Latest applicable M1 review: **[M1_REVIEW_R4.md](M1_REVIEW_R4.md)** — **APPROVED WITH NON-BLOCKING ISSUES** for publication of the preserved trusted-fixture baseline. R4 independently reran the suite on November 11, 2026 and retains R3's scoped approval and minor follow-ups. Model-generated RTL execution stays gated; technical approval does not adopt proposed team decisions. M2 was not started by the review.

Latest applicable M2-A review: **[M2A_CONTRACTS_REVIEW_R2.md](M2A_CONTRACTS_REVIEW_R2.md)** — **CHANGES REQUIRED**, November 16, 2026. R2 rechecked unchanged source for publication: 423 passed with Icarus, 375 passed / 48 skips without it, and all seven negative reviewer cases still fail. I1–I4 and minor N1 remain unresolved. The published code is a draft, not M2 approval; semester/weekly reporting artifacts are kept outside Git.

Current shared guidance is in [CONTRIBUTING.md](../../CONTRIBUTING.md). Any teammate may implement or independently review with their preferred AI assistant. Personal instruction files are local/untracked; they do not define repository-wide tool assignments. This index provides navigation, not a replacement for report evidence or team decisions.

Historical reports retain their original tool attribution and references. Their former root instruction files can be read at the November 11 snapshot: [AGENTS.md](https://github.com/YCW701/llm-verilog-copilot/blob/d9869b1707bf318e76ca6f11647f093ee73f9549/AGENTS.md) and [CLAUDE.md](https://github.com/YCW701/llm-verilog-copilot/blob/d9869b1707bf318e76ca6f11647f093ee73f9549/CLAUDE.md). Those links describe history, not current contribution requirements.

## Review reports

Outstanding issues in each row describe that review's snapshot, not a retrospective rewrite of its verdict. The latest report explicitly tracks closure of earlier issues.

| Milestone | Review round | Date | Report filename | Verdict | Outstanding blocking issues at that review |
| --- | --- | --- | --- | --- | --- |
| M1 | R1 (legacy filename) | 2026-11-08 | [M1_REVIEW.md](M1_REVIEW.md) | CHANGES REQUIRED (reported as not ready for approval) | M1-C1: forged checker pass; M1-C2: compiler signals classified as design failure; M1-C3: incomplete process cleanup. Important I1/I2 also required disposition. |
| M1 | R2 | 2026-11-08 | [M1_REVIEW_R2.md](M1_REVIEW_R2.md) | **CHANGES REQUIRED** | M1-C1 remains unresolved: lone-CR comment bypass yields a false pass. M1-I1 remains unresolved in version-probe capture. C2/C3 are independently verified fixed. |
| M1 | R3 | 2026-11-08 | [M1_REVIEW_R3.md](M1_REVIEW_R3.md) | **APPROVED WITH NON-BLOCKING ISSUES** | None for the qualified M1 scope. C1 and I1 fixes independently verified; C2/C3/I2 retained. Non-blocking follow-ups: M1-R3-N1 same-basename version-log collision; M1-R3-N2 verdict docstring clarification. |
| M1 | R4 — publication verification | 2026-11-11 | [M1_REVIEW_R4.md](M1_REVIEW_R4.md) | **APPROVED WITH NON-BLOCKING ISSUES** | None for the preserved default-tool baseline. Source/tests unchanged; 287 passed with Icarus, 239 passed / 48 skips without it. Existing minor wrapper/docstring issues deferred; manifest revision limitation disclosed. Final push/tag verification is reported in the publication handoff. |
| M2-A | R1 — independent contract review | 2026-11-16 | [M2A_CONTRACTS_REVIEW_R1.md](M2A_CONTRACTS_REVIEW_R1.md) | **CHANGES REQUIRED** | I1 malformed provider types escape ConfigError; I2 out-of-response extraction spans accepted; I3 contradictory response/provenance and unrelated verifier tasks accepted; I4 response schema unchecked. N1 float diagnostic count is minor. Existing suite passes; additional probes find missing negative coverage. |
| M2-A | R2 — publication review | 2026-11-16 | [M2A_CONTRACTS_REVIEW_R2.md](M2A_CONTRACTS_REVIEW_R2.md) | **CHANGES REQUIRED** | I1–I4 and N1 remain unresolved; source hashes match R1, existing suite passes, reviewer negative cases still fail. Published as a draft with technical review evidence; no contract approval or full M2 completion. |

`M1_REVIEW.md` is the original R1 report. Preserve its name and contents; do not rename, replace, or create a duplicate R1 solely to match the newer convention. The next M1 re-review should use the next unused round, normally `M1_REVIEW_R5.md`.

## Implementation handoffs

Implementation claims and ownership releases are also recorded in [ROADMAP.md](../ROADMAP.md); they are not independent approvals. After an assigned correction, the implementer must save a unique handoff addressing the applicable report and add its link here. Keep implementation handoffs separate from independent review verdicts.

| Milestone | Addresses | Date | Handoff filename | Claimed status (not independently verified) |
| --- | --- | --- | --- | --- |
| M1 | R2 ([M1_REVIEW_R2.md](M1_REVIEW_R2.md)) | 2026-11-08 | [M1_HANDOFF_R2.md](M1_HANDOFF_R2.md) | Claims M1-C1 fixed (the R2 lone-CR bypass plus two newly found bypasses: backslash-CRLF string continuation and number-prefixed constructs). Claims M1-I1 fixed for version-probe capture. M1-R2-N1 addressed in documentation. Awaiting Codex re-review (`M1_REVIEW_R3.md`); M2 not started. |
| M2 (slice M2-A) | No prior review; implements M2_PLAN §5–6 | 2026-11-15 | [M2A_CONTRACTS_HANDOFF_R1.md](M2A_CONTRACTS_HANDOFF_R1.md) | Claims a **draft** generation contract (schema "1"; M1 schema "3" unchanged), validated configuration, 12 contract examples (four coherent scenarios) and 136 offline tests. Also claims FU-M1-2 (docstring only). M2-P1–P5 remain **proposed**. Not independently verified. M2 is not complete; awaiting independent review of the slice. |

The handoff row preserves its submitted claims. Independent disposition is now recorded in [R3](M1_REVIEW_R3.md): the reported corrections are verified within the stated M1 scope, with two non-blocking follow-ups. The historical handoff itself is unchanged.

## Maintaining this index

- Save formal reviews automatically as uniquely named reports here. Include date, milestone/round, verdict, executed commands/results and skips, findings/severity, evidence, limitations and action items. Distinguish verified findings from assumptions, and track earlier issues as fixed, unresolved or deferred.
- Add every new formal review with its milestone, round, report filename, verdict, and outstanding blockers; update the latest-applicable link.
- Keep historical reports and their rows. Corrections and changed verdicts receive new uniquely named reports rather than edits to old reports.
- Link correction handoffs separately, naming the review round they address. Do not mark an issue independently fixed solely from an implementation claim.
- Claim this index and the exact new document paths through the existing ownership ledger before editing. Technical approval requires independent verification; no particular AI product is required; major architectural decisions still require team approval.
