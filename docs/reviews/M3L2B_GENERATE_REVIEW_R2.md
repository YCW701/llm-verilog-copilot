# M3 Live Demo L2b Independent Correction Review R2

**Date:** November 30, 2026  
**Milestone / round:** M3 live demo, L2b generate-only corrections, R2  
**Reviewer:** Codex; independent of the implementation and submitted regression tests  
**Verdict: APPROVED WITH NON-BLOCKING ISSUES — L2b generate-only code, tested macOS/Python 3.14 scope.**

Original **M3L2B-R1-I1, I2 and N1 are independently verified fixed** for the reviewed environment and reproductions. No Critical or Important blocker remains in this scope. Two new Minor follow-ups are documented below: terminal temporary-file cleanup and compatibility with the declared Python 3.10 minimum. This verdict is not a claim of a successful live-model smoke run, a qualified execution sandbox, full M3 completion or FPGA acceptance.

Reviewed [Claude's correction handoff](M3L2B_GENERATE_HANDOFF_R2.md) against [review R1](M3L2B_GENERATE_REVIEW_R1.md), the shared project contracts and [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md). Only the new review, its index and required roadmap entries were edited. No application/test/fixture/configuration or historical report was changed. No installation, real credential, paid API request, model-generated RTL execution, Git reference update, commit or push occurred.

## 1. Reviewed snapshot and preservation

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`; the corrections are uncommitted working-tree code. Submitted source hashes match the handoff:

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/live_ledger.py` | `e446f7a70a63d99872abb7e2bba8dd1bbffb417a3365c5c77abd59c9178c1d6b` |
| `src/verilog_copilot/live_storage.py` | `0c37823b8ae5da3815b371aff52a72c499619ad3ab276917fdf96d0c1323369a` |
| `src/verilog_copilot/live_service.py` | `c8856e58cb096aaa30569e03b4b9655ad4cc80aabf5325e457a441c2d89b1fb5` |
| `src/verilog_copilot/cli.py` | `cdeac80bd735b8cd24d8f53264c542be0a279e7f8ad5ec6df17a1d5182b05285` |

Compared with R1's saved file inventory, changes are limited to these four source files, the three L2b test files, DECISIONS/index/roadmap updates and the new handoff. No file was removed. The approved L2a adapter/tests, process runner, `repair_storage.py`, L1 model contracts/examples, pricing snapshot, packaging, offline implementation, trusted fixtures and historical reviews remain unchanged. CLI corrections stay in the live command's helpers. The adopted spending amounts and RTL execution gate are preserved.

Scratch evidence: **`/private/tmp/capstone-m3l2b-r2-review.lznzb9kq`**, called `S` below. It contains inventories/ref snapshots, logs/XML and additional scratch probes. These are local evidence, not committed artifacts.

## 2. Independently executed checks

Used the existing macOS `.venv`: Python 3.14.6, pytest 9.2.0, Anthropic SDK 2.13.0, httpx2/httpcore2 2.16.2 and available Icarus tools. No installation or other-platform qualification is claimed.

All pytest commands used literal options, with the selection and environment variants in the table:

```sh
S=/private/tmp/capstone-m3l2b-r2-review.lznzb9kq
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

Output was redirected to matching `<name>.log`. The full suite used the process-table permission required by its existing signal/cleanup tests.

| Selection / environment | Independent result | Evidence name |
| --- | --- | --- |
| Entire suite; no selection argument | **1916 passed**, 106.43 s | `full` |
| Entire suite with `PATH=/usr/bin:/bin` | **1825 passed, 91 skipped**, 54.33 s; every skip identifies missing Icarus tools | `no-icarus` |
| `tests/unit/test_live_service.py tests/unit/test_live_ledger.py tests/unit/test_cli_live.py` | **98 passed**, 6.93 s | `focused` |
| Same three files with `PYTHONPATH="$S/sdk-hidden"`, a scratch `anthropic/__init__.py` raising `ImportError` | **82 passed, 16 skipped**, 3.14 s; all skips identify the absent optional SDK | `hidden` |
| Unchanged `/private/tmp/capstone-m3l2b-review.ektlt2v_/test_review_probes.py` | **13 passed**, 5.01 s | `prior-probes` |
| `$S/test_extra_probes.py` | **3 passed, 2 failed**, 2.24 s; the two failures substantiate new Minor follow-ups, not the original findings | `extra` |

The prior probe's SHA-256 is `a67f5f469bce7cb6422be0fd437fd0e277633f718784460cd3c98febd170fe1c`, matching the handoff. Its original independently executed R1 result was 10 defect failures/3 controls passed; the same 13 assertions now pass without editing the probe.

The three passing extra cases verify normal operation, conservative treatment of an unreadable ledger read-back, and refusal to begin any provider call when reservation durability is uncertain. The remaining two inject a terminal cleanup failure and simulate absence of `add_note`, as detailed below. Probes use fake providers, guarded network/HDL paths and scratch ledgers only.

Claude's whole-suite SDK-hidden run, 17-failure old-source matrix and safeguard-revert matrix were read but **not independently rerun**. This review's SDK-hidden execution covers the three L2b files, in addition to full with/without-Icarus suites. No paid/service billing behavior, live DNS/TLS, Linux, clean installation or Python 3.10 execution was tested.

## 3. Original findings: verified closure

| Original finding | Status | Independent evidence |
| --- | --- | --- |
| **M3L2B-R1-I1**, unsafe/blocking file reads | **Fixed** | Ledger/config/audit reads now reuse the unchanged reviewed `repair_storage._read_regular` helper: nonblocking/no-follow open, descriptor regular-file check and bounded read. Audit limits each read to the originally published size. All three original FIFO cases return promptly; the same-bytes symlink is refused and the regular control passes. Permanent regressions also exercise grown files, lock/config special files and symlinks. No timeout was needed to rescue a hanging read in the independent rerun. |
| **M3L2B-R1-I2**, OS errors bypass handling / incorrect ledger state | **Fixed for the reported cases on this runtime** | Actual link/replace failures normalize to storage/ledger errors; pre-replace failures retain the reservation; failed settlement returns the completed result with a warning. `LedgerCommitUncertain` distinguishes a post-replace durability failure, and `_state_after_failed_close` reads actual state. The directory-fsync probe now returns a warning with the ledger already settled, rather than claiming reserved. Secondary cleanup failure retains the original error and adds a note. All original OS-level probes pass, as do new permanent boundary tests. The Python 3.10 follow-up below limits the cross-version claim. |
| **M3L2B-R1-N1**, interruption denies a published result | **Fixed** | `cli.py:370` checks saved-file metadata without reading content. Interrupting during settlement retains exit 130 and reports that `result.json` had already been written. The original probe and permanent CLI regression pass. No-directory/partial/undetermined states have separate messages. |

The corrections address the actual failure mechanisms, not only the high-level exception mocks. Ordinary OSError messages are bounded by operation/type, collisions retain `OutputExistsError`, and cancellation is not normalized into a model failure. The source keeps result publication before accounting close and now reports actual/uncertain state rather than assuming replacement never happened.

The new tests are meaningful regressions: FIFOs have an external SIGALRM bound, symlink tests use identical bytes so a hash-only check cannot pass, OS fault tests inject below domain exception handlers, and settlement tests compare on-disk state, returned entry and warning text. The independent original probe already establishes behavioral sensitivity across R1 and R2; the author's mutation counts are supplementary claims.

Earlier L2a I1–I4 closures remain supported by unchanged source/tests and the full suite. Its final-host cleanup timing qualification remains **deferred**, as does the operational choice of a canonical ledger/session convention. Neither is silently marked resolved by this correction.

## 4. New non-blocking findings

### M3L2B-R2-N1 — Minor: terminal temporary-file cleanup failure is silently accepted

**Status:** verified; unresolved follow-up. **References:** `live_storage.py:178`–180 and `:230`–235.

**Reproduction:** let all writes and the final `os.link` succeed, but raise `PermissionError` only when `os.unlink` removes `.result.json.<random>.tmp`. The writer suppresses the error. The service returns an apparently completed outcome, without a warning, while the run holds both `result.json` and the unlisted temporary hard link. The final audit ran **before** publishing the result, so it cannot catch this final leftover. The handoff's assertion that a leftover always fails the final inventory does not cover this terminal path.

**Consequence:** strict subsequent inspection can reject an otherwise valid stored candidate because the completed directory contains an extra file. This does not execute RTL, produce a functional pass, bypass the spend reservation or corrupt the result bytes; hence it is non-blocking for the current generate-only scope.

**Recommendation:** report a terminal cleanup failure explicitly, preserving the already-published result and accurate completion state; alternatively ensure the chosen completion contract checks this terminal leftover without erasing evidence or masking the primary failure. Do not simply whitelist arbitrary extra files. Add a terminal-unlink fault regression, and clarify the handoff/decision wording through a new record rather than rewriting historical reports. Address before the strict live reader accepts completed runs in L4.

### M3L2B-R2-N2 — Minor: exception notes require Python 3.11 despite metadata allowing 3.10

**Status:** verified source/API compatibility issue; actual Python 3.10 execution untested. **References:** `live_service.py:225`–226, `tests/unit/test_live_service.py:699`, `pyproject.toml:10` and `README.md:110`–112.

The cleanup path calls `exc.add_note(...)` unconditionally, and its new test directly reads `__notes__`. These APIs were added in Python 3.11, while project metadata requires `>=3.10`. [Python's official exception documentation](https://docs.python.org/3.11/library/exceptions.html#BaseException.add_note).

**Independent capability probe:** raise the same storage-domain error but with `add_note` deliberately unavailable, then fail reservation cleanup. The service raises `AttributeError` instead of retaining the original error. This models the absent API; it is **not** a claim that Python 3.10 was installed or executed. On the tested Python 3.14 host the original-error regression passes.

**Recommendation:** make attaching a diagnostic note conditional, always preserving the original error when the capability is absent; adapt the test to the supported capability. Prefer this small compatibility guard over raising the minimum Python version solely for error annotation. Add a no-notes regression; qualify Python 3.10 before claiming it tested. Non-blocking for the explicitly exercised Python 3.14 demo host, but fix before relying on the declared minimum-version compatibility.

## 5. Decisions, scope and next steps

| Item | Assessment |
| --- | --- |
| Revised **LD-P16**, ledger/locking/timing | Technically acceptable within the tested host scope. Safe reads, normalized errors, commit uncertainty and read-back address the original blockers. Keep the canonical-ledger and timing qualification limitations explicit; proposals still need team adoption. |
| **LD-P17**, call evidence | Retain technical acceptance. Layout/schema scope is unchanged by this batch. |
| Revised **LD-P18**, CLI/file policy | Technically acceptable: explicit paid-call guard, regular-file-only config policy, truthful post-publication warnings and saved-state-aware interruption messages. The flag does not establish Q02 readiness or authorize a paid run by itself. |
| **LD-D4**, spending policy | Already adopted; preserve US$25 aggregate, US$5/session within it and US$1 reservation. No new provider billing control or team-wide ledger synchronization is claimed. |

The service/adapter/storage boundaries remain sound: no provider SDK leaks into the controller, no model text chooses commands, and no HDL tool is invoked in generate-only mode. Successful candidates remain `model_generated`; matching a trusted fixture never relabels live output. Existing offline commands and inspectors remain unchanged, and `verify_isolated` is still refused.

**Next bounded work:** L2b code can support the planned generate-only integration; the next engineering slice is **L3 isolated Icarus backend qualification**, under its own exact-file claim and review. A separately authorized text-only smoke run still needs Q02 account/quota/data-use readiness and current pricing confirmation. Do not execute model-generated RTL until Q05's policy/runtime qualification is adopted and independently verified. Required FPGA G1/AC13–AC14 remains outstanding.

Before actual team/demo operation, confirm relevant architectural proposals and one canonical ledger/session convention. Different ledger directories/users/machines have separate accounting, and deleting a ledger resets it; application reservations do not guarantee an account-wide cap. This review does not reopen the already approved dollar limits or adopt pending proposals for the team.

**Follow-up acceptance:** for R2-N1, inject terminal unlink failure and confirm the completion/warning state agrees with actual files, preserving published evidence. For R2-N2, verify a missing-notes capability cannot replace the original error. Preserve the 13 original probe passes, permanent bounded-read/OS-failure tests, unknown/unverified CLI outcome, fixed profile/budget values, and closed RTL gate. Save a unique correction handoff if these follow-ups are implemented; subsequent adapter/storage/ledger changes require review of the affected guarantees.

There is no remaining blocking L2b correction on the reviewed Python 3.14 environment. Technical approval of this code does not complete the live-model smoke requirement, isolation qualification, faculty checkpoint baseline or physical FPGA demonstration.
