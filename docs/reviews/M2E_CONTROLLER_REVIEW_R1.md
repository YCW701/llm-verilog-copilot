# M2-E Controller and CLI Review — Round 1

**Date:** November 22, 2026<br>
**Milestone:** M2-E, offline one-shot controller and `generate` CLI<br>
**Round:** R1<br>
**Reviewer:** Claude Code (independent of the implementation; Codex implemented M2-E)<br>
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES**, for the offline mock controller and CLI slice only<br>
**Reviewed handoff:** [M2E_CONTROLLER_HANDOFF_R1.md](M2E_CONTROLLER_HANDOFF_R1.md)<br>
**Dependency:** [M2D_STORAGE_REVIEW_R4.md](M2D_STORAGE_REVIEW_R4.md) (storage approved)

## 1. Result and scope

The controller correctly runs one registered mock response through the approved components in order:
1. provider;
2. extraction;
3. ANSI interface check;
4. M1 lexical admission;
5. an **independent provenance decision against the closed module registry**;
6. public M1 `verify()`.

It records every reached stage and a terminal result through the approved `GenerationRun` writer. Git revision and dirty state are collected before any run file exists. No Critical or Important issue was found. Five minor, non-blocking items are listed in §4.

The approval does **not** cover full M2, which still lacks the M2-F replay adapter and the M2-AC3 two-adapter gate. It does not cover live inference, model-generated execution (blocked by Q05), benchmark results or the M7 FPGA work.

This is a **review-only** task. Only this report, one review-index line and row, and one ROADMAP ledger row were written. No application, test, fixture or other documentation file was changed: a SHA-256 inventory of `src/`, `tests/` and `docs/`, taken before and after, differs only in the claimed ROADMAP row. Nothing was committed or pushed, no tag was changed, and no dependency was installed.

## 2. Reviewed snapshot

Working tree on `main`, HEAD `726ceafc5b09e4ed8ba352a556ca60731f4b93bc`, with uncommitted M2 work.

| File | SHA-256 |
| --- | --- |
| `src/verilog_copilot/controller.py` (new) | `c6d31c4ff8242ed7b3c126ff6ce66e14bbda1698d3b52a4b2410cfff2e2e7363` |
| `src/verilog_copilot/cli.py` | `5e6200354b45524d9c3f8fdfe9431d685a95b035eda1f27f23e25f37586272b8` |
| `src/verilog_copilot/models.py` | `730f33b810dc49557bebc6ec27d0dca28889002ae4316d9941ced272dd9ed8ae` |
| `tests/unit/test_controller.py` | `8f5acde90d97ff0b63c8e3d81838c0fe227e545e924abf137a6e761411466dc9` |
| `tests/integration/test_generate_cli.py` | `0ed8447e1e3250353449203eb7f5bd8b796162858767b232bfc9982ce9b7638c` |

**Preservation, independently checked:**
- **Storage:** `generation_storage.py` (`4aa84e1b…`) and its tests (`d3c54ac4…`) equal the M2-D R4 approved hashes.
- **`rtl.py`** equals the M2-C approved hash (`8bfeca36…`).
- **HEAD comparison:** `git diff --quiet HEAD` passed over the M1 fixtures, `storage.py`, `tools/`, `benchmarks/local_fixtures.py`, the contract JSON and `pyproject.toml`.
- **`cli.py`:** the only removed lines are the module docstring, the description, two import lines and an exit-code comment; `_cmd_verify` is unchanged.
- **`models.py`:** differs from the M2-C approved version (`0f43494f…`) only in the disclosed validator change (§3.4).

## 3. Assessment

### 3.1 Sequencing and Git preflight (`controller.py:30–61`, `:132–134`)

`collect_code_revision` runs before `GenerationRun.create` (`:132`, then `:134`). It uses the bounded `run_process` runner with fixed arguments:
- `rev-parse --verify HEAD`;
- `status --porcelain=v1 --untracked-files=normal`;

each with `--no-optional-locks`, `-c core.hooksPath=/dev/null` and `-c core.fsmonitor=false`, a 5 s timeout, 8 KiB capture, and `minimal_env()` plus `GIT_CONFIG_NOSYSTEM`, `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_TERMINAL_PROMPT=0`.

A probe spied on the runner with `ANTHROPIC_API_KEY=SENTINEL` set in the parent environment. It confirmed exactly those two argument lists, with no sentinel and no `HOME` in the child environment. When Git is unavailable, the run records `{revision: null, dirty: null, reason: "Git executable unavailable"}` and the manifest still carries source hashes.

### 3.2 Provider normalization (`controller.py:68–108`)

A provider exception, or a response with the wrong request ID, adapter, kind or model label, a non-text body, an over-budget body (checked by characters, then by encoded bytes) or an invalid record, becomes a bounded `internal_error` or `response_too_large` record. The run then completes as `unknown` / `provider_error`; probes confirmed this for both a raising provider and a wrong-request-ID provider.

### 3.3 Independent origin decision (`controller.py:111–117`, `:211–227`)

Execution authority comes from the **module** registry (`generation_registry.get_case(config.mock_case_id)`), never from the provider object. The registry case must match the task, the pinned raw-response SHA-256 and size, and the finish reason, and then `reviewed_evidence` must recognize the exact extracted bytes.

The decisive probe injected a forged registry and fixture root into `MockProvider`. It pinned different, wrong RTL under the reviewed `raw-correct` ID. The result was `provenance_blocked` / `unknown`; `verify` was **never called** (spy); the stored candidate had `origin: null` and no reviewed-fixture evidence; and `inspect_run` reported a complete run. `verify()` is called only with explicit `TEAM_AUTHORED` after that match (`:227`). M1's own screen and integrity checks still apply, and storage's `write_verification` requires the M1 record's source hash to equal the stored candidate.

### 3.4 Disclosed validator change (`models.py:977–981`)

`check_candidate_consistency` now requires a resolved origin for an admitted candidate **only when reviewed-fixture evidence is present**. That permits the intended state: admission `ok`, provenance blocked, no origin. Two probes confirmed it doesn't widen trust:
- a candidate with **evidence** and no origin is still rejected;
- the relaxed record, paired with a result whose provenance stage is `ok`, is rejected by `check_attempt_links` ("an origin is recorded exactly when the provenance stage succeeded").

No record, enum or schema changed. **Accepted** as a contract clarification. The team may wish to note it under DECISIONS §7 (M2-P2).

### 3.5 End-to-end outcomes against the reviewed registry (M2-AC1, AC7, AC9, AC10)

A probe ran **every one of the 10 registered mock cases** through `run_one_shot` in verify mode, with real Icarus 13.0 and a 2 s simulation limit. **Every result category equals the registry's reviewed `expected_outcome`:**
- `none` (pass) for `raw-correct` and `fenced-correct`;
- `test_mismatch`, `compile_error`, `simulation_timeout`, `candidate_policy_violation` and `interface_mismatch` for the corresponding fenced cases;
- `extraction_error` for `empty` and `multiple-blocks`;
- `provider_error` for `provider-unavailable`.

Each run passes `check_one_shot_result` and `inspect_run(...).complete`.

In generate-only mode, a spy confirmed that `verify` is never called for any of the 10 cases. No result is a pass, and no verification directory exists.

A `KeyboardInterrupt` during verification leaves the request, response and `candidate.v` in place, with no `result.json`; `inspect_run` reports the run incomplete. A replay configuration is refused with `ConfigError` before any file is created.

### 3.6 CLI (`cli.py:105–117`, `:200–222`)

The exit codes follow adopted M2-P4: 0 pass, 1 definite failure, 3 unknown or generate-only, 2 usage. The handoff's two documented commands reproduce: `raw-correct` gives exit 0 (`pass` / `none`, 256 checks, 0 errors, 18 artifacts, revision `726ceafc…`, `dirty: true`, inspection complete); `provider-unavailable` gives exit 3 (`unknown` / `provider_error`). An unsafe `--case ../escape` exits 2. The existing CLI tests cover output collision and missing Icarus.

## 4. Findings

**Critical:** none. **Important:** none. Minor and non-blocking:

| ID | Severity | Verified evidence | Recommendation |
| --- | --- | --- | --- |
| **M2E-R1-N1** | Minor (UX) | `cli.py:111`: `--case` accepts any safe string. `--case not-registered` creates a full run directory recording `provider_error` and exits **3**, instead of a usage error (2). | Restrict `--case` to `generation_registry.case_ids()` (argparse `choices`), or document that an unknown case is recorded as a provider failure. |
| **M2E-R1-N2** | Minor (consistency) | `cli.py:213` catches only `ConfigError`, `PromptError` and `OutputExistsError`. With an unwritable output parent, `generate` exits **3** ("internal error: PermissionError …"), while the M1 `verify` command returns **2** for the same condition (`cli.py:161–162`). | Map an `OSError` from output-directory creation to exit 2, as `verify` does. |
| **M2E-R1-N3** | Minor (provenance precision) | `controller.py:46–58`: Git status output over the 8 KiB capture is treated as unavailable. A probe with 400 untracked files recorded `{dirty: null, reason: "Git dirty state unavailable within capture limits"}` for a checkout that is certainly dirty. This checkout's status is 1,859 bytes, so it is unaffected today. | Treat truncated but non-empty `status` output as `dirty: true`, which non-empty output already proves, or raise the cap. |
| **M2E-R1-N4** | Minor (limitation) | `controller.py:132` queries the repository that contains the **package directory**. A non-editable install inside another repository, for example a venv in a checkout, would record that repository's HEAD and dirty state. Source hashes in the manifest mitigate this. | Document it. Optionally, record Git only when the package directory is the checkout's `src/verilog_copilot`. |
| **M2E-R1-N5** | Minor (documentation) | `README.md:18` still says the application does not "generate RTL", but the mock `generate` command now saves a canned candidate. The `generate` example at `README.md:186–191` is accurate. | Clarify that generation is canned mock output only, with no LLM call. |

Further limitation, not a finding: `git status` honours repository-level configuration, including any `filter.*.clean` commands named in `.gitattributes`. That is inherent to querying a trusted checkout; this repository defines none.

## 5. Independently executed checks

Environment: macOS, Python 3.14.6, the existing `.venv` with pytest 9.2.0, Icarus Verilog 13.0. `PYTHONDONTWRITEBYTECODE=1`, pytest cache disabled, scratch temporary directories. No installation.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/pt-with` | **835 passed**, exit 0, zero skips, matching the handoff |
| `PATH=/usr/bin:/bin .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp <scratch>/pt-without` | **783 passed, 52 skipped**, exit 0. All skips are labeled `iverilog and/or vvp not found on PATH`; skips are not passes. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/unit/test_controller.py tests/integration/test_generate_cli.py` | **19 passed** |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -s <scratch>/probes/test_m2e_probes.py` | **31 passed**. Independent probes: the 10-case end-to-end outcome matrix; the 10-case generate-only no-verify spy; the forged provider registry; the validator-relaxation bounds; two misbehaving providers; Git unavailable; the Git argument list and environment; interruption during verification; non-mock refusal; two CLI case-handling checks; the unwritable output parent (it observed exit 3, recorded as N2). |
| `.venv/bin/python -m verilog_copilot generate --task adder4 --provider mock --case raw-correct --mode verify --output <scratch>/cli-raw-correct` | Exit **0**, `pass` / `none`; inspection complete |
| `... --case provider-unavailable --mode verify --output <scratch>/cli-provider-unavailable` | Exit **3**, `unknown` / `provider_error` |
| Over-cap Git probe (a temporary repository with 400 untracked files) | `dirty: null`; see N3 |

Not executed: live API calls; model-generated RTL; replay (it doesn't exist); other operating systems; running as root; the implementer's own development-run history, which is cited in the handoff and not reproduced. The probe file lives in the session scratchpad and is not a repository artifact; the reproductions above are self-contained.

## 6. Prior issues

| Issue | Status |
| --- | --- |
| M2-D R1–R3 storage findings | **Fixed and retained.** Storage is byte-identical to the R4 approval; the full suite, including all storage regressions, passes. |
| M2-C R1 findings and F1 | **Fixed and retained.** `rtl.py` is unchanged; the `models.py` encoding guards are unchanged (the only diff is §3.4). |
| FU-M1-1 (same-basename version logs) | **Deferred**, unchanged. |

## 7. Action items and acceptance

1. **Optional before M2-F:** N1 and N2 (CLI exit-code consistency) and N3 (Git dirty precision). Each needs a small change with one regression test under a separate file claim. They don't block M2-F.
2. **The team** may record the §3.4 validator clarification under DECISIONS §7.
3. **The documentation owner** updates `README.md:18` (N5).
4. **Next slice: M2-F replay.** It needs strict, bounded loading of recorded responses, type-checked against generation schema "1"; `check_response_source` and the single-hop rule; independent provenance (a replayed live response stays `model_generated` and blocked); and shared provider contract tests with the mock. M2-AC3 and full M2 acceptance (AC1–AC12) remain the milestone gate.

A re-review of this slice is needed only if N1–N3 are changed. It should confirm the new exit codes and dirty-state behavior and rerun the full suites.

**Final disposition: APPROVED WITH NON-BLOCKING ISSUES** for the M2-E offline controller and CLI. M2 is not complete.
