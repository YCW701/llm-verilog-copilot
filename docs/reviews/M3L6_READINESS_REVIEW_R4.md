# M3 Live Demo L6 — Status-Label Correction Review R4

**Date:** December 3, 2026 (America/New_York)
**Milestone / scope:** M3 live demo L6 readiness; exit-2 caption and status metadata
**Reviewer:** Codex
**Verdict:** **APPROVED — readiness correction only**
**Reviewed handoff:** [M3L6_READINESS_HANDOFF_R4.md](M3L6_READINESS_HANDOFF_R4.md)
**Previous review:** [M3L6_READINESS_REVIEW_R3.md](M3L6_READINESS_REVIEW_R3.md)

## 1. Conclusion and inspected changes

**M3L6-R3-N1 is independently verified fixed.** The exit-2 label now reads “refused or stopped; see its message.” This wording is accepted: neither the rendered job caption nor `/api/status` makes an unsupported claim about whether a request occurred. The detailed command message and earlier conservative ledger guidance remain available. No new blocking or non-blocking code finding was established in this correction.

Read the applicable shared project contract, architecture, decisions, roadmap, engineering roles, handoff and preceding review. Compared the current file inventory with the independently saved R3 inventory. Claude changed only `demo/jobs.py`, `tests/unit/test_demo_app.py`, the review index and roadmap, and added handoff R4. No files were removed. The runtime diff is one label plus its explanatory comment; the test diff appends two parametrized cases. Reconstructing the prior job module gives the exact hash saved in R3. Backend, controller, ledger, execution gates, `demo/app.py`, runbook, trusted assets and historical reports are unchanged.

This approves the **readiness correction**, not full L6, actual live inference, LD-AC11, full M3, an academic checkpoint or the FPGA demonstration. The reviewed working tree is based on HEAD `5d023500fbbcfd5f2f586017e8aef9ea168b467d`.

## 2. Independently executed tests and evidence

Existing local environment; no dependency installation. Scratch directory: `S=/private/tmp/capstone-l6-r4-gz4a7e9e`. Repository-root test commands used this prefix and flags, with logs redirected to `$S/<name>.log`:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  -p no:cacheprovider -q -rs -W error::SyntaxWarning \
  --basetemp "$S/<name>-tmp" --junitxml="$S/<name>.xml" <selection>
```

| Check | Selection / method | Independent result |
| --- | --- | --- |
| `focused` | `tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py tests/integration/test_demo_mock_icarus.py` | **67 passed, no skips**, 56.71 s: 59 unit, 6 server-process, 2 offline CLI/host-Icarus cases |
| `original` | `/private/tmp/capstone-l6-r3-u6ac_jl5/test_status_caption.py`, unchanged original reviewer HTTP/page probe | **1 passed**, 2.20 s; previously failed in R3 |
| `old` | Current `tests/unit/test_demo_app.py -k status_label`, importing the exact prior `demo/jobs.py` through a scratch package | **2 expected failures, 57 deselected**, 2.82 s; both fail on the old pre-request caption |
| Static checks | Runbook relative links; changed source/test whitespace; review-document links and whitespace; file/ref preservation | Links resolve; no trailing whitespace in changed source/tests or new report; allowed documentation changes only by review; Git refs unchanged |

For the old-source sensitivity control, copied `demo/` into `$S/old/demo`, restored only the previous comment/label, and checked the reconstructed module hash against the prior independent snapshot. Ran from `$S/old` using the absolute repository Python executable and `PYTHONPATH="$S/old:/Users/ycw/Desktop/Capstone/src"`. Explicitly checked `demo.__file__` points into that scratch package before pytest. These are deliberate failures on prior source, **not failures of current code**.

The new regression checks both a live-mode and a mock-mode job after a harmless fake child reports an artifact collision and exits 2. It fetches the actual HTML and status JSON, rejects the incorrect timing claim in the caption/metadata, asserts the replacement label and retains the command error. Scoping the assertion to the caption is correct: the separate live-confirmation form accurately says that a reservation is made before a request. The unchanged original full-page probe also passes. These are HTTP/process tests with scripted children; they do not constitute actual live-provider evidence.

**Full-suite distinction:** Claude reports **2296 passed, no skips**, in handoff R4. That entire suite was **not independently rerun this round**. The previous independent R3 full run had **2294 passed**, as recorded in that dated report. A focused suite, the unchanged reproducer and a discriminating old-source control are sufficient for this label-only correction; unchanged worker qualification was not repeated.

**Not performed:** paid/real API requests, actual model-generated RTL execution, a browser/visual rehearsal, alternate SDK/tool/isolation matrices, synthesis, FPGA programming, installs, image builds/pulls or Git publication. Existing evidence retains its original dates and scope.

## 3. Findings and issue tracking

| Issue / original severity | Status | Evidence / recommendation |
| --- | --- | --- |
| **M3L6-R3-N1 — Minor: exit-2 status caption/metadata claims pre-request timing** | **Fixed** | [demo/jobs.py:48](../../demo/jobs.py#L48) explains the post-response collision; line 50 supplies a neutral meaning. [tests/unit/test_demo_app.py:693](../../tests/unit/test_demo_app.py#L693) covers HTML and status JSON for live/mock. Current regressions and original reviewer probe pass; both old-label controls fail. No further fix requested. |
| **M3L6-R1-N1 — Minor: reservation/runbook guidance** | **Fixed; closure retained** | Runbook unchanged from independently approved R3; preserve its conservative message/ledger checks and no-blind-retry guidance. |
| **M3L6-R2-N1 — Minor: bold refusal notice** | **Fixed; closure retained** | `demo/app.py` unchanged; focused notice/reservation regressions pass. |
| **M3L6-R1-N2 — Minor: overstated preflight scope** | **Fixed; closure retained** | Unchanged runbook continues to distinguish local/keyless evidence from actual account, network, inference and worker readiness. |
| Earlier L5 findings | **Fixed; closures retained** | No relevant implementation changes; focused lifecycle, cancellation and offline command regressions pass. This is not a new browser qualification. |

**Remaining documented limitation, deferred:** CLI exception cleanup notes are not printed, so a failed reservation close may not appear in the immediate message. This is unchanged, already documented in R3 and the handoff, and not claimed fixed. Operators must retain evidence and inspect the real ledger; any future diagnostic enhancement needs its own bounded implementation assignment and tests. It does not invalidate this neutral label correction.

## 4. Next action and acceptance boundaries

No further code correction is requested for the submitted readiness batch. Complete remaining **Q02 account/quota/data readiness**, then obtain a **separately assigned actual live trajectory** under the adopted **US$1 trajectory reservation / US$5 session / US$25 aggregate** policy. These settled spending choices do not need to be reapproved by this review. Never include credentials in the handoff or artifacts.

For the next live-evidence review, provide actual request/response provenance, usage and conservative ledger state, and verification under LD-D5's exact qualified single-Mac Docker/Icarus profile. Only claim automated repair when an actual repair request occurred; label fixture/recorded fallback explicitly. Preserve the neutral exit-2 caption, detailed errors, ledger accounting, execution gates and evidence-derived verdicts. No outcome or spend-policy change was part of this approval.

**Still pending:** actual API/LD-AC11 evidence and complete L6; physical FPGA G1/AC13–AC14 and full M3. The single-host profile does not qualify another host, synthesis or FPGA tools. Technical approval does not replace team/faculty acceptance.

**Review edits / ownership:** created this report and updated only the review-index current status/new row and roadmap next-work/ownership entry. Ownership is released on completion. Application/tests, personal instruction files, trusted assets, historical reports/handoffs and Git refs are preserved. No commit, push or tag change.
