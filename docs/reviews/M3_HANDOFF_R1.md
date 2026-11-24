# M3 Milestone Handoff R1: Software Acceptance Evidence (M3-F, AC1–AC12)

| | |
| --- | --- |
| **Date** | November 23, 2026 |
| **Milestone** | M3, bounded simulation-guided repair; slice M3-F (acceptance), software part |
| **Implementer of this handoff** | Claude Code |
| **Addresses** | [M3 plan §8](../milestones/M3_PLAN.md#8-acceptance-matrix), criteria M3-AC1 to M3-AC12. Also refreshes current documentation, as [M3E_CLI_REVIEW_R2](M3E_CLI_REVIEW_R2.md) §4–5 asked. |
| **Companion** | [M3_HANDOFF_R1_EVIDENCE.md](M3_HANDOFF_R1_EVIDENCE.md): the per-criterion test sets, the probe source and the full probe output |
| **Status** | Implementer evidence only. **M3 is not complete.** AC13/AC14 (physical FPGA) have not started; they depend on Q11. An independent reviewer must execute the checks and save `M3_REVIEW_R1.md`. |

## 1. Authorship and independence

Claude Code authored the M3 application code and tests for slices A–E and their corrections. Codex reviewed every slice and authored none of the M3 application code; it wrote the M3 plan. Codex is therefore independent of the software under review here.

| Slice | Approved review |
| --- | --- |
| M3-A records and policy | [R2](M3A_CONTRACTS_REVIEW_R2.md) |
| M3-B feedback and prompt | [R2](M3B_FEEDBACK_REVIEW_R2.md) |
| M3-C sequences and scripted provider | [R1](M3C_SEQUENCES_REVIEW_R1.md) |
| M3-D storage and inspection | [R3](M3D_STORAGE_REVIEW_R3.md) |
| M3-E1 controller | [R2](M3E_CONTROLLER_REVIEW_R2.md) |
| M3-E2 CLI | [R2](M3E_CLI_REVIEW_R2.md) |

Each is **APPROVED WITH NON-BLOCKING ISSUES** for offline reviewed fixtures.

## 2. Changed files

This handoff changes no application code, tests, fixtures, registry or DECISIONS.

| File | Change |
| --- | --- |
| `docs/reviews/M3_HANDOFF_R1.md` | New (this file). |
| `docs/reviews/M3_HANDOFF_R1_EVIDENCE.md` | New: test sets, probe source and probe output, reproduced verbatim so that they survive scratch cleanup. |
| `README.md` | One current-M3 paragraph at the top of "Testing and verification". The dated history below it is kept. |
| `docs/milestones/M3_PLAN.md` | The header status line, the last sentence of §7's slice paragraph and the first sentence of §9: these said M3-A "awaits review". |
| `docs/ROADMAP.md` | One dated M3-F status paragraph, plus my claim row, now released. |
| `docs/reviews/README.md` | One status line and one handoff row. |

All probe output went to fresh scratch directories outside the repository. The `runs/` directory was not touched.

**Source preserved** (SHA-256 prefixes; each equals its approved review):

| File | SHA-256 prefix |
| --- | --- |
| `repair_models.py` | `32b7427e` |
| `feedback.py` | `8837d918` |
| `repair_prompts.py` | `a22dea6a` |
| `benchmarks/repair_sequences.py` | `3a40f08c` |
| `providers/repair_mock.py` | `9719fe1a` |
| `repair_storage.py` | `e73462ec` |
| `repair_controller.py` | `0edf690d` |
| `cli.py` | `a85dcc97` |
| `controller.py` | `83657781` |
| `models.py` | `b3720363` |
| `tests/integration/test_repair_cli.py` | `f8d3cac4` |

Against HEAD, `git diff --quiet HEAD` exits 0 for `tests/fixtures`, `storage.py`, `pyproject.toml` and `tools/process.py`.

### Correction to an earlier handoff

[M3E_CLI_HANDOFF_R2](M3E_CLI_HANDOFF_R2.md) §1 says that `git diff --quiet HEAD` over `tests/fixtures`, `src/verilog_copilot/tools`, `storage.py` and `pyproject.toml` "exited 0". **That was wrong for `src/verilog_copilot/tools`, and I did not check the output before writing it.** Rerun today:

- `tools/icarus.py` and `tools/simulation.py` differ from HEAD (4 insertions, 5 deletions). Their hashes, `86c0bf26` and `17ceeec6`, equal those approved in [M2_REVIEW_R2](M2_REVIEW_R2.md) for the pre-M3 correction batch. So M3 did not change them; they are not yet committed.
- `tools/process.py` equals HEAD.
- The other three paths exit 0.

The historical handoff is left unchanged, as the review rules require.

## 3. Environment and suite results

**Environment:** macOS (Darwin 27.2.0), Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0, the existing `.venv`. Options are `-p no:cacheprovider -rs -W error::SyntaxWarning` with `PYTHONDONTWRITEBYTECODE=1` and a fresh `--basetemp` under the session scratch directory. Process-table access (`ps`/`pgrep`) was available.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest <options>` | **1434 passed** in 107.99 s |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest <options>` | **1343 passed, 91 skipped** in 38.33 s. 0 skips have any reason other than "iverilog and/or vvp not found on PATH". |
| M1/M2 tests alone (`tests` with the 8 M3 test files passed to `--ignore`) | **880 passed** with Icarus; **827 passed, 53 skipped** without. These are exactly the counts from the pre-M3 baseline review ([M2_REVIEW_R2](M2_REVIEW_R2.md)). |
| `pgrep -lf "vvp -n"` after all runs | Nothing left running |

M3 adds 554 tests, collected from the 8 M3 test files. Per-criterion test sets were each run on and off; all exited 0 with no nonstandard skips (companion §1).

**Probes** (companion §2–3) ran from the repository root with Icarus on `PATH`, into a fresh empty scratch directory:

| Part | Evidence type | What it does |
| --- | --- | --- |
| **A/B** | REAL | Runs the public `repair` CLI for all 12 sequences into fresh directories, then checks each saved run: attempt indexes, parents, candidate and verified-copy hashes, which stages ran, repeats, provider usage and retries, and inspection. |
| **C** | Scan | Searches every provider-visible stored file for private terms, with a positive control on private evidence. |
| **D** | REAL plus a spy | A spy around the production `RepairMockProvider` inside `run_repair`, with real verification, records every request object the provider receives. |

**Evidence labels used below:**
- **REAL:** public CLI or production defaults with real Icarus.
- **OFFLINE:** a synthetic verifier record or a pure policy test.
- **DOUBLE:** an explicitly injected test double. The double is named each time.

## 4. Per-criterion evidence

### AC1: the wrong-behavior fixture is repaired with sanitized feedback, and lineage agrees. **Met (REAL)**

- **Tests:** 35 passed with Icarus; 14 passed and 21 skipped without.
- **Probe, `wrong-behavior-then-correct`:**
  - Attempt 0 has a real `test_mismatch`: compile ok, simulation ok, checker 256 checks and 120 errors.
  - Attempt 1 was produced from feedback of category `test_mismatch` with 1 entry, which carries counts only. It passes **256/256 with 0 errors**.
  - Indexes are 0 and 1. Attempt 1's parent is attempt 0's candidate ID. Each `candidate.v` and its verified copy hash to the recorded `candidate_sha256`.
  - Exit 0, `passed`, and the run inspects complete.
- **Sanitization:** see AC7. The repair request held no private term.

### AC2: the syntax-error fixture is repaired without simulating the broken candidate. **Met (REAL)**

- **Tests:** 39 passed with Icarus; 14 passed and 25 skipped without.
- **Probe, `syntax-error-then-correct`:** attempt 0 has compile `failed` and simulation **`not_run`**. Attempt 1 is built from `compile_error` feedback with 2 entries; it compiles and passes 256/256. Exit 0.
- **Same pattern elsewhere:** in `cycle-back` and `exhausted-one-repair`, every `compile_error` attempt has simulation `not_run`.

### AC3: call and repair counts. **Met (REAL, plus one labeled DOUBLE)**

- **Tests:** 100 passed with Icarus; 88 passed and 12 skipped without.
- **Probe (REAL):**
  - `pass-first`: 1 call.
  - Both repaired sequences: 2 calls and 1 repair.
  - `cycle-back`: 3 calls and 2 repairs, which is the default maximum.
  - All 12 runs have `transport_retries` 0.
  - **Provider failures are counted:** `provider-failure-initial` is 1 call; `provider-failure-on-repair` is 2 calls and 1 repair.
  - **The spy confirms the counts:** the provider received exactly `provider_calls` requests in every sequence.
- **Never more than three calls:**
  - `RepairLimits` refuses a raised limit (`test_limits_cannot_be_raised`).
  - Sequences never reach an unscripted attempt.
  - **DOUBLE:** default-limit exhaustion stops after exactly 3 calls. The double provider returns three distinct compilable wrong designs, a double trust function grants them, and a double verifier returns `test_mismatch`. This follows the user's M3C-R1-N1 decision.

### AC4: outcomes that are not repaired trigger no repair call, and verification never runs untrusted content. **Met, with two parts covered below the CLI**

- **Tests:** 56 passed with Icarus; 31 passed and 25 skipped without.
- **REAL, through the CLI:** each of these is 1 call with no `generate_repair`. The spy confirms this for the five sequences; the missing-tools case comes from its CLI test:

| Sequence or case | Final outcome | Verified? |
| --- | --- | --- |
| `provider-failure-initial` | `provider_error` | Not verified |
| `timeout-not-repaired` | `simulation_timeout`, simulation status `timeout` | Yes |
| `extraction-error-not-repaired` | `extraction_error` | Not verified |
| `interface-mismatch-not-repaired` | `interface_mismatch` | Not verified |
| `policy-violation-not-repaired` | `candidate_policy_violation` | Never compiled |
| Missing tools (`test_missing_tools_is_unknown_and_inspects_complete`) | `missing_tool` | Not verified |

  - `provider-failure-on-repair` stops after its failed repair call; no third call is made.
- **Provenance block (DOUBLE, plus a REAL process spy):** not reachable through the CLI, because the scripted provider returns only pinned registry bytes.
  - A double provider returns another case's bytes or a changed byte. With registry trust, both end `provenance_blocked` with no verifier call.
  - With real Icarus, a `Popen` spy sees no process launched.
  - `test_reviewed_trust_requires_both_the_pinned_response_and_the_reviewed_candidate` checks each trust gate on its own.
- **Unknown checker outcome (OFFLINE policy):** no reviewed fixture produces `checker_inconclusive`. The repairability table marks every category other than `compile_error` and `test_mismatch` non-repairable, `checker_inconclusive` included (`repair_models.py:240–245`). `test_repairability_table_decides_every_category_explicitly` checks this.
- **Untrusted content is never executed:**
  - Verification runs only after per-attempt registry trust.
  - M1's origin gate still blocks model-generated RTL.
  - The policy-violation candidate stops at the M1 screen before compilation.

### AC5: repeats and cycles stop before compiling, and exhaustion keeps the earlier failures. **Met (REAL)**

- **Tests:** 60 passed with Icarus; 36 passed and 24 skipped without.
- **Probe:**
  - **`repeat-wrong-behavior`:** attempt 1 has the same hash as attempt 0 and a distinct candidate ID. It is halted as `repeated_candidate` and has **no `verification/` directory**.
  - **`cycle-back`:** attempt 2 repeats attempt 0's hash, after a `compile_error` at attempt 1. It also has a distinct ID and no verification.
  - **`exhausted-one-repair`:** `repair_budget_exhausted`, keeping both earlier completed failures: `test_mismatch`, then `compile_error`.
- **Storage refusal:** `test_repeated_bytes_cannot_be_verified_again` shows storage refuses to verify repeated bytes.

### AC6: deadline, prompt, feedback, capture and artifact budgets are enforced. **Met (OFFLINE or DOUBLE with bounded stubs, plus REAL capture tests)**

- **Tests:** 42 passed with Icarus; 41 passed and 1 skipped without.
- **Deadline (clock double):**
  - between attempts;
  - before verification, using the 104 s reservation that includes cleanup;
  - after request preparation, where the request is stored and never sent.
- **Prompt space:** a request over the budget is stored and never sent (`prompt_budget_exceeded`).
- **Feedback:**
  - diagnostic entry and byte caps under floods;
  - clipping of long messages;
  - the UTF-8 byte bound counts encoded bytes;
  - invalid UTF-8 and input truncation are reported;
  - the feedback-budget floor (M3-P9) is enforced at preflight.
- **Per-stream capture (M1):**
  - `test_output_is_bounded_while_running`;
  - `test_nonterminating_simulation_times_out_with_bounded_logs`, which is REAL.
- **Artifact budget:**
  - the exact stage and total boundaries;
  - the terminal reserve;
  - verification evidence counts against the budget;
  - oversized evidence is refused and not recorded;
  - an undersized budget leaves a real run incomplete, not passed.
- **Earlier evidence is kept and nothing counts as a pass:** budget halts keep the earlier completed attempts, and `final_outcome` reports only a verified pass as a pass.
- **Limits, unchanged from E1:**
  - the 104 s figure is a start-time reservation, not a hard timer inside M1;
  - the artifact check uses an estimate that includes a `sim.vvp` allowance;
  - storage refuses oversized evidence only after it is written, so it is not a disk sandbox.

### AC7: the provider sees no private material. **Met for the reviewed fixtures (REAL spy, scan and tests)**

- **Tests:** 49 passed with Icarus; 45 passed and 4 skipped without. They cover:
  - hostile diagnostic text;
  - private scope clauses;
  - absolute paths;
  - short private names matched as tokens;
  - real-Icarus compile logs that mention the trusted testbench;
  - the provider-view allowlist;
  - import boundaries;
  - the mock having no network or subprocess access.
- **Spy (Part D):** across the 12 sequences, the provider received 19 requests. Each full request object and its `provider_view()` were searched for the 25 terms of the CLI scan plus that spy run's own nonces. **0 hits.**
  - **The terms:** the testbench's absolute path, relative path and name; `tb_adder4`; `checker_nonce`; `CHECKER_RESULT` and `CHECKER_MISMATCH`; the repository root and probe root; `/Users/` and `/private/tmp`; four testbench source lines; and the run's nonces.
  - **Keys in the provider view:** `attempt_index`, `feedback`, `max_response_bytes`, `previous_candidate_text`, `prompt_text`, `prompt_version`, `request_id`, `settings` and `task`.
- **Stored-file scan (Part C):** 38 provider-visible files (`public_task.json`, `request.json`, `feedback.json`) across the 12 CLI runs: **0 hits.**
- **Positive control:** the same search over private evidence (`verification.json` and the simulator stdout logs) found 19 of the 24 terms. The empty result above is therefore real.

### AC8: references resolve, tampering and contradictions are refused, and outputs are never overwritten. **Met (OFFLINE and REAL)**

- **Tests:** 158 passed with Icarus; 154 passed and 4 skipped without. They include the whole storage suite plus lineage and result-contradiction validators. Covered:
  - missing, extra, changed and symlinked files;
  - consistently rehashed tampering;
  - cross-run and out-of-order attempts;
  - contradictory results;
  - hostile JSON and type-swap fuzzing;
  - FIFOs;
  - unencodable text;
  - an existing output or an unusable parent, which is left untouched;
  - an interrupted run inspects incomplete.
- **Probe:** all 12 CLI runs inspect complete, and every recorded hash resolves to its file.

### AC9: interruption leaves partial evidence, no completed pass and no running tool children. **Met on macOS (REAL)**

- **Tests:** 17 passed with Icarus; 12 passed and 5 skipped without.
- **Real CLI signal tests:**
  - The test driver waits until it sees `vvp` among the CLI's descendants, then sends SIGINT or SIGTERM.
  - Exit 130 or 143, no `result.json`, partial evidence kept, and no recorded descendant still alive.
  - The saved-state messages are checked separately (E2 R2).
- **Storage interruption:**
  - during publication: no temp file is left;
  - between trajectory and result: the run inspects incomplete.
- **Capture or storage failures keep their classification:**
  - a version-probe capture failure blocks before compiling;
  - a simulation log write failure cannot pass;
  - oversized evidence is refused.
- **Not exercised:** Linux, SIGHUP and a second signal.

### AC10: M1/M2 behavior and regressions are preserved. **Met**

- **Full suite:** 1434 passed with Icarus; 1343 passed and 91 skipped without.
- **M1/M2-only:** 880 passed; 827 passed and 53 skipped without Icarus. These are identical to the pre-M3 baseline. The set includes the M1 `verify` and M2 `generate` CLI tests and the replay gate tests.
- **M3 guard tests** (4 passed in both environments):
  - generation schema 1 still refuses later attempts;
  - the closed case registry is unchanged;
  - storage primitives are the approved version;
  - `verify`, `generate` and `repair` are all registered.
- **Fixtures and source:** `tests/fixtures` equals HEAD. The `cli.py` repair additions were shown to leave the pre-E2 commands unchanged (E2 R1/R2 reconstruction).

### AC11: CLI examples run in fresh directories with real verdicts and stop reasons. **Met (REAL)**

- **Tests:** 27 passed with Icarus; 12 passed and 15 skipped without.
- **Probe:**
  - All 12 sequences ran through the public CLI into new directories and reproduced their reviewed stop reasons and exit codes.
  - The initial failure, the repair, the final trusted verdict and the stop reason are visible in each saved run.
  - Every stored response has `usage: null`. No token, cost or model-accuracy figure is reported anywhere.
  - The README labels these as reviewed canned responses, not model repairs.

### AC12: implementation handoff and independent review. **Implementer part met; independent review pending**

This file and its companion list the files, commands and results, artifacts and limitations. `M3_REVIEW_R1.md` is Codex's to write.

### AC13–AC14: physical FPGA. **Not started**

No board, toolchain or build host has been selected or qualified (Q11; Basys 3 is a recommendation only, under P10). No hardware evidence exists, and none is claimed. Full M3 acceptance requires both criteria.

## 5. Carried items

| Item | State |
| --- | --- |
| M3-P9, the feedback-budget preflight | Implemented and reviewed. Still **proposed** in DECISIONS; team adoption is not recorded. |
| M3C-R1-N2, static sequence field typing | **Deferred**, minor, for the closed registry. |
| M3C-R1-N1, default-limit exhaustion | Covered by a labeled controller double plus real one-repair CLI exhaustion (user decision). |
| Parent-path race (M3-D) | Disclosed, unchanged and not exploited. |
| The ROADMAP §1 "Progress" table, dated November 8 | Historical. It still lists M2 as "Not started". Outside this claim; a team or reviewer decision whether to refresh it. |

## 6. Limitations

- **Offline scope:** everything here is offline evidence for the closed `adder4` registry with reviewed canned responses. It is not a model baseline, a model repair result, benchmark evaluation or a checkpoint completion.
- **Execution gate:** model-generated RTL remains blocked from execution (Q05). Live providers remain gated by Q02.
- **Platform:** results come from one macOS host. Linux, SIGHUP, a fresh dependency install and a clean checkout were not tested in this round.
- **Probes:** Part D's spy and the per-criterion sets were run by the implementer and are not independent.

## 7. Next step

1. Codex independently reviews AC1–AC12 against this evidence and saves `M3_REVIEW_R1.md`, recording AC13/AC14 as not started.
2. M3-HW needs a team decision on Q11: board/part, toolchain and licence, build/programming host, and the hardware owner. Then Claude Code can claim the board smoke test (AC13), followed by core integration (AC14).
3. My ROADMAP claim is released.
