# M3 Live Demo L2b Implementation Handoff R1: Generate-Only Service, Storage, Spend Ledger and CLI

**Date:** November 28, 2026
**Slice:** live demo L2b ([plan](../milestones/M3_LIVE_DEMO_PLAN.md) §6, row L2), the generate-only path on top of the approved L2a adapter
**Implementer:** Claude Code
**Authorized by:** [M3L2A_ADAPTER_REVIEW_R3.md](M3L2A_ADAPTER_REVIEW_R3.md) §5 ("Claude can claim and implement L2b").
**Status:** claimed complete for review. This is implementer evidence, not an independent review (rule 11). Three new **proposals**, LD-P16 to LD-P18, are in [DECISIONS](../DECISIONS.md). They implement the adopted LD-D4 amounts without changing them, and none is adopted.

**Not done:**
- No paid or live API call, no real credential and no real DNS lookup.
- No model-generated RTL was executed: generate-only never starts an HDL tool.
- Nothing was installed, committed or pushed.
- No adapter, process-runner, UI, isolation or verify-mode change.
- Q02 account/data readiness, Q05 and G1 (AC13/AC14) remain open.
- The separately authorized live smoke run in the plan's L2 row has **not** been run.

**Correction to my earlier evidence (disclosure).** While rerunning suites for this slice, I found that zsh does not split an unquoted variable. Every pytest command where I passed the options as `$O` therefore received `-p no:cacheprovider -q -rs -W error::SyntaxWarning` as a single argument, so those options were **not** applied.
- **Affected:** the runs reported in [M3L2A_ADAPTER_HANDOFF_R3](M3L2A_ADAPTER_HANDOFF_R3.md) §4, whose "Options" line is overstated. This is confirmed: its retained `full.log` begins with pytest's `test session starts` banner, which `-q` would suppress. Handoff R2 used the same pattern, but its logs have since been removed from the scratch directory, so it cannot be checked; assume it is affected too.
- **Unaffected:** the pass and skip counts, because the options never select or deselect tests. Codex's reviews wrote the options out in full and reproduced the same counts.
- **Left behind:** no `.pytest_cache` exists in the repository (it would be gitignored anyway).
- **Unchecked as a result:** the `SyntaxWarning`-as-error check in my own runs.
- **Here:** every run in section 5 writes the options out literally. The historical handoffs are left unchanged.

A second scratch problem was found and fixed: the SDK-hiding stub from the L2a work had been deleted from the old scratch directory. A first "SDK hidden" run in this slice therefore actually had the SDK available, so its result is discarded. The stub was recreated and the run repeated.

## 1. Changed files

| File | Change | SHA-256 |
| --- | --- | --- |
| `src/verilog_copilot/live_ledger.py` | **New.** Persistent spend ledger and single-run lock (LD-P16) | `08a90c1f1873f538a76d4cf503abab2c48d975489d2a831b83aa3fc112a71390` |
| `src/verilog_copilot/live_storage.py` | **New.** Writer for the generate-only subset of the frozen live layout | `9dad692163d298bf4add1fce822c5145b22973e79071fb0edce53f5062ba3f2a` |
| `src/verilog_copilot/live_service.py` | **New.** `run_live_demo`, shared by the CLI now and the UI later | `5401057e097b838320cb1df0ac48dcf16a53d8e1acfb5a5fd095eeb95c60f5e4` |
| `src/verilog_copilot/cli.py` | `live-generate` subcommand, its handler and helpers, and docstring lines only (LD-P18) | `562b42d7d0bfa99755b4bca0a11d4448100989e5ec87452c781877dc637dc17b` |
| `src/verilog_copilot/live_models.py` | One `LIVE_ATTEMPT_FILES` entry, `"calls": "provider_calls.json"`, and its comment (LD-P17) | `d9550b0e831c57319135c968bf08ccf1f09549ecf9cf75f9924e84c48f1985c1` |
| `docs/contracts/live_demo_v1/README.md` | Layout item 1 names `provider_calls.json` and the L2b writer | `b2b36bd734dfd8c979005899a59613b023bb093c2ff484b23af93a401c821255` |
| `tests/unit/test_live_service.py` | **New.** 34 test functions, 42 cases | `9a2a79aec25b75ddd3ccddd9efe97050f4668993fccadcb7fbfb3e513c05a800` |
| `tests/unit/test_live_ledger.py` | **New.** 13 functions, 22 cases | `c98e5368b211e305d78b5206e7cc1b21bb4214cea8fb3e49cf203aec23767ba4` |
| `tests/unit/test_cli_live.py` | **New.** 10 functions, 14 cases | `6fb654a959a7c517ed5404bee57a155461ed11324209e22472ce255be1fd3121` |
| `docs/DECISIONS.md` | One appended block: LD-P16 to LD-P18, proposed | — |
| `docs/reviews/M3L2B_GENERATE_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | L2 status line and one handoff row; my claim row (released) and one dated sentence | — |

**Unchanged and byte-identical to what review R3 approved:**

| File | SHA-256 |
| --- | --- |
| `providers/anthropic.py` | `6b982558…` |
| `tests/unit/test_anthropic_provider.py` | `d17e3edc…` |
| `pyproject.toml` | `c1df0d1d…` |
| `tools/process.py` | `25bc1c19…` |

**Against Codex's 205-file R3 inventory** (`/private/tmp/capstone-m3l2a-r3-review.ooafiisq/after.json`), nothing was removed. Seven files differ:
- **Mine:** `cli.py`, `live_models.py`, the contract README, DECISIONS and ROADMAP.
- **Not mine:** `CONTRIBUTING.md` and `README.md` changed outside my claim. I did not edit or inspect them.

## 2. What the slice does

**Flow of `run_live_demo(config, *, session_id, provider, ledger_dir)`.** Each step is skipped once the run has stopped.

1. **Refusals with nothing written or reserved.** The run is refused here for:
   - an invalid config;
   - a spend reservation other than the adopted US$1, or pricing other than the reviewed snapshot. L1 only forbids *raising* the ceilings, so without this a config could set a 1 µUSD reservation and 1 µUSD/Mtok prices and the ledger would never trip. Lower ceilings stay allowed;
   - `verify_isolated` mode (refused until L4 and Q05);
   - an unsafe session ID;
   - a provider that is not a live, model-output adapter with call records;
   - an existing output path.
2. **Lock and reservation.** Take the ledger's exclusive lock, which raises `LedgerBusy` at once if it is held. Then durably reserve US$1. A session total of US$5 or an overall total of US$25 raises `BudgetUnavailable`, and no run directory is created.
3. **Run files.** Record the Git state (`collect_code_revision`), then create the run and write the live-tagged manifest (config snapshot, adapter, prompt, fingerprint, session ID, ledger entry ID, resolved ledger directory, reservation, pricing date, timing reserve), `public_task.json` and the request.
4. **Preflight,** in the order the L1 `preflight_state` rules assume:
   1. the prompt byte budget;
   2. at least `token_count_timeout_s` + 1.0 s left;
   3. the token count;
   4. a failed count (`token_count_failed`) or an over-limit count (`prompt_budget_exceeded`);
   5. an inference timeout of min(90 s, time left − 1.0 s), which must be at least 10 s.
5. **Inference.** A response that is not a valid live response for this request becomes an `internal_error` response.
6. **Evidence and outcome.** Write `provider_calls.json` and `response.json`. Then run extraction, the interface check and the admission screen (the same `rtl` helpers as the offline controller). Write `candidate.json` (an M3 `RepairCandidate` with `live_response` provenance) and `candidate.v`. Publish the `LiveResult` last, after `check_live_result` and an on-disk inventory and re-hash.
7. **Close the reservation** from the adapter's call records, then release the lock. If closing fails after `result.json` is published, the run is still returned, with a `ledger_warning`; the entry stays `reserved` and counts in full. The CLI prints the warning and exits with the verdict's code.

**Origin.** As in the offline controller, the origin is recorded at the provenance stage. For live output it is always `model_generated`; no registry lookup runs. A live response whose bytes exactly equal the reviewed `fenced-correct` mock case is stored `model_generated`, with no reviewed-fixture evidence (tested).

**Closing a reservation (`_charge`):**
- **Settled at the usage estimate:** every sent inference record reports input and output tokens. Token counts are not priced.
- **Settled at 0:** no inference request was attempted, or the inference record shows `sdk_calls == 0`. The adapter sets that field to 1 just before it opens the stream, so 0 means nothing left the process.
- **Ambiguous otherwise:** the full US$1 keeps counting. This covers HTTP errors, refusals, timeouts and malformed streams after a sent request.
- **After a non-cancellation error** (for example, a storage failure), the reservation is closed the same way before the error propagates. If closing it fails, the original error is not masked, and the entry stays `reserved`.
- **After cancellation** (KeyboardInterrupt or a termination signal), the reservation stays `reserved` and counts in full.

**Ledger (`live_ledger.py`, LD-P16):**
- **Lock:** `flock(LOCK_EX | LOCK_NB)` on a separate `live_run.lock`, never the ledger file, because the ledger is replaced on every write. The lock is held for the whole trajectory and released by the kernel if the process dies (tested with a real second process).
- **Writes:** temp file, fsync, `os.replace`, then a directory fsync.
- **Reads:** at most 1 MiB, opened with `O_NOFOLLOW`, regular file only, parsed with the existing strict JSON parser (`repair_storage.parse_strict_json`) and checked entry by entry.
- **Failure:** any problem is a `LedgerError` that stops every run, and the file is left untouched.

**Storage (`live_storage.py`):**
- **Writes:** exclusive publication (temp file, fsync, hard link) inside the run root, within the artifact budget, hashing the published bytes.
- **Credential scan:** records the application authors (manifest, task, request, call records) are scanned for credential-like text. Model text is stored as received; the result is scanned by `check_live_result`.
- **Result:** published last. It must list exactly the files written, and the disk must hold exactly those files, unchanged.
- **No reader:** the live reader is L4 work. The existing offline inspectors (`inspect_run`, `inspect_repair_run`) refuse a live run (tested), so the contract README's item 3 holds without any change to them.

**Command (`live-generate`, LD-P18):** `verilog-copilot live-generate --config FILE --session ID [--ledger-dir DIR] --allow-paid-call`.
- **Before anything happens:** without `--allow-paid-call` it refuses before reading the ledger or creating anything.
- **Config:** at most 64 KiB, strict JSON, then `load_live_config`.
- **Default ledger:** `~/.verilog-copilot/live`. Tests always override it, and the real directory was verified absent before and after every run.
- **Exit codes:**

  | Case | Exit code |
  | --- | --- |
  | Candidate saved, verdict unknown (like offline generate-only) | 3 |
  | Provider failure | 3 |
  | Storage failure | 3 |
  | Definite extraction, interface or admission rejection | 1 |
| Completed run whose reservation could not be closed (warning printed) | the verdict's code |
  | Refused before any request | 2 |
  | Interrupted (the message says the reservation stays open) | 130/143/129 |

## 3. Acceptance mapping (review R3 §5 and the plan's L2 row)

| Requirement | Evidence (test) |
| --- | --- |
| Generate-only success with stored, bounded evidence | `test_generate_only_success_through_the_real_adapter`. Real adapter and SDK over a mock transport: exactly two requests (count, then messages); the full file set; a valid `LiveResult`; usage 12/34; estimate 728 µUSD; ledger settled at that estimate; a live-tagged manifest with a valid code-revision record. |
| Missing key | `test_missing_key_stops_before_any_request_and_settles_at_zero` (no request reaches the transport; the call record shows `missing_credentials` with `sdk_calls` 0), and `test_the_real_adapter_without_a_key_sends_nothing` through the CLI and the production factory. |
| Normalized count failures | Count HTTP 429 and malformed count JSON give `token_count_failed` with no inference request. An over-limit count gives `prompt_budget_exceeded`. |
| Normalized inference failures | HTTP 429, HTTP 529, refusal, a malformed stream and the inference deadline all give `provider_failure`, with an ambiguous reservation, the failure kind in `provider_calls.json`, and the error-body sentinel absent from every file. |
| Cancellation | A `KeyboardInterrupt` mid-stream propagates. No `result.json` is written, the reservation stays `reserved`, and the lock is released. The CLI exits 130 and reports the open reservation. |
| Sanitized, secret-free evidence | The fake key's bytes appear in no run file and not in the ledger. `secret_like_problems` is empty for every file. Credential text in an authored record is refused by storage. |
| No HDL tool invoked | An autouse guard makes `find_tools` and `simulation.verify` raise, and rejects any `Popen` of `iverilog`/`vvp` by argv. Only `git` (code revision) starts. A policy-violating candidate is saved and never executed. |
| No trusted origin invented | Reviewed-fixture bytes from the live model stay `model_generated`; the revert making them `team_authored` is caught (section 4). |
| Spend controls | A config cannot weaken the reservation or pricing (three variants refused before any request or ledger file), while lower ceilings work. Session ceiling (US$5, open and ambiguous entries count in full), development ceiling (US$25 across sessions), a settled run counting only its estimate, a lower configured ceiling, one reservation per run, refusal before any request or directory, the reservation on disk before the first request, a corrupt/oversized/foreign-version/symlinked ledger refused and untouched, and the lock held in-process and across processes. |
| Timing reservations | No count without `token_count_timeout_s` + 1.0 s left; no inference without 10 s; the inference timeout capped at time left − 1.0 s (with 50 s left, 49 s). Durations are recorded as measured. |
| Regressions | The L2a adapter suite (137) and the L1 contract suite run unchanged in the full suite. The L1 example byte-equality tests still pass after the layout amendment. |

## 4. Single-safeguard reverts

`$S/reverts.py` (`S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/l2b`) removes one safeguard at a time in a copy of the tree, `$S/tree`. That copy includes `docs/` for the contract examples and is not a Git checkout. Each removal runs the three new files plus `test_live_models.py`, which is 324 cases unmodified, all passing. Results are in `$S/reverts.txt`.

**All 28 removals were caught:**

| Removed safeguard | Failures |
| --- | --- |
| Session ceiling | 4 |
| Development ceiling | 1 |
| Single-run lock | 4 |
| Corrupt ledger fails closed | 3 |
| Ledger version check | 1 |
| Reservation durable before requests | 37 |
| Ambiguous when usage is unknown | 6 |
| `sdk_calls == 0` means not sent | 1 |
| Close the reservation on error | 1 |
| Cleanup does not mask the error | 1 |
| Prompt byte budget | 1 |
| Time for a token count | 1 |
| Minimum inference time | 1 |
| Inference timeout capped by time left | 2 |
| Over-limit count stops | 1 |
| Failed count stops | 4 |
| Response envelope check | 1 |
| Origin never `team_authored` | 16 |
| `verify_isolated` refused | 1 |
| Output path refused before reserving | 1 |
| Call evidence written | 6 |
| Storage credential scan | 1 |
| Storage disk inventory | 1 |
| Result lists every written file | 1 |
| Reviewed pricing required | 1 |
| Adopted US$1 reservation required | 1 |
| A post-publication ledger failure keeps the run | 2 |
| `--allow-paid-call` required | 1 |

**How the matrix was fixed during development:**
- **Empty baseline at first.** The first matrix used a tree without `docs/`, and one test required a Git revision, so the baseline itself had 13 failures. I copied `docs/` and changed that test to validate the revision record's shape with `check_code_revision`, so it now passes outside a Git checkout too.
- **Weak tests replaced.** A first "result lists every file" row was uncaught, and a first "reserve before requests" row was a weak mutation. Both were replaced by direct tests (`test_storage_refuses_a_result_that_omits_a_written_file`, `test_the_reservation_is_on_disk_before_the_first_request`) and the matrix rerun.

- **Scratch-tree sync.** After the pre-review corrections, a first rerun used a scratch tree with stale copies of `live_service.py` and `cli.py`, which inflated every row. I synced the tree, confirmed the 324-case baseline passes, and reran. The table shows that run.

**Not exercised by any test:** the directory fsync, the `O_NOFOLLOW` open of the lock file, and the 1 MiB write-side bound.

## 5. Executed commands and results

**Environment:**
- macOS, Python 3.14.6, pytest 9.2.0, Icarus 13.0.
- The existing `.venv` (`anthropic` 2.13.0, `httpx2`/`httpcore2` 2.16.2). Nothing installed.
- `PYTHONDONTWRITEBYTECODE=1`.
- `S` as in section 4. `H=$S/sdk-hidden`, whose `anthropic/__init__.py` raises `ImportError`.

Every command spells out `-p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp "$S/<name>-tmp"`.

| Selection | Result |
| --- | --- |
| Whole suite (`--junitxml=$S/full.xml`) | **1896 passed**, 429.0 s (the machine was heavily loaded; an earlier run took 121 s) |
| Whole suite, `PATH=/usr/bin:/bin` | **1805 passed, 91 skipped**. Every skip is "iverilog and/or vvp not found on PATH". |
| Whole suite, `PYTHONPATH=$H` | **1772 passed, 124 skipped**. Every skip is "optional Anthropic SDK ('live' extra) not installed". |
| The three new files, `PYTHONPATH=$H` | **62 passed, 16 skipped**. The ledger, CLI and fake-provider service tests run without the SDK. |
| The three new files | **78 passed**, 5.5 s |
| After the runs | `~/.verilog-copilot` does not exist; no `.pytest_cache` in the repository; 0 HDL or lookup processes left. |

**What changed in the counts:**
- **+78 with Icarus** (1818 → 1896), and +78 without Icarus (1727 → 1805). The Icarus skip count is unchanged.
- **With the SDK hidden,** the skip count rose by 16 (108 → 124): the SDK-dependent service tests.

## 6. Limitations

- **The ledger is an application control:**
  - it cannot see other use of the account;
  - deleting `spend_ledger.json` resets it;
  - provider billing limits must be configured separately (LD-D4 already says so).
- **Ambiguous reservations are permanent for now.** There is no reviewed tool or procedure to resolve them, so each keeps counting US$1. With LD-D4 values, five ambiguous runs exhaust a session and 25 exhaust the development budget.
- **The ambiguity rule is deliberately conservative.** An HTTP 4xx/5xx or a refusal probably costs nothing, but counts in full until it is resolved.
- **A different `--ledger-dir` starts a separate ledger** with its own lock and budget, so "one active run" and the ceilings hold per directory. The manifest records which directory governed each run.
- **Platform:** POSIX only (`fcntl`). Linux was not tested.
- **One trajectory per lock:** a session ID is whatever string the operator passes, with no registry of sessions.
- **The 1.0 s stage reserve and the 10 s inference minimum** are engineering proposals, not measurements.
- **Untested until an authorized smoke run:** live service behaviour, real usage figures and pricing. The pricing snapshot is dated November 23, 2026 and must be rechecked before use.

## 7. Next step and ownership

The ROADMAP claim "M3 live demo L2b — generate-only service, storage, spend ledger and CLI" is **released**. Next is Codex's independent review, `M3L2B_GENERATE_REVIEW_R1.md`.

**Waiting on other gates:**
- **The live text-only smoke run:** needs Q02 readiness and its own explicit authorization.
- **L3:** needs Q05 qualification.
- **L4 and L5:** need those reviews.
