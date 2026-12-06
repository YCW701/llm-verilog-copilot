# M3 Live Demo L7 — C1b Service/Inspection Correction Review R2

**Date:** December 5, 2026 (America/New_York)  
**Milestone / scope:** M3 live-demo L7 C1b; correction of M3L7-C1B-R1-I1  
**Reviewer:** Codex  
**Verdict:** **APPROVED — C1b in the tested offline scope**  
**Reviewed handoff:** [M3L7_C1B_SERVICE_HANDOFF_R2.md](M3L7_C1B_SERVICE_HANDOFF_R2.md)  
**Previous review:** [M3L7_C1B_SERVICE_REVIEW_R1.md](M3L7_C1B_SERVICE_REVIEW_R1.md)  
**Contract:** [custom_spec_v1, revision 2](../contracts/custom_spec_v1/README.md)

## 1. Conclusion and scope

**M3L7-C1B-R1-I1 is independently verified fixed.** The public inspector now rejects all four original hash-listed forbidden/orphan-file cases, returns `result=None`, and gives the intended custom-layout problem. The new permanent tests detect the actual reviewed R1 implementation's behavior. Valid custom endings, registry repair histories and all four copied stored runs remain complete.

No new Critical, Important or Minor code finding was established in this correction. C1b may be used by the separately claimed C1c CLI slice, subject to the presentation sequencing obligation below. Approval covers the custom generate-only service/storage/inspection behavior exercised offline; it does not approve custom simulation, actual API output, the not-yet-built prompt form or full M3.

The user authorized sliced implementation; this technical review does not convert outstanding proposals into separate team-adopted decisions or authorize spending. Existing LD-D4/LD-D5 budget and qualified-host execution restrictions remain unchanged.

## 2. Change inspection and preservation

Compared the working tree to the R1 review's saved `after.json`. Only `src/verilog_copilot/live_inspection.py`, `tests/unit/test_live_inspection.py`, roadmap/index navigation and the new R2 handoff changed. No removed file. The current test file contains the entire previous test file as an exact byte prefix.

Independently SHA-256 verified Claude's saved R1 inspector (`2ab9839457f40b3c6364bac2ff74b489ee2aabc02b4decd7f0ff7ddb9aef40e8`) against the reviewer's R1 inventory, then compared its actual source to the correction. The code diff is limited to:

- A private custom layout helper and constants: [live_inspection.py:360](../../src/verilog_copilot/live_inspection.py#L360). Allowed artifacts are the existing run records and the defined request/response/candidate/call files under exactly attempt 000. Feedback, other attempts, isolated records/logs and unknown paths are excluded.
- Passing the existing reference dictionary into the source rule: [live_inspection.py:282](../../src/verilog_copilot/live_inspection.py#L282) and [live_inspection.py:533](../../src/verilog_copilot/live_inspection.py#L533). The only public-inspector call site supplies it. Registry/legacy branches retain their prior behavior.
- Bounded layout reporting: at most eight path problems, each path excerpt at most 200 characters, followed by one count marker.
- Matching module documentation. Schemas, layout versions, source/spec/prompt checks and execution gates are unchanged.

The layout helper makes path-membership decisions without parsing the extra file's contents. Ordinary existing inventory/hash checks still perform bounded regular-file reads; this review does not claim that public inspection never opens a forbidden file for hashing. Unlisted extra files remain rejected by the existing inventory rule. Conditional required records continue to be checked by the existing record validator.

All other source/test/contract/demo/fixture files match the prior review inventory. Original stored runs and ledger, historical reports, Git refs and HEAD `5d023500fbbcfd5f2f586017e8aef9ea168b467d` are preserved. Review edits are limited to the new report, index and required roadmap status/ownership entries.

## 3. Independently executed tests

Existing local environment. Scratch: `S=/private/tmp/capstone-c1b-r2-review-76zp30ij`. Commands remove `ANTHROPIC_API_KEY` and disable bytecode/pytest-cache writes. No dependency installation, image build/pull or paid request.

### Current inspector plus all prior reviewer probes

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/focused-tmp" --junitxml="$S/focused.xml" \
tests/unit/test_live_inspection.py \
/private/tmp/capstone-c1b-review-e47i3vbr/test_review_probes.py
```

**172 passed, no skips, 21.04 s**: 133 inspector cases plus all 39 original reviewer probes. The four former failures now pass without changing their assertions or probe source. Existing source/prompt/hash/provenance refusals, safe direct-spec refusals and real-adapter/mocked-HTTP custom generation remain covered. Tests use fake providers/mocked HTTP; no actual model request is implied.

### Full regression suite

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
.venv/bin/python -m pytest -p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/full-tmp" --junitxml="$S/full.xml"
```

**2589 passed, no failures/errors/skips, 215.40 s.** This independently reproduces the handoff's count (2573 previous cases plus 16 new).

Executed with the localhost/process-table/Docker permissions required by existing integration tests. Existing reviewed fixture tests may execute Docker/Icarus; no newly obtained model RTL was executed. No separate no-host-Icarus/SDK-hidden full suite or browser/FPGA walkthrough was run in this correction review.

### Actual R1-source sensitivity, independent of the implementer's mutation report

Copied current `src`, `tests`, `pyproject.toml` and `docs/contracts` into `$S/old-source`; replaced only the scratch inspector with the independently hash-verified R1 source. The repository remained unchanged.

From that scratch working directory, with the repository virtual environment:

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit \
/Users/ycw/Desktop/Capstone/.venv/bin/python -m pytest \
-p no:cacheprovider -q -rs -W error::SyntaxWarning \
--basetemp "$S/old-behaviour-tmp" --junitxml="$S/old-behaviour.xml" \
tests/unit/test_live_inspection.py \
-k 'not every_clean_custom_ending_stays_inside_the_layout'
```

**11 expected behavioral failures / 118 passes / 4 deselected, 11.89 s.** The failures are exactly the ten new forbidden-layout cases and bounded-reporting case. All earlier inspector tests and the new repaired-registry control pass on old source. Thus the permanent regressions exercise the fixed behavior rather than merely calling a new helper.

For completeness, an initial all-133-cases run on exact R1 source produced **15 failures / 118 passes**: the same 11 behavioral failures plus four structural `AttributeError` failures because the new clean-ending tests directly invoke the helper absent from R1. Those four are excluded from the behavioral sensitivity result above; they are not counted as defect detection. Logs/XML for both runs are retained as `old-source.*` and `old-behaviour.*`. Claude's separate mutation script was not rerun or substituted for this check.

### Existing run compatibility and cleanup

Copied all four `runs/demo` directories to `$S/stored-copies`, then inspected them through their respective readers. Three live runs remain complete with UNKNOWN / PASS / PASS; the offline repair-family run also remains complete. Results are in `compatibility.json`; original runs were not edited.

After the full suite, `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` returned **exit 0, empty output**: no labelled worker containers remained.

Executed evidence is retained in `focused.log/xml`, `full.log/xml`, `old-source.log/xml`, `old-behaviour.log/xml`, `source.diff` and the snapshot inventories. Review tests do not establish an actual custom-model, actual live-repair or hardware result.

## 4. Issue tracking and acceptance

| Issue / requirement | Status | Verified evidence |
| --- | --- | --- |
| **M3L7-C1B-R1-I1 — Important**, hash-listed forbidden/orphan artifacts accepted | **Fixed** | All four unchanged reviewer reproductions pass; permanent real-file regressions assert the public inspector returns no result and the intended layout error. Exact R1 source fails those cases. |
| Reject other custom out-of-layout paths; bound diagnostics | **Fixed / fulfilled** | Ten out-of-layout cases and bounded-reporting regression pass; exact R1 source fails all eleven behavioral checks. |
| Retain valid custom generated/rejected/provider-error/not-invoked outcomes | **Fulfilled** | Four new clean-ending controls, earlier custom tests and prior probes pass. |
| Preserve registry/legacy repaired histories | **Fulfilled** | New registry/legacy control, all prior inspector tests and four stored-run copies remain complete. |
| C1a N1 sizing and N2 execution wording | **Fixed; closure retained** | Relevant source/test/contract/handoff hashes unchanged from R1's independently verified closure; full regression passes. Historical handoff unchanged. |
| C1c CLI / C2 webpage / optional C3 paid rehearsal | **Deferred to assigned slices** | Not implemented or tested as user-facing custom-input features here. Paid rehearsal needs its own authorization. |

All R1 re-review requirements are met for C1b. No further correction batch is requested for this slice.

## 5. Next bounded task and remaining restrictions

Claude Code may claim **C1c**: `live-generate --spec`, the bounded regular-file/strict-JSON boundary before reservation, custom-id refusal by `live-verify` before profile measurement, and the contract's CLI exit classifications. Include pairing/refusal, no-side-effect, generated-not-verified and existing-command compatibility tests. Save a handoff and release ownership for review.

Coordinate C1c with **C2** before exposing custom runs through the current fixed-task demo views: the custom page must say “Generated — not verified” or the appropriate admission message, never a simulated PASS/FAIL. The prompt form/display remains unimplemented. A later custom paid rehearsal is optional and separately authorized.

Custom specs still have no trusted checker, execution or repair. Existing fixed-task live generation passed once; actual live repair remains undemonstrated. Full M3 still requires physical FPGA qualification and copilot-core demonstration under AC13/AC14. This review does not close those gates or establish team/faculty approval.

**Review-only files:** `docs/reviews/M3L7_C1B_SERVICE_REVIEW_R2.md` (new), `docs/reviews/README.md`, and `docs/ROADMAP.md` status/ownership entries. No application/test edits, credential handling, paid/API request, install, FPGA work, commit, push or tag change by this review.
