# M2 Review R2: Pre-M3 Correction Batch

**Date:** November 22, 2026
**Milestone and round:** M2, pre-M3 correction batch, review R2
**Reviewer:** Claude Code
**Implementer:** Codex
**Reviewed handoff:** [M2_HANDOFF_R2.md](M2_HANDOFF_R2.md), addressing [M2_REVIEW_R1.md](M2_REVIEW_R1.md), the M2-E R1 review, the M2-F R2 source review, and FU-M1-1.

**Verdict: APPROVED WITH NON-BLOCKING ISSUES.** Every claimed correction is independently verified. No finding blocks the start of offline M3.

## 1. Independence and scope

**My prior involvement:**
- I authored M2-A to M2-D, including `generation_storage.py` and the `models.py` validators that this batch edits.
- I wrote the M2-F test sections in `tests/unit/test_providers.py` and `tests/integration/test_generate_cli.py`.
- I reviewed the M2-E controller and CLI and the M2-F replay source, and I wrote the M2-G acceptance handoff.

**How the verdict is scoped.** It covers **only Codex's diff in this batch**. I rebuilt an exact pre-batch snapshot from my session scratch files, whose hashes match the M2-G and M2-F review records:
- `cli.py` `7f824c98`, `controller.py` `d3ad604c`, `generation_storage.py` `4aa84e1b`, `models.py` `93170ac0`, `providers/replay.py` `a9afc644`;
- `tools/icarus.py` and `tools/simulation.py` as at HEAD;
- the four test files as at M2-G.

`diff -rq` of `src/` and `tests/` against that snapshot finds exactly the 11 files the handoff lists: seven application files and four test files. Nothing else changed. My code from earlier milestones is in scope only where this batch modified it. The verification probes below are fresh scratch scripts, not my earlier tests.

**Current hashes** (SHA-256 prefixes):

| File | Hash |
| --- | --- |
| `cli.py` | `f2ccf45b` |
| `controller.py` | `83657781` |
| `generation_storage.py` | `693bca88` |
| `models.py` | `b3720363` |
| `providers/replay.py` | `e7630be1` |
| `tools/icarus.py` | `86c0bf26` |
| `tools/simulation.py` | `17ceeec6` |
| `tests/integration/test_generate_cli.py` | `512d4c93` |
| `tests/unit/test_controller.py` | `bc12aeb2` |
| `tests/unit/test_providers.py` | `7b287aef` |
| `tests/unit/test_simulation_policy.py` | `d8ea7585` |

**Preserved:** `git diff --quiet HEAD` over `tests/fixtures/adder4`, `storage.py`, `local_fixtures.py`, `pyproject.toml` and the contract example JSON exited 0. HEAD is still `726ceaf`.

## 2. Executed commands and results

Environment: macOS, Python 3.14.6, pytest 9.2.0, Icarus Verilog 13.0, the existing `.venv`, and `PYTHONDONTWRITEBYTECODE=1`. `$R` is a new scratch directory created for this review.

| # | Command | Result |
| --- | --- | --- |
| C1 | `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp $R/full` | **880 passed** in 64.27 s. Matches the expected 880. |
| C2 | `PATH=/usr/bin:/bin` + the same command, with `--basetemp $R/no-icarus` | **827 passed, 53 skipped** in 20.09 s. Matches the expected count. All 53 skips are labeled "iverilog and/or vvp not found on PATH"; none has another reason. |
| C3 | Focused run of the seven new or changed tests, plus `test_cli_stops_at_terminal_stage_and_preserves_evidence` (12 cases) | **12 passed** |
| C4 | **Sensitivity.** The current test files run against the pre-batch `src/`, with `PYTHONPATH` set to the snapshot and the import location confirmed | 6 failed, 102 passed. The six failures are the unknown-case, output-parent, playback-provenance, Git, symlink-swap and same-basename tests. `test_replay_leaves_unconsumed_evidence_to_run_inspection` passes on both, as expected: it pins retained behavior. |
| C5 | Public CLI probes for item 1 and item 5 (section 3) | All as expected |
| C6 | `git_probe.py`: Git metadata scratch repositories (item 2) | All as expected |
| C7 | `replay_probe.py`: in-process probes for items 3 and 4 | **25 passed, 0 failed** |
| C8 | The commands-file block, extracted verbatim and run with `TMPDIR=$R/cmd-tmp /bin/bash <block>` (item 6) | Block exit 0; all six stored records as documented |
| C9 | **Descriptor leak check.** 1,200 replay calls: 300 valid, 300 with a symlinked attempt directory, 300 with a FIFO record, 300 with a missing path | Open descriptors: 4 before, 4 after |

**Not executed:**
- SIGHUP;
- non-POSIX platforms;
- concurrent rewrites other than the stat-to-open swaps below;
- live inference, model-generated RTL execution, benchmarks.

M3 was not started.

## 3. Item-by-item verification

### Item 1: CLI exit codes (M2E-R1-N1, N2). **Verified**

- **Change:**
  - `--case` now uses `choices=generation_registry.case_ids()` (`cli.py:114–115`).
  - `GenerationRun.create` wraps a non-`OutputExistsError` `OSError` from root creation in the new `OutputDirectoryError` (`generation_storage.py:95–96, 258–263`), and the CLI maps it to exit 2 (`cli.py:220`).
- **Probes:**

| Probe | Exit | Result |
| --- | --- | --- |
| `--case no-such-case` | 2 | argparse "invalid choice"; no output directory created |
| A regular file as the output parent | 2 | "cannot create output directory …"; the file's contents unchanged |
| A `chmod 500` parent | 2 | Same message |
| Replay with a file as the output parent | 2 | Same message |
| `--case provider-unavailable` (verify) | 3 | `provider_error` / `service_unavailable`, `unknown`; a complete run of six files |

### Item 2: Git metadata (M2E-R1-N3, N4). **Verified**

- **Change:**
  - The status query accepts truncated stdout, while HEAD still requires complete output (`controller.py:44–58`).
  - `rev-parse --show-prefix` must equal `src/verilog_copilot/` (`controller.py:52–53`).
- **Probes** (scratch repositories):

| Probe | Result |
| --- | --- |
| Clean repository | `dirty: false` |
| Wide status of 234,000 bytes, about 28 times the 8 KiB cap | `dirty: true` with the revision; git exited 0 |
| Installed package under `.venv/lib/python3.14/site-packages/verilog_copilot` inside an unrelated checkout | Revision and dirty both `None`; reason "outside its Git checkout layout" |
| A package at a different path inside a repository | `None` |
| The real workspace | `726ceaf…`, `dirty: true` |

- **Observation O-1.** A copy placed at `src/verilog_copilot/` inside some other repository reports that repository's revision. This is inherent to a layout check. `source_sha256` remains the code pin, as the handoff states. No action needed.

### Item 3: replay provenance and the execution boundary (M2F-R2-N2). **Verified**

- **Change:**
  - Generate-only mock playback now records the provenance stage as `failed` with category `provenance_blocked`, then finishes as `generation_only` (`controller.py:231–238`).
  - The `models.py` link rule `_generation_only_without_authority` (`:1072–1077`, used at `:1101` and `:1210–1214`) allows that exact combination only for untrusted mock playback.
  - "Provenance stage `ok` ⇔ origin present" is now unconditional.
- **Probes:** each probe below ran with a `subprocess.Popen` spy and real tools present.

| Scenario | Category / verdict | Provenance stage | Origin | Processes launched |
| --- | --- | --- | --- | --- |
| Mock replay, generate-only | `generation_only` / `unknown` | `failed`, `provenance_blocked` | none | 0 |
| Mock replay, verify | `provenance_blocked` / `unknown` | `failed`, `provenance_blocked` | none | 0 |
| Live replay, generate-only | `generation_only` | — | `model_generated` | 0 |
| Live replay, verify | `execution_policy_blocked` | — | `model_generated` | 0 |

- **Other results:**
  - Every run's `candidate.v` was saved, and every run inspects complete.
  - No `verification/` directory exists for the mock runs, and no `sim.vvp` or compile log for the live runs.
  - The exact playback record passes `check_attempt_links` and `check_one_shot_result`.
- **Near-misses, all rejected:** verify mode, a live original, provenance `ok` without an origin, and a direct mock provenance source.

### Item 4: replay containment, ID and boundary (M2-F race, D-5, M2F-R2-N1). **Verified**

- **Change:**
  - `_open_directory` opens the run root and each parent with `O_DIRECTORY|O_NOFOLLOW`, relative to the preceding directory descriptor.
  - The leaf is checked with `lstat` (via `dir_fd`), opened with `O_NOFOLLOW|O_NONBLOCK`, and re-checked with `fstat` (`replay.py:68–94`).
  - `ResponseSource.source_run_ref` is now the source `run_id` (`replay.py:240`).
  - The manifest's `replay_source` is always `null` (`generation_storage.py:217–218`).
- **Probes:**

| Case | Result |
| --- | --- |
| Symlink at the run root, `tasks/`, the attempt directory, `response.json`, `result.json`, `manifest.json` | Each refused as `replay_record_invalid` |
| FIFO, or a directory, in place of `response.json` | Refused |
| Record swapped to a symlink between the `lstat` and the `open`. My hook is on `os.open`, a different hook from the repository test's `os.stat`. | Refused, via `ELOOP` and the generic message |
| Record swapped to a FIFO between `lstat` and `open` | Refused, by the `fstat` re-check |
| New record's `source_run_ref` | Equals the original manifest `run_id` |
| Search of every file in the new run for the record path, the source root and its resolved form | No hits; manifest `replay_source` is `null` |

- **Consumed-record validation** is unchanged in behavior:
  - A 372-mutation type-swap fuzz over the four consumed records raised no exception.
  - No edit to `request.json`, and no edit to `response.json` beyond legal `latency_s` or `provider_request_id` values, was accepted.
  - Outcomes: 189 `replay_record_invalid`, 39 `replay_fingerprint_mismatch`, 144 `ok`. All 144 are unconsumed manifest/result fields or legal values.
- **`inspect_run` is the separate whole-run check.** Changing only the source's unconsumed `candidate.v` makes `inspect_run` incomplete, while replay still succeeds. This matches the documented boundary in `docs/ARCHITECTURE.md:108` and `README.md:204`.
- **Historical runs:** `runs/m2-mock-correct` and `runs/m2-replay` (whose `replay_source` is still a path) both inspect complete.

### Item 5: same-basename tool wrappers (FU-M1-1). **Verified**

- **Change:** `probe_version` takes `tool_name` and names logs `<tool_name>.version.*` (`tools/icarus.py:68–76`). `simulation.py:243` passes `iverilog` or `vvp`.
- **Public CLI probe:** two wrappers, both named `icarus-tool`, one executing `iverilog` and one executing `vvp`:

```
verify --task adder4 --rtl tests/fixtures/adder4/candidates/correct.v --iverilog <dir1>/icarus-tool --vvp <dir2>/icarus-tool
```

| | Exit | Version logs | Captured versions |
| --- | --- | --- | --- |
| **Current code** | 0 (`pass`, 256 checks) | Separate `iverilog.version.*` and `vvp.version.*`. The compiler banner is in iverilog stdout; the runtime banner is in vvp stderr. | Both recorded |
| **Pre-batch code** | — | Only `icarus-tool.version.*`; both probes reported the same stdout path, so the vvp probe overwrote the compiler's log | — |

- No trusted Verilog asset changed.

### Item 6: the corrected commands (M2G-R1-N1). **Verified**

The six commands in [M2_HANDOFF_R1_COMMANDS.md](M2_HANDOFF_R1_COMMANDS.md) ran unmodified, with fresh `mktemp` outputs under `$R/cmd-tmp`. The block exited 0. Every run inspects complete.

| Run | Category | Verdict | Detail |
| --- | --- | --- | --- |
| `mock-raw-correct` | `none` | `pass` | 256 checks |
| `mock-fenced-verify` | `none` | `pass` | 256 checks |
| `mock-fenced-generate-only` | `generation_only` | `unknown` | — |
| `replay-generate-only` | `generation_only` | `unknown` | `offline_replay` |
| `replay-second-hop` | `provider_error` | `unknown` | `replay_record_invalid` |
| `replay-wrong-model` | `provider_error` | `unknown` | `replay_fingerprint_mismatch` |

## 4. Disposition of earlier issues

| ID | Status | Evidence |
| --- | --- | --- |
| M2G-R1-N1 (implicit or missing outputs) | **Fixed** | Item 6 |
| M2G-R1-N2 (stale CONTRIBUTING and DECISIONS pointers) | **Fixed** | `CONTRIBUTING.md:25` now describes M2 as delivered and M3 as next. The `DECISIONS.md:324` M2-F note now cites acceptance instead of "awaiting review". |
| M2E-R1-N1 (unknown `--case` exits 3) | **Fixed** | Item 1 |
| M2E-R1-N2 (output-directory `OSError` exits 3) | **Fixed** | Item 1 |
| M2E-R1-N3 (dirty state lost above 8 KiB) | **Fixed** | Item 2 |
| M2E-R1-N4 (package-directory Git scope) | **Fixed** | Item 2, with observation O-1 |
| M2F-R2-N1 (unconsumed source fields) | **Closed as a documented boundary** | Behavior retained by design; documented in ARCHITECTURE and README; regression test pins it (item 4). |
| M2F-R2-N2 (provenance `ok` without origin) | **Fixed** | Item 3 |
| M2-F D-5 (absolute paths in replay records) | **Fixed for new records** | Item 4. Historical records keep their original fields. |
| M2-F path-check/open race | **Fixed within POSIX scope** | Item 4. Hashes still bind content; a mutable directory is not a transactional snapshot, as the handoff states. |
| FU-M1-1 (version-log collision) | **Fixed** | Item 5 |
| M2-E N5, M2-F D-4 | Already closed | Unchanged |

## 5. New findings

None blocks closing this batch, and none blocks offline M3.

| ID | Severity | File and line | Consequence | Recommended fix |
| --- | --- | --- | --- | --- |
| M2-R2-N1 | Minor (documentation consistency) | `docs/reviews/M2_HANDOFF_R2.md` ("Q06 remains a team decision"); `docs/DECISIONS.md` §8 and the Q06 row at `:68` | The handoff calls Q06 open. DECISIONS §8 records "initial offline planning defaults recorded at the user's direction", and the Q06 row points to them. Readers can't tell whether M3's repair triggers and budgets are adopted. I can't verify the user direction from the repository. §8 was outside this batch's listed corrections and was not reviewed technically. | Before the M3 implementation claim, have the team or user confirm §8's status. Then align the wording, either "adopted initial defaults; Q06 remains open for later revision" or "proposed". Don't change historical reports. |
| M2-R2-N2 | Minor (evidence interpretation) | `controller.py:231–238`; `models.py:1210–1214`; historical runs such as `runs/m2-replay`, the M2-G acceptance scratch runs, and earlier playback examples | Generate-only playback records written before this batch say provenance `ok` with no origin. They still inspect complete, because `inspect_run` checks layout and hashes, not record semantics, but they would not satisfy the new link rule. Later evaluation tooling that reads stage status alone could misread them. | No migration needed. Have M4 evaluation code treat `candidate.origin` and the category as authority, and note the vocabulary change in the M2 history. Alternatively, make the evaluation loader re-check `check_attempt_links`. |

**Observations, with no action required:**
- **O-1:** the Git layout heuristic, under item 2.
- **O-2:** a symlink swapped in at open time yields the generic "could not read a valid source run record" message instead of the containment message. The outcome code is correct.
- **O-3:** replay is POSIX-only (`replay.py:197–198`), consistent with the documented scope.

## 6. Verdict and M3 status

**APPROVED WITH NON-BLOCKING ISSUES.** All six requested items are verified with executed evidence. The full suite reproduces the handoff's counts exactly. Six of the seven new or changed regression tests fail on the pre-batch source, and the seventh intentionally pins retained behavior.

**Effect on offline M3:**
- **Non-blocking:** M2-R2-N1 and N2.
- **Before the M3 claim:** confirm the status of the Q06 defaults (M2-R2-N1). M3 depends on that decision anyway.
- **Still open as gates:** Q01 (named owners), Q02 (live provider access) and Q05 (isolation for model-generated RTL). The generated-RTL execution gate stays closed.

This review edited only this report, the review index and its ROADMAP ledger row. No application code, test, fixture, historical report or Git state was changed; nothing was committed or pushed, and M3 was not started.
