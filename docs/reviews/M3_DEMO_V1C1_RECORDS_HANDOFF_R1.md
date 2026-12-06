# M3 Demo v1 — Slice V1-C1 Records, Task, Prompt and Interface Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Implements:** [contract demo_v1](../contracts/demo_v1/README.md) §2–§5 as pure functions, the first half of [M3_DEMO_V1_PLAN](../milestones/M3_DEMO_V1_PLAN.md) §6 V1-C. The contract says to split V1-C if it grows. **V1-C2** will do the service, manifest, inspector, CLI and webpage spec-file wiring.
**Previous review:** [M3_DEMO_V1B_BUDGET_REVIEW_R1](M3_DEMO_V1B_BUDGET_REVIEW_R1.md), APPROVED WITH NON-BLOCKING ISSUES. Its §7 items 1 and 2 apply here, together with [V1-A review R1](M3_DEMO_V1A_CONTRACT_REVIEW_R1.md) N1 and §7 item 2.
**Authorization:** the user's "codex reviewed continue". **No paid call, ledger change, run edit, FPGA work, commit or push.**
**Status:** implemented and tested offline. It awaits independent Codex review and is not an approval.

## 1. What changed

**Version "2" is not runnable yet.**
- `custom_spec.from_record_json` now returns a `CustomSpecV2` for a version "2" file.
- `CustomSpecV2` is deliberately **not** a `CustomSpec`, so the unchanged `live_service.resolve_custom_spec` refuses it: "the custom specification must be a CustomSpec".
- `live-generate --spec v2.json --allow-paid-call` therefore exits 2 with zero provider calls, no ledger and no run directory. This is tested.
- V1-C2 replaces the refusal with the real path.

**`models.py`** (the only change to shared validation):
- `VERILOG_2005_KEYWORDS` moved here from `custom_spec`, which re-exports the same object, so `rtl` can use it without a new import edge.
- `CUSTOM_TASK_ID_RE`, `is_custom_task_id`, `CUSTOM_V2_TASK_REVISION = "u2"` and `is_open_interface_task(task)`.
- `check_task_spec` accepts `ports == ()` **only** for a full-match custom id at revision `u2` with neither clock nor reset (contract §3.2). Every other task keeps "ports must be a non-empty tuple". A non-empty port list is checked exactly as before.

**`live_models.py`:** `CUSTOM_TASK_ID_RE` is now `models.CUSTOM_TASK_ID_RE`, and `is_custom_live_task_id` delegates to it. A test pins that all three names agree.

**`custom_spec.py`** (version "1" behaviour unchanged):
- `derive_module_name(label, port_names)`: `derive-1`, the seven steps of §2.3.
- The label rules (§2.2):
  - 1–80 code points and at most 256 bytes;
  - already stripped;
  - every `Cc` character, lone surrogates and the 12 bidirectional controls give `unsafe_text`;
  - credential-like text gives `credential`;
  - messages call the field "name" and never repeat it.
- `CustomSpecV2` with `to_record` (nine keys, explicit nulls), `canonical_bytes`, `spec_sha256`, `task_id` and `to_task_spec` (revision `u2`, ports `()` when model-selected, label and origin not in the task).
- `validate_v2(record)`, which enforces:
  - the exact key set;
  - version "2";
  - the label rules;
  - the v1 description and module-name rules;
  - origin `declared` or `derived`, with a derived name recomputed by `derive-1`;
  - interface `declared` (the v1 port and role rules) or `model_selected` (ports, clock and reset must be `null`).
- `from_record_json` dispatches: version "2" goes to `validate_v2`; everything else takes the unchanged v1 path and messages.
- `from_describe_form(fields)` reads the §8.3 Describe names: `label`, `description`, `top_module`, `ports`, `clock`, `reset`.
  - It strips the label once and canonicalizes the description.
  - An empty module name means derived; empty or blank port text means model-selected.
  - A clock or reset with no ports is a field error on that field (V1A-P3).
  - An invalid typed module name is an error and is never replaced.
- One refactor: v1's three-line module-name check became `_top_module_problems`, shared by both versions. v1 output is unchanged; all 159 v1 tests pass unmodified.
- `_TASK_ID_RE` stays as an alias of the shared pattern, because an existing `test_live_models` case compares against that private name.

**`prompts.py`:**
- `rtl-custom-v1` and `rtl-custom-v2` now share one private builder, `_custom_prompt_text`. So the declared v2 prompt equals v1's text by construction: 1,163 bytes for the counter.
- `render_custom_v2_prompt(task)` requires a custom id and `u2`. For an open task it emits the §4 model-selected text: **1,455 bytes**, SHA-256 `cba9fa4e…`, byte-identical to the V1-A reference renderer; the largest is 5,258 bytes. The label is never in the prompt.
- `render_custom_prompt` now also requires `u1`, so it refuses any `u2` or open task.
- The registry `render_prompt` explicitly refuses an open task.

**`rtl.py`:**
- `validate_interface`'s module scan is extracted into `_scan_modules`, shared with the new observer. A differential check over 912 inputs shows identical results (§3).
- `validate_interface` returns `unsupported` with one fixed diagnostic for an open task, never `ok` or a list of "unexpected port" mismatches.
- `observe_interface(candidate, top_module)` is checker `observe-1`. It covers every §5.2 row and accepts exactly what a user could declare: 1–32 input/output ports, scalar or `[N:0]` with 1 ≤ N ≤ 63, names of at most 64 characters that are not keywords or the module name, and at least one output.
- Its `ok` diagnostic lists **every observed port** in header order: "model-selected interface (observe-1): 3 ports: input clk, input rst, output [1:0] state; not compared with any declaration".
- `format_port` and the `OBSERVE_*` limits are exported, and a test pins the limits to the `custom_spec` limits.

**Contract (`docs/contracts/demo_v1/README.md`):**
- A dated status note.
- §5.2's `ok` diagnostic now lists the ports.
- §5.4 was rewritten for N1 (§2 below).

## 2. Review items

| Item | Status in this slice | Evidence |
| --- | --- | --- |
| **M3-V1A-R1-N1**, the status-only binding promise | **Addressed in the contract and pinned here; the inspector half is in V1-C2.** | §5.4 now states the actual guarantee: one pinned checker (`observe-1`); any change to its results is a new version with its own read rule; and the inspector (V1-C2) compares the stored interface stage message, which lists every port, as well as the status. Tests: `test_observe_1_readings_are_pinned` (candidate to status **and** port list), `test_status_alone_does_not_distinguish_readings_so_ports_are_compared`, and `test_thirty_two_ports_with_long_names_are_read_in_full`. The message comparison is described as V1-C2's rule, not as a guarantee already in force. |
| **M3-V1B-R1-N1**, mislabelled evidence in the V1-B handoff | **Corrected here; [V1-B handoff R1](M3_DEMO_V1B_BUDGET_HANDOFF_R1.md) is preserved.** | That handoff's "fake providers and fake children only" (line 9) and "Docker … not executed" (§3) were inaccurate. Its full-suite run used fake providers, fake children for the webpage tests, **real host Icarus** and the **real isolated Docker worker** for the existing fixture regressions (28 isolated-Icarus and 5 live-verify-worker tests, unskipped), with reviewed synthetic fixture bytes. It made no paid API call and no image build or pull. The same classification applies to this slice's full-suite run (§3). |
| M3-V1A-R1-N2 (navigation wording) | Deferred to V1-D/V1-E | Unchanged |
| Software-closeout N1/N2, native browser follow-up | Deferred to V1-E | Unchanged |

## 3. Commands and results

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1c1`. Every command ran with `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1`.

**Evidence classes:**
- no SDK or network call and no paid request;
- the new tests are pure functions;
- the full suite additionally exercises the existing fake-provider service tests, the fake-child webpage tests, real host Icarus 13.0 and the real isolated Docker worker on reviewed synthetic fixtures, with no image build or pull.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full --junitxml=$S/full.xml tests` | Final run: **2987 passed, 0 failed, 0 errors, 0 skipped, exit 0** (379.5 s; junit agrees). The first run gave 3 failed / 2983 passed; all three are explained and resolved in §7. |
| `pytest … tests/unit/test_custom_spec_v2.py` | **160 passed** (39 test functions) |
| `pytest … tests/unit/test_cli_live.py -k version_2` | 1 passed: a v2 spec file, then exit 2, no provider call, no ledger, no run |
| `pytest … tests/unit/test_prompts.py tests/unit/test_custom_spec.py` | 179 passed, unmodified files |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` after the suite | Empty, exit 0 |
| **Interface differential.** `$S/diff_iface.py` runs `validate_interface` on 110 distinct `(candidate, task)` pairs harvested from the unit suite (a scratch pytest plugin, `$S/plug/record_iface.py`, wrapped the function during a 2,689-test run), plus 45 `.v` files under `tests/`, `runs/` and `sandbox/` and 11 edge candidates, each against 8 tasks. Recorded before any `rtl.py` edit and again after the edits. | **912 of 912 `InterfaceCheck` results identical** (595 mismatch, 205 unsupported, 112 ok) |
| Contract figures reproduced by code (and pinned in tests) | Both example hashes and byte counts (438 and 609); the public task example equal in every field; the v1 vector `9c1fc499…` unchanged; all 11 `derive-1` vectors; 1,455-byte model-selected prompt equal to the V1-A reference renderer; declared v2 equal to v1 (1,163 bytes); worst case 5,258 bytes |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json` (the real ledger; not the `runs/preflight` artifact) | Unchanged (`5d74780c…`), rechecked after the documentation updates |
| `git diff --check` on the changed files | Clean |

**No old-source control was run.** The new tests exercise new functions, so on the old source they would fail only with missing-name errors, which proves nothing. The behaviour that already existed is guarded instead by:
- the differential above;
- the unmodified v1, prompt and interface suites;
- the full suite.

**Not executed:** the service, storage, inspector, CLI success path and webpage for v2 (V1-C2 and V1-D); any browser; any API call.

## 4. §12 V1-C acceptance: done here versus V1-C2

| §12 item | V1-C1 |
| --- | --- |
| §2.3 and §2.5 vectors; label rules; origin recomputation; clock or reset without ports refused | Done |
| v1 vector and v1 `--spec` unchanged | Done (vector, dispatch and the 159 unmodified v1 tests); the CLI v1 path is covered by the existing CLI tests in the full suite |
| `check_task_spec` predicate both ways, with each §3.2 refusal | Done: open task accepted; 9 negatives (registry, uppercase, 15 or 17 digits, `u1`, `U2`, clock, reset, list); declared `u2` checked as today; `check_request` accepts an open task |
| Declared v2 prompt equals v1; model-selected bytes pinned | Done |
| `observe_interface` cases for every §5.2 row; `validate_interface` unchanged | Done: 24 outcome cases, 4 pinned `ok` readings, 32-port maximum, the differential |
| Service with one count and one inference and the correct dispatch | **V1-C2** |
| Manifest `task_source` v2 writer; the §6.2 reader table with tampering; inspector §5.4 rule | **V1-C2** |
| Maximum-size fixtures (spec file, form body, manifest and artifact accounting) | **V1-C2** (the 32-port maximum observer reading is done here) |
| Offline paths still refuse a custom id (`build_generation_request`, `generation_storage`, `repair_*`) | **V1-C2**. `render_prompt`, which `build_generation_request` calls, refuses an open task here. |
| Existing runs inspect unchanged | Full suite; inspector unchanged in this slice |

## 5. Choices to review

1. **Blank port text means model-selected.** Port text that is empty, or holds only spaces and line breaks, selects the model-selected interface. The contract says "an empty field".
2. **Label messages say "name"**, the page's word, with field id `label`.
3. **Derived-name mismatch.** In a record, a derived name that does not match `derive-1` is reported on `top_module`.
4. **`Cc` is enforced by the existing C0/DEL/C1 check.** A one-off check over all 1,114,112 code points confirmed that Unicode `Cc` is exactly C0, DEL and C1. That keeps `unicodedata` out of `custom_spec`'s import allow-list test, which stays unchanged.
5. **Open-task refusals.** `validate_interface` on an open task returns `observed_ports=None`, and `observe_interface` returns the parsed ports with `unsupported` subset results. Pages must use the status before showing ports (V1-D).

## 6. Files changed

Line counts are `git diff --no-index --numstat` against the pre-edit copies in `$S/base/`, taken at 2026-12-05 15:31:52 before any edit in this slice. They are not against HEAD, because these files already differed from HEAD before V1-C1. `tests/unit/test_rtl_generation.py` has no copy there, so it has no count.

| File | Change | SHA-256 prefix after |
| --- | --- | --- |
| `src/verilog_copilot/models.py` | keyword set, custom-id pattern, `u2` predicate (+43/−1) | `a4f72161d009` |
| `src/verilog_copilot/live_models.py` | reuses the pattern (+2/−2) | `4ec4999ea349` |
| `src/verilog_copilot/custom_spec.py` | version "2" (+265/−25) | `f5a57a26be04` |
| `src/verilog_copilot/prompts.py` | shared builder, `rtl-custom-v2`, refusals (+65/−12) | `49f188b55765` |
| `src/verilog_copilot/rtl.py` | `_scan_modules`, open-task guard, `observe_interface` (+132/−22) | `7bf432ff82df` |
| `tests/unit/test_custom_spec_v2.py` | new, 39 tests and 160 cases | `532bfc374827` |
| `tests/unit/test_cli_live.py` | one appended test; the `wrong-version` expected message (declared, §7) and a new `unknown-version` case | `8fbe7ffed34e` |
| `tests/unit/test_rtl_generation.py` | the M1 AST guard exempts `validate_interface` only (declared, §7) | `b086fe620608` |
| `docs/contracts/demo_v1/README.md` | status note; §5.2 `ok` text; §5.4 rewritten | `507775a5bfa3` |
| `docs/reviews/M3_DEMO_V1C1_RECORDS_HANDOFF_R1.md`, `docs/reviews/README.md`, `docs/ROADMAP.md` | this handoff; status line and row; claim row and one dated sentence | — |

**Two existing tests changed (declared in §7).** `tests/unit/test_custom_spec.py` was claimed in case a change was needed; `cmp` against `$S/base/` shows it byte-identical.

**Unchanged, and how that is known:** `live_inspection.py` (`546fd652e53b`) and `demo/app.py` (`946dfa2746a3`) match the hashes recorded in the V1-B handoff. `live_service.py`, `live_storage.py`, `live_ledger.py`, `cli.py`, `demo/jobs.py`, `demo/views.py` and the contract example files have no pre-slice copy. Their evidence is that `find demo docs/contracts src tests -type f -newermt "2026-12-05 15:31:52"` lists only the files claimed above, so no file outside the claim was written after the snapshot. Many of these files are untracked, so `git diff` is not evidence for them.

## 7. Declared changes to existing tests

The first full-suite run on this slice gave **3 failed, 2983 passed**. All three failures were guards reacting to intended changes:

| Test | Why it failed | Change |
| --- | --- | --- |
| `test_cli_live.py::test_a_refused_spec_file_reserves_constructs_and_writes_nothing[wrong-version]` | A six-key record marked version "2" now goes to the v2 validator, which refuses it by its key set instead of `custom_spec_version must be "1"`. It is still exit 2, with nothing built, reserved or written; only the message differs. | Expected message updated. A new `unknown-version` case (version "3") keeps the old message pinned. |
| `test_live_models.py::test_the_live_id_rule_agrees_with_custom_spec` | It reads the private name `custom_spec._TASK_ID_RE`, which this slice had removed | **No test change.** `custom_spec._TASK_ID_RE` is kept as an alias of `models.CUSTOM_TASK_ID_RE`. |
| `test_rtl_generation.py::test_existing_m1_definitions_are_unchanged` | It requires every pre-existing `rtl.py` definition to be AST-identical to HEAD. `validate_interface` gained the open-task refusal that contract §3.2 requires, and now calls `_scan_modules`. | That one name is exempted, with a comment citing this handoff. Every other definition is still compared. The behavioural evidence is the 912-input differential (§3) and the unchanged interface tests. |

**Next:** Codex review of V1-C1. Then V1-C2 under its own claim:
- the service dispatch (observer for open tasks, one count and one inference);
- manifest `task_source` v2;
- the inspector's §6 rules with the §5.4 message comparison;
- the CLI and `demo/jobs.py` spec file;
- the maximum fixtures;
- the offline-path refusals.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.
