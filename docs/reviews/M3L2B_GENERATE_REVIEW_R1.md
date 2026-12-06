# M3 Live Demo L2b Independent Generate-Only Review R1

**Date:** November 28, 2026  
**Milestone / round:** M3 live demo, L2b generate-only service/storage/spend ledger/CLI, R1  
**Reviewer:** Codex; independent of this slice's implementation and submitted tests  
**Verdict: CHANGES REQUIRED.** Two Important findings, **M3L2B-R1-I1** and **M3L2B-R1-I2**, must be corrected before relying on this path for paid runs or dependent live integration. Minor **M3L2B-R1-N1** can be fixed with the same batch or explicitly deferred. No Critical finding or model-RTL execution bypass was found.

Reviewed [Claude's handoff](M3L2B_GENERATE_HANDOFF_R1.md), the [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md), shared project contracts and [L2a R3 review](M3L2A_ADAPTER_REVIEW_R3.md). This is review-only: application code, tests, trusted fixtures, configuration and historical reports/handoffs were not modified. No dependency installation, real credential, paid/live API request, generated-RTL execution, commit, push or tag change occurred.

## 1. Scope, snapshot and preservation

HEAD is the published `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; this review applies to Claude's uncommitted L2b working-tree changes:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_service.py` | `5401057e097b838320cb1df0ac48dcf16a53d8e1acfb5a5fd095eeb95c60f5e4` |
| `src/verilog_copilot/live_storage.py` | `9dad692163d298bf4add1fce822c5145b22973e79071fb0edce53f5062ba3f2a` |
| `src/verilog_copilot/live_ledger.py` | `08a90c1f1873f538a76d4cf503abab2c48d975489d2a831b83aa3fc112a71390` |
| `src/verilog_copilot/cli.py` | `562b42d7d0bfa99755b4bca0a11d4448100989e5ec87452c781877dc637dc17b` |
| `src/verilog_copilot/live_models.py` | `d9550b0e831c57319135c968bf08ccf1f09549ecf9cf75f9924e84c48f1985c1` |

The code diff retains the approved Anthropic adapter and process runner. `live_models.py` adds only the documented `provider_calls.json` layout entry/comment. The existing CLI handlers are retained, with a separate `live-generate` handler and factory. No verifier, RTL admission implementation, trusted checker, reviewed mock response, pricing snapshot or adopted spending amount was changed. This report is the first L2b review; it establishes no prior L2b issue closure.

Local evidence directory: **`/private/tmp/capstone-m3l2b-review.ektlt2v_`**, called `S` below. It holds file/ref snapshots, JUnit XML/logs and the independent scratch probe source. Scratch evidence is local and not committed.

## 2. Independently executed tests

Used the existing macOS `.venv` (Python 3.14.6, pytest 9.2.0, Anthropic SDK 2.13.0, httpx2/httpcore2 2.16.2) and available Icarus tools. Every pytest invocation below spelled its options out literally:

```sh
S=/private/tmp/capstone-m3l2b-review.ektlt2v_
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching `<name>.log`. The full suite used the process-table access required by its existing signal/cleanup checks.

| Selection / environment | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite, no selection argument | **1896 passed**, 103.21 s | `full` |
| Entire suite with `PATH=/usr/bin:/bin` | **1805 passed, 91 skipped**, 45.36 s; all skips identify missing Icarus tools | `no-icarus` |
| `tests/unit/test_live_service.py tests/unit/test_live_ledger.py tests/unit/test_cli_live.py` | **78 passed**, 5.90 s | `focused` |
| Same three files with `PYTHONPATH="$S/sdk-hidden"`, a scratch `anthropic/__init__.py` raising `ImportError` | **62 passed, 16 skipped**, 2.33 s; all skips identify the absent optional SDK | `hidden` |
| `$S/test_review_probes.py`, final `--basetemp "$S/probes-complete-tmp"` and XML/log `probes-complete.*` | **10 defect-assertion failures, 3 controls passed**, 9.70 s | `probes-complete` |

The final 13-case probe run supersedes two smaller development selections; their counts are not added together. Its three controls are a normal storage audit, a successful fake-provider service run and a successful fake-provider CLI run. Potentially blocking file probes run in separate children with a two-second parent timeout; timed-out children are killed and reaped by `subprocess.run`. All files, ledgers and outputs are in scratch/pytest directories. API calls and HDL execution are guarded; no actual key is used.

Claude's full SDK-hidden suite and 28-row safeguard-revert matrix were read but **not independently rerun**. Their results are not added to the executed counts. The handoff's disclosure about earlier zsh `$O` invocations and a missing SDK shim is retained; historical reports are not rewritten. The independent commands here apply the actual requested options and reproduce the reported passing/skipped counts for the executed selections.

## 3. Important findings

### M3L2B-R1-I1 — Filesystem reads can block indefinitely or follow substituted evidence

**Severity:** Important. **Status:** verified, unresolved.

**References:**

- `live_ledger.py:187`: `os.open(..., O_RDONLY | O_NOFOLLOW)` can block before `fstat` checks the file type at `:193`–195.
- `cli.py:352`–353: normal `open(..., "rb")` blocks on a FIFO before the 64 KiB read bound matters.
- `live_storage.py:173`–183: final disk audit uses `Path.read_bytes()` without a nonblocking regular-file check, a no-follow boundary or a read-size bound.

**Independent reproductions:**

1. Put a FIFO at `<scratch ledger>/spend_ledger.json`, with no writer. `SpendLedger.acquire()` hangs while holding the run lock. It does not promptly reject the non-regular ledger.
2. Supply a FIFO to `_load_live_config`. It hangs rather than reporting an unusable configuration.
3. Write a valid manifest through `LiveRun`, replace `manifest.json` with a FIFO, then run `_check_disk()` (also called by `write_result`). It hangs during its supposedly bounded final evidence check.
4. Replace that manifest with a symlink to an outside scratch file containing **identical bytes**. `_check_disk()` accepts the substitution because it follows the link and the digest matches. The hash does not establish that the run contains a regular, self-contained artifact.

All three FIFO probes exceeded the independent **2 s** limit and were terminated safely. The regular-file audit control passes. No external file or real ledger was touched. Minimal safe setup for the first case is:

```python
# Use a fresh scratch directory, never the real user ledger.
directory.mkdir()
os.mkfifo(directory / "spend_ledger.json")
with SpendLedger(directory).acquire():
    pass  # currently never reached without another process opening the FIFO
```

**Consequence:** corrupt or substituted local files can freeze the CLI/service before a request or after a paid request has completed. The API/trajectory deadline does not bound these blocking reads. Audit substitution can also leave a completed run dependent on an external symlink target. These are filesystem integrity/resource failures, not RTL design failures or verified passes.

**Fix:** use nonblocking opens and check the opened descriptor is a regular file **before reading**. Reject ledger/artifact symlinks and special files, and hash/read artifacts under explicit byte limits. Configuration input must at least reject special files promptly; document any intended support for explicit config symlinks. Preserve on-disk containment, size/hash checking and collision refusal. Existing `repair_storage.py:741`–754 and `feedback.py:237`–243 already demonstrate the project's `O_NONBLOCK`/`O_NOFOLLOW` plus `fstat` approach; reuse or adapt that pattern without a new framework. Do not weaken the audit or rely on a pre-open `is_file()` check alone.

**Missing regressions:** ledger/config/audit FIFOs, same-bytes symlink substitution, over-limit audit input and ordinary-file controls. Bound negative tests externally so they fail rather than hang the suite; assert no provider call/result publication occurs after rejection, and the lock/reservation state is preserved appropriately.

### M3L2B-R1-I2 — Real I/O errors bypass the intended storage/ledger failure handling

**Severity:** Important. **Status:** verified, unresolved.

**References:**

- `live_storage.py:198`–209 and `:173`–183 perform mkdir/temp-file/write/fsync/link/read operations without normalizing ordinary `OSError` into `LiveStorageError`.
- `live_ledger.py:164`–167 and `:224`–242 likewise allow ordinary lock/directory/write/replace/fsync failures outside the promised `LedgerError` boundary.
- `live_service.py:215`–225 catches **only `LedgerError`** for secondary cleanup and for the completed-run warning path.
- `cli.py:391`–397 expects domain errors; raw errors fall through to the generic handler at `:443`–445.

**Independent low-level fault injections:**

| Fault / timing | Observed result |
| --- | --- |
| `os.link` raises `PermissionError` publishing `response.json` after fake inference | Service raises raw `PermissionError`, not `LiveStorageError`. |
| First ledger replace (reservation) succeeds; second replace (settlement) raises `PermissionError` | A valid `result.json` already exists, but the service raises rather than returning it with `ledger_warning`. The CLI returns 3 through its generic handler and prints **`internal error: PermissionError: ...`**, omitting its promised completed-run warning/output. |
| `LiveStorageError("original storage failure")` is active, then settlement's `os.replace` raises `PermissionError` | The cleanup error replaces the original error, contrary to the service's no-masking contract. |
| Settlement `os.replace` succeeds, then its directory `fsync` raises `OSError` | Service raises after result publication; the actual readable ledger is already **`settled`, charge 728 µUSD** for the fake 12/34-token usage. It is **not reserved**. An unconditional assertion that every failed close “stays open” is therefore also incorrect. |

These use no real disk exhaustion, filesystem permission changes or paid calls: only targeted OS-function failures on scratch files. The original atomic write and normal success paths remain exercised. The new tests expose failures at the **OS boundary** rather than replacing `HeldLedger.settle` or `LiveRun.write_result` with a domain exception.

**Consequence:** the future UI receives an exception despite a completed generation; callers lose the intended completed-run outcome and warning. Secondary failures can mask the cause of an incomplete run, and operators can be told the wrong accounting state. The generic CLI catch still prevents a false hardware failure/pass and returns unknown; it does **not** fulfill the service/ledger error contract. This review did not observe actual overspending or a billing charge.

**Fix:** normalize expected filesystem failures at the storage/ledger boundaries into bounded, sanitized domain errors while retaining `OutputExistsError` collision semantics and BaseException cancellation. Ensure best-effort reservation cleanup cannot replace the original exception. After publication, preserve the completed result and report a truthful ledger warning. Distinguish failure **before** replacement from failure **after** replacement/during durability confirmation; report the known or uncertain commit state instead of always claiming the old reservation remains. Do not delete/reset accounting to recover, swallow programming errors, or introduce a new transaction framework.

**Missing regressions:** actual low-level mkdir/open/link/write/fsync/replace failures, successful reservation followed by failed settlement, directory-fsync failure after rename, and original-error preservation when cleanup also fails. Retain the existing domain-error tests but supplement them with OS-level failures; verify result presence, returned outcome/CLI message and actual ledger contents together.

## 4. Minor finding

### M3L2B-R1-N1 — Interruption message can deny an already-published result

**Severity:** Minor, non-blocking on its own. **Status:** verified, unresolved.

**Reference:** `cli.py:367`–370; service publishes the result before closing the reservation at `live_service.py:214` and `:223`.

**Reproduction:** inject `KeyboardInterrupt` at settlement, after the fake-provider result has been published. CLI exits **130**, `result.json` exists, but stderr says **“no result written”**. This is a separate BaseException path from I2's ordinary I/O errors. The completed candidate/evidence should remain discoverable even when accounting cleanup is interrupted.

**Recommendation:** use saved-state-aware interruption reporting, distinguishing no/partial run from a published result and distinguishing unknown/open accounting when possible. Keep signal exit codes and avoid an unbounded read merely to format the message. The earlier offline repair CLI has already addressed the analogous concern. Add a post-publication interruption test; fix in this batch or explicitly document deferral.

## 5. What works, architecture and acceptance assessment

| L2b requirement | Review assessment |
| --- | --- |
| Generate-only service and CLI | Normal fake-provider and real-SDK/mock-HTTP tests pass; normal CLI returns **3** for saved/unverified output, not pass. No paid test is inferred. |
| Fixed model/profile and public-only request | Request uses reviewed prompt/task and live settings. Adapter source is unchanged; SDKs remain behind the provider boundary. |
| Model provenance and HDL execution gate | Retained. Successful live output is `model_generated` even when matching fixture bytes; earlier-stage rejected candidates can have no assigned origin, never trusted fixture origin. No HDL tool is invoked by this path. `verify_isolated` is refused. |
| Missing key / count/preflight / provider errors | Covered by executed tests, including normalized count/over-limit/failure paths and cancellation. Request/count time checks preserve the proposed stage reserve. |
| Durable reservation / lock / limits | Normal cases pass: reservation precedes both count and inference, nonblocking lock spans the run, limits count reserved/ambiguous entries, settled usage is retained, and weakened reservation/pricing configs are rejected. **I1/I2 prevent approval of failure-path reliability.** |
| Stored evidence / completion point | Normal live-tagged manifest, public task, request/calls/response/candidate and final result validate; offline inspectors refuse live runs. I1 final-audit reads and I2 I/O errors need correction. |
| Errors and cancellation | Current tests exercise many normalized/domain failures, but miss the reproduced OS-error, unsafe-file and post-publication interruption cases. |
| Actual live smoke / Q02 | **Not executed; not satisfied.** No service response/model performance or billable behavior was verified. The plan's separately authorized smoke evidence remains due after code readiness and Q02. |

The implementation is reasonably modular: the shared service orchestrates, the adapter owns provider requests, the existing runner owns subprocesses, and the writer/ledger have separate responsibilities. No extra framework, UI, GPU requirement or infrastructure was introduced. Ordinary file-error normalization and reuse of existing bounded-read patterns are sufficient fixes; a rewrite is unnecessary.

**Earlier findings:** L2a original I1–I4 remain **fixed within their approved scope**, supported by unchanged adapter bytes and the passing full suite. Its minor cleanup allowance qualification remains **deferred** to final-host live qualification; this slice reserves 1 s around calls but does not provide new cross-platform timing evidence. Offline M1–M3 and L1 approvals remain intact. This review does not reopen them or claim FPGA completion.

## 6. Proposed decisions

| Proposal | Recommendation |
| --- | --- |
| **LD-P16 — ledger/lock, charging and timing** | **Modify** the failure handling under I1/I2 before technical approval. Retain reservation-before-call, fixed adopted amounts, minimal persistent JSON and POSIX lock. Make the post-replace/uncertain accounting warning truthful. Keep the 1 s reserve / 10 s inference minimum as proposals requiring host qualification, not measured universal guarantees. |
| **LD-P17 — per-attempt call evidence** | **Accept technically**, pending team adoption. Additive `provider_calls.json` preserves useful sanitized token-count/inference evidence. It remains governed by the live family; the future reader must validate it. No existing example bytes or offline schema are changed. |
| **LD-P18 — CLI and paid-call guard** | **Modify** failure/interruption reporting as above; normal interface/exit behavior and the explicit opt-in guard are reasonable. The flag is an operator guard, not Q02 or a new authorization for this review to spend money. |

**Operational limit, not a reproduced exploit:** `--ledger-dir` selects an independent lock/accounting namespace, deleting a ledger resets it, and separate users/machines do not share totals. Before team/demo use, confirm one canonical ledger/session operating convention and provider billing controls so the adopted **US$25 team aggregate** is not mistaken for automatically coordinated account/team enforcement. A second directory is not evidence of a shared ceiling. No distributed accounting system is requested here. LD-D4's US$25 aggregate, US$5/session and US$1 reservation remain adopted and unchanged; reviewer recommendations do not adopt proposals on the team's behalf.

Remaining untested risks: real provider behavior, current pricing, account/data readiness, live DNS/TLS behavior, clean installation, Linux and final-host timing. The full SDK-hidden suite, directory-fsync mutation coverage and live artifact reader were not independently qualified. Do not treat these offline results as the professor's live-model end-to-end baseline. Q05 and physical FPGA G1/AC13–AC14 remain open.

## 7. Prioritized action items and next review acceptance

1. **I1:** claim the relevant ledger/storage/CLI files; make config/ledger/audit reads nonblocking, regular-file checked and bounded, with no-follow containment for ledger/evidence. Add externally bounded special-file and symlink regressions.
2. **I2:** normalize real filesystem failures; preserve original errors and completed results; report actual/uncertain ledger state after a failed close. Add low-level failure injection tests, including post-rename directory fsync.
3. **N1:** fix saved-state-aware interruption reporting or explicitly defer it with justification and a documented limitation.
4. Save a unique `M3L2B_GENERATE_HANDOFF_R2.md`, update the index, list issue-by-issue claimed status, exact file changes, executed commands/results and released ownership. Keep this report and the original handoff immutable.

For the next re-review: all I1/I2 defect assertions in the final 13-case probe set must pass with the intended corrected outcomes (or a documented, equivalently safe interface adjustment), retaining the three controls. N1 must be corrected or explicitly tracked as deferred. FIFO regressions must discriminate against this snapshot without hanging; same-bytes artifact symlinks must be refused; OS errors must exercise the intended domain handlers; partial/final artifacts and actual ledger status must agree with messages. Rerun the full with/without-Icarus suites, focused L2b tests and optional-SDK absence checks. Preserve the L2a adapter, offline behavior, fixed model/profile, adopted budget amounts and closed model-RTL gate unless a separately reviewed change is necessary.

No paid API run is needed to fix or verify these findings. Correct and independently re-review L2b before treating it as ready for paid demonstration or dependent live service integration.
