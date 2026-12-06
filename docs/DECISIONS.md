# Decisions and Open Questions

Baseline date: November 8, 2026. This record separates supplied requirements and adopted architectural boundaries from proposed implementation choices. “Confirmed” does not imply faculty approval. No implementation or experiment has been completed.

> **Current status (updated November 8, 2026, M1 closeout).** The sentence above describes the planning baseline.
>
> - M1, the offline Icarus verification harness, is **technically approved** by Codex in [reviews/M1_REVIEW_R3.md](reviews/M1_REVIEW_R3.md) (APPROVED WITH NON-BLOCKING ISSUES) for team-authored RTL in the restricted subset on macOS / Python 3.14.6 / Icarus 13.0. Two minor follow-ups are in the ROADMAP follow-up backlog.
> - Technical approval is **not** team adoption. The M1 implementation choices in section 6 remain **proposed** until the team records a decision; see the summary at the start of section 6.
> - No LLM generation, benchmark run, or experiment has been performed. M2 has not started.

> **Historical publication update (November 11, 2026; staffing superseded by the subsequent update below):** the team now reports **three students**, academic year **2026–2027**, and explicitly authorizes publishing the preserved M1 implementation to `https://github.com/YCW701/llm-verilog-copilot` on `main`, followed by `m1-baseline` after verifying the branch push. Existing local commit `7b4fbbe` and the remote starter commit `097c7f1` are retained in the integrated history. This updates C01/C02's original staffing/publication constraints; it does not adopt the still-proposed M1-D1–D6 choices or authorize M2 implementation. Historical reviews and the earlier four-role M2 planning document remain unchanged; current proposed staffing is in TEAM_ROLES.

> **Current staffing and planning update (November 11, 2026):** the team subsequently corrected its size to **four undergraduate ECE students**. This supersedes the three-student staffing assumption above, not the historical publication record. C01 reflects the current team; the four roles remain proposals without named assignments. The team supplied the four academic checkpoints and recurring results-table instruction from Professor Hang Liu's presentation; their wording and M0–M7 mapping are in ROADMAP. The current task authorizes documentation-only changes, a normal commit/push to `main`, preservation of `m1-baseline`, and no M2 implementation. M1-D1–D6 remain proposed.

> **Current adoption/scope update (November 15, 2026):** the user accepted **M1-D1–D6** for the controlled M1 scope (section 6), and made the **M7 FPGA board demonstration required** (C17). Earlier dated pending/optional statements above record their original snapshots and are superseded for current planning. M2-P1–P5 remain proposed; M2-A is an implementation handoff awaiting independent review. No faculty approval, hardware access or new execution permission is inferred.

For a consequential change, append/update an entry with ID, date, status, owner, context, alternatives, decision, rationale, consequences, and evidence. Preserve superseded decisions with a link to their replacement; do not silently rewrite history. Promote a proposal only after an explicit team decision or an authorized implementation choice with its rationale recorded.

## 1. Confirmed requirements and working boundaries

| ID | Decision / requirement | Basis and consequence |
| --- | --- | --- |
| C01 | Project is “An LLM Copilot for Verilog Design,” Rutgers ECE Group 62, **four undergraduate students**, academic year **2026–2027**; advisor Professor Hang Liu. | The subsequent November 11, 2026 user correction supersedes the three-student publication assumption recorded above. Named role assignments remain unconfirmed. Historical reports and completed milestone records retain their original wording. |
| C02 | Use the existing local `Capstone` root; preserve files; no nested project. Publish only under explicit task authorization. | The November 11, 2026 request authorizes publication to `YCW701/llm-verilog-copilot`, main and m1-baseline. Earlier tasks prohibited publication; explicit task authorization supersedes that restriction within scope. The subsequent documentation task authorizes only a documentation commit/push to main; preserve the existing `m1-baseline` tag and history. |
| C03 | Natural language → RTL → compile/simulate → diagnostics → bounded LLM repair. | Required scope. A compile-only demonstration is insufficient. |
| C04 | Modular Python, interchangeable runtime LLM providers; Icarus or Verilator simulation. | Required scope. Do not assume keys, GPUs, or paid services. |
| C05 | Evaluate on VerilogEval or RTLLM; compare one-shot and repair; report pass@1/pass@k and synthesis area/timing. | Required scope. One selected benchmark is enough. The original optional FPGA scope is superseded by the user's required board demonstration in C17; benchmark and synthesis requirements remain. |
| C06 | Historical initial allocation: Codex plans/reviews/tests; Claude Code implements. Either could change role when explicitly assigned. | Superseded for shared contributor workflow by C14 on November 15, 2026. Retained as M0/M1 history; one-editor and small-milestone rules still apply. |
| C07 | Trusted benchmark testbenches/checkers cannot be changed to force passes; tests must be executed before claiming they passed. | Supplied integrity rules; applies to both agents. |
| C08 | The original M0 task created planning/instruction documents only. | Historical scope: no full RTL agent, dependencies, benchmark download, or live model call was authorized in M0. Later work follows its explicit milestone/task assignment. |
| C09 | Controller, providers, tools, benchmark adapters, evaluation, synthesis, and artifact storage have distinct contracts. | Architect's baseline adopted in this documentation task, derived from modularity/provider interchangeability. Keeps SDK/tool details out of core policy. Concrete paths/signatures remain adjustable. |
| C10 | Repair lineage is separate from independent sampling; report repair success separately from ordinary pass@k. | Architect's evaluation baseline; dependent attempts cannot be counted as independent generations. See PROJECT_SPEC section 4. |
| C11 | Use explicit verdicts, separate infrastructure/model failures, and preserve raw evidence with provenance. | Architect's correctness/reproducibility baseline. Prevents false passes and misleading aggregate results. |
| C12 | Offline mock/replay operation is required for development; secrets are excluded from tool environments and artifacts. | Architect's baseline enabling progress without assumed credentials or hardware. |
| C13 | Use the four supplied faculty checkpoints as the high-level academic timeline, retaining the internal M0–M7 definitions and the biweekly shared results-table instruction. | Team-supplied wording from *Four LLM Capstone Projects*, Slide 7; exact wording/mapping in [ROADMAP](ROADMAP.md#academic-checkpoints-and-milestone-mapping). No exact calendar dates, checkpoint completion, or advisor approval is inferred. M1/mock-only work does not satisfy the model-based baseline. |
| C14 | Shared contribution instructions describe the project and tasks without assigning jobs to specific AI products. Personal root `AGENTS.md` and `CLAUDE.md` stay local/untracked; `CONTRIBUTING.md` is the shared entry point. | User request, November 15, 2026: keep personal instructions out of the repository so teammates can use their own AI. Supersedes C06 for future work. Historical reports, M1 code, milestone gates and baseline tag are preserved; no M2 implementation is authorized. |
| C15 | Team semester target: finish M3 in the December 7, 2026 week, with weekly goals/reports covering the weeks beginning November 16, November 23, November 30 and December 7. | User instruction, November 15, 2026; four-week window supplied by the user. Detailed schedules and weekly reports are now maintained outside this repository in the team's Google Docs under C18; exact demo day, named owners and capacity remain unconfirmed. This is not advisor approval, a new faculty checkpoint, completed M2/M3 evidence, adoption of technical proposals or authorization to implement. Weekly reporting supplements the existing biweekly table requirement. |
| C16 | Use Anthropic Claude **Messages API** as the planned first live provider for natural-language-to-Verilog generation. The Python application requests RTL text through a provider adapter. | User explicitly selected this integration on November 15, 2026. Keep the provider contract interchangeable and offline mock/replay available. C19 selects the planned model and effort. Access, budget and live request policy remain open under Q02. Executing model-generated RTL requires Q05. |
| C17 | **M7 — Required FPGA board demonstration** replaces the earlier “Optional FPGA or extensions” scope. Demonstrate at least one passing copilot-produced RTL candidate on a physical FPGA with reproducible build/programming instructions and observed I/O evidence. | User scope change, November 15, 2026. This is a current project requirement, not newly attributed faculty wording. Board/tool access, I/O and demonstration event/date remain Q11. Preserve M0–M6, the four official checkpoints, M3 semester target, host-execution gate and benchmark/synthesis requirements. Earlier optional-scope statements in dated records remain historical. |
| C18 | Keep semester plans, weekly-goal/report templates and advisor reports outside the repository; the user will maintain them in Google Docs. Retain technical specifications, M0–M7 milestone contracts, decisions and code-review evidence in Git. | User instruction, November 16, 2026. Remove the local semester/report artifacts and active links, preserve historical review/handoff records, and publish the remaining project changes without rewriting history or moving `m1-baseline`. No Google Doc was created or shared by this task. |
| C19 | Target **Claude Opus 5.5** at **`high` effort** for the first live Claude Messages API profile. Use `model: "claude-opus-5-5"` and `output_config: {"effort": "high"}` explicitly. | User preference, November 22, 2026. Role 2 owns the profile. Record the effective model and effort with run evidence and hold both constant in matched one-shot versus repair comparisons. API access, quota, request limits and spend require Q02. See [model guidance](https://platform.claude.com/docs/en/models/opus-5-5/migration-guide) and [effort configuration](https://platform.claude.com/docs/en/build-with-claude/effort). |
| C20 | **Fall M3 includes a physical FPGA demonstration** alongside bounded RTL repair. Preserve M7 as the final hardware demonstration milestone. | User clarification on November 22, 2026, recorded November 23: “m3 fall our professor want us to use fpga board to demonstrate.” This is the user's report of Professor Hang Liu's requirement. It brings board integration into M3 and supersedes current guidance that placed all FPGA work after M3. Official presentation checkpoint quotations stay unchanged. Board/tool access and the exact event remain Q11. Manual build and programming are permitted by the proposed demonstration workflow; fully autonomous board deployment has not been required. |
| C21 | Prioritize a working online software demo before FPGA implementation; Codex prepares the implementation plan for Claude Code. | User instruction, November 23, 2026. [M3_LIVE_DEMO_PLAN](milestones/M3_LIVE_DEMO_PLAN.md) recommends real Messages API generation/repair, independently qualified isolation and a thin local webpage. This confirms work order and planning scope only: UI technology, live limits, spending and isolation remain proposals; C20's physical FPGA requirement, Q02/Q05 and full-M3 hardware gate remain in force. No paid request or runtime installation is performed by the planning task. |

## 2. Proposals awaiting implementation choice or team review

| ID | Proposal | Rationale / alternative / gate |
| --- | --- | --- |
| P01 | Start with a synchronous CLI and standard-library runtime modules. | Smallest useful interface; GUI/web service can be reconsidered after core evaluation. Choose packaging/test tools during M1. |
| P02 | First simulator adapter: Icarus (`iverilog` + `vvp`). | Already installed; alternative is Verilator with a compatible execution harness. Pin versions only after benchmark qualification. |
| P03 | Begin with VerilogEval's specification-to-RTL task and a fixed development subset. | Matches natural-language scope. Alternative: RTLLM after a portability spike. No benchmark version or subset is selected yet. |
| P04 | Use the proposed `src/verilog_copilot/` layout and JSON artifacts/CSV summaries. | Keeps boundaries visible with minimal infrastructure; final package/tool settings are chosen in M1. No database proposed. |
| P05 | Prefer synthesizable Verilog-2005 RTL, with explicitly declared benchmark-required SystemVerilog features. | Reduce language complexity without changing benchmark semantics. Final supported feature subset depends on tool/task qualification. |
| P06 | Yosys mapping plus OpenSTA timing using an accessible Liberty library and explicit SDC constraints. | Open-source candidate flow; library/corner, tool versions, units, and constraints must be proven in an early spike. Alternative flow needs equivalent reproducible evidence. |
| P07 | First passing candidate per trajectory for area/timing; paired one-shot/repair initial candidates; independent resampling control. | Limits selection bias and separates feedback benefit from extra budget. Final protocol is frozen before campaigns. |
| P08 | M1 is an offline simulator harness with known-good/bad/hanging fixtures. | Establish trustworthy verification before LLM integration. Assignment and acceptance contract are in ROADMAP. |
| P09 | Four engineering ownership areas: AI Agent & Backend Engineering; LLM Generation & Automated Repair; RTL Simulation & Verification; Benchmarking, Evaluation & Synthesis. | User-requested role proposal, detailed in TEAM_ROLES and reflected in M2 tasks. Names, availability and assignments are pending (Q01); no additional implementation is authorized. |
| P10 | For fall M3, automate RTL generation/verification/repair, then let a team member initiate a reproducible FPGA build and programming workflow. Consider Basys 3 if the team can obtain it and a compatible build host. | Recommendation from the project conversation. Check laboratory boards and existing tools before purchasing. Board selection, tool versions, build host and automation level remain open under Q11. Preserve the verified core hash through the board wrapper and bitstream build. |

## 3. Unresolved questions and when to resolve them

Owners refer to proposed engineering roles; named students are not assigned yet.

| ID | Question | Owner / decision gate |
| --- | --- | --- |
| Q01 | Which student takes each of the four proposed roles, what is actual availability, and how will work fit the four supplied academic checkpoints? | Team / before scheduling implementation. Estimates are not deadlines. |
| Q02 | For the first live profile (C16/C19), confirm account access, quota, data policy, request limits and supported sampling controls; the initial spending policy is adopted in LD-D4. | **Partially resolved, November 23, 2026:** user approved US$25 aggregate initial development, US$5/session and US$1/trajectory reservation. Model/effort are selected. Account/quota and data-policy readiness remain to be established before assigned paid calls; budget enforcement is not yet implemented. Role 2 + team own readiness. Development-tool subscriptions and Messages API access are managed separately. **Evidence note, December 4, 2026 (Claude Code; [M3L6_LIVE_RUN_HANDOFF_R1](reviews/M3L6_LIVE_RUN_HANDOFF_R1.md)):** data check done (the request carries only the public task and prompt); account readiness **not met**: the credential configured for the authorized trajectory was rejected by the API (HTTP 401 `authentication_error` at the free token-count step, December 3 and 4); no inference, US$0 spent, all reservations settled at 0. Quota/credits remain unverified. **Evidence note, December 4, 2026, later (Claude Code; [M3L6_LIVE_RUN_HANDOFF_R2](reviews/M3L6_LIVE_RUN_HANDOFF_R2.md)):** after the user replaced the key, one authorized trajectory authenticated and completed: token count and one `claude-opus-5-5` inference succeeded (379/78 tokens, estimated 3076 µUSD settled); account access is therefore demonstrated for this key. No balance/quota figure was read. |
| Q03 | Which benchmark, revision, task format, supported subset, and license/use constraints apply? | Role 4 leads, Role 3 reviews simulator/checker compatibility / before M4; record provenance before import. |
| Q04 | Which Python/simulator versions and local or isolated environment support the chosen benchmark? Does the installed Icarus v13 pass qualification, or should benchmark runs use v12? | Roles 1/3 / compatibility spike before M4. Do not downgrade globally without an explicit implementation decision. |
| Q05 | What isolation mechanism can restrict generated-code execution on team machines without assuming Docker? | **Resolved for the initial single-Mac Icarus demo, November 30, 2026:** user adopted the independently qualified daemon-bound Docker Desktop profile in LD-D5. Other hosts, synthesis and FPGA tool execution remain outside this qualification. Roles 1/3 implement separately reviewed registry enablement before model-generated RTL executes; the code gate remains closed until then. M1 stays on its existing trusted-fixture path. |
| Q06 | Which failure categories, repair budgets and stopping rules apply? | **Resolved for initial offline M3** through the user's instruction to apply the recommendations. [Section 8](#8-offline-m3-repair-defaults) defines the adopted defaults. Roles 1/2/3 own implementation. Live request/token ceilings stay under Q02. Record effective limits in each run manifest. |
| Q07 | What `n`/`k`, task split, repeats, sampling settings, outage policy, and cost-matched comparison fit resources? | Role 4 + team / freeze before M6. No arbitrary numerical pass target is assumed. |
| Q08 | Which feedback is exposed, and are independent held-out checkers available? | Roles 2/3/4 / before M3 benchmark repair. Label feedback-assisted results even if held-out checks are unavailable. |
| Q09 | Which library/corner, synthesis/STA versions, clock/I/O constraints, units, and timing-coverage rules are usable? | Role 4 / feasibility spike during M2; resolve before M5. Generic counts do not close the area/timing requirement. |
| Q10 | Beyond the supplied four checkpoints, what numerical goals or detailed demo/report expectations does the team/advisor specify, and where will the biweekly shared results table be maintained? | Team / early scope discussion; record actual instructions only. |
| Q11 | For the required fall M3 and final M7 FPGA demonstrations, which board/part, toolchain/license, build/programming host, passing candidate, I/O/clock/reset/pin constraints, hardware owner and event/date are available? | Roles 3/4 + team / resolve board access and a working programming path during M3. Begin a board smoke test alongside repair development. Hardware access remains unconfirmed. Basys 3 is a recommendation, with no board selection or purchase recorded. |

## 4. Observed local environment

Read-only inspection on November 8, 2026 found Python **3.14.6**, Icarus Verilog **13.0 stable**, and `vvp` on PATH. `verilator`, `yosys`, and `sta` were not found on PATH; this does not prove they are absent elsewhere. No compiler/simulation test or model call was executed during planning. No credentials were inspected.

The [VerilogEval README](https://github.com/NVlabs/verilog-eval/blob/main/README.md) describes Python 3.11.0/Icarus v12 and cautions against its v13 development setup. Our installed v13 identifies as stable, but compatibility is **unverified**. This observation is not a toolchain decision. [RTLLM](https://github.com/hkust-zhiyao/RTLLM/blob/main/README.md) includes VCS-oriented execution instructions, so open-source simulator portability is also unverified. These source notes were checked November 8, 2026; pin exact revisions during benchmark selection.

## 5. Decision-entry template

```text
ID and title:
Date:
Status: proposed | confirmed | superseded
Owner and decision authority:
Context / requirement IDs:
Options considered:
Decision and rationale:
Consequences / affected contracts and files:
Validation or evidence (executed vs planned):
Replaces / follow-up questions:
```

## 6. M1 implementation choices (confirmed November 15, 2026)

These entries record the implemented M1 choices and their review history. On **November 15, 2026**, the user explicitly accepted the recommendation to adopt **all six decisions for the documented M1 trusted-fixture scope**, then requested that the records be updated. Decision authority/evidence: the user's instructions in this project conversation; recorded by Codex. This is an adopted project choice, not a claim that all students voted or that the faculty advisor approved it.

The six decisions include their recorded M1 amendments. Scope limitations remain: the RTL screen is conservative, the nonce is not authenticated oracle separation, the origin declaration is not proof of authorship, benchmark compatibility is unqualified, and model-generated RTL stays blocked until Q05 is adopted and validated. Accepting M1 does not approve M2-P1–P5 or independently verify Claude's new M2-A contract implementation.

### Adoption summary (November 15, 2026)

The reviewer column preserves the recommendations and evidence available at M1 closeout, from [R1](reviews/M1_REVIEW.md) section 8 and [R3](reviews/M1_REVIEW_R3.md) sections 4 and 7. The last column records the user's subsequent acceptance. [R4](reviews/M1_REVIEW_R4.md) separately records later publication verification. Historical reports and implementation handoffs remain unchanged; this adoption adds no new test result.

| Entry | Adopted choice | Reviewer ruling at M1 closeout (historical) | Adoption decision |
| --- | --- | --- | --- |
| M1-D1 | setuptools src layout; pytest only dev dependency; stdlib-only runtime; project-local `.venv`; `runs/` and local agent/OS files not version-controlled | Accept (R1 §8) | **Accepted — 2026-11-15, user instruction** |
| M1-D2 | `pass`/`fail`/`unknown` with categories; a policy rejection is `fail` but a different category from `test_mismatch`; exit codes 0/1/2/3 and 128+signal; no verdict on cancellation | Accept (R1 §8); signal classification verified fixed (R3 §4, C2) | **Accepted — 2026-11-15, user instruction** |
| M1-D3 | Trusted checkers in `tests/fixtures/`, sha256-pinned; checkout or editable install required; nonce plusarg and single result-line protocol; `*.v -text` Git line-ending policy | Fixtures: accept for M1 (R1 §8); nonce protocol: modify, addressed by M1-D4. R3 §8 asks for a line-ending policy that preserves pinned `.v` bytes; the `.gitattributes` file was added at closeout, after R3, and has not been reviewed | **Accepted — 2026-11-15, user instruction** |
| M1-D4 | Restricted RTL subset and its intentional false positives: `$` inside identifiers, identifiers ending in `force`/`release`/`defparam`, generate-scope references, `` `default_nettype ``, multi-line strings. Must be requalified against the chosen benchmark before M4 | Acceptable conservative M1 restriction; the team must adopt the tradeoff (R3 §7) | **Accepted — 2026-11-15, user instruction** |
| M1-D5 | Required `origin` argument; model-generated RTL blocked until an isolation policy (Q05) is adopted and validated; M2 mocks limited to reviewed team fixtures | Fixed for the declared-origin contract (R3 §4, I2) | **Accepted — 2026-11-15, user instruction** |
| M1-D6 | Schema "3" with `version_probe`; an unrecognized or non-zero version probe is recorded but not blocking (a portability policy, not version qualification); documented ARCHITECTURE §3 deviations | Deviations: modify slightly (R1 §8). Schema 3 and probe policy: accept; campaigns still need pinned, known tools (R3 §7) | **Accepted — 2026-11-15, user instruction** |

Adoption clarifications: `candidate_policy_violation` is an admission failure, not a functional mismatch. Interrupted runs may leave partial artifacts and must not be reported as completed verification. The selected line-ending policy is the existing `*.v -text`; schema **3** and the explicit `verify(..., origin=...)` interface are retained. Cleanly captured unrecognized/nonzero version probes remain a portability policy, not toolchain qualification. The stdlib-only runtime choice describes M1; future provider-specific dependencies require a separate bounded adapter assignment.

Related open questions that gate upcoming work (section 3): Q01 (role assignment), Q02 (provider access before live M2 calls), Q05 (isolation before any model-generated RTL executes), Q06 (repair/retry limits and which `unknown` categories are repairable), and Q04 (benchmark toolchain, kept separate from the tested M1 environment).

```text
ID and title: M1-D1 Packaging and test tooling
Date: 2026-11-08
Status: confirmed (2026-11-15; user accepted the scoped reviewer recommendation)
Adoption authority: user instruction in the project conversation; recorded by Codex
Historical status: proposed (implemented; review section 8 recommends "accept")
Owner and decision authority: Role 1 / team
Context / requirement IDs: P01, R8
Options considered: setuptools + pytest + project-local .venv; Poetry/uv/tox (more infrastructure)
Decision and rationale: setuptools (src layout); pytest as the only dev dependency; runtime uses
  the standard library only. Smallest conventional setup.
Consequences / affected contracts and files: pyproject.toml, README.md; `pip install -e '.[dev]'`
  needs network access once.
Validation or evidence (executed vs planned): executed on macOS, Python 3.14.6, pytest 9.2.0.
  Other Python versions/platforms not exercised.
Replaces / follow-up questions: Q04 (toolchain pinning) remains open.
Amendment (2026-11-08, M1 closeout; still proposed): `.gitignore` keeps generated `runs/`, `.venv/`,
  caches, egg-info, `.DS_Store` and `.claude/settings.local.json` out of version control. Run
  evidence is therefore local only; review reports record the material evidence.
```

```text
ID and title: M1-D2 Verdict policy, failure categories and CLI exit codes
Date: 2026-11-08
Status: confirmed (2026-11-15; user accepted the scoped reviewer recommendation)
Adoption authority: user instruction in the project conversation; recorded by Codex
Historical status: proposed (review: "accept"; signal mapping corrected per M1-C2)
Owner and decision authority: Roles 1/3 / team
Context / requirement IDs: R3, C11, PROJECT_SPEC section 4
Decision and rationale: verdict `fail` only for definite design defects:
  - candidate_policy_violation
  - compile_error (non-zero compiler exit)
  - test_mismatch (trusted checker reported errors)
  Everything else that is not a pass is `unknown`:
  - compile/simulation timeout
  - checker_inconclusive
  - simulation_error
  - missing_tool
  - infrastructure_error, including tools killed by a signal and log-capture failures
  - execution_policy_blocked
  CLI exit codes: 0 pass, 1 fail, 2 usage, 3 unknown, 128+signal when interrupted
  (130 SIGINT, 143 SIGTERM, 129 SIGHUP; no verdict written, child process groups killed).
Consequences: M3 repair routing must use failure_category, not only verdict.
  For example, simulation_timeout and missing_tool must not be treated alike.
Validation: unit + integration tests in tests/; review probes rerun after the correction.
Follow-up: the team decides which `unknown` categories are repairable (Q06).
```

```text
ID and title: M1-D3 Trusted fixtures and checker protocol
Date: 2026-11-08
Status: confirmed (2026-11-15; user accepted the scoped reviewer recommendation)
Adoption authority: user instruction in the project conversation; recorded by Codex
Historical status: proposed (review: fixtures "accept for M1"; nonce protocol "modify" -> see M1-D4)
Owner and decision authority: Role 3 / team
Decision and rationale:
  - Trusted checkers live in tests/fixtures/ and are pinned by sha256 in
    src/verilog_copilot/benchmarks/local_fixtures.py.
  - The pinned hash is verified before and after every run.
  - The checker echoes a per-run nonce passed as a plusarg.
  - Pass requires exactly one well-formed result line with the expected check count and zero errors.
Consequences: needs a source checkout or editable install. A future git repo should mark *.v as
  `-text` (or eol=lf), or the pinned hash breaks on CRLF checkouts.
Validation: tests/unit/test_checker_rule.py; tests/unit/test_storage.py (hash pin).
Amendment (2026-11-08, M1 closeout; still proposed): `.gitattributes` now contains `*.v -text`.
  Executed check in a scratch copy: with `core.autocrlf=true` and no attribute, a clone changed the
  checker's sha256 to ff1885017e63…, breaking the pin. With the attribute, the clone kept 0436fdfb2619…
  while README.md was converted to CRLF, and the full suite passed in that clone (287 passed).
```

```text
ID and title: M1-D4 RTL admission screen (checker-interference restrictions)
Date: 2026-11-08
Status: confirmed (2026-11-15; user accepted the scoped reviewer recommendation)
Adoption authority: user instruction in the project conversation; recorded by Codex
Historical status: proposed (implemented in response to review finding M1-C1)
Owner and decision authority: Roles 2/3 / team
Context / requirement IDs: M1-C1, PROJECT_SPEC section 3 (testbench-only constructs are not valid
  designs), section 4 (oracle integrity)
Options considered:
  (a) nonce only: defeated by the review's nonce-aware probe;
  (b) allowlist of candidate hashes: blocks legitimate team RTL;
  (c) lexical screen of the compiled copy (chosen);
  (d) separate-process checker: not possible with a shared simulator.
Decision and rationale: before compilation, reject the following in the private candidate copy:
  - system tasks/functions except $signed, $unsigned, $clog2;
  - hierarchical references;
  - escaped identifiers;
  - force, release, defparam;
  - every compiler directive except `timescale.
  A violation is fail / candidate_policy_violation, and the candidate is not compiled.
Consequences: fake_pass.v, early_finish.v and hang.v are now rejected on the supported path.
  Their former checker-layer classifications are still tested on the inner layer, with the screen
  skipped through a private, test-only entry point. The screen is NOT a sandbox and is not
  proven complete.
Validation or evidence: new evidence beyond the review. A candidate with no system tasks forged
  "checks=256 errors=0" under Icarus 13.0 via `always @(tb_adder4.checks) tb_adder4.errors = 0;`
  (fixture hierarchical_tamper.v). Both that and the review's nonce probe are now rejected
  (tests/integration/test_icarus_verify.py, tests/unit/test_rtl_policy.py).
Follow-up: re-evaluate the screen against the chosen benchmark's legal RTL subset before M4.
Amendment (2026-11-08, M1 R2 correction; still proposed): review M1_REVIEW_R2 found that a lone CR
  ends a // comment in Icarus 13.0 but not in the screen (false pass). The correction also found
  two more bypasses, each verified to forge a pass through public verify() on the R2-era screen:
  - backslash + CRLF inside a string (Icarus continues the string; the screen ended it at LF);
  - a number directly before a construct (`#0$display`, `#256tb_adder4.errors = 0`).
  Rules added:
  - a // comment ends at LF or CR, matching Icarus; VT, FF, NEL and U+2028/2029 do not end it;
  - a string literal must close on its own line. Raw CR/LF or backslash + CR/LF inside a
    string is rejected, not emulated;
  - '$' is allowed only to begin $signed/$unsigned/$clog2, and never directly after an
    identifier character or digit. This deliberately rejects '$' inside identifiers (legal
    Verilog that R2 had seen admitted);
  - force/release/defparam match without an identifier-boundary exemption. This also rejects
    identifiers that end in those words, e.g. `enforce`;
  - a dotted name preceded by a digit is a hierarchical reference.
  Scope wording (M1-R2-N1): these rules define a restricted supported subset for M1. Several
  rejected constructs are legal, synthesizable Verilog (local generate-scope references,
  `default_nettype`, '$' in identifiers); a policy rejection is not a functional mismatch.
  Evidence: docs/reviews/M1_HANDOFF_R2.md.
```

```text
ID and title: M1-D5 Execution gate for model-generated RTL
Date: 2026-11-08
Status: confirmed (2026-11-15; user accepted the scoped reviewer recommendation)
Adoption authority: user instruction in the project conversation; recorded by Codex
Historical status: proposed (implements review recommendation M1-I2 and the team's instruction to keep
  generated-RTL execution blocked)
Owner and decision authority: Roles 1/3 / team
Decision and rationale:
  - verify() takes a required keyword `origin` (no default).
  - CandidateOrigin.MODEL_GENERATED returns unknown / execution_policy_blocked before anything is
    copied or run.
  - The gate applies before the FIRST execution of model-generated RTL, regardless of milestone name.
  - M2 mock responses may only be reviewed team fixtures.
Consequences: an API tripwire, not proof of authorship; a caller can still declare
  TEAM_AUTHORED. Lifting the gate requires an adopted and validated isolation policy (Q05).
  Host isolation and same-simulator interference (M1-D4) are separate concerns.
Validation: tests/unit/test_simulation_policy.py.
```

```text
ID and title: M1-D6 Result schema version 2 (now 3) and documented contract deviations
Date: 2026-11-08
Status: confirmed (2026-11-15; user accepted the scoped reviewer recommendation)
Adoption authority: user instruction in the project conversation; recorded by Codex
Historical status: proposed (review: "modify slightly")
Decision and rationale:
  Schema "2" adds:
  - ProcessResult.capture_errors
  - VerificationResult.candidate_origin, rtl_screen, policy_violations
  - categories candidate_policy_violation and execution_policy_blocked
  Deviations from ARCHITECTURE section 3, all accepted for M1 by the review:
  - verify() takes explicit (candidate, bundle, limits, run_dir, tools, *, origin)
  - tool version lives on StageResult
  - candidates are identified by path + sha256 (no Candidate/lineage IDs yet)
  - flat per-run artifact layout
Consequences: lineage IDs are needed when generation is integrated (M2).
Amendment (2026-11-08, M1 R2 correction; still proposed): schema "3" adds
  StageResult.version_probe (the `-V` probe's ProcessResult). A version probe with a spawn,
  capture, timeout, signal, or log-read failure stops the run before compilation as
  unknown / infrastructure_error (review M1-I1). A cleanly recorded probe with no recognizable
  version line, or a non-zero probe exit, is recorded but does not block the run.
```

## 7. M2-A generation contract choices (adopted November 16, 2026)

Originally proposed November 15, 2026 in the M2-A implementation slice, following [M2_PLAN §13](milestones/M2_PLAN.md#13-unresolved-decisions-and-gates). **Adoption authority:** the user's November 16 instruction, “do it as ypur recommandation and review what cc done,” accepts the five preceding reviewer recommendations, including ANSI-only initial interfaces. Recorded by Codex; this does not claim a vote by all students or faculty approval. The IDs M2-P1–P5 are retained for traceability.

Independent correction review [M2A_CONTRACTS_REVIEW_R4](reviews/M2A_CONTRACTS_REVIEW_R4.md) is **APPROVED WITH NON-BLOCKING ISSUES** for the M2-A records/configuration slice. Original I1–I4/N1 and nested replay issue M2A-R3-I1 are verified fixed. The adopted generation schema "1" and M1 schema "3" boundaries are ready for dependent slices; a later incompatible change requires a recorded decision and versioning review. This is not approval of a complete M2 runtime pipeline.

| ID | Adopted decision | Contract / consequence |
| --- | --- | --- |
| M2-P1 | **Mock plus replay** satisfy the offline two-adapter M2 gate once both are implemented and pass shared contract tests. | `config.ALLOWED_PROVIDERS` permits `mock` and `replay`. Defining a `live` record kind does not authorize live configuration. C16 retains Anthropic Claude Messages API as the first later live adapter, under a separate assignment after Q02. Both offline adapters passed the shared contract tests in [M2 acceptance](reviews/M2_REVIEW_R1.md). |
| M2-P2 | Only an independently recognized, closed-registry reviewed mock case, or replay preserving that original source, may qualify as team-authored. Require exact extracted-byte fixture evidence. Direct/replayed live output always remains model-generated. | Validate provider kind, provenance and record links together. JSON fields, adapter names and hashes alone do not grant execution. The controller must re-derive origin from the trusted registry. Accept the correction's bounded initial restriction: **single-hop replay only**, naming an original mock or live response; replay-of-replay is unsupported. The registry format and role-level custodian are recorded in the dated registry note below; a named student remains pending. The controller origin-resolution path is still future work. |
| M2-P3 | Accept raw RTL or exactly one Verilog/untagged fenced block, preserving its exact bytes. Start with **one unparameterized ANSI-style module**, explicit constant packed ranges or scalar ports, and the public `adder4` profile. | ANSI means ports declared in the module header. Non-ANSI declarations, parameterized/multiple/helper modules and broader unsupported legal forms return `unsupported_interface`, not functional mismatch. No repair/rewriting during extraction. Retain the pinned extraction/interface statuses and category maps in `models.py`. Broader support needs a separate recorded scope change. The reviewed checker supports decimal endpoints of up to nine digits and reports larger representations and escaped module names as unsupported. [M2-C review R2](reviews/M2C_EXTRACTION_REVIEW_R2.md). |
| M2-P4 | Generation schema **"1"**, embedding M1 schema **"3"** unchanged; stable attempt IDs and version-1 canonical request fingerprint. Use the existing pinned outcome tables. | `fail`: extraction error, definite interface mismatch and M1 admission policy rejection; verification preserves M1 outcome. `unknown`: provider error, truncation, oversize response/candidate, unsupported interface, blocked provenance and generation-only. **Oversize remains unknown.** M2-E exit codes: 0 verified functional pass, 1 definite failure, 2 usage error, 3 unknown/generation-only. The CLI is not yet implemented. |
| M2-P5 | Task and prompt at most **64 KiB each**; response and candidate at most **1 MiB each**; **20 diagnostics plus one marker**. **One sample, one provider call, zero retries, zero repairs.** | `config.DEFAULT_LIMITS`, `FIXED_RUN_POLICY`, `SUPPORTED_SETTINGS`: no supported sampling settings initially; reject unsupported settings. Size caps may be lowered, not raised without a recorded change. Reuse M1 simulation limits. Live request deadlines/settings/usage remain separate future work; no fake token/cost evidence. |

Current M2-B technical review: [R2](reviews/M2B_MOCK_REVIEW_R2.md), November 16, 2026 — **APPROVED WITH NON-BLOCKING ISSUES**. M2B-R1-I1 is independently verified fixed through normalized I/O errors, cancellation and valid/tampered controls. Adopted choices remain unchanged; this slice approval does not complete M2 or lift Q05.

The November 22 M2-C re-review is **APPROVED WITH NON-BLOCKING ISSUES**. I1–I3 and the pre-existing surrogate-text validator issue F1 are verified fixed. Q05 still governs execution of model-generated RTL. [M2-C review R2](reviews/M2C_EXTRACTION_REVIEW_R2.md).

Dependencies and boundaries:

- M1-D1–D6 were adopted November 15. M2-P1–P5 are now adopted at the user's direction; this supersedes earlier dated pending-state snapshots, not historical reports or handoffs.
- Q01 named student assignments/custodian, Q02 exact live model/access/budget/data policy, and Q05 execution isolation are still open. The subsequent dated registry note resolves format and role-level custodianship. Q05 is mandatory before the first model-generated RTL execution.
- M2A-R4-N1 draft-status labels are corrected in the M2-B implementation and verified in its review; adopted decisions and contract behavior remain unchanged.
- FU-M1-2 (`Verdict` docstring) is independently verified fixed. FU-M1-1 (same-basename version-probe log collision) remains a minor deferred follow-up before using such wrappers.

**Registry note (November 16, 2026, recorded by Claude Code during M2-B).** This resolves the M2-P2 registry details listed as open above, by the user's direct answer to a recommendation question in the project conversation. It is not a vote of all four students, and the named custodian remains open under Q01.

- **Serialization:** a reviewed, hash-pinned Python module, `src/verilog_copilot/benchmarks/generation_registry.py` (registry ID `adder4-generation-v1`). It follows the M1 `local_fixtures.py` pattern. Each case pins:
  - its response file under `tests/fixtures/generation/` by size and SHA-256;
  - the exact SHA-256 of the candidate bytes, for each case that has one.

  `.gitattributes` keeps these response files byte-exact.
- **Change review:** add or change an entry only under an exact-file ROADMAP claim, with an implementation handoff and independent review. Never change an entry to make a run pass.
- **Custodian:** Role 3 (RTL Simulation & Verification) at role level. The named student is pending Q01.
- **Trust boundary:** `reviewed_evidence(case_id, candidate_bytes)` recognizes only exact pinned bytes and accepts no external hash. The controller (M2-E) must still derive origin from that evidence, never from a stored `origin` field.

Evidence: [reviews/M2B_MOCK_HANDOFF_R1.md](reviews/M2B_MOCK_HANDOFF_R1.md). The M2A-R4-N1 status labels in `models.py`, `config.py` and their tests were updated to the adopted wording, with docstrings and comments only.

**M2-E integration note (November 22, 2026).** Lexical admission precedes provenance. A candidate that passes admission but fails provenance can be recorded with a null origin and no reviewed-fixture evidence. The terminal stage must still agree with origin through `check_attempt_links`. The controller derives the execution decision from the pinned raw response and exact reviewed candidate bytes. Git metadata is collected with bounded read-only queries before creating run files. The writer uses the existing schema and artifact layout. The independent review accepted the validator clarification. [M2-E review](reviews/M2E_CONTROLLER_REVIEW_R1.md).

**M2-F integration note (November 22, 2026).** Replay accepts the original `response.json` in a completed one-shot layout and verifies the linked manifest, request and response hashes. Request content must match the original fingerprint. A replay failure before establishing source may record `source: null`. A valid replayed failure retains original metadata and uses the source JSON file hash because an error response has no raw text. A saved mock recording is user-editable evidence, so its candidate can complete generation-only with unresolved origin but cannot be executed. Live replay preserves `model_generated` and reaches the existing execution gate. The adapter and controller passed technical acceptance within this scope. [M2-F source review](reviews/M2F_REPLAY_REVIEW_R2.md) · [M2 acceptance review](reviews/M2_REVIEW_R1.md).

## 8. Offline M3 repair defaults

**Date:** November 22, 2026. **Status:** Adopted initial offline M3 defaults. The user's instruction, “do the recommandation i wan to use opus 5.5 effort high,” directed Codex to apply the preceding recommendations. This is user adoption for the initial fixture slice. Named student assignments and faculty approval are unconfirmed. The [pre-M3 correction review](reviews/M2_REVIEW_R2.md) verified the code fixes. The [M3 plan](milestones/M3_PLAN.md) starts with records and policy under a separate implementation claim. This status clarification supersedes the earlier pending Q06 wording in the immutable M2 handoff and closes M2-R2-N1's documentation ambiguity.

| Decision | Initial offline default |
| --- | --- |
| Repairable failures | Trigger repair only after a definite `compile_error` or `test_mismatch` from the trusted M1 verifier. Stop on a verified pass or any other result, including policy rejection, extraction/interface failure, timeout, missing tools, provider or storage errors, and inconclusive checker output. |
| Attempts and deadlines | Allow at most **two repairs** after the initial sample, **three provider calls total** and **zero transport retries**. Use a **180-second trajectory deadline**. Keep Icarus below **30 seconds per compile** and **10 seconds per simulation**, capped by remaining trajectory time. Offline fixtures have no token usage to report. |
| Repair input | Include the public specification, the previous candidate and up to **20 sanitized diagnostic entries** within **4 KiB of UTF-8 feedback**. Use normalized candidate line/column compiler diagnostics or aggregate checker counts. Exclude trusted checker and reference source, private vectors and expected outputs, absolute paths, nonce material and raw logs. |
| Evidence and stopping | Keep **1 MiB per captured tool stream** and a **32 MiB retained artifact budget per trajectory**, with room reserved for terminal metadata. Record the effective limits, parent candidate IDs and stop reason. Stop at the first repeated extracted candidate hash anywhere in the trajectory before compiling it again. Preserve partial evidence on cancellation and report a budget stop when a limit would prevent the next stage. |

The bounded policy makes the first repair demonstration reproducible. A broader set of repair triggers and larger budgets can be evaluated after there is evidence from the offline fixture path. Q08 remains open for benchmark-specific feedback, especially held-out verification. The current model-generated RTL execution gate remains closed pending Q05.

**Role-level ownership:** Role 2 leads repair prompts and policy. Role 1 owns controller integration, budgets and artifact lifecycle. Role 3 reviews failure classification and feedback redaction. Role 4 reviews lineage, reproducibility and evidence. Named students and a non-author M3 reviewer still need to be assigned under Q01.

## 9. M3-A repair record extension (proposed November 22, 2026)

**Status:** Proposed by Claude Code in the M3-A slice ([handoff](reviews/M3A_CONTRACTS_HANDOFF_R1.md)), pending Codex review. Section 8's offline values are adopted; the record shapes and policy choices below are not adopted until reviewed. Implementation: `src/verilog_copilot/repair_models.py`; tests: `tests/unit/test_repair_models.py`.

| ID | Proposal | Compatibility rationale |
| --- | --- | --- |
| M3-P1 | A separate record family tagged `repair_schema_version: "1"`: `RepairLimits`, `RepairConfig`, `SanitizedFeedback`, `RepairRequest`, `RepairCandidate`, `RepairAttempt`, `RepairResult`, `RepairStopReason`. | M2 generation schema "1" is unchanged. `models.check_request` and `models.check_candidate_consistency` still accept only attempt 0 with no parent, and a test pins that. M1 verification records stay schema "3" and are embedded unchanged. Historical M2 runs are validated with M2 validators only. |
| M3-P2 | Attempt 0 of a repair trajectory uses the M2 `GenerationRequest` and `Provider.generate`. Repairs use `RepairRequest` and a separate `RepairProvider.generate_repair` operation. Both return the M2 `GenerationResponse`, validated by `models.check_response` unchanged. | The existing provider protocol and adapters stay valid. The repair request's provider view is a pinned allowlist with no bundle, path, replay source, fixture sequence or raw log. |
| M3-P3 | Repairability is a table over every M1 and generation category, with only `compile_error` and `test_mismatch` repairable. It also requires a completed, trusted verification with consistent evidence: compile failed and simulation not run, or a checker summary with at least one error. | Applies the section 8 trigger rule by failure location, not verdict. Policy, extraction and interface failures are `fail` but are not repaired. |
| M3-P4 | Stop reasons: `passed`, `repair_budget_exhausted`, `deadline_exceeded`, `repeated_candidate`, `artifact_budget_exhausted`, `prompt_budget_exceeded`, `provider_failure`, `non_repairable_outcome`. Every provider-stage outcome (`provider_error`, `response_truncated`, `response_too_large`) maps to `provider_failure`; it consumes its invocation and is never repaired. Cancellation is not a completed-result stop reason: an interrupted run keeps partial evidence, leaves `trajectory.json` unsealed and publishes no result, as in M2. | Stop reasons describe controller termination and stay separate from each attempt's verdict and category. |
| M3-P5 | The final verdict, category and candidate are those of the last completed attempt. The final verdict is `pass` exactly when the stop reason is `passed`. With no completed attempt, the verdict is `unknown`. | A halted or never-invoked attempt verified nothing new, and a budget ending never creates a pass. |
| M3-P6 | `terminal_reserve_bytes` defaults to **256 KiB** inside the 32 MiB artifact budget. Feedback size is the canonical UTF-8 JSON of the whole feedback record. Task size is canonical JSON bytes, the same measure M2's prompt builder uses. | Section 8 requires a reserve but gives no size. Both values can be lowered, not raised. |
| M3-P7 | Initial repair configurations allow only the scripted offline `mock` provider. | Replay and live repair need their own decisions (Q02 and Q05 still apply). |
| M3-P8 | Attempt records follow M2's candidate rule: a candidate record exists once the provider stage succeeded, and it carries a byte hash exactly when extraction succeeded. `trajectory.json` is a `RepairTrajectory`: ordered entries of attempt directory, request, response, candidate and parent IDs, sealed only when `result.json` is published. The repair `manifest.json` shape is left to M3-D. | M2's failed-extraction records (for example `empty`, `multiple-blocks`) stay valid inside a repair trajectory. |

**M3-E1 note (November 23, 2026, recorded by Claude Code).**
- **Default-limit exhaustion coverage (M3C-R1-N1): adopted by the user.** The user chose test-double coverage: "Use the recommended test-double approach. Test default-limit exhaustion at controller level and demonstrate real CLI exhaustion with the existing one-repair sequence. Document which evidence uses mocks versus real Icarus. No registry change is needed for this slice."
  - The closed M2 registry stays at its ten reviewed cases.
  - Exhaustion at the default limit is evidenced by a labeled controller test double (`tests/unit/test_repair_controller.py`).
  - Real-tool exhaustion is shown with the reviewed `exhausted-one-repair` sequence.
  - Adding a third reviewed repairable case remains possible later, under its own Role 3 claim and review.
- **M3-P9, feedback-budget preflight (M3B-R2-N1): proposed, pending Codex review.**
  - The controller refuses, before any provider call or run file, limits whose `max_feedback_bytes` cannot hold the worst-case minimal feedback record (`repair_controller.feedback_budget_floor`, 107 bytes at the default limits).
  - A later `FeedbackBudgetError` is therefore an invariant violation that leaves the run incomplete. It is not a new stop reason.
  - The M3-A record contract is unchanged.

## 10. Live software demo extension (proposed November 23, 2026)

The user prioritizes online software before board implementation (C21). [M3_LIVE_DEMO_PLAN](milestones/M3_LIVE_DEMO_PLAN.md) records six bounded steps for Claude Code, with Codex reviewing each. C16/C19 already select Claude Messages API and Opus 5.5/high; the following concrete implementation choices are **recommendations pending team adoption and slice review**, not evidence that live inference or isolation works.

| ID | Proposed choice | Gate / compatibility |
| --- | --- | --- |
| LD-P1 | Interpret the first online demo as real API calls from a local Python application and a loopback browser UI; recommend optional Streamlit after CLI/service integration. | No public hosting or production web platform. UI remains a thin client of the shared service; no new repair policy or credential entry in the browser. |
| LD-P2 | Optional official Anthropic SDK adapter implementing both initial and repair operations; explicit zero retries, bounded response handling and request deadlines. | Q02 access/data/spend confirmation before paid calls. Pin tested dependency versions in implementation; offline operation must not import optional dependencies. |
| LD-P3 | Qualify a dedicated VM-backed, network-disabled, resource-limited Icarus worker and record host-issued execution evidence. | Q05 requires actual host qualification, team policy adoption and independent review. No relevant runtime command was found on this session's PATH. M1's model-generated gate stays intact; live output never becomes team-authored. |
| LD-P4 | Separate live configuration and versioned result/isolated-verification representation; reuse safe common types and storage primitives. | L1 must freeze schema dispatch, provenance, repairability, writer/reader bindings and legacy compatibility. Do not send a new isolated record through the offline schema-3-only writer or silently broaden schema-1 meaning. |
| LD-P5 | At most three inference calls/two repairs, zero retries, 16,384 input tokens and 8,192 output tokens per call; at most 90 s/call and a proposed 600 s live trajectory. Retain byte/evidence limits. **Spending portion adopted via LD-D4:** US$25 initial aggregate development, US$5/session and US$1/trajectory reservation. | Budget approved November 23, 2026; other controls retain their separately recorded status and no offline defaults change. Q02 account/quota/data readiness remains open. Count preflight API operations separately and retain ambiguous charges conservatively. Offline 180 s limits are unchanged. Revalidate pricing/latency before use. |
| LD-P6 | Start with the existing `adder4` task/checker, label live/mock/recorded evidence and show actual generation, isolated verification and repair only when it occurs. | Broader arbitrary-specification verification and any explicitly seeded live-repair mode need their own contracts/tests. LD-AC1–LD-AC12 do not replace required FPGA AC13/AC14; G1/Q11 remain open. |

These steps supplement the existing M2/M3 work, preserving M0–M7 and historical review records. L1 is the next proposed bounded implementation assignment; its handoff precedes dependent code. The planning task ran documentation/preservation checks only, with no application change or new test-suite result.

### L1 live contract proposals (November 23, 2026, recorded by Claude Code)

**Status:** proposed in the L1 slice ([handoff](reviews/M3L1_CONTRACTS_HANDOFF_R1.md)), pending Codex review and team adoption. Implementation: `src/verilog_copilot/live_models.py`; examples and the L4 compatibility plan: [docs/contracts/live_demo_v1](contracts/live_demo_v1/README.md). No approved module changed.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P7 | Separate live records: `LiveRunConfig`, `LiveLimits`, `SpendPolicy`, `LiveAttempt`, `LiveResult` (tag `live_schema_version: "1"`). A live config has no fixture, mock, replay or credential field. | Offline `RepairConfig` still allows only the scripted mock; M2 configuration still allows only mock/replay. The validators reject each other's types. |
| LD-P8 | Live profile identity travels in request `settings` as exactly `effort` and `max_output_tokens`, so the existing M2/M3 fingerprints cover it. Model and effort are fixed (C19); other settings are rejected. | L2 re-checks the allowlist against the official Opus 5.5 documentation before the first call. |
| LD-P9 | `IsolatedVerificationResult` and host-issued `ExecutionReceipt` (tag `isolated_schema_version: "1"`) reuse M1 stage, checker and category meanings but are not M1 `VerificationResult`s. Blocked isolation is `unknown` / `execution_policy_blocked` with a `blocked_reason`, and no process. Capture, signal or cleanup failure is `infrastructure_error`. | M1 schema 3 and its model-generated refusal are unchanged. Execution policy version `"1"` names the LD-P3 targets. |
| LD-P10 | Execution authority needs both an adopted policy version and a qualified profile digest. Both registries (`ADOPTED_EXECUTION_POLICIES`, `QUALIFIED_EXECUTION_PROFILES`) are empty until Q05 adoption and independent qualification. Live repair (`is_live_repairable`) also requires model-generated origin and a receipt bound to the candidate's bytes. | Offline `is_repairable` still requires team-authored verification. With the L1 registries no live candidate can execute or be repaired. |
| LD-P11 | Stop reasons add `generated_not_verified` and `execution_blocked` to the eight offline reasons; `prompt_budget_exceeded` also covers a counted-token preflight. Inference calls and token-count calls are counted separately. Usage is the provider's report or null; the cost estimate is derived from it and dated. | Offline stop reasons keep their meaning. Exact integer micro-USD: the proposed limits' worst case is 688,128 µUSD (about US$0.69). |
| LD-P12 | Every tagged stored record has exactly one top-level schema tag; `record_family` refuses missing, multiple or unsupported tags. Some files are untagged (public task, feedback, configuration snapshots), so a run's family is its manifest's family and each file is then expected by name. A scan of 49 files from five fresh offline runs found none ambiguous. The live layout stores isolated evidence as `isolated_verification.json` plus `isolated/` logs, never under the offline `verification/` directory. | Legacy readers must refuse live runs, and vice versa; L4 adds the reader and those regression tests. |

**L1 amendments after review R1 (November 23, 2026, recorded by Claude Code; proposed, pending re-review).** [Review R1](reviews/M3L1_CONTRACTS_REVIEW_R1.md) required changes I1–I5; the corrections are in [handoff R2](reviews/M3L1_CONTRACTS_HANDOFF_R2.md). The table above is kept as first proposed. These amendments refine it:

- **LD-P9 (isolated evidence).**
  - Stage status must equal the status M1 derives from the process facts.
  - A pass needs exactly one checker result marker and the trusted checker's positive count.
  - Process logs use one `<stage>.std{out,err}.log` namespace. The receipt imports exactly the logs of the stages that ran, and stage tool versions equal the receipt's.
  - Failed cleanup is `infrastructure_error`.
  - Malformed or non-UTF-8 values are reported as problems.
- **LD-P10 (authority).**
  - `isolated_authority_problems` also takes the host's trusted checker count and **selected profile**. The receipt's profile ID and digest, image, tool versions and enforced limits must equal that profile.
  - `is_live_repairable` fails closed without that host context.
- **LD-P11 (stops and accounting).**
  - A new stop reason, `token_count_failed`.
  - The preflight state (not counted, count failed, within limit, over limit) determines a never-invoked attempt's stop reason.
  - Attempt 0 may be prepared and never sent, so a run can have zero inference calls.
  - `repairs_invoked` counts invoked attempts with index 1 or more.
- **LD-P7 (result identity).**
  - Request, response and candidate IDs are unique per trajectory.
  - Repeated bytes may appear only as a halted `repeated_candidate` naming the earlier candidate with those bytes, before any verification.

**Current Q02/Q05 status (updated November 23, 2026).** The user adopted the US$25 / US$5 / US$1 spending policy in LD-D4 below. Q02 remains partially open for actual account access/quota, data-policy readiness and effective request settings before assigned paid calls. For Q05, qualify the LD-P3 worker on an actual host with negative controls, then add the policy version and profile digest to the registries only through a reviewed change. Budget adoption does not qualify isolation or approve the adapter's outstanding corrections.

### L2 implementation choices (November 23, 2026, user decisions recorded by Claude Code)

**Status:** user decisions for the L2 work order and adapter behaviour, made in answer to Claude Code's questions when starting L2 after [L1 review R3](reviews/M3L1_CONTRACTS_REVIEW_R3.md). They do not answer Q02 (access, data use, spend) or Q05 (isolation), and they authorize no paid call.

| ID | Decision | Rationale and gate |
| --- | --- | --- |
| LD-D1 | **Install and pin the official SDK.** The `anthropic` Python SDK is installed in the local `.venv` and declared as the optional extra `live = ["anthropic==2.13.0"]`. | User choice "Install and pin". The core package, mock and replay never import it, and tests that need it skip when it is absent. Upgrading the pin is a reviewed change. |
| LD-D2 | **No refusal fallback.** A refusal (`stop_reason: "refusal"`) is a recorded provider failure with its category. No server-side or client-side fallback to another model is configured, and a response served by any model other than `claude-opus-5-5` is rejected. | User choice "No fallback", keeping C19's fixed model and effort. Anthropic's current SDK guidance recommends enabling fallbacks for this model; the project declines them so that every result stays attributable to the selected profile. Enabling them later needs a recorded decision amending C19. |
| LD-D3 | **Split L2.** L2a is the adapter only (`providers/anthropic.py`, both operations, the token-count preflight, normalized bounded failures, offline tests). L2b, the generate-only service, configuration, CLI and storage path, follows under its own claim and review. | User choice "Split: L2a adapter first", for a smaller review surface. The plan's L2 acceptance is met only after L2b and, for its live smoke run, Q02. |

### LD-D4 — Initial Messages API spending policy (adopted November 23, 2026)

**Status:** confirmed by the user. **Adoption authority:** the user's response, “we can go with taht recommandation,” to Codex's US$25 / US$5 / US$1 budget recommendation. Recorded by Codex. This is user approval of the stated budget, not faculty approval or adoption of unrelated architectural proposals.

| Control | Adopted value and scope |
| --- | --- |
| Initial development budget | **US$25 aggregate** for the team's initial Messages API testing and demo work, not US$25 per student, session or automatic reset period. |
| Rehearsal/demo session ceiling | **US$5**, counted inside the same US$25 total. |
| Per-trajectory reservation | **US$1**, reserved before a generation/repair run against both remaining limits. This is a reservation, not a predicted charge or a flat API price. |

Routine development remains offline. Reconcile actual reported usage; retain reservations for ambiguous timeout/cancellation charges until resolved. Do not reset accounting on browser refresh/process restart or top up the budget automatically. Increasing the total/session/reservation policy requires a new user decision.

`SpendPolicy` already expresses these numeric values, but the persistent ledger, run lock and spend enforcement remain future integration work. No provider billing setting has been changed or verified. Use available account billing controls as well; application estimates are not a guaranteed account-wide cap.

The budget portion of Q02 is resolved. Account/quota, data-policy readiness and outstanding implementation reviews still apply. Future assigned live tests may use this budget once those gates are met; this documentation update makes no paid request, stores no key, and does not resolve Q05 or physical FPGA acceptance. No application code, API account, installation, commit or push is changed.

### L2a R1 corrections: adapter time and size bounds (proposed November 23, 2026, recorded by Claude Code)

**Status:** proposed in [M3L2A_ADAPTER_HANDOFF_R2](reviews/M3L2A_ADAPTER_HANDOFF_R2.md) in response to [M3L2A_ADAPTER_REVIEW_R1](reviews/M3L2A_ADAPTER_REVIEW_R1.md) I1 and I2, pending Codex re-review and team adoption. LD-P13 was revised and LD-P15 added in [M3L2A_ADAPTER_HANDOFF_R3](reviews/M3L2A_ADAPTER_HANDOFF_R3.md) for [M3L2A_ADAPTER_REVIEW_R2](reviews/M3L2A_ADAPTER_REVIEW_R2.md); all three remain proposals. They replace the R1 handoff's "budget plus one transport wait" description, which is withdrawn. No live measurement supports them yet: live latency, resolver behaviour and wire sizes remain Q02 smoke-test questions.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P13 | **Adapter time contract** (revised November 23, 2026 after [M3L2A_ADAPTER_REVIEW_R2](reviews/M3L2A_ADAPTER_REVIEW_R2.md); the earlier resolver and address-loop exceptions are withdrawn). Each operation has one overall deadline: the caller's `timeout_s` capped by `inference_timeout_s` (90 s), or `token_count_timeout_s` for a count. In production every wait is capped by the time left, and none starts after the deadline: host-name resolution (LD-P15), each attempt on a resolved address (tried in turn, each with the time left when it starts), the TLS handshake, and each write and read. The operation therefore ends within its budget plus local processing time and a cleanup allowance of **0.25 s** for killing and reaping a lookup child that is still running at its timeout (measured 10.5–29.7 ms, median 16.4 ms, n = 30 on one macOS host). A controller (L4) reserves the budget plus that allowance and processing time. Trying the next resolved address is not a retry: it happens only inside the TCP connect step, before TLS and before any request byte is sent; a TLS, write or read failure never moves to another address, and httpcore2's connection retries stay at 0, so one operation still sends its request at most once. The write bound holds for the pinned HTTPS endpoint: a localhost measurement showed one TLS write stopping at its timeout, while httpcore2's plain-TCP write loop gives each partial send a fresh timeout (plain HTTP is never used). | The cap is installed on httpx2's socket layer through a private attribute of a fresh connection pool. That is why `httpx2==2.16.2` is pinned next to the SDK in the `live` extra (an extension of LD-D1's pin), and any other transport layout is refused as `sdk_unavailable`. The socket layer connects only to the pinned `api.anthropic.com:443` and hands the underlying backend a numeric address, so no in-process name lookup occurs. Offline adapters and limits are unchanged. |
| LD-P14 | **Raw response bound.** Every response body (stream, token count or HTTP error) is cut off once more than `max_transport_bytes` (2 MiB) raw bytes have arrived, before the SDK parses it; the crossing chunk is never passed on, and the failure kind is `body_too_large`. Only uncompressed bodies are requested (`Accept-Encoding: identity`), and a response with any other content encoding is refused unread, so the raw count is the size the parser decodes. The streamed-delta (2 MiB) and response-text checks remain. | The 2 MiB value is reused rather than adding a new limit. Estimate for a legitimate response: at 124 bytes of SSE framing per delta event, even one event per output token with 64 bytes of content gives 8,192 × 188 ≈ 1.54 MB, under 2 MiB. With equal values the delta check can no longer trip first and is kept as a redundant layer. If the service ignores the identity request, every live call fails visibly as malformed; this is checked at the Q02 smoke test. |
| LD-P15 | **Host-name resolution in a bounded child process.** The operating system resolver has no timeout and cannot be interrupted in-process, so the live adapter resolves the pinned host in a short-lived Python child (`-I -S`) started through the existing bounded process runner `tools/process.py` (unchanged). The child receives only the host and port and that runner's minimal environment (never the credential); its output is capped at 4 KiB and accepted only as 1–8 numeric IP addresses with a zero exit status; on timeout, completion or interruption (for example KeyboardInterrupt) its process group is killed and the child reaped before control returns. A lookup that times out is a deadline or timeout failure; any other lookup problem is a connection failure. | Costs one child process per operation: a `localhost` lookup measured 43–120 ms (median 75 ms, n = 30); real DNS latency is unmeasured until the Q02 smoke test. No new dependency or framework. A thread that is abandoned on timeout was rejected because it cannot be cleaned up. Offline mock/replay paths never start the child. |

### L2b generate-only path: spend ledger, evidence and command (proposed November 28, 2026, recorded by Claude Code)

**Status:** proposed in [M3L2B_GENERATE_HANDOFF_R1](reviews/M3L2B_GENERATE_HANDOFF_R1.md), implementing the slice authorized by [M3L2A_ADAPTER_REVIEW_R3](reviews/M3L2A_ADAPTER_REVIEW_R3.md) §5. Pending Codex review and team adoption. They implement adopted LD-D4; they do not change its amounts. No paid call has been made; Q02 account/data readiness, Q05 and G1 remain open.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P16 | **Local spend ledger and run lock** (`live_ledger.py`). One JSON ledger per user and machine, by default `~/.verilog-copilot/live/spend_ledger.json` (CLI `--ledger-dir` overrides it). An exclusive non-blocking `flock` on a separate lock file is held for a whole trajectory, so only one live run is active per ledger; the kernel releases it if the process dies. Before any API request, token counts included, the run durably reserves `trajectory_reservation_microusd` (temp file, fsync, rename, directory fsync) after checking the session total plus the reservation against the session ceiling and the overall total against the development ceiling. **Counting:** a `reserved` entry (in progress, interrupted or killed) and an `ambiguous` entry (an inference request may have been sent, usage unknown) count the full reservation; a `settled` entry counts the usage estimate at the recorded pricing date, which is 0 when the adapter's records show no inference request left the process (`sdk_calls == 0`, or no inference attempted). Any HTTP error, timeout, refusal or malformed stream after a sent request is ambiguous. A session is the caller-chosen `--session` ID. An unreadable, oversized or malformed ledger stops every run and is never reset. **Fixed values:** L1 only forbids raising the ceilings, so the service also refuses a config whose reservation differs from the adopted US$1 or whose pricing differs from the reviewed snapshot (checked November 23, 2026); either would let every run be under-counted. Lower ceilings remain allowed. The manifest records the resolved ledger directory. **Failures (after [M3L2B_GENERATE_REVIEW_R1](reviews/M3L2B_GENERATE_REVIEW_R1.md)):** the ledger and lock files are opened non-blocking without following a final symlink, with the type checked on the opened descriptor, so a FIFO, device or symlink is refused at once; every operating-system failure is a `LedgerError`; a failure after the new ledger replaced the old one (confirming durability) is reported as an uncertain commit, and the service then reads the ledger back and reports the state it actually records instead of assuming the reservation stayed open. A failed close during error cleanup is added as a note to the original error, which is never replaced. **Timing:** each API call keeps `STAGE_RESERVE_S` = 1.0 s free (LD-P13's 0.25 s cleanup allowance plus processing); a token count starts only with at least `token_count_timeout_s` + 1.0 s left, and inference only with at least 10 s (`MIN_INFERENCE_TIMEOUT_S`), using at most min(90 s, time left − 1.0 s). | A conservative application control, not an account-wide billing cap: other use of the account is invisible to it, deleting the ledger file resets it, a different `--ledger-dir` starts a separate ledger with its own lock and budget, and provider billing controls must be set separately. A pricing change needs a reviewed update of the snapshot. Resolving an ambiguous entry needs a reviewed tool or procedure (not provided; ambiguous entries keep counting). POSIX only (`fcntl`). Counting is unchanged when L4 adds repairs; only the timing reserve must then also cover compile and simulation. |
| LD-P17 | **Per-attempt call evidence.** The frozen live layout gains `provider_calls.json` in each attempt directory: `{request_id, calls}` with the adapter's sanitized `LiveCallRecord`s for that attempt's token count and inference (operation, SDK call count, outcome, failure kind, HTTP status, service error type, provider message ID, stop reason, byte counts, usage tokens, duration). Untagged; the live manifest's family governs it. Added to `live_models.LIVE_ATTEMPT_FILES`. | Additive: no existing record changes, and the L1 examples are unchanged. It records why a run settled or stayed ambiguous. |
| LD-P18 | **`live-generate` command.** `verilog-copilot live-generate --config FILE --session ID [--ledger-dir DIR] --allow-paid-call` runs one generate-only trajectory through the shared `live_service.run_live_demo`. Without `--allow-paid-call` it refuses before reading the ledger or creating anything. The configuration is a `LiveRunConfig` JSON file (as `live_config.generate_only.json`), read with a 64 KiB bound and strict JSON; `verify_isolated` is refused until L4/Q05. Exit codes follow offline generate-only: 3 when a candidate was saved (unknown, never verified) or the provider failed; 1 for a definite extraction, interface or admission rejection; 2 when refused before any request; 130/143/129 when interrupted, with the reservation kept open. If a completed run's reservation cannot be closed, the exit code still follows the verdict and a warning states the ledger's actual (read-back) state. The configuration must be a regular file, not a FIFO or symlink. An interruption message says what was saved: no run directory, a partial run without a result, or a published result whose reservation may still be open. | The flag is a guard against accidental spend, not an authorization: a paid run still needs Q02 readiness and an explicit assignment. The key is read only from `ANTHROPIC_API_KEY` by the adapter. |

### L3 isolated Icarus worker: proposed Q05 profile (proposed November 30, 2026, recorded by Claude Code)

**Original proposal, now adopted for the narrow scope in LD-D5 (November 30, 2026).** Proposed in [handoff R1](reviews/M3L3_ISOLATION_HANDOFF_R1.md), corrected in [handoff R2](reviews/M3L3_ISOLATION_HANDOFF_R2.md) and independently qualified in [review R2](reviews/M3L3_ISOLATION_REVIEW_R2.md), **APPROVED WITH NON-BLOCKING ISSUES**. The user subsequently adopted the single-Mac recommendation. This supersedes the initial not-adopted/not-qualified status and the pending scope choice below. `ADOPTED_EXECUTION_POLICIES` and `QUALIFIED_EXECUTION_PROFILES` remain empty in code: a separately claimed, implemented and independently reviewed enablement change is still required. M1's `verify` gate is unchanged.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P19 | **Q05 isolation profile `docker-desktop-icarus-v1` (policy version "1").** **Runtime:** Docker Desktop on the development Mac (engine 29.9.3, linux/arm64 VM), installed by the user. **Identity binding (after [M3L3_ISOLATION_REVIEW_R1](reviews/M3L3_ISOLATION_REVIEW_R1.md) I1):** the profile's `runtime` names the daemon's installation ID (`docker-desktop daemon a891c321-e764-4601-9158-4ccb514bb081`) and `runtime_version` the engine (`docker 29.9.3 linux/arm64`); every launch first asks the actual daemon (`docker info`, `docker version`) and refuses before creating anything unless both match, so the profile digest binds this one daemon on this one host. **Image:** `sandbox/Dockerfile` (Debian bookworm-slim pinned by digest `e67eeead…`, `iverilog=11.0-1.1+b1`, `python3=3.11.2-1+b1`, the trusted read-only `sandbox/worker.py`, user 10001), built locally from `sandbox/` only; image ID `bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a` pinned in the profile and launched with `--pull never`. **Launch controls (`tools/isolation.create_argv`):** `--network none`, `--read-only`, `--user 10001:10001`, `--cap-drop ALL`, `--security-opt no-new-privileges`, the runtime's default seccomp profile, `--cpus 1`, `--memory 512 MiB` with `--memory-swap` equal (no swap), `--pids-limit 64`, `--ipc none`, `--log-driver none`, a 256 MiB `rw,nosuid,nodev,noexec` tmpfs at `/scratch`, and exactly two read-only bind mounts (candidate, trusted); no environment is passed, and the Docker CLI itself runs with a minimal environment and an empty private config. **Before start**, `docker inspect` must show exactly that configuration (the `runc` runtime, no privileged mode, devices, host namespaces or shared IPC, ports, extra hosts, extra mounts, runtime socket, extra environment or unconfined seccomp), or the launch is refused. **Always afterwards** (also on interruption, including during `docker create`): the exit-state read, the forced removal and the confirmation are each attempted regardless of the others' failures; a cleanup error is recorded, makes `cleanup_ok` false and never replaces the original error or interruption. With an unreachable daemon this guarantees bounded attempts and a fail-closed result, not removal. **Host-side evidence:** a pass also requires the host's own `docker start --attach` record to show a clean attach and capture; the worker envelope is strict JSON and every process fact is checked before use. **Time bound:** one deadline (compile + simulation timeouts + 50 s) covers every call up to and including the run; the three cleanup calls then get 10 s each, so a verification ends within that deadline plus 30 s plus the runner's kill-and-reap time. **Outputs:** no writable host mount; the worker returns one bounded JSON envelope on stdout; the host writes and hashes the four allowed logs and applies the trusted verdict rule itself with a nonce it chose. **Profile digest:** `f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952` (replacing `01d3127c…` from the first handoff, which named no daemon). **Before adoption only reviewed synthetic fixtures run** (closed set by sha256, `QUALIFICATION_FIXTURES`). | **Scope: a single demo-host profile.** It qualifies one Docker Desktop installation on the development Mac; every other machine stays blocked, and Q05 as asked for other team machines ("without assuming Docker") remains open. Whether one qualified demo host is sufficient for the demo is a team and Codex decision. **Platform tradeoff (ARCHITECTURE §execution gate):** this relies on Docker Desktop's Linux VM plus container namespaces, cgroups and seccomp; it is not a separate per-run VM. Other machines (no runtime, other runtime or version, other image) are blocked as `runtime_unavailable` or `profile_unqualified`, with no host fallback. Process facts (exit, timeout, duration) come from the trusted worker inside the same container as the candidate. The container's Icarus is 11.0 while the host's is 13.0; all nine reviewed fixtures give identical outcomes under both. A new image, runtime version or host needs requalification. Building the image downloads the pinned base image and packages; runs never do. |


### LD-D5 — Single-Mac Q05 Icarus execution policy (adopted November 30, 2026)

**Status:** adopted by explicit user instruction, “ok do the recommandation,” following Codex's recommendation to use this one qualified Mac as the initial demo machine. Recorded by Codex. This records the user's scope decision; it does not claim a separate vote by all four students or faculty approval. The recommendation is based on [L3 independent review R2](reviews/M3L3_ISOLATION_REVIEW_R2.md), **APPROVED WITH NON-BLOCKING ISSUES**. Historical reports remain unchanged.

| Control | Adopted scope |
| --- | --- |
| Initial execution host | This development Mac only, using `docker-desktop-icarus-v1`, execution policy version `"1"`. Teammates may develop with offline mock/replay without qualifying every computer for the initial demo. |
| Qualified identity | Runtime `docker-desktop daemon a891c321-e764-4601-9158-4ccb514bb081`; engine/platform `docker 29.9.3 linux/arm64`; image ID `bfe3fe1360fa630619db43c4c7c26e3dc598e111cafd75dd203277eb7a81148a`; profile digest **`f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952`**. Adopt the corrected daemon-bound profile, not the superseded `01d3127c…` proposal. |
| Execution controls | Retain LD-P19's network-disabled, resource-limited, non-root, read-only worker, minimal environments, exact launch inspection, bounded cleanup attempts and host-validated evidence. No host execution fallback. Model output remains model-generated. |
| Technical limits | Qualification is specific to this host/daemon/engine/image and the reviewed Icarus path. Docker Desktop uses a shared Linux VM kernel, not a separate VM per candidate. This policy does not qualify synthesis, vendor FPGA tools, arbitrary checker assets or another computer. An identity/image/engine change requires requalification. |
| Enablement | Claude Code may implement the minimal policy/profile registry enablement under an exact-file claim, retaining negative gate tests and the unchanged M1 gate. Codex independently reviews it before operational use. This documentation update leaves both registries empty and runs no model-produced RTL. |
| Remaining follow-up | M3L3-R2-N1 (late imported-log I/O errors) must be handled at the backend or L4 boundary and tested before L4 claims complete failure-path coverage. Q02 readiness and the assigned/budgeted live-call workflow remain required. |

**Rationale and alternatives:** one already-tested demo host gives the team a reproducible starting point without making Docker a requirement for every student's offline development. Requiring all four machines now adds qualification work without strengthening this first demo. Other runtimes/hosts remain possible through their own qualification and review. No public service, OS-wide isolation guarantee or automatic FPGA programming is approved.

**Registry enablement implemented, pending review (November 30, 2026, recorded by Claude Code):** [M3L3_REGISTRY_HANDOFF_R1](reviews/M3L3_REGISTRY_HANDOFF_R1.md) sets `ADOPTED_EXECUTION_POLICIES = {"1"}` and `QUALIFIED_EXECUTION_PROFILES = {f7a96dc7…}` in `live_models.py`, and nothing else. M1's `verify` gate is unchanged, any other profile is refused, and no model-generated RTL was executed. Operational use waits for Codex's review of that change.

**Next bounded work:** submit the registry-enablement change for independent review, then integrate L4 isolated verification/repair with truthful infrastructure stops and linked evidence. Paid calls still need account/quota/data readiness and an explicit live-test assignment; LD-D4 spending limits remain unchanged. No new dependency, application code, credential, live call, commit, push or baseline-tag change is made by this adoption task.

### L4a isolated verification and live repair service (proposed December 1, 2026, recorded by Claude Code)

**Status:** proposed in [M3L4A_SERVICE_HANDOFF_R1](reviews/M3L4A_SERVICE_HANDOFF_R1.md), implementing the first part of the L4 slice authorized by [M3L3_REGISTRY_REVIEW_R1](reviews/M3L3_REGISTRY_REVIEW_R1.md) §5. Pending Codex review and team adoption. They operate inside adopted LD-D4 and LD-D5 and change neither. No paid call has been made and no real model output has been executed; Q02 readiness and G1 remain open. The live inspector, legacy-reader refusals and the CLI command are L4b.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P20 | **Host verifier and pre-reservation gate.** `verify_isolated` mode needs a `live_service.HostVerifier` built by the host: the profile it measured from its own runtime (`tools.isolation.proposed_profile`), the runtime and the trusted bundle. Configuration only names the profile (`execution_profile_id` must equal the measured profile's ID); no profile is built from configuration or stored JSON. If `execution_gate` refuses the measured profile, or the runtime is missing, the run is refused with `LiveConfigError` **before** the spend reservation, so no paid call is made for a candidate that could not be verified. `execution_blocked` stays the outcome of a gate that closes during a run. Every live candidate is verified with origin `model_generated`, also when its bytes equal a reviewed qualification fixture. | The backend re-checks the gate and the runtime identity at launch (L3, unchanged). The configuration also refuses a `max_feedback_bytes` below the offline feedback floor (review M3B-R2-N1), so every repairable outcome has valid feedback. |
| LD-P21 | **Time and artifact reserves.** One verification keeps `verification_time_s` = backend wall deadline (compile + simulation timeouts + 50 s) + 30 s cleanup allowance + 1 s = **121 s** at the proposed limits. In `verify_isolated` mode: an input-token count starts only when the whole attempt fits (count timeout + 1 s + 10 s minimum inference + 1 s + 121 s = 143 s); the inference timeout is min(90 s, time left − 1 s − 121 s); a candidate with less than 121 s left halts as `deadline_exceeded` before verification; a repair is prepared only with 143 s left, else the trajectory stops `deadline_exceeded` without writing a request. Artifact pre-checks: a verification needs 4 × `max_stream_bytes` + 64 KiB, and a repair needs that plus a conservative attempt estimate (2 × prompt + 3 × candidate + 2 × response bytes + feedback + 64 KiB); otherwise the trajectory halts or stops `artifact_budget_exhausted`. | Generate-only timing (LD-P16) is unchanged. The estimates are pre-checks; publication still enforces the 32 MiB budget as a hard cap (a storage error then leaves the run incomplete). Three whole attempts fit the 600 s ceiling only when earlier stages finish early: a third inference may get less than 90 s, and the deadline stop is expected in slow runs. |
| LD-P22 | **Host binding of isolated evidence.** The backend writes its logs into a private temporary directory outside the run. The service reads back each log the receipt lists (bounded, regular file, no symlink) and checks its hash; a pass, compile error or mismatch must also pass `isolated_authority_problems` with the bundle's **pinned** trusted-file hashes, its checker count and the measured profile. Evidence that does not bind is replaced by the host's own record: `unknown` / `infrastructure_error`, no stage, checker or receipt, with a message naming the claimed outcome and every problem. It is never a pass and never repairable, and no log is published for it. Repair additionally needs `is_live_repairable` with the same host context. | `check_live_result` remains consistency-only; authority comes from the host context. Imported logs are published at `attempts/NNN/isolated/<log>` (the L1 `isolated/` directory, per attempt). |
| LD-P23 | **Live repair feedback and requests.** `live_feedback.build_live_feedback` adapts a model-generated isolated record to the reviewed offline sanitizer without relabelling it: compile errors keep only diagnostics naming the staged candidate (`/work/candidate/candidate.v`, rewritten to `candidate.v`) with a line inside it; private terms come from the host bundle (trusted names, stems, host and worker paths, testbench top, nonce plusarg) plus the record's `-s` top and plusargs (the run's nonce); mismatches give aggregate checks/errors only. Repairs use the unchanged M3 `RepairRequest` / `rtl-repair-v1` prompt with the fixed live model, settings and response bound, validated against `live_feedback.live_repair_limits` (the live feedback, text and tool limits as `RepairLimits`). | Offline `feedback.build_feedback` and `is_repairable` are unchanged and still refuse model-generated records. The provider sees only the public task, the previous candidate's text and the sanitized feedback. |

### L4b live inspector and `live-verify` command (proposed December 1, 2026, recorded by Claude Code)

**Status:** proposed in [M3L4B_INSPECT_CLI_HANDOFF_R1](reviews/M3L4B_INSPECT_CLI_HANDOFF_R1.md), implementing the L4b task authorized by [M3L4A_SERVICE_REVIEW_R1](reviews/M3L4A_SERVICE_REVIEW_R1.md) §5. Pending Codex review and team adoption. LD-D4, LD-D5 and LD-P20–LD-P23 are unchanged. No paid call has been made; Q02 readiness and G1 remain open.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P24 | **Live run inspector.** `live_inspection.inspect_live_run(root)` checks the manifest's record family first (refusing offline, untagged and ambiguous manifests), then the inventory (no symlink or non-regular object, no leftover temporary file, every file listed once in `result.json` with its sha256, within the recorded artifact budget), `check_live_result`, and the cross-bindings: manifest ↔ result (IDs, mode, model profile, limits, spend, attempt-0 prompt and fingerprint, and in `verify_isolated` runs the execution profile digest, trusted files and checker count of every receipt); per attempt, request type and live identity, IDs, fingerprint, parent and feedback hash, `feedback.json` = the request's feedback, call records (one count per preflight, one inference per invoked request), response, candidate and `candidate.v` hash, a repair's previous candidate = its parent's stored bytes, the stored isolated record = the result's, and `isolated/` = exactly the receipt's logs and hashes. A run without `result.json` is reported incomplete. **A complete inspection is consistency only:** it grants no pass, repairability or execution permission. | The offline readers are not changed; they already refuse live runs on the result family, before interpreting any record (tested). Reads reuse the reviewed bounded, no-follow, strict-JSON helpers of `repair_storage`. |
| LD-P25 | **`live-verify` command.** `verilog-copilot live-verify --config FILE --session ID [--ledger-dir DIR] --allow-paid-call` runs one `verify_isolated` trajectory through the shared `run_live_demo`; no repair logic lives in the CLI. Order: without `--allow-paid-call` nothing happens (no measurement, no ledger); the configuration must be a `verify_isolated` `LiveRunConfig` (`live-generate` likewise refuses `verify_isolated`); then the host's runtime and profile are **measured** (`tools.isolation.find_docker`, `proposed_profile`, which runs the trusted versions probe in the worker); then the service refuses a closed gate before the reservation. Exit codes follow offline `repair`: 0 verified pass; 1 definite final failure (including exhausted repairs or a repeated candidate after one); 3 unknown or an unexpected host-side isolation error; 2 refused before any request (with a note when no runtime or image was found); 130/143/129 when interrupted, the reservation then staying open. | `live-generate` behaviour and messages are unchanged apart from refusing a `verify_isolated` configuration by name. The flag guards against accidental spend; it is not an authorization (Q02 and an explicit assignment still precede a real run). |

**LD-P24 revised after [M3L4B_INSPECT_CLI_REVIEW_R1](reviews/M3L4B_INSPECT_CLI_REVIEW_R1.md) (December 1, 2026, recorded by Claude Code; pending re-review):** the inspector's consistency contract now also covers (I1) each candidate re-derived from its stored response by the pure extraction/interface/admission helpers, every request's task equal to `public_task.json`, candidate size, trajectory and live-response provenance; (I2) the manifest's exact key sets and JSON types, the supported `layout_version`, the configured profile ID, and the recorded execution identity rebuilt into a profile whose digest must reproduce the recorded one and match every receipt's policy, image, tool versions and enforced limits — stored consistency only, never the registries or today's host; (I3) call records loaded as the adapter's exact `LiveCallRecord`, exactly one `count_tokens` per preflight then one `generate` (attempt 0) or `generate_repair` per invoked request, `sdk_calls` 0 or 1, consistent outcome/failure kind, the count equal to the recorded preflight and inference usage equal to the attempt's when usage is known. Zero-SDK-call failures, unavailable usage and failed or over-limit counts remain valid. See [M3L4B_INSPECT_CLI_HANDOFF_R2](reviews/M3L4B_INSPECT_CLI_HANDOFF_R2.md).

**LD-P24 revised after [M3L4B_INSPECT_CLI_REVIEW_R2](reviews/M3L4B_INSPECT_CLI_REVIEW_R2.md) (December 1, 2026, recorded by Claude Code; pending re-review):**

- **Contained candidate read (R2-I1).** The reader opens a candidate's bytes only at that attempt's own `candidate.v` layout path, with no symlinked component, checked before the read. An earlier recorded problem is not treated as a guard.
- **Inference outcome (residual R1-I3).** The inference record's outcome is bound to the stored response:
  - a successful response needs an `ok` inference record;
  - an error response needs a failed record whose kind maps to the response's error code (`error_code_for`);
  - `internal_error` is accepted with any record, because the service may replace an inconsistent provider response with its own.

See [M3L4B_INSPECT_CLI_HANDOFF_R3](reviews/M3L4B_INSPECT_CLI_HANDOFF_R3.md).

### LD-D6 — L5 webpage stack and modes (adopted December 2, 2026)

**Status:** adopted by the user on December 2, 2026, when Claude Code asked before starting L5. This replaces the plan's Streamlit suggestion for this slice only; the plan document itself is unchanged.

- **Stack:** a standard-library HTTP server on `127.0.0.1` with hand-written escaped HTML, CSS and a small status-polling script. No new dependency and no install.
- **Job model:** each run is the reviewed CLI started as a child process, so cancelling uses the CLI's reviewed interrupt handling.
- **Modes:** live Claude (`live-verify`), offline mock (`repair` with a reviewed fixture sequence) and recorded runs (read-only), all in the first L5 slice.

### L5 local demo webpage (proposed December 2, 2026, recorded by Claude Code)

**Status:** proposed in [M3L5_DEMO_HANDOFF_R1](reviews/M3L5_DEMO_HANDOFF_R1.md); not yet reviewed.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P26 | **Webpage request and job rules.** Loopback only; the Host header must name the server; GET is read-only; the only state changes are two POSTs (start, cancel), each same-origin with the page token and a one-time form nonce, answered by a 303 redirect; one job at a time. Live runs need `--live-session` at startup, the key in the server's environment, the SDK, and a confirmation box per run. Cancel sends SIGINT to the CLI's pid, then SIGTERM, then SIGKILL. | No change to `src/`, the CLI, the service, the ledger or the readers. The page offers no field that changes the model, profile, limits or task. |
| LD-P27 | **What the page shows.** A verdict only from a complete inspection by the reviewed reader for that record family, never from the exit status. Downloads are each attempt's `candidate.v`, re-hashed when read, plus a generated public summary; no logs, trusted files or archives. Stored and model text is escaped; strict CSP with no inline script or style and no external origin. | Inspection still grants nothing. Recorded runs are labelled as making no new inference. |
| LD-P28 | **Visual direction** from the UI UX Pro Max design-system search (`developer tool dashboard engineering`): Swiss/minimal, dark slate code palette with a light scheme, system fonts only. Status is always given as text and an icon shape as well as color, with visible focus and reduced-motion support. The search's FAQ-page pattern, Google Fonts link and GSAP motion were not used. | Style only. Not persisted as a design-system file. |

**LD-P26 revised after [M3L5_DEMO_REVIEW_R1](reviews/M3L5_DEMO_REVIEW_R1.md) (December 2, 2026), still proposed.**
- **Referrer policy.** Pages now send `Referrer-Policy: same-origin` instead of `no-referrer`. Under `no-referrer`, Safari (review R1) and Chrome (handoff R2) send `Origin: null` with the page's own form posts, which the origin check refuses. `Origin: null` and other origins are still refused, and the token and nonce checks are unchanged.
- **Server exit.** Ctrl-C, SIGTERM or SIGHUP first stops a running job, or keeps cancelling one already being cancelled. The server then waits for the command for at most two grace periods plus a margin, sending SIGKILL itself if the command is still alive. No new job starts once stopping begins, and a repeated interrupt does not cut the wait short. A command that cannot be confirmed stopped is reported, and the server exits with status 1.

See [M3L5_DEMO_HANDOFF_R2](reviews/M3L5_DEMO_HANDOFF_R2.md).

### L7 custom-specification generation-only contract (proposed December 4, 2026, recorded by Claude Code)

**Status:** proposed in [custom_spec_v1](contracts/custom_spec_v1/README.md) and [M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1](reviews/M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md); awaiting Codex review. Revision 1 was reviewed CHANGES REQUIRED in [M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1](reviews/M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md); revision 2 is in [M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2](reviews/M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R2.md). Not adopted and not implemented. The user's December 4, 2026 request (to continue with a custom-specification generation-only contract, contract first) changes the earlier redesign boundary of "no arbitrary task submission", for generation only and only under this contract once reviewed.

| ID | Proposal | Compatibility / gate |
| --- | --- | --- |
| LD-P29 | **Scope.** A user-described circuit goes through the live generate-only path only: at most 1 token count and 1 inference, no repair, no HDL tool on the host or in the worker. A usable result is "Generated — not verified"; a custom run never shows PASS. | The adder4 example, its trusted checker, isolated verification, repair, LD-D4 spend and LD-D5 execution policy are unchanged. |
| LD-P30 | **`CustomSpec` record (version "1").** One shared parser. The description is strict UTF-8, canonicalized only by CRLF/CR→LF and a trim, and limited to 1–2,000 code points and 4,000 bytes. Control characters, delimiter lines and credential-pattern matches are refused. The top module and port names are non-reserved identifiers of at most 64 characters. There are 1–32 ports, either as structured JSON (exactly six top-level keys and five port keys, with explicit `null`s and strict bool and int types) or as web port text (one linear line grammar, at most 4,096 bytes): `input`/`output`, optional `signed`, `[N:0]` with 1 ≤ N ≤ 63, and a 1-bit port only as a scalar. Optional clock and reset must be 1-bit unsigned inputs. One semantic validator serves a file adapter (the description must already be canonical) and a form adapter. The hash is `sha256` of `models.canonical_json_bytes(record)`, with a normative example vector in the contract. *Revised after review R1 (I2).* | New module `custom_spec.py`. It imports only the standard library, `models` and the existing `live_models.secret_like_problems` (review N1), and no verification, checker or fixture code. |
| LD-P31 | **Interface: user-declared only** in v1, so the existing exact interface check still applies. A model-inferred interface needs a later contract. | A mismatch ends as the existing `interface_mismatch` category. |
| LD-P32 | **Identity and transport.** The task id is `custom-` plus 16 hex digits of the canonical spec hash, with revision `u1`. `live-generate` gains `--spec FILE`, read with the existing bounded, non-blocking, regular-file reader (at most 32 KiB, strict JSON) before any reservation. `check_live_config` accepts a custom id only in `generate_only` mode with no profile. `live-verify` refuses custom ids. The service takes an optional `custom_spec`. A contract table fixes every id, spec, mode and verifier combination, and every mismatch is refused before reservation: a custom id without a spec never falls back to the registry. *Revised after review R1 (I2, I4).* | No new `LiveRunConfig` field, so the inspector's exact config keys stay valid. Registry ids never start with `custom-`, and no fixture bundle exists for one. |
| LD-P33 | **Prompt `rtl-custom-v1`.** The description goes verbatim between fixed delimiter lines, with the same interface and output rules as the one-shot prompt. | `rtl-oneshot-v1` and adder4 fingerprints are byte-identical and pinned by tests. |
| LD-P34 | **Storage and inspection.** No new run file; `public_task.json` holds the spec. The manifest gains an optional `task_source` (`registry` or `custom`, with the spec version and hash); a manifest without it reads as `registry`. A manifest without `task_source` is a legacy **registry** run only: it never permits reading a custom id. Unknown sources, kinds, versions or key sets are refused. For a custom run the inspector requires generate-only, no execution, one attempt, the **full** derived `TaskSpec` equal to `public_task.json`, a rebuilt spec hash, and the custom prompt re-rendered from the stored task. A stored `pass` is refused, while the existing generate-only `fail` and `unknown` admission records are kept unchanged. **New for registry runs:** `public_task.json` must equal the registry task, and attempt 0 must be `rtl-oneshot-v1` rendered from it. Repair attempts keep `rtl-repair-v1` and their existing checks. *Revised after review R1 (I1, I4).* | `layout_version` is unchanged. Acceptance includes unchanged inspection of the existing `runs/demo` runs. |
| LD-P35 | **Display.** A contract outcome matrix maps each stored generate-only result to a custom headline: "Generated — not verified" for a usable candidate; "No usable candidate" with a plain reason for extraction, interface, policy, size, provider or not-sent stops; NO VERDICT for incomplete evidence. A stored admission `fail` appears only in the run details, labelled as an admission check with nothing simulated, never as a FAIL badge. Custom exit-status meanings are given too. *Revised after review R1 (I1).* | No shared enum, outcome table or validator changes. The adder4 generate-only display is unchanged. |
| LD-P36 | **Webpage form (C2 slice).** A "Describe a circuit" live mode posting `mode=custom` with every existing check plus strict UTF-8. The `/jobs` body cap rises to 32 KiB, refused from `Content-Length` before reading, and `max_num_fields` to 12, with duplicate and unknown fields refused while parsing, before any semantic check or side effect (wording corrected after contract review R2-N4); `/cancel` is unchanged. Field errors answer 422 with display-safe values shown again and a fresh nonce. Credential-like or unsafe fields are cleared. Transport errors stay generic and are never shown again. Rejected text never reaches a redirect, log, job output or file. *Revised after review R1 (I3).* | Q-C1 to Q-C4 dispositions follow review R1 §5 (accept, modify, defer the preview, accept). They are reviewer recommendations, **not adopted decisions**. |

**Implementation authorization (recorded December 4, 2026 by Claude Code).**

- **Technical status.** Contract revision 2 was technically approved with non-blocking issues in [M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2](reviews/M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R2.md).
- **The user's December 4, 2026 instruction:** "After contract approval, implement the functional input path and simple webpage integration in small slices. No paid API calls, FPGA work, commits or pushes. Save each handoff under docs/reviews/ and release ownership for review." Following the review, the user said "codex reviewed continue".
- **What this authorizes.** This is the user's **implementation authorization** for LD-P29–LD-P36 and the Q-C1–Q-C4 dispositions, as written in the contract, in slices C1a, C1b, C1c and C2, each reviewed separately.
- **What it does not record.** It is not recorded as adoption by the other team members. The rows above keep their "proposed" labels and earlier history.
- **Spending.** No paid call (C3) is authorized, and LD-D4 and LD-D5 are unchanged.
- **Slices.** C1a is in [M3L7_C1A_RECORDS_HANDOFF_R1](reviews/M3L7_C1A_RECORDS_HANDOFF_R1.md).

**Current status (recorded December 5, 2026 by Claude Code, after [M3_SOFTWARE_STATUS_REVIEW_R1](reviews/M3_SOFTWARE_STATUS_REVIEW_R1.md) N1).** The L7 status line above is a December 4 snapshot and is kept unchanged. Since then:

- **Implementation and technical review.** All authorized slices are implemented and technically reviewed by Codex:
  - C1a: [review R1](reviews/M3L7_C1A_RECORDS_REVIEW_R1.md);
  - C1b: [review R2](reviews/M3L7_C1B_SERVICE_REVIEW_R2.md);
  - C1c: [review R1](reviews/M3L7_C1C_CLI_REVIEW_R1.md);
  - C2a: [review R2](reviews/M3L7_C2A_INPUT_REVIEW_R2.md);
  - C2b: [review R3](reviews/M3L7_C2B_DISPLAY_REVIEW_R3.md), plus the native-browser walkthrough in [review R4](reviews/M3L7_C2B_DISPLAY_REVIEW_R4.md).
- **What has been run.** Every described-circuit result so far comes from fake providers or a mocked HTTP transport. No real described-circuit request has been made.
- **Not adopted.** LD-P29–LD-P36 and the Q-C1–Q-C4 dispositions remain **proposed**. They are not adopted by the team. Technical approval and the user's implementation authorization are not team adoption.
- **Spending.** No paid call is authorized. The optional C3 rehearsal still needs its own budgeted authorization under LD-D4.


### LD-D7 — Demo v1 workflow and US$20 local development ceiling (December 5, 2026)

**Status:** user-confirmed product requirements and budget amendment; implementation pending. **Authority:** the user's December 5 request for Name/Description with Advanced, a generated-result page with Back, exactly Describe/Mock/History primary pages, named History entries, and an initial US$20 instead of US$25. Recorded by Codex while preparing [M3_DEMO_V1_PLAN](milestones/M3_DEMO_V1_PLAN.md) for Claude Code. This is not faculty approval or team adoption of unreviewed schema/interface choices.

- **Navigation and input:** three primary tabs, **Describe**, **Mock**, **History**. Describe requires Name and Description; hardware Advanced options are optional. Generate leads to a dedicated progress/result view with Back to Describe; that detail view is not a fourth primary tab. Previous results belong in History/result views.
- **Readable history:** names are the primary labels. Keep unique internal IDs, original paths, hashes and stored evidence intact; ID details remain available secondarily. New labels must persist and be validated/escaped; legacy records need readable fallbacks.
- **Budget amendment:** replace LD-D4's **US$25 local aggregate development ceiling with US$20 for new paid work**. Retain **US$5/session** and **US$1/trajectory reservation**, the same persistent ledger, conservative unknown/open-reservation accounting, pricing/model/effort and execution gates. Previously committed estimates/reservations reduce the new remaining amount; no reset, deletion, relabelled refund or alternate ledger/session is authorized. A lower cap does not undo past spending.
- **Meaning and compatibility:** this is a local application spending ceiling, not a claim about an Anthropic account balance or cross-machine enforcement. Historical US$25 policy records retain their original meaning and must remain inspectable without being edited. New work must enforce US$20 even when presented with an old configuration; read compatibility is not authorization to spend under the old cap.
- **Current implementation:** the inspected default still uses US$25. This note changes the intended policy, not running code or provider-account settings. The change requires a reviewed implementation that separates current spending enforcement from historical-record validation.
- **Engineering choices:** the plan recommends versioned optional-interface input, one-call model selection of unspecified ports, deterministic host parsing and a preserved verified-adder example within Describe. These are implementation proposals for normal contract review, not already implemented features or user/faculty endorsement of a particular schema. User-described circuits remain generation-only until a separate verification contract exists.
- **Authorization boundary:** this task prepares the handoff for Claude; no application/test code, ledger, key or historical record is changed. No actual API request, account billing change, FPGA work, commit, push or tag update is authorized by this note. Existing completed review records remain historical evidence.
- **V1-A contract proposed (Claude Code, December 5, 2026):** [docs/contracts/demo_v1](contracts/demo_v1/README.md) proposes custom specification version "2" (label, declared or derived module identifier, declared or model-selected interface), task revision `u2` with one narrow empty-port acceptance in `check_task_spec`, prompt `rtl-custom-v2`, host re-derivation of model-selected ports from hash-bound candidate bytes, a v2 manifest `task_source`, the read-only `/jobs/<job_id>` view, History name fallbacks, and a split between the current US$20 new-run policy and historical US$25 record validation. Its twelve engineering choices (V1A-P1–P12) are **proposals pending Codex review**, not adopted decisions. Documentation only: no application, test, ledger, run or provider change, and no API request.
- **V1-B budget implemented (Claude Code, December 5, 2026):** new live runs, configurations and ledger reservations are now held to the US$20 total (`live_models.CURRENT_SPEND_POLICY`, the `SpendPolicy()` default; US$5/session and US$1/run unchanged). An older configuration asking for more is refused before any provider, ledger or file. Stored results recorded under the US$25 total are read under the separately named `HISTORICAL_SPEND_BOUNDS` and stay inspectable; that bound never authorizes new spending. The webpage shows a US$20 local project budget and disables paid starts when another US$1 cannot fit. The ledger needs no migration and was not changed; no run was edited. This supersedes this section's earlier "the inspected default still uses US$25" for the code. It is an implementer claim pending Codex review ([M3_DEMO_V1B_BUDGET_HANDOFF_R1](reviews/M3_DEMO_V1B_BUDGET_HANDOFF_R1.md)); no API request was made.
- **Demo v1 pages and acceptance (Claude Code, December 5, 2026; status note only):** the three-tab page (Describe, Mock, History), the Describe form with optional Advanced options, the verified example inside Describe, job and result pages and named History are implemented ([V1-D2 review R2](reviews/M3_DEMO_V1D2_PAGES_REVIEW_R2.md): approved with non-blocking issues, corrected scope). The V1-E acceptance handoff ([M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1](reviews/M3_DEMO_V1E_ACCEPTANCE_HANDOFF_R1.md); Codex review pending) adds a scripted headless-Chrome rehearsal with a fake provider, and one fix it found: the paid-confirmation boxes opt out of browser form restoration. No real Describe request has been made, and nothing here adopts the contract's §13 proposals for the team.
