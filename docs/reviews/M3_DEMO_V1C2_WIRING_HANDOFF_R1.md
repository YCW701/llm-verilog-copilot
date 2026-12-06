# M3 Demo v1 — Slice V1-C2 Service, Manifest, Inspector, CLI and Job Wiring Handoff R1

**Date:** December 5, 2026 (America/New_York)
**Implementer:** Claude Code
**Implements:** [contract demo_v1](../contracts/demo_v1/README.md) §5.4, §6 and the §9 label source; the second half of [M3_DEMO_V1_PLAN](../milestones/M3_DEMO_V1_PLAN.md) §6 V1-C.
**Addresses:** [M3_DEMO_V1C1_RECORDS_REVIEW_R1](M3_DEMO_V1C1_RECORDS_REVIEW_R1.md) (APPROVED WITH NON-BLOCKING ISSUES): its §6 items 1–7, and the open half of **M3-V1A-R1-N1**.
**Authorization:** the user's "codex reviewed continue". **No paid call, ledger change, run edit, image build or pull, FPGA work, commit or push.**
**Status:** implemented and tested offline. It awaits independent Codex review and is not an approval. Pages (§8, §9 display) are V1-D.

## 1. What changed

**Version "2" now runs, generate-only.** `live-generate --spec FILE` accepts a version "2" file. The service writes the v2 manifest source, uses the `rtl-custom-v2` prompt, reads a model-selected interface with `observe-1`, and the inspector verifies all of it. Only fake providers have exercised this path; no real described-circuit run has been made.

**`rtl.py`** (+12/−0): one new function, `read_interface(candidate, task)`. It calls `observe_interface(candidate, task.top_module)` for a task that `models.is_open_interface_task` accepts, and `validate_interface` otherwise. Nothing existing changed. The live service and the live inspector both use it, so a stored reading is re-derived by the rule that produced it. The offline `controller.py` and `repair_controller.py` still call `validate_interface` directly (registry tasks only); this is deliberate and they are unchanged.

**`live_service.py`** (+40/−15):
- `resolve_custom_spec` accepts a `CustomSpec` or a `CustomSpecV2` and rebuilds it with `validate` or `validate_v2` from `to_record()`. Construction failures (`AttributeError`, `TypeError`, `ValueError`) are refused as before. **Everything after this step uses only the rebuilt spec**: task, manifest record and prompt. A forged model-selected object that carries ports loses them in `to_record`, so the run uses the genuine portless task (tested).
- `_task_source` writes `{"kind": "custom", "custom_spec_version": "2", "spec_sha256", "record"}` for a v2 spec (§6.1). The v1 and registry sources are unchanged.
- `build_live_request` picks `rtl-custom-v2` for a custom task at revision `u2`; v1 custom and registry prompts are unchanged. Each renderer still refuses the other revision.
- The interface stage calls `rtl.read_interface`. For a model-selected task, the observer's diagnostic (it lists every port) is stored as the interface stage message; a non-`ok` reading is the stop message, as before.
- Unchanged: one token count, at most one inference, the manifest written before the public task, request and any provider call, generate_only only (a custom id in verify_isolated is still refused by `check_live_config`), no HDL tool.

**`live_inspection.py`** (+127/−14):
- `_source_problems` sends a `custom_spec_version == "2"` source to `_v2_source_spec`, which requires, in order:
  1. exactly the four keys, `kind` "custom", lowercase 64-hex `spec_sha256`;
  2. `custom-` + `spec_sha256[:16]` equal to the run's task id;
  3. `custom_spec.validate_v2(record)` (so `derive-1` is recomputed for a derived name);
  4. the stored record exactly equal to its validated form (`_same`, canonical JSON);
  5. the record's hash equal to `spec_sha256`.
  Every message is fixed text: the label and description are never repeated (tested with a marker label and a credential).
- `_custom_v2_problems`: the shared generate-only rules, `public_task.json` equal in every field to the record's `to_task_spec()`, and attempt 0's prompt version `rtl-custom-v2` with text equal to `render_custom_v2_prompt` of that task. The custom layout rule applies unchanged.
- `_generate_only_problems` is factored out of `_custom_problems` and shared by both versions. `_custom_problems` keeps its signature and messages.
- `_derivation_problems` re-reads the interface with `rtl.read_interface`, then calls `_interface_message_problems`: **for every revision `u2` custom task, the stored INTERFACE stage message must equal the re-derived diagnostics.** This closes the inspector half of N1 (§3).
- The v1 unsupported-source message now reads "… registry or custom (version 1 or 2) source"; existing tests match the unchanged prefix.
- New `manifest_custom_spec_v2(root)` for History (§9): one bounded, contained, no-follow read of `manifest.json`, the live family check, then the same `_v2_source_spec` rules against the manifest's `task_id`. It returns the validated `CustomSpecV2` or None and never raises. It is not an inspection: it says nothing about the rest of the run.

**`cli.py`** (+5/−2): `--spec` help and the module docstring mention version "2". The command's code is unchanged: `from_record_json` already dispatched on the version, and the spec is passed to the service.

**`demo/jobs.py`** (+5/−4): `start_custom` accepts a `CustomSpec` or a `CustomSpecV2` and writes its canonical bytes as the spec file for the unchanged `live-generate --spec` command. `demo/app.py` and `demo/views.py` are unchanged, so the page cannot yet submit version "2".

**Contract** (+3/−2): a V1-C2 status update and a §5.4 implementation note (the message rule's scope, §4 below).

## 2. Review V1-C1 R1 §6 acceptance, item by item

| Item | Status | Evidence |
| --- | --- | --- |
| 1. Service: revalidate; prompt and checker from the validated task; one count, one inference; generation only | Done | `test_a_model_selected_run_makes_one_count_one_inference_and_stores_the_record`; the 9-row outcome matrix; the forged-object test; 9 pairing refusals before any reservation |
| 2. Storage: the exact nine-key record in `task_source`; v1 preserved | Done | the manifest's record equals the contract example record as parsed JSON; v1 and registry source tests unchanged and passing; nine saved runs inspect complete |
| 3. Inspection: §5.4 status and full message, tamper tests with rehashing; refuse wrong versions, label, origin, hash, task, prompt | Done | §3 below; 6 unsupported-source rows; a downgrade to a three-key version "1" source with the same hash (both example runs) is refused by the v1 rebuild of the `u2` task, with no fallback; registry and other-custom-id rows; 8 record tampers; declared label-hash and relabel-with-rehash cases; public task and prompt bindings |
| 4. CLI and jobs: v1 and v2 through the bounded file read; generate only | Done | both example files exit 3 and inspect complete; a malformed v2 file still exits 2 with nothing reserved; job spec-file test |
| 5. Limits and partial evidence: maximum fixtures; validated label for incomplete runs | Done | §5 below; label reader cases (§6) |
| 6. Offline isolation: registry, offline generate and repair refuse custom ids; no trusted text in prompts; no authority from model text | Done | `local_tasks`, `check_registry_task_id` and `local_fixtures.get_bundle` (no trusted checker) refuse v2 ids; `generate --task` and `repair --task` exit 2 at argument parsing; `live-verify` exits 2 before measuring; an adder4-copying description gets the custom prompt with no testbench line; model text claiming "Verified: PASS" stays `generation_only` with no HDL tool |
| 7. Handoff, ownership, review request | Done | this file; §9 |

## 3. N1: the stored stage message binds the observed ports

**Rule.** For a revision `u2` custom task, the attempt's INTERFACE stage message must be exactly `" | ".join(diagnostics)` of the re-derived reading. An `ok` model-selected reading's message lists every port, so a changed name, direction, range or signedness changes it even when the status stays `ok`.

**Tamper tests.** `substitute()` edits the stored model text and then updates every record that binds the candidate: the response's `raw_text`, `raw_sha256` and `raw_bytes`; `candidate.v`; `candidate.json`'s hash and size; the result's `candidate_sha256` and extraction span; and every inventory hash. Then:

| Substitution (status stays `ok`) | Problems reported |
| --- | --- |
| port name `ew_light` → `ew_lamps` | exactly one: "attempt 0: the stored interface stage message is not the reading the candidate bytes give" |
| direction `input rst` → `output rst` | the same single problem |
| range `[1:0] ns_light` → `[2:0]` | the same single problem |
| signedness `ew_light` → `signed` | the same single problem |
| editing only the stored stage message in `result.json` | the same single problem |
| an edit that leaves the ports alone (helper control) | none: inspects complete |

**Mutation control.** With only `_interface_message_problems` replaced by a function returning `[]` (monkeypatched in the test), each of the four substitutions **inspects complete**. So the message comparison is the binding that catches them; nothing else does. This control is in the suite, not a one-off script.

**Scope (a choice, §4).** The contract requires the comparison for a model-selected `ok`. The implementation applies it to every revision `u2` reading: each status, declared and model-selected. The service stores the diagnostics as the message in all those cases, so it is the same rule, stricter. Registry and version "1" tasks are never revision `u2`, so they are not reached (tested directly), and their stored runs inspect unchanged.

**What this is not.** It is a consistency check with the same frozen checker (`observe-1`), not a second parser.

## 4. Choices made

1. **One dispatcher in `rtl.py`** instead of two copies of the branch, so the service and inspector cannot drift.
2. **Message rule on every `u2` reading** (§3), not only model-selected `ok`.
3. **The v2 branch is selected by `custom_spec_version == "2"`** in any dict source, then the exact key set is required. A three-key or five-key v2 source is refused as unsupported, never read by the v1 path.
4. **Task id before record validation** in `_v2_source_spec`: a relabelled record with its hash recomputed fails on the task id, and the label is never validated or used.
5. **`manifest_custom_spec_v2` returns the spec, not the label**, so V1-D can show origin and interface kind too. It reads only the manifest; the caller decides which rows are inspected (§9's window rule).
6. **The display gap is left for V1-D.** `views._custom_view` reads only version "1" public tasks, so a complete v2 run currently shows "public_task.json no longer gives this custom run's specification; nothing in it is claimed": no label, no verdict, no exception (tested). That wording reads like tampering; V1-D replaces it. The page cannot start a v2 job until then, so only CLI-made v2 runs can reach it.

## 5. Maximum-size fixtures (pinned)

Each worst case is derived, then pinned to the exact measured value.

| Bound | Worst case | Pinned | Cap |
| --- | --- | --- | --- |
| Label, canonical JSON escape | 21 `"` + 58 four-byte + 1 three-byte (80 code points, 256 bytes; exhaustive search) | 277 bytes | — |
| Label, ASCII escape / percent-encoding | 64 four-byte characters | 768 bytes | — |
| Largest canonical v2 record | declared origin and interface, v1's largest ports and description, the largest label | **10,245 bytes** | 32 KiB file |
| Largest `indent=2` ASCII-escaped file | 2,000 `é` description, 64-emoji label | **19,043 bytes** | 32 KiB file |
| Largest Describe body **with no strippable padding** | label 768 + description 15,996 (666 emoji and 1,334 CRLF line breaks) + module name 64 + ports 12,274 (one minimal line, tabs to 4,096) + 155 fixed bytes (43-char token, 22-char nonce, mode, confirm, keys) | **29,257 bytes** | 32 KiB `/jobs` |
| Manifest `task_source` addition | the largest ASCII-escaped record, in the writer's own `indent=2` encoding | **20,163 bytes** (the contract measured 19,999 on a smaller fixture) | 8 MiB inspection read; 32 MiB run budget |
| Model-selected interface message | 32 `output signed [63:0]` ports, 64-character names | **2,865 characters**, stored in full | no length bound on stage messages |

The largest declared run and the largest model-selected run both go through the fake-provider service, stay inside the artifact budget less the terminal reserve, and inspect complete. **The body figure is not an absolute maximum.** Whitespace around the label or the description is legal form input of any length that canonicalization strips, so only the 32 KiB transport cap bounds it, and a padded form may be refused, as custom_spec v1 says of padded files. 29,257 bytes is the largest body without such padding. It uses this server's fixed fields; V1-D re-pins it end to end with its own form.

## 6. History label reader

`manifest_custom_spec_v2` returns the spec for: a complete model-selected run; a complete declared run; a run cancelled at the token count, with no `result.json` (the reservation stays open). It returns None for: a label edit; a relabel with its hash recomputed; a manifest `task_id` change; a registry source; a manifest without the live family tag; a non-object manifest; malformed JSON; a missing manifest; a manifest over 8 MiB; a symlinked manifest; a v1 run; a registry run; a missing directory; a symlinked run directory. None of the 23 manifests under `runs/` gives a v2 spec.

## 7. Validation

`$S` is `/private/tmp/claude-501/-Users-ycw-Desktop-Capstone/79ecae96-786b-499a-92aa-c83d8ffc76fd/scratchpad/v1c2`. Every command ran with `env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1`.

**Evidence classes.** Providers are fake (`FakeProvider`) throughout; the job test uses fake child commands. The full suite also includes the existing real host-Icarus tests and the real isolated Docker worker on reviewed synthetic fixtures (the approved image, already present). No paid call was made, and no image was built or pulled. None of this is a live-model result.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --basetemp $S/bt8 tests/unit/test_custom_v2_runs.py` | **76 passed** (33 functions), final version |
| `pytest … test_live_service.py test_live_inspection.py test_custom_spec_v2.py test_custom_spec.py test_cli_live.py test_rtl_generation.py test_prompts.py test_custom_v2_runs.py test_demo_app.py test_live_verify.py test_live_models.py` | **1418 passed**, 0 failed (207 s); run before the two downgrade cases were added, which the full suite below includes |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning --basetemp $S/bt-full2 --junitxml=$S/full2.xml tests` | Final run: **3065 passed, 0 failed, 0 errors, 0 skipped, exit 0** (360.1 s; junit agrees). 3065 = 2987 (V1-C1) + 76 new + 2 net from the declared CLI change (one test replaced by three cases). An earlier run before the downgrade cases gave 3063 passed / 0 skipped. Includes the existing real host-Icarus and real isolated-worker fixture tests. |
| The focused command above (before the downgrade cases were added) with host Icarus removed from `PATH` (`PATH=/usr/bin:/bin`) | **1418 passed, 0 skipped**, exit 0 (207.8 s). These files replace the isolated launch or `find_docker` and the autouse guard blocks `iverilog` and `vvp`; that is not proof that no real backend could be reached, so no backend claim is made. This is a focused run, not a second full-suite matrix. |
| `$S/../v1b/inspect_real.py` (read-only inspection of every saved live run) | All **nine** US$25 runs `complete`, 0 problems; identical to the V1-B listing |
| `shasum -a 256 ~/.verilog-copilot/live/spend_ledger.json` before and after | Unchanged (`5d74780c…`) |
| `shasum -a 256` of all 362 files under `runs/`, before and after | Unchanged |
| Hash inventory of 100 source, test, demo and contract files, before and after | Only the claimed files changed (§8) |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` after the runs | Empty, exit 0 |

## 8. Files changed

Line counts are `git diff --no-index --numstat` against the pre-edit copies in `$S/base/`, taken before the first edit in this slice; these files already differed from HEAD before V1-C2.

| File | Change | Lines | SHA-256 prefix after |
| --- | --- | --- | --- |
| `src/verilog_copilot/rtl.py` | `read_interface` only | +12/−0 | `152a20c6c160` |
| `src/verilog_copilot/live_service.py` | v2 rebuild, source, prompt, interface dispatch | +40/−15 | `dc5c47b80c40` |
| `src/verilog_copilot/live_inspection.py` | v2 reader, §5.4 message rule, shared rules, label reader | +127/−14 | `a871cc08652c` |
| `src/verilog_copilot/cli.py` | help and docstring | +5/−2 | `5090493e20fb` |
| `demo/jobs.py` | `start_custom` type check and docstring | +5/−4 | `7cb55514f8c9` |
| `tests/unit/test_custom_v2_runs.py` | new: 33 functions, 76 cases | 728 lines | `cd5ff977856b` |
| `tests/unit/test_cli_live.py` | declared, §9 | +24/−6 | `6265e9fc4841` |
| `tests/unit/test_custom_spec_v2.py` | declared, §9 | +6/−5 | `cfa25f0edf0c` |
| `docs/contracts/demo_v1/README.md` | status update; §5.4 note | +3/−2 | `01c7dddd3fb5` |
| this handoff, `docs/reviews/README.md`, `docs/ROADMAP.md` | handoff; status line and row; claim row and one dated sentence | — | — |

**Unchanged, verified by hash against the pre-slice inventory:** `models.py`, `custom_spec.py`, `prompts.py`, `live_models.py`, `live_storage.py`, `live_ledger.py`, `controller.py`, `repair_controller.py`, `demo/app.py`, `demo/views.py`, `demo/static/*`, every other test file (including `test_live_service.py`, `test_live_inspection.py` and `test_demo_app.py`) and every contract example file.

## 9. Declared changes to existing tests

Both pinned the V1-C1 refusal that this slice replaces by design.

| Test | Before | After |
| --- | --- | --- |
| `test_custom_spec_v2.py::test_the_unchanged_service_refuses_a_version_2_spec` | `resolve_custom_spec` refused a v2 spec ("must be a CustomSpec") | Renamed `test_the_service_rebuilds_a_version_2_spec`: it returns the rebuilt spec with no problems. The module docstring sentence about the refusal is updated. |
| `test_cli_live.py::test_a_version_2_spec_file_is_refused_before_any_spend` | a v2 file exited 2 with nothing reserved | Replaced by `test_a_version_2_spec_file_runs_generate_only_and_inspects_complete` (both example files: exit 3, one count and one inference, the exact record in the manifest, `rtl-custom-v2`, inspected complete) and `test_a_malformed_version_2_spec_file_is_still_refused_before_any_spend` (clock without ports: exit 2, no provider, ledger or run), which keeps refusal-before-spend pinned for v2 |

No other existing test changed. `test_live_service.py`'s "not a spec" case still matches, because the message is now "must be a CustomSpec or CustomSpecV2".

## 10. Limitations and carried issues

- **No real described-circuit run.** Fake providers only; a live v2 run needs a separate budgeted authorization.
- **Display (V1-D):** the result page and History do not show v2 runs yet (§4 item 6); the Describe page cannot submit version "2".
- **M3-V1A-R1-N1:** both halves are now implemented; closure is Codex's to verify.
- **M3-V1A-R1-N2**, native History/result-link focus and software-closeout N1/N2: unchanged, deferred to V1-D/E.
- The maximum body bound is pinned with this server's fixed fields; V1-D's form fields may differ slightly and must re-pin it end to end.

**Next:** Codex review of V1-C2. Then V1-D (pages) under its own claim.

**Ownership:** released by Claude Code on December 5, 2026. Claude Code holds no active editing claim.
