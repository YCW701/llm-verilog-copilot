# M3 Live Demo L7 — Slice C1c (CLI `live-generate --spec`) Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:**
- [M3L7_C1B_SERVICE_REVIEW_R2.md](M3L7_C1B_SERVICE_REVIEW_R2.md) §5: the C1c task, and the obligation to coordinate with C2 before custom runs reach the fixed-task demo views;
- [custom_spec_v1](../contracts/custom_spec_v1/README.md) §4.1, §4.2, §7 (the exit column) and §9.3–§9.6 (the CLI rows).

**Earlier handoffs (unchanged):** [C1b R1](M3L7_C1B_SERVICE_HANDOFF_R1.md), [C1b R2](M3L7_C1B_SERVICE_HANDOFF_R2.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized and none was made.**
**Status:** implemented and tested offline, with fake providers and a key-less real adapter only. It awaits independent Codex review and is not an approval.

## 1. What this slice delivers

| Item | Where | Behavior |
| --- | --- | --- |
| `--spec FILE` | `src/verilog_copilot/cli.py:189` (argument), `:33` (module docstring) | Only `live-generate` has `--spec`. `live-verify` does not, so `live-verify --spec …` is an argparse usage error (exit 2). |
| Reading the spec (§4.1) | `_load_custom_spec` (`cli.py:427`) | The spec file goes through these steps, in order: <br>1. Read with `repair_storage._read_regular(path, custom_spec.MAX_SPEC_FILE_BYTES)`. The file is opened non-blocking and without following a final symlink, must be a regular file, and may be at most 32 KiB. <br>2. Parse and validate with `custom_spec.from_record_json`, the C1a file adapter. It applies strict UTF-8 with no BOM, no duplicate keys, no `NaN` or `Infinity`, bounded integers, the exact §2.2 structure, the version and a canonical description. It is the same strict parse as `parse_strict_json`, with C1a's non-echoing messages. <br>3. A `ValueError` or `OSError` from the read becomes a fixed `CustomSpecError` message, as `_load_live_config` does for the configuration. |
| Order (§4.1) | `_cmd_live` (`cli.py:479`) | 1. The `--allow-paid-call` refusal, unchanged. <br>2. **The spec is read and validated.** <br>3. The configuration is loaded and its mode checked. <br>4. The provider is built, then `run_live_demo(..., custom_spec=spec)` runs (`cli.py:502`). A refused spec therefore exits 2 with `error: invalid custom specification: …` before the configuration is used, before the provider object is built, and before any reservation, ledger directory or run directory exists. |
| Pairing (§4.2) | The service (C1b, unchanged) | The CLI passes the validated spec, or `None` without `--spec`; the service decides every row. Each refusal exits 2 through the existing `LiveConfigError` path. |
| `live-verify` refusal (§4.2) | `check_live_config` (C1b, unchanged) | A custom id in a `verify_isolated` config is refused when the configuration is loaded, which is **before** `_host_verifier` measures the host. No extra CLI branch was added, because it could never be reached; the test proves nothing is measured. |
| Exit statuses (§7) | The existing verdict-to-exit mapping | Saved candidate: 3. Extraction rejected: 1. Too large: 3. Interface mismatch: 1. Policy rejection: 1. Provider error: 3. Not sent (token count failed, over the token limit): 3. Interrupted: 130. Storage error: 3. Refused: 2. No new exit path was added; a generate-only run never records PASS, so a custom run never exits 0. |
| Custom-only output line | `cli.py:526` | `source:    custom specification <spec_sha256> (generation only; nothing is verified)`, printed only when `--spec` was given. Registry stdout is byte-for-byte unchanged, which a test pins. |
| **Interim C1c sequencing guard** | `demo/views.py:42` (notice), `:208–211` (`_live_view`) | A **complete** live run whose task id is a custom id is not interpreted. The view is `complete=False` with no verdict and no attempts, and its single problem is the notice. The page therefore shows **NO VERDICT** with "this is a custom generation-only run; this page cannot display it yet…", and offers no download. Registry and legacy runs, and incomplete runs, keep their existing path. C2 replaces this guard with the §7–§8.4 display. |

### Why the demo guard is in this slice (declared deviation from contract §10)

The contract's §10 table assigns `demo/views.py` to C2. The C1b R1 handoff's sequencing note and review R2 §5 require that custom runs not reach the fixed-task views before C2. The relevant fact was **verified this round**: the real adapter with **no key** stores a complete custom run at zero spend (`test_the_real_adapter_without_a_key_stores_a_custom_run_at_zero_spend`, and the smoke run in §4). `--allow-paid-call` is only a flag, so a configuration whose `output_dir` lies under the demo's runs root (`runs/demo` by default) would put a custom run on the page with adder4 wording, which §7 forbids.

A policy note would not have been enough, so the slice adds the narrowest mechanism: one early return in `_live_view`. The claim row names this deviation. The guard never shows PASS, FAIL or UNKNOWN for a custom run, and C2 removes it.

## 2. Review C1b R2 §5 task list: claimed status

| Requirement | Claimed | Evidence (appended tests) |
| --- | --- | --- |
| `live-generate --spec` | **Done** | `test_custom_outcomes_exit_as_the_contract_matrix` (8 rows) |
| Bounded regular-file and strict-JSON boundary before reservation | **Done** | `test_a_refused_spec_file_reserves_constructs_and_writes_nothing` (19 files): <br>• oversize (32 KiB + 1, including a valid record padded over the limit), empty; <br>• invalid UTF-8, not JSON, a duplicate key, an unknown key; <br>• `NaN`, `Infinity`, a 30-digit integer; <br>• a wrong type, a bool given as an int, version `"2"`, an integer version; <br>• a non-canonical CRLF description, a description with a trailing space, a top-level array, a credential sentinel, a reserved module name. <br>Each exits 2 with nothing on stdout, and stderr contains **that row's own reason**, for example `repeats a JSON key`, `NaN or Infinity`, `too many digits`, `description is not canonical`, `looks like it contains a credential` or `reserved Verilog-2005 word`. The two oversize rows are stopped earlier by the bounded read (`regular file of at most 32768 bytes`). No marker value, the sentinel or U+FFFD appears in stderr. `fake == []` (no provider built), and there is no ledger and no run directory. <br>`test_only_a_bounded_regular_spec_file_is_read` (6): a symlink, a FIFO (refused at once inside `within()`), a directory, `/dev/null`, a missing file, an unreadable (mode 000) file. <br>`test_the_paid_call_refusal_still_comes_first`: a FIFO spec without `--allow-paid-call` gives the paid-call message, not a spec error. <br>`test_the_spec_is_refused_before_the_configuration_is_used` (3): a verify-mode, a missing or an invalid configuration, together with a bad spec, gives the spec error. <br>`test_the_largest_legal_spec_is_accepted`: the §2.5 worst case, file adapter equal to `validate`, sent as `count_tokens` then `generate`, and the run complete. |
| `live-verify` refuses a custom id before profile measurement | **Done** | `test_live_verify_refuses_a_custom_task_before_measuring`: exit 2, `measured == 0`, no provider, ledger or run. `test_live_verify_has_no_spec_option`: argparse exit 2. |
| The contract's CLI exit classifications | **Done** | The matrix test checks, for each row: <br>• the exit status (never 0); <br>• the stdout verdict, category and stop; <br>• the `source:` line; <br>• the manifest `task_source`; <br>• a complete `inspect_live_run`; <br>• that the guard saw no `iverilog`, `vvp` or `docker`. <br>Also `test_a_custom_interruption_keeps_the_reservation_open` (130, reservation `reserved`) and `test_a_custom_storage_failure_exits_unknown` (3). |
| Pairing and refusal | **Done** | `test_spec_and_configuration_must_pair` (3): a custom id without a spec, a registry id with a spec, a spec whose derived id differs. Each exits 2 with the service's message. The provider is built but `calls == []`, and there is no ledger and no run. |
| Existing-command compatibility | **Done** | Every existing `test_cli_live.py` and `test_demo_app.py` test passes **unmodified**. `test_a_registry_run_prints_no_source_line` pins the adder4 stdout. `test_registry_live_runs_are_still_shown`. |
| Coordinate with C2 before custom runs reach the fixed-task views | **Done (interim guard)** | `test_a_complete_custom_run_gets_no_verdict_badge_until_c2` (5 endings: generated, extraction-fail, interface-fail, provider-error, not-sent). Each is written into the demo's runs root by the real service. The tests check: <br>• the view is `complete=False` with no verdict and no attempts, and the notice is its only problem; <br>• `/runs/run` and `/?mode=recorded` show NO VERDICT and no PASS, FAIL or UNKNOWN badge; <br>• both downloads return 404; <br>• nothing is started. |

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c1c`. Every command ran with `ANTHROPIC_API_KEY` unset, and no network request was made.

| Command | Result |
| --- | --- |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt1 tests/unit/test_cli_live.py` | **76 passed**: 29 existing plus 47 new. |
| The same command for `tests/unit/test_demo_app.py` (`--basetemp $S/bt3`) | **106 passed**: 100 existing plus 6 new. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full2 --junitxml=$S/full2.xml` (the default full suite, on the final bytes listed in §4) | **2642 passed**, 0 failures, errors or skips, exit 0 (228.9 s), according to the junit file: C1b R2's 2589 plus the 53 new cases. An earlier full run (`$S/full.xml`), before the per-row reasons and the trailing-space row were added, gave 2641 passed, with per-file counts `test_cli_live` 75, `test_demo_app` 106, `test_live_inspection` 133 and `test_live_service` 77. It includes the existing reviewed live and isolated integration cases (mocked providers), some of which execute Docker and Icarus on reviewed fixtures. |
| **Mutation controls.** `$S/mutate.py` applies one mutation to a scratch copy of `src`, `tests`, `demo`, `pyproject.toml` and `docs/contracts`. Then `pytest tests/unit/test_cli_live.py tests/unit/test_demo_app.py` runs in that copy. | These ran on the test file before the per-row reasons were added (75 cases); the reason edit touched only the refusal-file test, which the mutations do not affect. <br>**`no-pass-through`** (`custom_spec=None` passed to the service): 14 failed, 167 passed. The failures are the 8 matrix rows, the interruption, storage, key-less and largest-spec tests, and 2 pairing rows. <br>**`spec-after-config`** (the spec read moved after the configuration and mode checks): 3 failed, 178 passed, exactly the 3 order tests. <br>**`no-demo-guard`**: 5 failed, 176 passed, exactly the 5 guard rows. |
| **Key-less smoke run** through `verilog_copilot.cli.main`, using the real adapter with no key and a scratch spec, configuration and ledger in `$S/smoke`. `python -m verilog_copilot.cli` has no `__main__` entry and did nothing on a first attempt, so `main()` was called directly. | `live-generate --help` lists `--spec FILE`. <br>`live-generate --config custom.json --spec spec.json --allow-paid-call` printed the `source:` line and `stop: token_count_failed`, `calls: 0 inference, 1 token count` and `ledger settled, estimate 0 µUSD`, then exited **3**. <br>Without `--spec`: `a custom task needs its specification…`, exit **2**. <br>`live-verify` on the same generate-only configuration: the existing mode refusal, exit **2**. |
| `$S/../c1b/r2/stored.py $S` and `$S/stored_views.py $S` (fresh copies of `runs/demo`) | All 4 stored runs still inspect complete: the same verdicts (unknown, pass, pass, mock fail). Through `demo.views.load_view` they show the same verdicts, and the guard does not apply to any of them. |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` (after the full suite) | Printed nothing (exit 0): no worker container remains. |

## 4. Files changed in this slice

| File | Change | SHA-256 after |
| --- | --- | --- |
| `src/verilog_copilot/cli.py` | `--spec`, `_load_custom_spec`, the read order, the pass-through, the `source:` line, the docstring | `99e52e5a5d1df058c5cd113eba47cb39b7eee7f67bad0bee1a123db14a6f6ced` |
| `tests/unit/test_cli_live.py` | Appended from line 326: 47 cases | `f034af65a1a0674ab301698ff18818232766f3406c8c8668f8fba072e1f7fb73` |
| `demo/views.py` | The interim guard: one constant and one early return | `97fa60ce121656b4610cc81302abf85d9165b6492b5459dc79afd25c5f1fd238` |
| `tests/unit/test_demo_app.py` | Appended from line 921: 6 cases | `86985ae4d2cb945406ada8b8c4f8aa13ef334af0f5d0e8c922c4dd7cff106773` |
| `docs/contracts/custom_spec_v1/README.md` | Status line only (C1b approved; C1c awaiting review) | `b9b0cac17724747e74ab8a2971836be9979e9bcf9e360279c36485ae77d83f50` |
| `docs/reviews/M3L7_C1C_CLI_HANDOFF_R1.md` | This handoff | (new) |
| `docs/reviews/README.md`, `docs/ROADMAP.md` | Index status line and row; the claim row and one dated sentence | |

The pre-edit copies of the five edited files are in `$S/*.before`. The SHA-256 prefixes before editing were `daba05a9…` (`cli.py`), `18192519…`, `ff1a5ef3…`, `3cfc8313…` and `2ffccbfa…`. No service, inspector, model, fixture, ledger or run file changed. `tests/unit/test_live_verify.py` was not needed: the `live-verify` CLI tests live in `test_cli_live.py`.

## 5. Limitations

- **The demo guard is interim.** A custom run on the page shows NO VERDICT with a notice, not the §7 headlines ("Generated — not verified" and the rest). Those, the form and `start_custom` belong to C2.
- The interim notice reuses the existing NO VERDICT panel, including its "Inspection problems" heading and its generic sentence "the stored evidence is incomplete, inconsistent or not a supported run". For a complete custom run only the "not a supported run" part applies. `demo/app.py` was not changed; C2 replaces both the heading and the sentence for custom runs.
- The guard keys on a **complete** inspection. An incomplete custom run shows the existing NO VERDICT problem list, which is what §7 prescribes for storage errors.
- The runbook (`docs/demo/LIVE_DEMO.md`) and the README do not mention `--spec` yet. They were left out of this claim; C2 documents the user-facing path.
- Only fake providers and the key-less real adapter were used. No custom run has a real model output; a paid rehearsal (C3) needs separate authorization after C2.
- `python -m verilog_copilot.cli` is not a supported entry point. The installed `verilog-copilot` script or `cli.main` is. This is not a change from before.

## 6. Next bounded task and ownership

**Next:** Codex review of C1c. After approval, **C2** (contract §8: `start_custom`, the custom form and POST limits, the error policy, the source-aware display replacing the interim guard, and the CSS and README) gets its own claim.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.
