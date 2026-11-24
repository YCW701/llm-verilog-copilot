# M3 Handoff R1 Evidence: Test Sets, Probe Source and Probe Output

**Date:** November 23, 2026  
**Companion to:** [M3_HANDOFF_R1.md](M3_HANDOFF_R1.md)  
**Status:** Implementer evidence, not an independent review. The scripts below were run from scratch copies outside the repository; they are reproduced here verbatim so that the evidence survives scratch cleanup.

## 1. Per-criterion test sets

Each set was run as one pytest invocation with `-p no:cacheprovider -q -rs -W error::SyntaxWarning` and a fresh `--basetemp`, once with Icarus on `PATH` ("on") and once with `PATH=/usr/bin:/bin` ("off"). A node without a parameter suffix runs all of its parametrized cases. `nonstandard skips` counts skips whose reason is anything other than "iverilog and/or vvp not found on PATH".

| Set | On | Off | Nonstandard skips |
| --- | --- | --- | --- |
| AC1 | 35 passed (exit 0) | 14 passed, 21 skipped (exit 0) | 0 |
| AC2 | 39 passed (exit 0) | 14 passed, 25 skipped (exit 0) | 0 |
| AC3 | 100 passed (exit 0) | 88 passed, 12 skipped (exit 0) | 0 |
| AC4 | 56 passed (exit 0) | 31 passed, 25 skipped (exit 0) | 0 |
| AC5 | 60 passed (exit 0) | 36 passed, 24 skipped (exit 0) | 0 |
| AC6 | 42 passed (exit 0) | 41 passed, 1 skipped (exit 0) | 0 |
| AC7 | 49 passed (exit 0) | 45 passed, 4 skipped (exit 0) | 0 |
| AC8 | 158 passed (exit 0) | 154 passed, 4 skipped (exit 0) | 0 |
| AC9 | 17 passed (exit 0) | 12 passed, 5 skipped (exit 0) | 0 |
| AC10-m3-guards | 4 passed (exit 0) | 4 passed (exit 0) | 0 |
| AC11 | 27 passed (exit 0) | 12 passed, 15 skipped (exit 0) | 0 |
| M1M2-only | 880 passed (exit 0) | 827 passed, 53 skipped (exit 0) | 0 |

`M1M2-only` is the whole `tests` tree with the eight M3 test files passed to `--ignore`.

**`nodesets.py`** (the set definitions):

```python
U, I = "tests/unit/", "tests/integration/"
def f(file, *names): return [f"{file}::{n}" for n in names]
SETS = {
"AC1": f(I+"test_repair_cli.py", "test_real_cli_repaired_mismatch_lineage")
     + f(U+"test_repair_controller.py", "test_offline_repaired_mismatch_lineage", "test_real_icarus_every_sequence_reaches_its_reviewed_outcome")
     + f(U+"test_feedback.py", "test_test_mismatch_feedback_is_counts_only", "test_real_icarus_feedback_leaks_no_private_material")
     + f(U+"test_repair_prompts.py", "test_real_verification_to_repair_request")
     + f(U+"test_repair_models.py", "test_valid_lineage", "test_lineage_contradictions_are_refused")
     + f(U+"test_repair_storage.py", "test_repair_request_must_carry_the_stored_previous_bytes", "test_real_icarus_runs_store_and_inspect_complete"),
"AC2": f(I+"test_repair_cli.py", "test_real_cli_reproduces_each_reviewed_trajectory")
     + f(I+"test_icarus_verify.py", "test_syntax_error_fails_compile_and_never_simulates")
     + f(U+"test_feedback.py", "test_golden_real_icarus_log", "test_build_feedback_reads_the_bounded_compile_log",
         "test_line_numbers_must_fall_inside_the_executed_copy", "test_only_the_exact_candidate_tokens_are_accepted")
     + f(U+"test_repair_controller.py", "test_real_icarus_every_sequence_reaches_its_reviewed_outcome"),
"AC3": f(U+"test_repair_models.py", "test_limits_cannot_be_raised", "test_default_limits_are_the_adopted_section_8_values",
         "test_transport_retries_stay_zero", "test_decide_after_attempt", "test_policy_decisions_agree_with_the_result_validator",
         "test_contradictory_results_are_refused", "test_m3a_r1_i2_boolean_and_negative_counters_are_refused")
     + f(U+"test_repair_sequences.py", "test_a_sequence_never_reaches_an_unscripted_attempt_under_its_limits",
         "test_declared_expectation_equals_the_policy_prediction")
     + f(U+"test_repair_controller.py", "test_offline_every_sequence_reaches_its_reviewed_outcome",
         "test_double_default_limit_exhaustion_after_three_distinct_repairable_failures",
         "test_provider_exception_is_a_recorded_provider_failure", "test_m3e_r1_n1_deadline_after_request_preparation_never_invokes_the_repair")
     + f(I+"test_repair_cli.py", "test_real_cli_reproduces_each_reviewed_trajectory"),
"AC4": f(U+"test_repair_models.py", "test_repairability_table_decides_every_category_explicitly", "test_is_repairable_follows_the_failure_location",
         "test_contradictory_verifier_evidence_is_not_repairable", "test_repair_candidates_reuse_m2_provenance_rules")
     + f(U+"test_repair_controller.py", "test_double_untrusted_bytes_are_provenance_blocked_and_never_verified",
         "test_real_untrusted_bytes_launch_no_process", "test_reviewed_trust_requires_both_the_pinned_response_and_the_reviewed_candidate",
         "test_real_icarus_every_sequence_reaches_its_reviewed_outcome", "test_m3e_r1_i2_unencodable_response_metadata_becomes_a_recorded_provider_error")
     + f(I+"test_repair_cli.py", "test_missing_tools_is_unknown_and_inspects_complete", "test_real_cli_reproduces_each_reviewed_trajectory")
     + f(U+"test_feedback.py", "test_non_repairable_records_raise_feedback_error")
     + f(U+"test_repair_sequences.py", "test_membership_grants_no_trust_and_imports_no_tools"),
"AC5": f(U+"test_repair_storage.py", "test_repeated_bytes_cannot_be_verified_again")
     + f(U+"test_repair_controller.py", "test_offline_every_sequence_reaches_its_reviewed_outcome", "test_real_icarus_every_sequence_reaches_its_reviewed_outcome")
     + f(I+"test_repair_cli.py", "test_real_cli_reproduces_each_reviewed_trajectory")
     + f(U+"test_repair_models.py", "test_valid_trajectories", "test_decide_after_attempt"),
"AC6": f(U+"test_repair_controller.py", "test_deadline_between_attempts", "test_deadline_before_verification_halts_without_running_it",
         "test_m3e_r1_i1_reservation_includes_runner_cleanup", "test_m3e_r1_i1_verification_starts_only_with_the_full_reservation",
         "test_m3e_r1_i1_a_verification_using_its_full_reservation_stays_within_the_deadline",
         "test_m3e_r1_n1_deadline_after_request_preparation_never_invokes_the_repair", "test_prompt_budget_stores_the_request_but_never_sends_it",
         "test_artifact_budget_halts_before_verification", "test_preflight_refuses_before_any_file_or_call",
         "test_feedback_floor_covers_every_supported_feedback_record", "test_feedback_budget_error_after_preflight_leaves_the_run_incomplete")
     + f(U+"test_feedback.py", "test_entry_and_byte_bounds_hold_for_floods", "test_long_messages_are_clipped_and_flagged",
         "test_input_truncation_is_reported", "test_build_feedback_handles_invalid_utf8_and_truncation", "test_m3b_r1_i2_budget_floor_is_exact",
         "test_m3b_r1_i2_checker_summary_degrades_then_rejects", "test_m3b_r1_i2_supported_profiles_still_return_valid_feedback",
         "test_m3b_r1_i2_unverified_copy_fallback_respects_the_budget", "test_m3b_r1_i1_fifo_evidence_cannot_block")
     + f(U+"test_repair_models.py", "test_feedback_byte_bound_counts_encoded_utf8", "test_prompt_budget_problems", "test_budget_helpers")
     + f(U+"test_repair_prompts.py", "test_oversized_request_is_built_and_reported_by_the_budget_check")
     + f(U+"test_repair_storage.py", "test_stage_budget_boundary_is_exact", "test_m3d_r1_i4_stage_evidence_may_not_use_the_terminal_reserve",
         "test_m3d_r1_i4_total_budget_boundary_is_exact", "test_terminal_records_may_use_only_the_reserve",
         "test_default_reserve_holds_a_worst_case_terminal_record", "test_verification_evidence_counts_against_the_budget",
         "test_oversized_verification_evidence_is_refused_and_not_recorded", "test_an_undersized_budget_stops_a_real_run_incomplete")
     + f(U+"test_process.py", "test_output_is_bounded_while_running")
     + f(I+"test_icarus_verify.py", "test_nonterminating_simulation_times_out_with_bounded_logs"),
"AC7": f(U+"test_feedback.py", "test_hostile_text_is_cleaned_into_a_valid_record", "test_lines_with_private_material_or_absolute_paths_are_dropped",
         "test_private_scope_clause_is_removed_but_the_diagnostic_kept", "test_private_terms_come_from_the_verification_record",
         "test_real_icarus_feedback_leaks_no_private_material", "test_m3b_r1_i3_long_name_control_is_unchanged",
         "test_m3b_r1_i3_real_icarus_short_testbench_top_does_not_leak", "test_m3b_r1_i3_short_private_names_are_kept_and_matched_as_tokens",
         "test_absolute_copy_path_is_accepted_and_rewritten", "test_one_unsafe_line_is_dropped_without_losing_the_safe_ones",
         "test_import_loads_only_models_and_repair_models")
     + f(U+"test_repair_prompts.py", "test_the_prompt_contains_only_public_material", "test_golden_prompt_text_and_hash",
         "test_import_boundary_excludes_bundle_controller_storage_and_providers")
     + f(U+"test_repair_models.py", "test_valid_repair_request_and_provider_view_allowlist", "test_repair_request_tampering_is_rejected")
     + f(U+"test_repair_controller.py", "test_real_repair_requests_carry_no_private_material")
     + f(U+"test_repair_mock.py", "test_import_boundary", "test_no_network_or_subprocess"),
"AC8": [U+"test_repair_storage.py"]
     + f(U+"test_repair_models.py", "test_lineage_contradictions_are_refused", "test_contradictory_results_are_refused",
         "test_m3a_r1_i1_contradictory_candidate_states_and_paths_are_refused", "test_m3a_r1_i1_verification_ref_is_bound_to_its_attempt",
         "test_trajectory_record_binds_to_the_result")
     + f(U+"test_repair_controller.py", "test_existing_output_is_refused_untouched")
     + f(I+"test_repair_cli.py", "test_existing_output_is_refused_and_untouched", "test_unusable_output_parent_is_a_usage_error"),
"AC9": f(I+"test_repair_cli.py", "test_real_cli_interruption_keeps_partial_evidence_and_no_result", "test_interruption_message_matches_saved_state")
     + f(U+"test_repair_storage.py", "test_interrupted_run_is_incomplete_with_evidence_kept", "test_cancellation_during_publication_leaves_no_temp_file",
         "test_interruption_between_trajectory_and_result_leaves_an_incomplete_run", "test_oversized_verification_evidence_is_refused_and_not_recorded")
     + f(U+"test_feedback.py", "test_m3b_r1_n1_complete_evidence_is_not_flagged_but_lost_evidence_is")
     + f(U+"test_simulation_policy.py", "test_version_probe_capture_failure_blocks_before_compile")
     + f(I+"test_icarus_verify.py", "test_simulation_log_write_failure_cannot_pass", "test_version_probe_capture_failure_cannot_pass"),
"AC10-m3-guards": f(U+"test_repair_models.py", "test_m2_schema_one_still_rejects_later_attempts")
     + f(U+"test_repair_sequences.py", "test_the_closed_case_registry_is_unchanged")
     + f(U+"test_repair_storage.py", "test_generation_storage_primitives_are_the_approved_version")
     + f(I+"test_repair_cli.py", "test_existing_commands_are_still_registered"),
"AC11": [I+"test_repair_cli.py"],
}
M3_FILES = [U+n for n in ("test_repair_models.py", "test_feedback.py", "test_repair_prompts.py", "test_repair_sequences.py",
            "test_repair_mock.py", "test_repair_storage.py", "test_repair_controller.py")] + [I+"test_repair_cli.py"]
```

**`run_sets.py`** (the runner; invoked as `.venv/bin/python <scratch>/run_sets.py <fresh dir>` from the repository root):

```python
import os, re, subprocess, sys, tempfile, json
sys.path.insert(0, os.path.dirname(__file__)); from nodesets import SETS, M3_FILES
base = sys.argv[1]; out = {}
def run(name, args, env_extra):
    bt = tempfile.mkdtemp(prefix=name + ".", dir=base)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **env_extra}
    p = subprocess.run([".venv/bin/python", "-m", "pytest", "-p", "no:cacheprovider", "-q", "-rs", "-W", "error::SyntaxWarning",
                        "--basetemp", bt, *args], capture_output=True, text=True, env=env)
    tail = p.stdout.strip().splitlines()[-1]
    skips = [l for l in p.stdout.splitlines() if l.startswith("SKIPPED")]
    other = [l for l in skips if "iverilog and/or vvp not found" not in l]
    return {"rc": p.returncode, "summary": re.sub(r"=+", "", tail).strip(), "nonstandard_skips": other}
for name, nodes in SETS.items():
    for label, env in (("on", {}), ("off", {"PATH": "/usr/bin:/bin"})):
        out[f"{name}/{label}"] = run(name, nodes, env)
        print(f"{name:16} {label:3}", out[f"{name}/{label}"])
ign = [a for f in M3_FILES for a in ("--ignore", f)]
for label, env in (("on", {}), ("off", {"PATH": "/usr/bin:/bin"})):
    out[f"M1M2-only/{label}"] = run("m1m2", ["tests", *ign], env)
    print(f"{'M1M2-only':16} {label:3}", out[f"M1M2-only/{label}"])
json.dump(out, open(os.path.join(base, "sets.json"), "w"), indent=2)
```

## 2. Acceptance probe

Invoked as `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python <scratch>/acceptance.py <fresh empty dir>` from the repository root, with Icarus 13.0 on `PATH`.

```python
"""M3-F software acceptance probe (scratch; not part of the repository).

Usage: python acceptance.py <fresh ACC dir>

Part A  REAL: the public CLI runs every reviewed sequence into a fresh directory.
Part B  record checks on each saved run (indexes, parents, hashes, stage execution,
        repeats, usage/retries, inspection).
Part C  private-term scan of every provider-visible stored file
        (public_task.json, request.json, feedback.json) across all runs.
Part D  REAL + spy: run_repair with a spy around the production RepairMockProvider
        records every request object the provider actually receives; the same scan
        is applied to each full request and its provider_view.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from verilog_copilot import models as m
from verilog_copilot.benchmarks import local_fixtures, local_tasks, repair_sequences as seqs
from verilog_copilot.providers.repair_mock import RepairMockProvider
from verilog_copilot.repair_controller import RepairContext, run_repair
from verilog_copilot.repair_models import RepairConfig
from verilog_copilot.repair_storage import inspect_repair_run
from verilog_copilot.tools.icarus import find_tools

ACC = Path(sys.argv[1]).resolve()
assert ACC.is_dir() and not any(ACC.iterdir()), "ACC must be a fresh empty directory"
REPO = local_fixtures.REPO_ROOT
BUNDLE = local_fixtures.get_bundle("adder4")
TB = BUNDLE.trusted_files[0].path
TB_LINES = [l.strip() for l in TB.read_text().splitlines()]
TB_SIGNATURE_LINES = [l for l in TB_LINES if l.startswith(("$display(\"CHECKER", "if (sum !==", "if (!$value$plusargs"))]
BASE_TERMS = sorted({str(TB), str(TB.relative_to(REPO)), TB.name, BUNDLE.testbench_top, BUNDLE.nonce_plusarg,
                     "CHECKER_RESULT", "CHECKER_MISMATCH", "TRUSTED CHECKER", str(REPO), str(ACC), "/private/tmp",
                     "/Users/", *TB_SIGNATURE_LINES})
report: dict = {"terms": BASE_TERMS, "cli": {}, "scan": {}, "spy": {}}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def nonces(root: Path) -> set[str]:
    found = set()
    for f in root.rglob("verification.json"):
        argv = (json.loads(f.read_bytes())["simulation"].get("process") or {}).get("argv") or []
        found |= {a.split("=", 1)[1] for a in argv if a.startswith(f"+{BUNDLE.nonce_plusarg}=")}
    for f in root.rglob("simulation.stdout.log"):
        found |= set(re.findall(r"CHECKER_RESULT nonce=(\S+)", f.read_text(errors="replace")))
    return found


# ---- Part A + B -----------------------------------------------------------------
all_nonces: set[str] = set()
for sid in seqs.sequence_ids():
    out = ACC / "cli" / sid
    done = subprocess.run([sys.executable, "-m", "verilog_copilot", "repair", "--task", "adder4", "--sequence", sid,
                           "--output", str(out)], capture_output=True, text=True, timeout=300,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    res = json.loads((out / "result.json").read_bytes())
    insp = inspect_repair_run(out)
    attempts = res["attempts"]
    sample = next(out.glob("tasks/adder4/samples/*"))
    rows, problems = [], []
    if [a["attempt_index"] for a in attempts] != list(range(len(attempts))):
        problems.append("attempt indexes not contiguous")
    prev = None
    for a in attempts:
        adir = sample / "attempts" / f"{a['attempt_index']:03d}"
        vdir = adir / "verification"
        row = {"i": a["attempt_index"], "outcome": a["outcome"], "category": a.get("category"),
               "halt": a.get("halt_reason"), "verified": vdir.is_dir()}
        if a["attempt_index"] > 0 and prev is not None and prev.get("candidate_id") and \
                a.get("parent_candidate_id") != prev["candidate_id"]:
            problems.append(f"attempt {a['attempt_index']}: parent does not name the previous candidate")
        if a.get("candidate_sha256"):
            cand = adir / "candidate.v"
            if sha(cand) != a["candidate_sha256"]:
                problems.append(f"attempt {a['attempt_index']}: candidate.v hash differs from the record")
            row["sha"] = a["candidate_sha256"][:12]
        if vdir.is_dir():
            v = json.loads((vdir / "verification.json").read_bytes())
            row["compile"], row["simulation"] = v["compile"]["status"], v["simulation"]["status"]
            row["checker"] = v["checker"] and (v["checker"]["checks"], v["checker"]["errors"])
            if sha(vdir / "candidate.v") != a.get("candidate_sha256"):
                problems.append(f"attempt {a['attempt_index']}: verified copy differs from the candidate")
        if (adir / "feedback.json").is_file():
            fb = json.loads((adir / "feedback.json").read_bytes())
            row["feedback"] = (fb["category"], len(fb.get("entries", [])))
        resp = adir / "response.json"
        if resp.is_file():
            r = json.loads(resp.read_bytes())
            if r.get("usage") is not None:
                problems.append(f"attempt {a['attempt_index']}: provider usage is not null")
        rows.append(row)
        prev = a
    # repeats: same hash, distinct IDs, halted repeat never verified
    seen: dict[str, str] = {}
    repeats = []
    for a, row in zip(attempts, rows):
        h = a.get("candidate_sha256")
        if h and h in seen and a.get("halt_reason") == "repeated_candidate":
            repeats.append({"attempt": a["attempt_index"], "same_hash_as": seen[h],
                            "distinct_id": a["candidate_id"] != attempts[int(seen[h])]["candidate_id"],
                            "verified": row["verified"]})
        if h and h not in seen:
            seen[h] = str(a["attempt_index"])
    nonces_here = nonces(out)
    all_nonces |= nonces_here
    report["cli"][sid] = {
        "exit": done.returncode, "stop": res["stop_reason"], "verdict": res["final_verdict"],
        "category": res["final_category"], "calls": res["provider_calls"], "repairs": res["repairs_invoked"],
        "prepared_not_invoked": res["prepared_not_invoked"], "retries": res["transport_retries"],
        "max_repairs": res["limits"]["max_repairs"], "inspect_complete": insp.complete, "attempts": rows,
        "repeats": repeats, "problems": problems, "nonces": len(nonces_here)}

# ---- Part C ---------------------------------------------------------------------
terms = BASE_TERMS + sorted(all_nonces)
hits, scanned = [], 0
for f in sorted((ACC / "cli").rglob("*.json")):
    if f.name not in ("public_task.json", "request.json", "feedback.json"):
        continue
    scanned += 1
    text = f.read_text()
    hits += [(str(f.relative_to(ACC)), t) for t in terms if t in text]
report["scan"] = {"files": scanned, "nonces": len(all_nonces), "hits": hits}


# ---- Part D ---------------------------------------------------------------------
class Spy:
    def __init__(self, inner):
        self.inner, self.seen = inner, []

    @property
    def capabilities(self):
        return self.inner.capabilities

    def generate(self, request):
        self.seen.append(("generate", m.to_jsonable(request), request.provider_view()))
        return self.inner.generate(request)

    def generate_repair(self, request):
        self.seen.append(("generate_repair", m.to_jsonable(request), request.provider_view()))
        return self.inner.generate_repair(request)


tools = find_tools()
for sid in seqs.sequence_ids():
    seq = seqs.get_sequence(sid)
    out = ACC / "spy" / sid
    spy = Spy(RepairMockProvider(sid))
    cfg = RepairConfig(task_id="adder4", provider="mock", model_label="offline-mock", output_dir=out,
                       fixture_sequence_id=sid, limits=seq.limits)
    outcome = run_repair(local_tasks.get_task_spec("adder4"), cfg, RepairContext(BUNDLE, tools), provider=spy)
    run_terms = terms + sorted(nonces(out))
    spy_hits = []
    for kind, full, view in spy.seen:
        blob = json.dumps(full) + json.dumps(m.to_jsonable(view))
        spy_hits += [(kind, t) for t in run_terms if t in blob]
    report["spy"][sid] = {"calls_seen": [k for k, _, _ in spy.seen], "result_calls": outcome.result.provider_calls,
                          "stop": outcome.result.stop_reason.value, "hits": spy_hits,
                          "view_keys": sorted({k for _, _, v in spy.seen for k in m.to_jsonable(v)})}

(ACC / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True))

# ---- summary --------------------------------------------------------------------
print(f"terms={len(terms)} (base {len(BASE_TERMS)} + nonces {len(all_nonces)})")
for sid, c in report["cli"].items():
    att = "; ".join(f"{r['i']}:{r['outcome']}/{r['category'] or r['halt']}"
                    + (f" c={r.get('compile')} s={r.get('simulation')} chk={r.get('checker')}" if r["verified"] else " unverified")
                    + (f" fb={r['feedback']}" if 'feedback' in r else "") for r in c["attempts"])
    print(f"{sid:32} exit={c['exit']} stop={c['stop']} verdict={c['verdict']}/{c['category']} calls={c['calls']} "
          f"repairs={c['repairs']} retries={c['retries']} limit={c['max_repairs']} complete={c['inspect_complete']} "
          f"problems={c['problems']} repeats={c['repeats']}\n    {att}")
print(f"scan: {report['scan']['files']} provider-visible files, {report['scan']['nonces']} nonces, hits={report['scan']['hits']}")
for sid, s in report["spy"].items():
    print(f"spy {sid:32} seen={s['calls_seen']} result_calls={s['result_calls']} stop={s['stop']} hits={s['hits']}")
print("spy view keys:", sorted({k for s in report['spy'].values() for k in s['view_keys']}))
```

## 3. Probe output

Search terms: 16 fixed terms plus 9 per-run nonces. The fixed terms are the testbench's absolute path, repository-relative path and file name, `tb_adder4`, `checker_nonce`, `CHECKER_RESULT`, `CHECKER_MISMATCH`, `TRUSTED CHECKER`, the repository root, the probe's output root, `/private/tmp`, `/Users/`, and four testbench source lines (the nonce read, the comparison and both `$display` statements). Absolute paths are written here generically.

### Part A/B: public CLI, fresh directories

| Sequence | Exit | Stop | Final | Calls / repairs / retries | Limit | Inspects complete | Record problems |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `cycle-back` | 1 | `repeated_candidate` | fail / `compile_error` | 3 / 2 / 0 | 2 | True | 0 |
| `exhausted-one-repair` | 1 | `repair_budget_exhausted` | fail / `compile_error` | 2 / 1 / 0 | 1 | True | 0 |
| `extraction-error-not-repaired` | 1 | `non_repairable_outcome` | fail / `extraction_error` | 1 / 0 / 0 | 2 | True | 0 |
| `interface-mismatch-not-repaired` | 1 | `non_repairable_outcome` | fail / `interface_mismatch` | 1 / 0 / 0 | 2 | True | 0 |
| `pass-first` | 0 | `passed` | pass / `none` | 1 / 0 / 0 | 2 | True | 0 |
| `policy-violation-not-repaired` | 1 | `non_repairable_outcome` | fail / `candidate_policy_violation` | 1 / 0 / 0 | 2 | True | 0 |
| `provider-failure-initial` | 3 | `provider_failure` | unknown / `provider_error` | 1 / 0 / 0 | 2 | True | 0 |
| `provider-failure-on-repair` | 3 | `provider_failure` | unknown / `provider_error` | 2 / 1 / 0 | 2 | True | 0 |
| `repeat-wrong-behavior` | 1 | `repeated_candidate` | fail / `test_mismatch` | 2 / 1 / 0 | 2 | True | 0 |
| `syntax-error-then-correct` | 0 | `passed` | pass / `none` | 2 / 1 / 0 | 2 | True | 0 |
| `timeout-not-repaired` | 3 | `non_repairable_outcome` | unknown / `simulation_timeout` | 1 / 0 / 0 | 2 | True | 0 |
| `wrong-behavior-then-correct` | 0 | `passed` | pass / `none` | 2 / 1 / 0 | 2 | True | 0 |

Attempt detail (`c` compile status, `s` simulation status, `chk` checker checks/errors, `fb` the feedback that produced the attempt: category and entry count):

| Sequence | Attempts |
| --- | --- |
| `cycle-back` | 0: completed / test_mismatch, c=ok s=ok chk=(256, 120)<br>1: completed / compile_error, c=failed s=not_run chk=None, fb=('test_mismatch', 1)<br>2: halted / repeated_candidate, not verified, fb=('compile_error', 2) |
| `exhausted-one-repair` | 0: completed / test_mismatch, c=ok s=ok chk=(256, 120)<br>1: completed / compile_error, c=failed s=not_run chk=None, fb=('test_mismatch', 1) |
| `extraction-error-not-repaired` | 0: completed / extraction_error, not verified |
| `interface-mismatch-not-repaired` | 0: completed / interface_mismatch, not verified |
| `pass-first` | 0: completed / none, c=ok s=ok chk=(256, 0) |
| `policy-violation-not-repaired` | 0: completed / candidate_policy_violation, not verified |
| `provider-failure-initial` | 0: completed / provider_error, not verified |
| `provider-failure-on-repair` | 0: completed / test_mismatch, c=ok s=ok chk=(256, 120)<br>1: completed / provider_error, not verified, fb=('test_mismatch', 1) |
| `repeat-wrong-behavior` | 0: completed / test_mismatch, c=ok s=ok chk=(256, 120)<br>1: halted / repeated_candidate, not verified, fb=('test_mismatch', 1) |
| `syntax-error-then-correct` | 0: completed / compile_error, c=failed s=not_run chk=None<br>1: completed / none, c=ok s=ok chk=(256, 0), fb=('compile_error', 2) |
| `timeout-not-repaired` | 0: completed / simulation_timeout, c=ok s=timeout chk=None |
| `wrong-behavior-then-correct` | 0: completed / test_mismatch, c=ok s=ok chk=(256, 120)<br>1: completed / none, c=ok s=ok chk=(256, 0), fb=('test_mismatch', 1) |

Repeated candidates:

- `cycle-back`: attempt 2 has the same candidate hash as attempt 0, a distinct candidate ID (True), and was not verified (True).
- `repeat-wrong-behavior`: attempt 1 has the same candidate hash as attempt 0, a distinct candidate ID (True), and was not verified (True).

### Part C: provider-visible stored files

38 files (`public_task.json`, every `request.json` and `feedback.json`) across the 12 runs: **0 hits**.

**Positive control (run separately on the same output):** the same terms searched in the 12 runs' `verification.json` files and simulator stdout logs, which are private evidence. 19 of the 24 terms were found there: the paths, `tb_adder4`, `checker_nonce`, `CHECKER_RESULT`, `CHECKER_MISMATCH` and 8 nonces. The four testbench source lines and `TRUSTED CHECKER` occur only in the testbench source itself, which no run record copies, and the remaining nonce was not in that subset of logs. An empty result for provider-visible files is therefore not an artifact of a broken search.

### Part D: spy around the production provider

| Sequence | Calls the provider received | `provider_calls` in the result | Stop | Hits |
| --- | --- | --- | --- | --- |
| `cycle-back` | generate, generate_repair, generate_repair | 3 | `repeated_candidate` | 0 |
| `exhausted-one-repair` | generate, generate_repair | 2 | `repair_budget_exhausted` | 0 |
| `extraction-error-not-repaired` | generate | 1 | `non_repairable_outcome` | 0 |
| `interface-mismatch-not-repaired` | generate | 1 | `non_repairable_outcome` | 0 |
| `pass-first` | generate | 1 | `passed` | 0 |
| `policy-violation-not-repaired` | generate | 1 | `non_repairable_outcome` | 0 |
| `provider-failure-initial` | generate | 1 | `provider_failure` | 0 |
| `provider-failure-on-repair` | generate, generate_repair | 2 | `provider_failure` | 0 |
| `repeat-wrong-behavior` | generate, generate_repair | 2 | `repeated_candidate` | 0 |
| `syntax-error-then-correct` | generate, generate_repair | 2 | `passed` | 0 |
| `timeout-not-repaired` | generate | 1 | `non_repairable_outcome` | 0 |
| `wrong-behavior-then-correct` | generate, generate_repair | 2 | `passed` | 0 |

Union of `provider_view()` keys seen: `attempt_index`, `feedback`, `max_response_bytes`, `previous_candidate_text`, `prompt_text`, `prompt_version`, `request_id`, `settings`, `task`. The scan covered each full request object as well as its view.

