# M3 Demo v1 — V1-C2 Independent Wiring Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 demo v1, V1-C2 service, manifest, inspector, CLI and job wiring  
**Reviewer:** Codex  
**Verdict:** **APPROVED WITH NON-BLOCKING ISSUES — backend/CLI scope only**  
**Handoff:** [V1-C2 handoff R1](M3_DEMO_V1C2_WIRING_HANDOFF_R1.md)  
**Contract:** [demo_v1 §5.4, §6 and §9 label source](../contracts/demo_v1/README.md)  
**Previous review:** [V1-C1 R1](M3_DEMO_V1C1_RECORDS_REVIEW_R1.md)

## 1. Conclusion

V1-C2 meets the reviewed backend acceptance criteria. A validated v2 specification can now pass through the CLI/service into generation-only storage and independent saved-run inspection. The model-selected interface is bound by its complete stored diagnostic as well as status. **M3-V1A-R1-N1 is independently verified fixed.**

No Critical or Important production defect was established. One Minor test-documentation/guard issue is recorded below. **Claude may proceed to V1-D under a fresh exact-file claim.** This is not approval of the redesigned webpage: it cannot submit v2 yet, and its old v1-only result renderer currently shows a v2 archive with nothing claimed. That documented display gap belongs to D.

All new generation evidence here uses fake providers. No real described-circuit API result, behavioral correctness, custom RTL simulation/repair, or FPGA completion is established. Custom circuits remain **generation-only, never verified**.

## 2. Changes inspected and preserved boundaries

Read the shared requirements/architecture/ownership, demo-v1 contract and work order, C1 review and C2 handoff. Claude released ownership. Compared actual files against the independent C1 review inventory; source/test/demo/contract pre-edit copies were hash-verified before using them for diffs. Coordination documents legitimately contain the intervening C1 review updates, so they were not treated as pre-implementation code baselines.

- `rtl.read_interface` is additive. Every existing RTL function retains its C1 AST. Live service/inspector share the dispatcher; offline controllers retain their registry-only declared-interface path.
- `resolve_custom_spec` rebuilds both versions through the appropriate validator. Subsequent task, prompt and manifest construction uses the rebuilt object. Forged object fields cannot supply a different public task or verification authority.
- Service persists the exact v2 record in the existing manifest source field, selects the v2 prompt and interface reader, and preserves one token count/at most one inference and generation-only restrictions. No provider SDK, retry, ledger, execution-gate or storage-writer implementation changed.
- Inspector strictly checks source version/keys, validated record, full hash, task id, public task and prompt. Re-derived interface status remains checked; the new `u2` message comparison additionally detects changed observed ports.
- The manifest-only helper provides a validated spec for incomplete-run names. It does **not** certify completeness or grant authority, and D must retain the bounded inspected-row window.
- CLI implementation bodies are unchanged; only help strings in `build_parser` and the module docstring differ. Jobs accept the new validated record type and serialize the spec for the existing CLI command.
- Existing C1 refusal tests were replaced only where v2 success is now intentional. Their replacements test success plus malformed-v2 refusal before spending. The remaining old tests and trusted fixtures are unchanged.

Original application pages, models, custom-spec validators/prompts, approved budget policy, ledger/storage implementation, offline controllers, example JSON records and historical reviews are preserved. Reviewer edits are limited to this new report, index and required roadmap coordination/current-next-work text. HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 3. Independently executed validation

Existing virtual environment, no installation. API key removed; fake providers, reviewed fixture bytes and fake-child demo tests. The full suite additionally runs real host Icarus and the existing approved Docker worker. No paid API call, image build/pull, original-run edit, ledger reset, FPGA operation or Git publication.

Scratch evidence:

```sh
S=/private/tmp/capstone-demo-v1c2-review-y43n4ogl
```

### Full regression

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml" tests > "$S/full.log" 2>&1
```

**3,065 passed, zero failures/errors/skips, exit 0, 346.82 seconds.** Matches the handoff total. Includes all **76 new C2 cases** and **33 real-worker cases** (28 isolated-Icarus, five live-verify-worker), unskipped. The 78-case increase from C1 is consistent with the new 76 cases and the declared net increase of two CLI cases. Existing integration tests received required localhost/process/runtime access.

### Focused backend regression without host Icarus

```sh
env -u ANTHROPIC_API_KEY PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-no-icarus-tmp" --junitxml="$S/focused-no-icarus.xml" \
tests/unit/test_custom_v2_runs.py tests/unit/test_live_service.py \
tests/unit/test_live_inspection.py tests/unit/test_live_verify.py tests/unit/test_cli_live.py \
tests/unit/test_custom_spec_v2.py tests/unit/test_custom_spec.py tests/unit/test_rtl_generation.py \
tests/unit/test_prompts.py tests/unit/test_live_models.py > "$S/focused-no-icarus.log" 2>&1
```

**1,157 passed, zero failures/errors/skips, exit 0, 62.78 seconds.** This focused suite excludes the unchanged demo page suite, which passed in the full run. It is not a second full-suite matrix or proof, by itself, that a guard prevents every container launch.

### Additional reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/probes-tmp" --junitxml="$S/probes.xml" \
"$S/test_reviewer_wiring.py" > "$S/probes.log" 2>&1
```

**23 passed, exit 0, 4.95 seconds** in the initial probe file. Reviewer-authored cases use a separate `pulse` circuit and the established fake provider/network guard. They cover:

- declared and model-selected generation-only success, wrong module, unsupported interface, multiple modules and admission-policy rejection: all archive consistently, with no PASS/isolated record and exactly one count plus one inference;
- four fully rehashed output changes (name, direction, width, signedness), each with the original message retained and then with the message consistently updated: stale-message cases fail on exactly the interface-message binding, while updated self-consistent archives inspect complete;
- interrupted token count with no terminal result: validated label remains available, but full inspection stays incomplete; edited label is refused;
- FIFO, dangling symlink and directory substituted for `manifest.json`: controlled refusal within a two-second alarm, no hang;
- maximum 32-output interface: the **2,865-character message** is stored intact and the run inspects complete.

A subsequently appended guard probe was run separately:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs \
--basetemp "$S/guard-probe-tmp" --junitxml="$S/guard-probe.xml" \
"$S/test_reviewer_wiring.py" -k shared_guard > "$S/guard-probe.log" 2>&1
```

**1 passed / 23 deselected, exit 0, 2.47 seconds.** A harmless scratch shell executable named `docker` exits zero under the shared guard and is recorded in its process list. No actual Docker runtime was invoked by this probe. It verifies the Minor finding below. Total additional probes: **24**, across these two invocations.

The fully consistent archive controls are not evidence of functional correctness or authenticated history. Inspection checks consistency of unkeyed records; an actor who rewrites every relevant record, including the message, can produce another consistent archive. Archived data still grants no permission to execute RTL.

### Existing evidence and cleanup

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python "$S/check_saved_runs.py"
/Users/ycw/.docker/bin/docker ps --all \
--filter label=verilog-copilot.isolated-worker --format '{{.ID}}'
```

All **nine historical US$25 live runs independently inspect complete with zero problems**; the real ledger hash matches the pre-Claude baseline. The worker query returned no containers, exit 0. Final preservation checks confirm all 362 original run files, ledger, Git refs, historical reports and reviewer-read application/tests are unchanged by review. Scoped whitespace and report file/line-link checks pass.

No native browser walkthrough, real custom API request, new webpage success path, or full no-host-Icarus matrix was run. No result is presented as a live-model or FPGA demonstration.

## 4. Acceptance criteria and design choices

| C1 review §6 requirement | Assessment |
| --- | --- |
| Service revalidates v2 objects and uses the rebuilt spec | **Pass.** [resolver](../../src/verilog_copilot/live_service.py:248), forged-object/pairing regressions and declared/model-selected paths. |
| Correct prompt/checker; one count/one inference; generation only | **Pass.** Shared [dispatcher](../../src/verilog_copilot/rtl.py:716), outcome matrix, no-execution mode checks and independent probes. |
| Manifest exact record/hash/task/prompt binding and v1 preservation | **Pass.** Strict [source reader](../../src/verilog_copilot/live_inspection.py:336), fully rehashed tampering/downgrade cases and historical-run inspection. |
| Status plus complete message binding | **Pass; closes V1-A-N1.** [message checker](../../src/verilog_copilot/live_inspection.py:686), all four port substitutions and mutation controls; independent stale/updated-message pairs. |
| CLI/job v1/v2 dispatch and malformed-file refusal | **Pass.** Both normative examples run through fake-provider CLI and inspect complete; malformed input refuses before spending; job writes the exact spec bytes for generation-only CLI. |
| Maximum records/messages/artifact accounting and partial labels | **Pass within the stated bounds.** Maximum fixtures and service runs inspect complete; label-only reader rejects invalid/special files. Encoded-body bound explicitly excludes arbitrary strippable padding and needs end-to-end re-pinning in D. |
| Offline/custom separation and no new authority | **Pass for supported orchestration paths.** Registry/checker lookup and generate/repair CLI refuse custom ids; live verification refuses before host/provider construction. Generic storage helpers are not treated as execution-authority gates. |

The shared dispatcher avoids service/inspector drift. Applying message equality to all v2 readings is a reasonable conservative extension of the required model-selected-OK rule: both producer and reader use the same diagnostics, and v1/registry records remain outside it. Source-version dispatch is strict with no fallback. Returning the validated spec from the manifest helper is appropriate for D, provided callers use it only for display metadata and preserve bounded history reads.

## 5. Findings

No Critical or Important production issue was established.

### M3-V1C2-R1-N1 — New test-module docstring overstates the shared guard (Minor)

**Verified:** [test_custom_v2_runs.py lines 8–10](../../tests/unit/test_custom_v2_runs.py:8) says the guard blocks every HDL tool and no test can run Docker. In fact, [the shared guard](../../tests/unit/test_live_service.py:73) rejects subprocess basenames `iverilog` and `vvp`, but records and permits `docker`. The independent fake-executable probe confirms the missing veto without contacting a runtime. The C2 handoff §7 already qualifies this limitation correctly.

**Consequence:** a reader could mistake removal of host Icarus from PATH or this guard's presence for proof that a future misrouted path cannot invoke an isolated worker. No such production misrouting or unexpected container execution was demonstrated in the C2 generation-only tests. Full-suite real-worker execution is intentional and separately classified.

**Recommendation:** correct the new module docstring to describe the actual guard. If a hard “no Docker possible” guarantee is desired for this module, add a module-local Docker-launch trap; avoid changing the shared guard indiscriminately because other test modules intentionally exercise mocked or real isolated backends. No production refactor is needed.

**Acceptance:** text accurately describes enforced versus observed behavior; any strengthened guarantee has an explicit launch-refusal test. This is non-blocking for V1-D and can be handled under a small exact-file claim before final evidence closeout.

## 6. Previously identified issues

| Issue | Verified disposition |
| --- | --- |
| **M3-V1A-R1-N1**, observer binding | **Fixed.** C1 pins the observer/port representation; C2 writes and rechecks the full message. Fully rehashed same-status substitutions fail, disabled-rule mutation controls pass, consistent updated-message controls pass, and maximum messages remain intact. |
| **M3-V1A-R1-N2**, every-POST-redirect/Browser Back wording | **Deferred / open for D/E.** No navigation implementation in C2. |
| **M3-V1B-R1-N1**, old fake-child/no-Docker handoff classification | **Fixed; retained.** Explicit correction remains in C1 handoff; current C2 handoff properly distinguishes fake providers and real-worker regressions. The new module-doc issue above has a separate ID. |
| Native History/result-link focus follow-up | **Deferred / open for D/E.** No new browser evidence here. |
| Software-closeout R1 N1/N2 wording | **Deferred / open for E.** Budget/backend work does not close these older wording items. |
| History R1 I1/N1 warning/notice behavior | **Fixed; retained.** Page/view implementation unchanged, full regression passing. |

## 7. Next task for Claude: V1-D

1. Claim exact page/view/job/static/test files; read this review and the plan first. Address the Minor test-doc issue under an explicit additional claim if included.
2. Exactly Describe/Mock/History tabs; Name + Description with optional Advanced. Use validated v2 input, one generation request, and no custom verification/repair authority. Preserve the fixed registered verified example within Describe.
3. Separate progress/result views and Back; retain refusal/cancellation/incomplete-evidence warnings. Browser Back/refresh and field-error paths need explicit no-repeat tests; resolve V1A-N2's wording rather than claiming every POST redirects.
4. Display v2 results honestly as generated/not verified, and use validated names in History with legacy/incomplete fallbacks and a bounded inspection window. The current v1-only view's false-alarm wording for a valid v2 CLI run must be replaced here.
5. Preserve the US$20 current budget, prior commitments and historical records; re-pin the encoded form size with D's actual fields. Escape labels/descriptions, retain consent/nonces and bound subprocess/artifact behavior.
6. Save a unique handoff and release ownership for review. E then covers the native browser/keyboard/download rehearsal, documentation and final closeout wording. No paid API call, FPGA action or publication is authorized by this review.
