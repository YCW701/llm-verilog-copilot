# M2-A Publication Review — Round 2

Date: **November 16, 2026** (America/New_York)
Milestone: **M2**, slice **M2-A — Contracts and decisions**
Reviewer: **Codex**
Verdict: **CHANGES REQUIRED** for contract approval
Prior review: [M2A_CONTRACTS_REVIEW_R1.md](M2A_CONTRACTS_REVIEW_R1.md)
Implementation handoff: [M2A_CONTRACTS_HANDOFF_R1.md](M2A_CONTRACTS_HANDOFF_R1.md)

## 1. Scope and result

The user requested another code review, removal of semester plans/weekly-report artifacts from the workspace, and publication of the remaining project work. Detailed academic reporting will be maintained by the user in Google Docs; no Google Doc is created or shared by this task.

**The M2-A source is byte-identical to R1; no correction handoff or code fix has been supplied.** Re-inspection and fresh executed tests confirm the same four important validation findings and minor type issue. This report preserves their IDs and marks each unresolved. No new critical execution flaw is demonstrated. The code remains an **unapproved draft**; publishing it for collaboration is not technical approval or M2 completion.

M2-A supplies generation records/configuration, 12 illustrative JSON examples and 136 new tests. Mock/replay adapters, production prompt/extraction/interface logic, controller, generation storage and `generate` CLI remain absent. Claude Messages API is the chosen future live provider; this slice contains no live adapter or API evidence. M2-P1–P5 still await adoption. M1-D1–D6 are already confirmed at the user's direction; required M7 FPGA scope remains recorded.

No application, fixture, test or JSON-example change is made by this review/cleanup. No dependencies are installed, model or hardware calls run, historical reports/handoffs overwritten, or baseline tag moved. The requested publication includes the existing M2-A draft, tests/examples, technical planning/decision changes and review evidence with its limitations visible.

## 2. Reviewed snapshot and preservation

Before publication, HEAD is `c67954f92ba64d285f009740fbd4bb83958e6d00` on `main`, matching GitHub `main` as independently read through the GitHub connector. The source is uncommitted at this review snapshot; exact publication commit/remote verification is reported in the final handoff.

| File | SHA-256, identical to R1 |
| --- | --- |
| `src/verilog_copilot/models.py` | `c3f18fc3dfab902e8b5d994551e1a5da734fdff41eb42a5959197a00cf548725` |
| `src/verilog_copilot/config.py` | `99bff3663203099030b7fd176ca8776f998768cb45e02c8d560f83e13a93f59c` |

The same code paths were re-inspected: provider/configuration membership checks, response schema validation, extraction span checks, and response/candidate/verifier cross-record links. Historical R1 reproductions remain applicable without modification. No earlier test result is relabeled as newly executed.

## 3. Independently executed tests

Existing local environment: macOS, Python **3.14.6**, pytest **9.2.0**, Icarus compiler/runtime **13.0**. No fresh installation or other-platform qualification.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider \
  --basetemp /private/tmp/capstone-publish-m2a-with-icarus-20261116
```

**423 passed in 29.44 s**, exit 0, zero skips.

```bash
PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m pytest -p no:cacheprovider -rs \
  --basetemp /private/tmp/capstone-publish-m2a-without-icarus-20261116
```

**375 passed, 48 skipped in 4.21 s**, exit 0. All skip reasons identify unavailable Icarus executables; skips are not passes.

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q \
  /private/tmp/capstone-m2a-review-probes-20261116.py
```

**7 failed, 5 passed in 0.08 s**, exit 1. These are the same negative tests from R1, rerun unchanged outside the repository. Six failures reproduce I1–I4 and one reproduces N1; the four valid contract scenarios and valid raw extraction pass as controls. The normal suite lacks these negative cases. Full persistent reproduction snippets remain in [R1 section 4](M2A_CONTRACTS_REVIEW_R1.md#4-reproduction-snippets); the scratch path is not required to understand or fix the findings.

Not executed: the implementer's separate mutation experiments, live API calls, benchmark efficacy, synthesis/FPGA tests or full generation CLI tests. Those features do not exist in the reviewed slice. No runtime deployment occurs.

## 4. Previous findings: current independent disposition

| Finding | Severity / status | Reproduction evidence and consequence | Required fix |
| --- | --- | --- | --- |
| **M2A-R1-I1** | **Important — unresolved** | [config.py:144](../../src/verilog_copilot/config.py#L144), also line 166. `provider=[]` and `provider={}` in an otherwise valid mapping still raise `TypeError` rather than `ConfigError`. A future caller handling normalized configuration errors receives an unexpected exception. | Type-check provider before membership/indexing; consistently reject malformed JSON values through `ConfigError`; add permanent negative tests and preserve valid mock/replay configurations. |
| **M2A-R1-I2** | **Important — unresolved** | [models.py:779](../../src/verilog_copilot/models.py#L779), especially line 789. The 189-byte raw fixture is still accepted with span `[0,1189)`, size 1189 and the actual 189-byte hash. Python clamps the slice at EOF, allowing contradictory span/size evidence. | Validate integer/non-boolean byte offsets, explicit end-within-response bounds, actual slice length and hash. Test raw/fenced invalid spans and valid controls. |
| **M2A-R1-I3** | **Important — unresolved** | [models.py:1046](../../src/verilog_copilot/models.py#L1046), especially line 1103. All relevant validators still accept a LIVE/Anthropic response paired with a mock/TEAM_AUTHORED candidate; they also accept an embedded verifier result whose task is `unrelated_task` while the outer task is `adder4`. | Cross-check response kind/adapter/replay source against candidate provenance/origin, and bind embedded verifier task identity to the outer task. Add negative link tests. Keep the controller's independent registry-based trust derivation. |
| **M2A-R1-I4** | **Important — unresolved** | [models.py:714](../../src/verilog_copilot/models.py#L714). Response `generation_schema_version="999"` still passes with `[]`. Unsupported response documents can be labeled consistent. | Enforce supported generation schema in `check_response`; add valid/invalid version tests. Later replay parsing must remain strict too. |
| **M2A-R1-N1** | **Minor — unresolved** | [config.py:113](../../src/verilog_copilot/config.py#L113). `max_diagnostics=20.0` is still accepted as a float; downstream integer-count use could fail. | Apply the existing non-boolean integer check to this fixed count; test float/bool/string inputs. Can accompany I1. |
| **FU-M1-2 / M1-R3-N2** | **Fixed — retained** | The clarified verdict docstring still distinguishes policy rejection from functional mismatch. M1 runtime definitions/enum values remain preserved as verified in R1; source is unchanged. | No further change required for this issue. |
| **FU-M1-1 / M1-R3-N1** | **Deferred — unchanged** | Explicit tools sharing a basename may still collide in version-probe log names; this tool-runner behavior is untouched. | Fix separately before relying on that wrapper configuration. |

I3 is a **record-consistency defect**, not a demonstrated executed RTL bypass or new functional false pass. The probes do not invoke a controller/provider/simulator. M1's model-origin gate stays closed, and schema/provenance validators are not execution authority.

## 5. Documentation cleanup and publication boundary

At inspection, `docs/SEMESTER_PLAN.md` and `docs/reports/README.md` were present and untracked; the weekly template and first report were already absent. The remaining files were copied outside the workspace to a temporary scratch backup and then removed. The empty reports directory was removed. The inspected files were untracked before this task and are excluded from publication.

Active links to the removed files are replaced with a plain statement that the user maintains semester/weekly reporting in Google Docs. No unknown document URL is invented. Ignore rules exclude those paths from future accidental commits. The technical project specification, M0–M7 roadmap, adopted M1 choices, Claude provider selection, required FPGA scope, contract examples and code-review history stay in the repository. Completed ledger entries and historical reports retain their original snapshot facts and may mention former filenames as history.

The README, architecture, M2 plan, decision record, contract-example README and review index identify the draft and **CHANGES REQUIRED** status. No milestone is presented as complete merely because its code is published. Personal `AGENTS.md`/`CLAUDE.md`, keys, environments, generated runs and scratch reviewer probes remain outside the published tree.

Staged whitespace check note: the original M2-A implementation handoff contains five intentional Markdown hard breaks (two trailing spaces on its metadata lines). Strict `git diff --cached --check` reports those existing lines. The handoff is preserved byte-for-byte as historical evidence; strict checking of all other staged paths passes, and the handoff exception is limited to those five known lines.

## 6. Action items and next review acceptance

1. Correct **I1–I4**, preferably with N1 in the same small validation-fix assignment. No framework or application rewrite is needed.
2. Add the missing negative cases permanently, rerun focused/full available tests and explicit no-Icarus checks, and save a unique correction handoff addressing these existing IDs.
3. Independently re-review the corrected source; preserve valid scenarios, M1 behavior/schema/fixtures, the model-origin gate and all historical reports. The next review should use the next unused round.
4. Record the still-pending M2-P1–P5 choices before freezing dependent interfaces. Only after the corrections/review and relevant decisions should the smallest M2-B prompt/mock slice proceed with its reviewed-registry dependency.

**Acceptance remains unchanged from R1:** malformed provider values yield normalized configuration errors; extraction spans/sizes are within actual response bytes; provider/provenance and verifier-task contradictions are rejected; unsupported response schemas are rejected; positive cases continue to pass. M2 completion still requires its AC1–AC12 end-to-end evidence, not this data-contract slice alone. The user authorized publication; this review identifies the source as a draft rather than an approved milestone. Use no force-push or tag mutation; exact remote verification belongs in the final handoff.
