# M3 Live Demo L7 — C1c CLI Review R1

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C1c, custom specification CLI and interim demo guard  
**Reviewer:** Codex  
**Verdict:** **APPROVED — C1c in the tested offline scope**  
**Handoff:** [M3L7_C1C_CLI_HANDOFF_R1.md](M3L7_C1C_CLI_HANDOFF_R1.md)  
**Previous applicable review:** [C1b review R2](M3L7_C1B_SERVICE_REVIEW_R2.md)  
**Contract:** [custom_spec_v1, revision 2](../contracts/custom_spec_v1/README.md)

## 1. Conclusion

The new `live-generate --spec FILE` path satisfies the reviewed file boundary, validation order, pairing and generate-only exit semantics. Custom verification is refused before host profile measurement. The small interim demo guard prevents the newly creatable custom runs from being displayed with fixed-task verdicts or downloads until C2 supplies the custom presentation.

**No Critical, Important or Minor code finding was established.** Independently reproduced **2642 full-suite passes with no skips**, **182 focused passes**, and **19 additional reviewer probes**. Three independently prepared behavioral mutations are detected; their restored-source control passes. All four stored-run copies remain complete and retain their prior displayed verdicts. No worker containers remain.

Approval is for the CLI, the interim display refusal and their offline-tested integration. It is not approval of a custom-input webpage, actual custom model output, custom simulation/repair, actual live repair, FPGA or full M3. C2 is the next bounded implementation slice.

## 2. Scope, ownership and source preservation

Read the handoff, applicable custom contract §4/§7/§9/§10, prior review and current ownership/status entries. Shared project rules/specification/architecture/decisions/roles remain unchanged from the previous review inventory. Claude released the implementation claim; Codex claimed only this report, review index and required roadmap entries.

Compared against the C1b R2 reviewer's saved inventory. Changed only:

- `src/verilog_copilot/cli.py`;
- `demo/views.py`;
- appended tests in `tests/unit/test_cli_live.py` and `tests/unit/test_demo_app.py`;
- the custom contract's status line, roadmap and review index;
- the new C1c handoff.

No removed file. SHA-256 verified all five pre-edit copies supplied by Claude against the independently saved C1b R2 hashes before using them for actual diffs. Both previous test files are exact byte prefixes of the current files. The CLI diff adds only the documented argument/helper, validation order/pass-through, custom source line and module documentation. The view diff adds one fixed notice and one guarded early return. Service, inspector, models, providers, storage, admission/isolation gates, trusted fixtures and all other implementation/tests are unchanged.

**Declared slice deviation accepted:** contract §10 originally put `demo/views.py` in C2, but prior review §5 explicitly required coordinating presentation before custom CLI runs could reach the existing demo. The narrow guard is claimed, documented and tested; it fulfills that obligation without implementing the C2 form or redesigning the page. No additional permission is needed for this bounded integration choice under the existing assignment.

HEAD remains `5d023500fbbcfd5f2f586017e8aef9ea168b467d`. Original runs/ledger, historical reports and Git refs are preserved. No application/test edit, install, image build/pull, paid request, FPGA work, commit, push or tag change by this review.

## 3. Contract and acceptance assessment

| Requirement | Result | Evidence / references |
| --- | --- | --- |
| Argument only on `live-generate` | Met | [cli.py:189](../../src/verilog_copilot/cli.py#L189); `live-verify --spec` is argparse exit 2. |
| Regular, non-blocking, no-final-symlink, at most 32 KiB; strict spec JSON and semantic validation | Met | [cli.py:427](../../src/verilog_copilot/cli.py#L427) reuses `_read_regular` and the approved file adapter. Existing tests cover FIFO/device/directory/symlink/unreadable/missing/oversize and malformed content. Reviewer additionally exercises exact 32 KiB acceptance, BOM/UTF-16/trailing JSON/duplicate-key/marker/credential refusal. |
| Paid-call flag first; rejected spec before config/provider/reservation/files | Met | [cli.py:475](../../src/verilog_copilot/cli.py#L475). Tests assert the specific refusal, no provider creation, no ledger and no output. Independent order mutation fails all three intended tests. |
| Config/spec id pairing; no registry fallback | Met | [cli.py:501](../../src/verilog_copilot/cli.py#L501) passes the validated spec to unchanged service checks. The tests detect removal of that pass-through. |
| Custom `live-verify` refusal before profile measurement | Met | Existing config validator rejects custom verify mode before [cli.py:498](../../src/verilog_copilot/cli.py#L498). Reviewer also tests nearby malformed ids with host/provider tripwires. |
| Exit classifications, generated-not-verified and no HDL | Met | Eight permanent outcome rows, interruption/storage cases and three additional normalized outcome categories pass. Usable custom generation exits 3/UNKNOWN; admission rejections exit 1; no custom PASS or execution path. |
| Public CLI entry | Met | Two separate `python -m verilog_copilot live-generate ... --spec ...` subprocess runs with the real key-less adapter exit 3, inspect complete, record zero inference and zero SDK dispatch, and settle at zero. No actual API/model result is implied. |
| Keep registry behavior and stored evidence | Met | Original tests retained and passed; all four stored copies inspect/display complete with UNKNOWN/PASS/PASS/FAIL as before. New source line is custom-only. |
| Keep custom runs out of fixed-task verdict/download presentation until C2 | Met, interim | [views.py:208](../../demo/views.py#L208). Five real local-HTTP tests cover generated/rejected/provider-error/not-sent custom runs: NO VERDICT, explanatory notice, no attempts/downloads/job start. Removing the guard makes all five fail behaviorally. |

The approved file adapter's strict JSON parsing is equivalent to the contract's stated strict parsing requirements. Using `custom_spec.from_record_json` directly after the bounded read avoids redundant parsing and retains fixed, non-echoing error messages; no second parser pass is needed.

## 4. Independently executed validation

Scratch: `S=/private/tmp/capstone-c1c-review-9o8c47u2`. Existing virtual environment; API key removed, bytecode and pytest-cache writes disabled. Local HTTP/process/Docker tests ran with their required permissions. No network provider request was authorized or made.

### Full suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2642 passed, no failures/errors/skips, 222.49 s.** This reproduces C1b's 2589 plus 53 new cases. Existing integration tests execute reviewed fixture RTL in Icarus/Docker with mocked providers; no newly obtained model RTL was executed.

### Focused CLI and local-HTTP view suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_cli_live.py tests/unit/test_demo_app.py
```

**182 passed, no skips, 52.79 s:** 76 CLI cases and 106 demo cases. The demo tests use actual ephemeral loopback HTTP, with fake providers/child commands; this is not a manual browser rehearsal.

**Reviewer command correction:** an initial invocation mistakenly used `/private/tmp/capstone-c1c-review-PLACEHOLDER/focused-tmp`, whose parent did not exist. It finished with **29 passed / 153 fixture-setup errors**, exit 1, from `FileNotFoundError`; it is not application failure evidence. Corrected the scratch path in the command and reran the entire focused suite above. No repository change was needed. A subsequent attempted stop found that initial process already finished.

### Additional independent probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/probes-v3-tmp" --junitxml="$S/probes-v3.xml" \
"$S/test_review_probes.py"
```

**19 passed, no skips, 3.12 s.** Covers the additional cases in the assessment table, including public module-entry runs and UNKNOWN classification for unsupported interface, truncated response and normalized response-too-large errors. A malformed fake provider returning oversized successful raw content instead of the adapter's bounded error is safely normalized to `provider_error`, also UNKNOWN/exit 3.

**Reviewer-harness corrections:** the first probes used an invalid response/candidate cap combination, correctly refused as configuration exit 2 (**17 passed / 1 failed reviewer expectation**). After fixing the cap pair, an oversized successful fake response was correctly normalized as a malformed provider response, rather than the adapter's structured response-too-large error (**17 passed / 1 failed reviewer expectation**). The final probe distinguishes both cases and uses a correctly shaped error/call record for the normalized provider error. Logs/XML `probes.*`, `probes-final.*`, `probes-v3.*` retain these stages. No product code/test was changed to obtain a pass.

### Independent regression sensitivity

Made a scratch copy of current `src`, `tests`, `demo`, `pyproject.toml` and `docs/contracts`. Applied one isolated source mutation at a time, restoring current source between mutations; repository source remained untouched. Used the original virtual environment, `PYTHONPATH=src:tests/unit`, the same pytest flags, unique scratch basetemps and JUnit files. Results:

| Scratch change / pytest selection | Independent result |
| --- | --- |
| Pass `custom_spec=None` to service; CLI `-k custom_outcomes_exit_as_the_contract_matrix` | **8 expected behavioral failures**, 68 deselected, 2.07 s. |
| Move spec reading after config/mode checks; CLI `-k test_the_spec_is_refused_before_the_configuration_is_used` | **3 expected behavioral failures**, 73 deselected, 1.93 s. |
| Remove only custom view early return, retaining notice constant; demo `-k test_a_complete_custom_run_gets_no_verdict_badge_until_c2` | **5 expected behavioral failures**, 101 deselected, 4.20 s. No missing-helper/constant failures. |
| Restore both modules and run the union of those three selections | **16 passed**, 166 deselected, 5.48 s. |

These are independently executed mutations, not a restatement of Claude's mutation report. Logs/XML are `mutant-pass.*`, `mutant-order.*`, `mutant-guard.*`, `mutant-control.*`; all operate under `$S/mutant`.

### Stored evidence and cleanup

Copied the four current `runs/demo` directories to `$S/stored-copies`, then ran the appropriate inspector and `demo.views.load_view`. All four remain complete with the same display verdicts (three live UNKNOWN/PASS/PASS; offline repair FAIL), no problems; see `compatibility.json`. No original run was rewritten.

After the full suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**. No workers remained. Source diffs and inventory hashes are saved alongside the test evidence.

No separate SDK-hidden/no-host-Icarus full suite, actual custom API generation, paid rehearsal, manual browser walkthrough or FPGA demonstration was run in this review. Do not interpret key-less adapter failure-path evidence as real custom generation.

## 5. Prior issue tracking, limitations and next acceptance

| Item | Status | Evidence / obligation |
| --- | --- | --- |
| M3L7-C1B-R1-I1: forbidden/orphan custom artifacts | **Fixed; closure retained** | Inspector and its tests unchanged from approved C1b R2; full suite, including its permanent regressions, passes. The prior 39-probe scratch file was not rerun separately this round. |
| C1a N1/N2 | **Fixed; closure retained** | No changes to their corrected test/contract wording or correction handoff; full suite passes. |
| C1b review §5: bounded CLI file boundary, pairing and early verify refusal | **Fixed / fulfilled for C1c** | Executed focused/probe/mutation evidence above. |
| C1b review §5: prevent wrong custom display before C2 | **Fixed / fulfilled temporarily** | Claimed interim guard, five local-HTTP cases and independent mutation detection. |
| C2 custom form and full source-aware display | **Deferred to its assigned slice** | Not implemented; guard currently withholds custom attempts/downloads and shows NO VERDICT rather than final custom headlines. |
| C3 actual custom paid rehearsal; live repair; FPGA | **Deferred / separate acceptance** | No new real custom model output or physical result established by this slice. |

The interim generic panel's “Inspection problems / incomplete, inconsistent or not a supported run” wording is tolerable only as a temporary unsupported-display notice. The stored inspection remains complete, and the guard does not rewrite evidence or fabricate a verdict. C2 must replace it with the contract's explicit generated-not-verified/admission messages, details and allowed downloads. README/runbook documentation for user-facing custom input is also due with C2, as the handoff declares.

**Next for Claude:** claim **C2** exact files and implement contract §8: `start_custom`, description/interface fields, bounded POST parsing and duplicate/unknown-field rejection, secret-safe validation/repopulation, paid confirmation/data-use notice, and source-aware results/downloads replacing the guard. Preserve origin/token/nonce/one-job/cancellation/budget controls and fixed-task behavior. Include automated HTTP/security tests and browser evidence appropriate to the UI; use the project's UI/UX workflow. Save a unique handoff, release ownership and request independent review.

C2 acceptance must distinguish custom generation from trusted verification: no custom PASS/functional FAIL badges, no simulation/repair claims, no new execution path or extra API calls. Optional paid C3 still needs its own explicit budgeted assignment. Team adoption of architectural proposals, actual live repair evidence and required physical FPGA AC13/AC14 remain separate from this C1c technical approval.

Review documentation only: this report, `docs/reviews/README.md` and required `docs/ROADMAP.md` status/ownership entries. Historical reports, application/test files, trusted fixtures, original runs/ledger and Git version history remain preserved.
