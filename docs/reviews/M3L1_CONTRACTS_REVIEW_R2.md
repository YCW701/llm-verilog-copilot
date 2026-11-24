# M3 Live Demo L1 Independent Correction Review R2

**Date:** November 23, 2026  
**Milestone / slice:** M3 live-demo extension, L1 contracts  
**Round:** R2  
**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED** — one narrow process-evidence issue remains before L1 approval.

Reviewed [Claude's correction handoff R2](M3L1_CONTRACTS_HANDOFF_R2.md), [review R1](M3L1_CONTRACTS_REVIEW_R1.md), the [live-demo plan](../milestones/M3_LIVE_DEMO_PLAN.md), contract examples, implementation diff and regressions. All 18 corrected original probes pass. Additional boundary probes find one remaining Important issue, **M3L1-R2-I1**, covering two invalid compiler-completion records. The default execution gate stays closed; no current execution bypass is demonstrated.

## 1. Independently executed checks

Used the existing local `.venv`, macOS and Icarus environment. Scratch evidence: `/private/tmp/capstone-m3l1-r2-review.7fx0ga0a/`.

| Executed command | Independent result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/full --junitxml /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/full.xml` | **1669 passed**, 89.18 s. Required process-table access was authorized for existing simulator signal-cleanup tests. Saved `full.log`/XML. |
| `PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -rs -W error::SyntaxWarning --basetemp /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/no-icarus --junitxml /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/no-icarus.xml` | **1578 passed, 91 skipped**, 31.95 s. All skips explicitly identify missing `iverilog` and/or `vvp`. Saved `no-icarus.log`/XML. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/test_review_probes_adapted.py --basetemp /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/old-probes --junitxml /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/old-probes.xml` | **18 passed**, 0.07 s. Independent adaptation of the reviewer's original probes, not a copy of Claude's assertions. |
| `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/test_extra_boundaries.py --basetemp /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/extra-canonical --junitxml /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/extra-canonical.xml` | **2 failed, 8 passed**, 0.08 s. Two additional expected-behavior failures reproduce R2-I1; positive/negative controls pass. |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/private/tmp/capstone-m3l1-r2-review.7fx0ga0a/r1-copy/src:/private/tmp/capstone-m3l1-r2-review.7fx0ga0a/r1-copy/unit .venv/bin/python /private/tmp/capstone-m3l1-r2-review.7fx0ga0a/verify_r1_markers.py` | Corrected no-marker and zero-check mutations both validate and receive test-qualified authority on hash-verified **R1** source. Saved `r1-marker-evidence.json`; see the evidence correction below. |

Independent JUnit parsing confirms **234 L1 cases pass in each full suite**. These are subsets of those full executions, not separately executed focused-suite counts. The 57 added parameterized cases account for the change from 1612 to 1669. The eight extra passing cases cover rejection of absent completion facts, wrong trusted check counts, mismatched enforced limits, malformed nested limits/status and preservation of legitimate compile/simulation timeout and spawn-error infrastructure outcomes.

An initial run of the ten extra cases also gave 2 failed / 8 passed. Its timeout controls used raw negative return codes. They were corrected to the existing runner's canonical representation (`exit_code=None`, positive signal), and the complete ten-case file was rerun as shown above. Only that canonical rerun is used for the final control evidence.

The direct residual witness separately invokes record validation, host authority and live repairability for both defects; all accept the malformed compile-error records under **test** qualification, while default repairability remains false. Saved `residual-evidence.json`. No live provider or isolated execution was used.

## 2. Correction to R1 reviewer evidence

I used the nonexistent field name **`marker_count`** in two original scratch probes; M1's unchanged `CheckerSummary` field is **`result_lines`**. Those two original failures were probe `TypeError`s, not executed demonstrations of validator acceptance. The R1 total of 17 failures therefore comprised 15 defect reproductions plus these two harness errors. The historical report remains unchanged; this report corrects that evidence attribution.

For R2, I independently changed only those two field references and added the new required host `expected_checks=256` and `profile=ex.PROFILE` arguments. The exact diff is saved as `probe-adaptations.diff`. All 18 probes then pass.

I also verified the supplied R1 copies of all three L1 code files against my original SHA-256 inventory. Running the corrected marker mutations on that exact old source confirms that no marker and zero checks were indeed accepted by the old standalone and authority validators. Their substantive defects are now independently established and their fixes verified; they were not established by the two erroneous R1 calls.

## 3. Previous issue disposition

| R1 finding | R2 status and independent evidence |
| --- | --- |
| **M3L1-R1-I1 — process/checker truth** | **Unresolved in the broader completion contract; original reproductions fixed.** Normal nonzero/timeout contradictions, marker counts and trusted expectations are rejected by the corrected probes and regressions. R2-I1 below still permits malformed completion facts to become a repairable compile error. |
| **M3L1-R1-I2 — receipt/profile/log bindings** | **Fixed for reported cases.** Authority requires the host-selected profile and expected checks, compares receipt/image/tools/enforced limits, and requires stage logs. All original binding probes pass. The example's `simulate.*` names are corrected to `simulation.*`. Actual file/hash enforcement remains L3/L4. |
| **M3L1-R1-I3 — malformed nested types/encoding** | **Fixed for reported cases.** Original receipt/process/path/surrogate reproductions return problems or a blocked outcome. Extra malformed enforced-limit and stage-status controls pass; valid Unicode coverage passes in the full suite. No exhaustive validator fuzzing is claimed. |
| **M3L1-R1-I4 — initial preflight/zero calls** | **Fixed.** Initial never-invoked records validate, stop reasons follow the preflight state, and repairs count actual positive-index invocations. Initial/later count failure, token-cap and pre-invocation deadline regressions pass. |
| **M3L1-R1-I5 — repeat/identity invariants** | **Fixed for reported cases.** Unique IDs and first-repeat tracking reject false repeats, duplicate IDs and repeated verification. Immediate-repeat/cycle positive controls pass. The earlier shipped repeat test now uses matching bytes. |

The new host-context parameters and `token_count_failed` stop are justified interface changes for the draft live family. They do not change legacy M1/M2/offline M3 schemas or adopt team proposals. The revised negative repairability tests now supply full host context, avoiding vacuous success from the new fail-closed default. A corresponding positive test confirms repairability with valid evidence and explicit test registries.

## 4. M3L1-R2-I1 — Important: malformed completion facts still become repairable compile errors

**Severity:** Important; must fix before L1 approval. This is one residual process-consistency issue, not a new sandbox bypass.

**References:** `src/verilog_copilot/live_models.py:867`–869 (exit/signal type checks), `:881`–888 (spawn-error and missing-completion checks), `:892`–902 (status derivation), `:1390`–1403 (live repairability); `src/verilog_copilot/tools/process.py:248`–249 (existing normalized result convention).

Starting with the valid illustrative compile-error record, the following two mutations are accepted:

| Compiler completion fields | Standalone validator | Test-qualified authority | Test-qualified live repairability |
| --- | --- | --- | --- |
| `exit_code=None`, `signal=None`, `timed_out=False`, `spawn_error=""` | `[]` | `[]` | `True` |
| `exit_code=-9`, `signal=None`, `timed_out=False`, `spawn_error=None` | `[]` | `[]` | `True` |

**Cause:** the absent-completion guard tests `spawn_error is None`, so an empty string defeats it. Status derivation then treats that string as false and `None != 0` as a failed compile. Negative exit values are type-valid and likewise become ordinary failures without required signal facts. The existing runner normalizes raw negative return codes to **`exit_code=None`, `signal=<positive number>`**; the accepted second record contradicts that established representation.

**Consequence:** lack of an actual normal compiler exit, or malformed signal evidence, can be represented as a definite design failure and authorize a repair once test qualification is supplied. Real execution has not produced these records here, and the empty production registries continue to block live repair. The live contract must reject them before an adapter/reader/controller relies on it.

**Minimal reproduction** from the project root (pure records, no HDL execution):

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:tests/unit .venv/bin/python - <<'PY'
from dataclasses import replace as R
import live_examples as ex
from verilog_copilot import live_models as L
v = ex.isolated_compile_error()
p = R(v.compile.process, exit_code=None, signal=None,
      timed_out=False, spawn_error="")
v = R(v, compile=R(v.compile, process=p))
a = R(ex.result_repaired().attempts[0], isolated=v)
host = dict(trusted_files=ex.TRUSTED, expected_checks=256,
            profile=ex.PROFILE,
            adopted_policies=frozenset({L.EXECUTION_POLICY_VERSION}),
            qualified_profiles=frozenset({ex.PROFILE_SHA256}))
print(L.check_isolated_result(v))                         # observed []
print(L.isolated_authority_problems(
    v, candidate_sha256=v.candidate_sha256, **host))       # observed []
print(L.is_live_repairable(a, **host))                     # observed True
print(L.is_live_repairable(a))                            # observed False
PY
```

Repeat with `exit_code=-9, spawn_error=None` for the second case.

**Concrete fix:** in the process-shape boundary, require nonnegative ordinary exit codes when present and the existing canonical signal representation. Treat an empty spawn-error string as absent or invalid; it must not satisfy the requirement for a completion fact. A compile-error record must have a real nonzero normal exit with no timeout/signal/spawn/capture failure. Keep malformed records rejected or represented as infrastructure/unknown, never as repairable design failures. Preserve legitimate nonempty spawn errors and canonical timeout/signal records. No runner change, API change or new framework is needed.

**Required regression evidence:** reject both records through `check_isolated_result` and `isolated_authority_problems`, and return false through `is_live_repairable` with otherwise valid host context. Retain ordinary nonzero compiler error, normal zero-exit pass, spawn-error infrastructure and canonical timeout/signal positive controls. Add targeted permanent tests rather than weakening the probes or altering trusted fixtures.

## 5. Preservation, coverage and remaining limits

Compared with the R1 review snapshot, only the three L1 code files, the contract README/two JSON examples, the dated DECISIONS amendment, handoff/index and roadmap changed. Every approved pre-L1 application/test/fixture is preserved. The three new hashes match Claude's R2 handoff (`12225fdf…`, `180d5cf4…`, `128b4dbd…`).

Independent comparison against the hash-verified R1 example builder confirms that **only two of the twelve JSON examples change**, each solely in its two simulation log paths; saved `example-diff.json`. AST comparison shows six existing test functions changed and one old repairability test renamed/updated, consistent with the disclosed seven changes. The rest of the old test functions are retained. Passing golden tests were not treated as sufficient negative coverage.

Claude's per-fix revert experiments were read, not independently rerun. The surviving redundant receipt guard is not itself a finding: the independently passing malformed-receipt probes demonstrate the effective early return. Filesystem import integrity, runtime qualification and cross-reader rejection are correctly deferred to L3/L4; pure examples do not establish them.

Prior **M3-R1-N1 remains fixed**, while **G1 / FPGA AC13/AC14 remains unresolved**. Q02 access/data/spend and Q05 adoption/actual-host isolation remain open. LD-P7–LD-P12 and amendments remain proposals. No paid call, SDK/UI/runtime installation, model-generated RTL execution, benchmark result or physical-board demonstration occurred. UI UX Pro Max remains L5 work.

This review modifies only this report, the review index and required roadmap entries. Existing handoffs/reviews, application/tests/examples, Git history and tag references are preserved. No commit or push.

## 6. Next bounded task and re-review acceptance

1. Claude Code claims the process-shape validator and its targeted tests, fixes **M3L1-R2-I1**, and preserves I2–I5 closures and the corrected examples.
2. Run the 18 adapted original probes plus the ten additional boundary cases: all **28** should pass under the corrected contract. Retain permanent regressions and demonstrate that the two new negatives fail against this reviewed version.
3. Run the relevant/full suites with/without Icarus and record actual outcomes; save a unique `M3L1_CONTRACTS_HANDOFF_R3.md`, index it and release ownership for Codex re-review. No SDK, gate-opening, UI or live-call work in this correction.

L2/L3 wait for L1 technical approval. Paid calls still require Q02; processing model-generated RTL still requires adopted and independently validated Q05. This review requests a narrow consistency fix, not another architecture redesign.
