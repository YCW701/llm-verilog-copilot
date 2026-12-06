# M3 Live Demo L7 — Slice C1b (Custom Service, Storage and Inspection) Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:**
- [M3L7_C1A_RECORDS_REVIEW_R1.md](M3L7_C1A_RECORDS_REVIEW_R1.md): §6, the C1b task list, and the minor findings N1 and N2;
- [custom_spec_v1](../contracts/custom_spec_v1/README.md) §4.2–§4.3, §6 and §7 (the rows the service decides).

**Earlier handoff (unchanged):** [C1a handoff R1](M3L7_C1A_RECORDS_HANDOFF_R1.md)
**Authorization:** the user's December 4, 2026 implementation authorization (DECISIONS L7 note), followed by "codex reviewed continue". This is not team adoption. **No paid call is authorized.**
**Status:** implemented and tested offline, with fake providers only. It awaits independent Codex review and is not an approval.

## 1. What this slice delivers

| Item | Where | Behavior |
| --- | --- | --- |
| Task-id rule | `live_models.py` | `check_live_config` accepts `adder4` or a task id that **fully matches** `custom-[0-9a-f]{16}` (`CUSTOM_TASK_ID_RE.fullmatch`, guarded by `isinstance(str)`), and a custom id only in `generate_only` mode. The existing message prefix `task_id must be one of: adder4` is kept. The pattern is duplicated from `custom_spec`, because importing that module would create a cycle; a test pins that the two agree on 16 id shapes. New exported names: `CUSTOM_TASK_ID_RE` and `is_custom_live_task_id`. |
| Pairing and revalidation | `live_service.py`: `resolve_custom_spec` and `check_service_config(..., *, custom_spec=None)` | Every §4.2 row is refused inside `check_service_config`, so before the output-path check, the ledger lock and any provider call. The refused cases are: a custom id with no spec, a spec with a registry id, a non-`CustomSpec`, an invalid spec, a different derived id, and verify mode, a profile or a verifier. **The spec is never trusted as given.** It is rebuilt with `custom_spec.validate(spec.to_record())` (a `to_record` failure is caught), and the task, hash, prompt and manifest source all come from the rebuilt spec. |
| Custom path | `run_live_demo(..., custom_spec=None)` and `build_live_request` | The task is `spec.to_task_spec()`, and attempt 0 is `rtl-custom-v1` / `render_custom_prompt` whenever the task id is a custom id. The token preflight, reservation, storage, extraction, interface and admission steps are unchanged. In generate_only mode the trajectory stops after attempt 0, so no tool, worker or repair path is reachable. |
| Manifest `task_source` | `_manifest` | `{"kind": "registry"}` for registry runs; `{"kind": "custom", "custom_spec_version": "1", "spec_sha256": …}` for custom runs. No run file is added and `layout_version` is unchanged. |
| Reader table (§6.2) | `live_inspection._source_problems` | The manifest key set may be the legacy set, or the legacy set plus `task_source`. An absent source is a **legacy registry run** and cannot hold a custom id; a `registry` source cannot either. A custom source must be exactly the three keys, version `"1"` and a lowercase 64-hex hash, and `custom-` plus the first 16 hex digits of that hash must be the run's task id. Every other value is refused with a fixed message that does not repeat the value. |
| Registry binding (§6.3) | `_registry_problems` | `public_task.json` must equal `local_tasks.get_task_spec(task_id)` (an unknown id is a problem, not an exception). Attempt 0 must be `rtl-oneshot-v1`, with `prompt_text == render_prompt(registry task)`. Repair attempts keep their existing checks. |
| Custom runs (§6.4) | `_custom_problems` | `custom_spec.from_task_spec(public task)` must succeed, which checks the **full** derived task including id, revision, constraints, language, parameters, ports, clock and reset. The rebuilt hash must equal the manifest's. The run is generate_only, with exactly one attempt (index 0), no isolated record and never a `pass`. Attempt 0 is `rtl-custom-v1`, its text re-rendered from the stored task. |
| C1a-R1-N1 | `tests/unit/test_prompts.py` (that one test), contract §2.5 | The largest prompt is now derived: **8,286 bytes**, with unsigned `[63:0]` outputs. The signed 8,226-byte example is kept as a second assertion, and the fixture's task bytes (8,562) are pinned. The contract text is corrected. |
| Contract status line | `docs/contracts/custom_spec_v1/README.md` | Records C1a as approved with issues and C1b as awaiting review. |

**Reading of "byte-for-byte unchanged" (§4.2, row 1).** §6.1 requires new registry runs to write `task_source: {"kind": "registry"}`, so a new adder4 manifest gains one key. "Unchanged" is read as covering the request, prompt, fingerprint, task, records and behavior, all of which are unchanged and pinned. No existing test pins the live manifest key set (checked with `grep`), and every existing test passes **unmodified**.

## 2. Review C1a R1 §6 task list — claimed status

| # | Requirement | Claimed | Evidence (appended tests unless stated otherwise) |
| --- | --- | --- | --- |
| 1 | Full-match ids; every pairing refused before reservation or dispatch | **Done** | `test_a_custom_task_id_is_accepted_only_in_generate_only_mode`, `test_malformed_or_unknown_task_ids_are_refused` (13 refused shapes, including a trailing `\n`, uppercase, 15 or 17 hex digits and non-strings, plus the `adder4` control, which is accepted), `test_the_live_id_rule_agrees_with_custom_spec`. `test_custom_pairing_refusals_happen_before_anything_is_reserved` covers 9 rows; each asserts `provider.calls == []`, no run directory and **no ledger directory**. |
| 2 | Revalidate the spec at the service boundary | **Done** | Pairing cases 4–8: a non-spec, a reserved module name, an `INOUT` port, credential text and non-port objects. `test_a_tampered_spec_object_is_revalidated_not_trusted`: a directly edited `CustomSpec` derives its own id and is refused. |
| 3 | Request version, task/prompt linkage, source, no HDL, no repair, never PASS | **Done** | `test_a_custom_run_uses_the_spec_task_custom_prompt_and_source` checks the manifest source and prompt version, the stored task through the real `load_record`, the request text, call operations `[count_tokens, generate]`, and the guard reporting no `iverilog`, `vvp` or `docker`. `test_registry_runs_record_the_registry_source_and_keep_the_one_shot_prompt`. `test_different_specs_reach_the_provider_as_different_requests`. |
| 4 | Admission categories and generated-not-verified semantics preserved | **Done** | `test_custom_outcome_matrix_keeps_the_existing_generate_only_records` covers 8 rows: success, extraction error, candidate too large, interface mismatch, policy violation, provider error, token count failed, over the token limit. Each asserts the stored verdict, category and stop reason, one attempt, no isolated record, no PASS and no tool start. `test_cancelling_a_custom_run_keeps_the_reservation_open`. No enum, table or validator changed. |
| 5 | Inspector: full equality, source and version, legacy handling, attempt-0 binding, repaired histories | **Done** | `test_custom_runs_inspect_complete` (5 rows). `test_a_legacy_registry_run_without_task_source_still_inspects`. `test_a_legacy_repaired_history_still_inspects`. `test_a_custom_task_is_never_read_without_its_custom_source`. `test_unsupported_task_sources_are_refused_without_echo` (12 values, including a 100,000-character string). `test_the_source_hash_must_give_the_run_id_and_match_the_rebuilt_spec`. `test_a_registry_run_cannot_claim_a_custom_source`. `test_a_tampered_custom_public_task_is_refused` (6 fields, each with its expected check named). `test_a_tampered_custom_port_is_refused_by_the_spec_rebuild`. `test_the_custom_prompt_is_re_rendered_from_the_stored_task`. `test_registry_binding_refuses_an_edited_public_task_and_attempt_0_prompt`. `test_custom_rules_refuse_verification_pass_repairs_and_isolated_records`, which checks results that cannot be produced through the service directly on the rule. `test_an_unknown_registry_task_is_a_problem_not_an_exception`. |
| 6 | Fake-provider coverage, exact files and released ownership | **Done** | This file, §3 and §5. |

**Tamper tests assert the new rule's own message**, not a message from an earlier check. Where an older check fires first (a `language_profile` or `parameters` edit fails `check_task_spec` before the rebuild), the test names that check explicitly.

## 3. Executed evidence

All runs were offline, with `ANTHROPIC_API_KEY` removed from the environment. Scratch directory: `S=/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/c1b`.

| Command | Result |
| --- | --- |
| Existing tests first, **before any test was appended**: `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit .venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning --basetemp $S/existing-tmp tests/unit/test_live_service.py tests/unit/test_live_verify.py tests/unit/test_live_inspection.py tests/unit/test_live_models.py tests/unit/test_demo_app.py tests/unit/test_cli_live.py tests/unit/test_prompts.py tests/unit/test_custom_spec.py tests/integration/ -k "live or demo or prompt or custom"` | **749 passed**, 122 deselected, with the new service and inspector code in place. |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit .venv/bin/python -m pytest -p no:cacheprovider -q -W error::SyntaxWarning tests/unit/test_live_inspection.py` (after appending) | **117 passed** |
| `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp "$S/full-tmp" --junitxml="$S/full.xml"` (the default full suite) | **2573 passed**, 0 failures, errors or skips, exit 0 (224.9 s), according to the junit file: the C1a review's 2502 plus the 71 new cases. Per-file counts are `test_live_models` 262, `test_live_service` 77, `test_live_inspection` 117, `test_prompts` 20 and `test_custom_spec` 159. The run includes the 33 existing live and isolated integration cases (reviewed fixtures, mocked providers). Afterwards, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` printed nothing: no worker container remains. |
| `.venv/bin/python $S/compat.py $S` (scratch) | Results listed below this table. |
| `.venv/bin/python $S/mutate.py "$PWD" "$S"` (scratch) | Results listed below this table. |
| A prefix check against the C1a reviewer's snapshot `/private/tmp/capstone-custom-c1a-review-1j0xxogo/after.json` | Results listed below this table. |

**`compat.py` results.**

- **Stored runs.** Copies of the **three** stored live runs in `runs/demo`, none of which has `task_source`, inspect **complete** under the new rules, with verdicts `unknown`, `pass` and `pass` as before. The fourth directory (`mock-…`) is a **repair-family** run that the live inspector has never read; `inspect_repair_run` still reports it complete.
- **Interim CLI behavior.** A `generate_only` config with a custom id passed to `live-generate --allow-paid-call` (no key in the environment) exits **2** with "a custom task needs its specification; there is no fallback to the task registry", and creates no output or ledger directory. Until C1c adds `--spec`, the CLI therefore refuses every custom id through the service.

**`mutate.py` results.** The script makes a scratch copy of `src`, `tests` and `pyproject.toml`, applies one mutation at a time, and runs the C1b tests. **Each of the 14 mutations is caught by at least one new C1b test:**

- the id rule: custom allowed in verify mode; `match` used instead of `fullmatch`;
- the service:
  - the spec trusted without revalidation;
  - a missing spec falling back to the registry;
  - a spec accepted with a registry id;
  - the one-shot prompt used for custom tasks;
  - no `task_source` written;
- the inspector:
  - an absent or `registry` source allowing a custom id (two mutations);
  - the spec hash not compared;
  - the custom prompt not re-rendered;
  - the registry public task or attempt-0 prompt not bound (two mutations);
  - a custom pass allowed.

The unmutated control has one failure, `test_legacy_examples_keep_their_family`. It is a copy artifact: it reads `docs/contracts/generation_v1`, which the copy omits, and it passes in the repository.

**Prefix check results.**

- **Append-only tests.** In `test_live_models.py`, `test_live_service.py` and `test_live_inspection.py`, everything before the appended C1b block hashes **identically** to the reviewer's C1a snapshot. The blocks add 35, 164 and 154 lines.
- **Changed files.** Comparing the whole snapshot with the working tree, the only changed files are the 9 claimed files (§5). The only unlisted new files are the git-ignored `src/verilog_copilot.egg-info/*`, dated November 8, 2026.

### Execution wording (C1a-R1-N2), with a correction note for C1a handoff R1

[C1a handoff R1](M3L7_C1A_RECORDS_HANDOFF_R1.md) §3 says "no paid call, Docker, Icarus or HDL execution". That is accurate only for work outside the regression suite. **The correct statement for C1a and for this slice:**

- no paid or API call;
- no standalone tool run;
- no new execution of model-generated RTL.

The default full suite, however, ran the repository's **existing reviewed integration tests**. The reviewer counted 33 worker integration cases, some of which execute Docker and Icarus on reviewed fixtures with mocked providers; others test refusals and launch nothing. The historical handoff is left unchanged; this note is its correction.

**Not done:**

- no API, token-count or SDK network request;
- no paid call or browser run;
- no install, FPGA work, commit or push;
- no CLI `--spec`, `live-verify` refusal, exit-status mapping (C1c) or webpage work (C2).

## 4. Limitations

- **CLI exit statuses and page headlines** for the §7 rows belong to C1c and C2. This slice tests the stored verdict, category and stop reason only.
- **Legacy runs are trusted to be registry runs.** The binding applies to every registry run, including legacy ones without `task_source`. All three stored live runs satisfy it (checked above). A copied run whose adder4 task or prompt was produced by an older prompt version would now inspect as incomplete. That is intended by §6.3, but it is new strictness.
- **No credential scan of stored files yet** (contract §9.10). No test scans a custom run's stored files with `secret_like_problems`. Spec validation refuses credential-like text before anything is stored, so a match is not possible today. The end-to-end scan is left for C2's tests.
- **Interface acceptance depends on the extraction and interface checks.** The success row's test module uses `output reg [3:0] q`; the reviewed checker accepts it, but the model's real output may use other legal forms. A rejected form ends as `unsupported_interface` or `interface_mismatch`, without verification.

## 5. Files changed (exact)

| File | Change | SHA-256 (final) |
| --- | --- | --- |
| `src/verilog_copilot/live_models.py` | `CUSTOM_TASK_ID_RE`, `is_custom_live_task_id`, the `check_live_config` id and mode rule, `__all__` | `e384e1b428122f2614423bd5c8d130f28a2de2b9ba641bfedf29f9c888d52429` |
| `src/verilog_copilot/live_service.py` | Docstring, imports, `resolve_custom_spec`, `_task_source`, the `check_service_config` keyword, `build_live_request` prompt selection, `_manifest` `task_source`, the `run_live_demo` `custom_spec` parameter | `c82fc0b66874940a5db589e78f7727a0d7cfde3d484d15811dce4ac315b06207` |
| `src/verilog_copilot/live_inspection.py` | Docstring, imports, `_source_problems`, `_registry_problems`, `_custom_problems`, the manifest key-set rule and one call | `2ab9839457f40b3c6364bac2ff74b489ee2aabc02b4decd7f0ff7ddb9aef40e8` |
| `tests/unit/test_live_models.py` | Appended (3 tests, 16 cases; 246 → 262) | `cf37e35b2c4d4bf753cc6ce398c566ffd33a5a0e936276fe5f003120255ef753` |
| `tests/unit/test_live_service.py` | Appended (7 tests, 22 cases; 55 → 77) | `66e887d0d595c4188eb23020d672129cd3f831d5c2d8c84602eeb2e97e05c42b` |
| `tests/unit/test_live_inspection.py` | Appended (13 tests, 33 cases; 84 → 117) | `0f68b12956458581551f7d7d9d3509af1904ffe36344e083bb7c99769634b9ed` |
| `tests/unit/test_prompts.py` | The C1a largest-prompt test only (N1) | `93f59e4f3207c4d5a0ca35b033f75483603086ac86146c4ee1437206cfe00476` |
| `docs/contracts/custom_spec_v1/README.md` | The status line and the §2.5 request-size wording | `2ffccbfa79a96dd22d4b69b2d8434423589568cdb747b07dba7f5bdd5a879717` |
| `docs/reviews/M3L7_C1B_SERVICE_HANDOFF_R1.md` | New (this file) | — |
| `docs/reviews/README.md` | One status line and one handoff row | — |
| `docs/ROADMAP.md` | The ledger row and one dated sentence | — |

**Unchanged:**

- `custom_spec.py` (`46ba1d0f…`) and `prompts.py` (`8a7c6d4a…`), at their C1a hashes;
- `cli.py`, `demo/*`, fixtures, checker files, gates, the real ledger and `runs/demo`.

## 6. Ownership

- **Claimed and edited:** the files in §5, per the ROADMAP ledger row.
- **Ownership is released.** No active editing claim remains.

**Next bounded task:** an independent Codex review of C1b. After approval, **C1c** goes under its own claim: `cli.py` gains `live-generate --spec`, read with the bounded regular-file reader and `custom_spec.from_record_json` before reservation, and `live-verify` refuses custom ids before measuring a profile; §7 exit statuses come with it. **C2** (the webpage form) follows. C3, a paid rehearsal, still needs its own authorization.

**Sequencing note for C1c.** The inspector now accepts custom runs as complete, but `demo/views.py` still uses registry wording, so it would show an admission FAIL badge, which §7 forbids for custom runs. Once `--spec` exists, C1c must keep custom output out of the demo's runs directory until C2 changes the display, or land together with C2. Nothing is exposed today, because no path can create a custom run yet.
