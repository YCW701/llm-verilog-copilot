# M3 Live Demo L6 Live-Run Handoff R2 (First Real Live Trajectory: Verified Pass, No Repair)

**Date:** December 4, 2026

**Addresses:** [M3L6_LIVE_RUN_REVIEW_R1](M3L6_LIVE_RUN_REVIEW_R1.md) (APPROVED WITH NON-BLOCKING ISSUES, authentication-failure evidence only; LD-AC11 not met):
- its §5 next-task criteria 1–5;
- Minor **M3L6-LIVE-R1-N1**: token counting is not prompt-free.

Earlier handoff: [M3L6_LIVE_RUN_HANDOFF_R1](M3L6_LIVE_RUN_HANDOFF_R1.md).

**Authority.** User, December 4, 2026: "I replaced the API key and restarted the server. After preflight, I authorize one new live trajectory under the existing budget, using session demo-2026-12-03. Stop after that trajectory; do not retry automatically."

**Implementer:** Claude Code
**Status:** evidence recorded by Claude Code. Codex review is pending (rule 11). This is not an independent review or approval.

## 0. Outcome

One real live trajectory ran on the qualified Mac and **passed on its first attempt**:
- **The model:** `claude-opus-5-5` generated a 4-bit adder.
- **Verification:** the candidate compiled and simulated in the isolated Docker worker under profile `f7a96dc7…`, and the trusted checker confirmed **256/256 vectors, 0 errors**.
- **Calls:** 1 token count and 1 inference, 0 repairs and 0 retries.
- **Usage:** 379 input and 78 output tokens. The estimated charge is **3076 µUSD (about US$0.003)**; the US$1 reservation was settled at that amount.
- **Inspection:** complete with no problems; verdict **PASS**.
- **Cleanup:** no worker containers were left.

**No repair occurred**, so none is claimed: the first candidate passed, and no repair request was sent.

As instructed, no further trajectory was started.

**Not done:**
- No application, test, gate or configuration change.
- No install, build or pull, commit, push or FPGA work.
- The key was never read, printed or stored by Claude Code. The demo server held it. My process did not have it, and I did not inspect the server's environment.

## 1. Preflight (executed, no spend), December 4, 2026

Run from the repository root before the trajectory, after the user replaced the key and restarted the server.

| Check | Result |
|---|---|
| `docker info --format '{{.ServerVersion}}'` | `29.9.3` |
| `docker image ls verilog-copilot-icarus-worker:1 --format '{{.ID}}'` | `bfe3fe1360fa` (the qualified image) |
| `docker ps --all --filter label=verilog-copilot.isolated-worker --quiet` | empty |
| Demo server `GET /` on 127.0.0.1:8765 | 200 |
| No-spend check: `env -u ANTHROPIC_API_KEY PYTHONPATH=src .venv/bin/python -m verilog_copilot live-verify --config runs/preflight/live_config-2026-12-04b.json --session preflight --ledger-dir runs/preflight/ledger --allow-paid-call` | exit **3**; `token_count_failed`; `calls: 0 inference, 1 token count, 0 repair`; profile **`docker-desktop-icarus-v1 (f7a96dc7d0ec80761f85dbdb040782a1fde216361ef61592c49b8143536e0952)`**; scratch ledger reserved and settled at 0 |
| Stored `provider_calls.json` | `"sdk_calls": 0`, `"outcome": "missing_credentials"` |
| `inspect_live_run(runs/preflight/run-2026-12-04b)` | complete, no problems |
| Workers afterwards | none |

**The Live tab before the run** (`GET /?mode=live`):
- the live form was offered, with no "unavailable" notice;
- the server was idle ("No job has run since the server started", confirming the restart);
- `Committed: US$0.00 this session (demo-2026-12-03), US$0.00 in total`; `Remaining: US$5.00 this session, US$25.00 in total`; `Open reservations: 0`;
- no `sk-ant` text on the page.

**Account, quota and data readiness:**
- **Data:** the request carries only the public `adder4` task and the `rtl-oneshot-v1` prompt built from it. This was checked in handoff R1 §1, and the request schema is unchanged.
- **Account and quota:** these could only be confirmed by the run itself. The token count succeeded (it was rejected with 401 before the key was replaced), and the inference was billed-path successful. See §2.

## 2. The trajectory

**How it was started.** Scratch script `…/scratchpad/live/start_and_watch.py`, unchanged from R1:
- it checked that the live form was offered and no job was active;
- it sent **one** `POST /jobs` with the page's own token and nonce, `mode=live` and `confirm=yes`, plus same-origin headers;
- the server answered `303 → /?mode=live&notice=started`;
- it then polled `/api/status` every 2 s, with no retry.

Log: `…/scratchpad/live/watch2.log`. The job finished after 5.7 s with exit 0, "verified pass".

| Item | Value |
|---|---|
| Run directory (Git-ignored) | `runs/demo/live-20261204-233813-f68b8f` |
| Run / trajectory / sample | `run-59a7639b72c14c389b2ab1e2991be6a6` / `trj-d67c636210c44b92955c271af7ddff2c` / `smp-f10e42b67caf499eb9ce77aa6cc31a2d` |
| Session | `demo-2026-12-03` |
| CLI summary | `stop: passed`, `verdict: pass`, `category: none`, `calls: 1 inference, 1 token count, 0 repair`, `origin: model_generated`, `attempt 0: completed, category none, isolated pass/none`, `spend: reserved 1000000 µUSD; ledger settled, estimate 3076 µUSD` |

### 2.1 Provider calls (`attempts/000/provider_calls.json`)

| Operation | SDK calls | Outcome | Details |
|---|---|---|---|
| `count_tokens` | 1 | ok | `input_tokens: 379`; 2.58 s |
| `generate` | 1 | ok | `provider_message_id: msg_011ChhZobfYw9DPfgza5q4Qz`; **`served_model: claude-opus-5-5`**; `stop_reason: end_turn`; no refusal; 379 input / 78 output tokens; 144 streamed bytes; 1.18 s |

### 2.2 The actual response (`attempts/000/response.json`)

- `provider_kind: live`, `adapter_id: anthropic-messages`, `model_label: claude-opus-5-5`, `status: ok`, `finish_reason: stop`;
- `usage: {input_tokens: 379, output_tokens: 78, simulated: false}`;
- `raw_bytes: 144`, `raw_sha256: 12c97a5827f9a9c93487155a2acc626553041cd5cb88114d999731e5148896f6`;
- `provider_request_id: msg_011ChhZobfYw9DPfgza5q4Qz`.

The raw text is a fenced `verilog` block containing the module below.

### 2.3 The candidate and its provenance

`attempts/000/candidate.v` (130 bytes, sha256 `8a73f642d74fedf3568d8f12005801e9e61099eb8eb5999e74d4d064828fd080`):

```verilog
module adder4 (
    input  [3:0] a,
    input  [3:0] b,
    output [4:0] sum
);
    assign sum = {1'b0, a} + {1'b0, b};
endmodule
```

`candidate.json`:
- `origin: model_generated`; `provenance.source: live_response`, `adapter_id: anthropic-messages`, `basis: "live model output; always model_generated"`;
- `reviewed_fixture: null` and `replay_source: null`: this is not fixture or recorded text;
- `extraction`, `interface` and `admission` all `ok`;
- `parent_candidate_id: null` (attempt 0);
- the request and response IDs match §2.1 and §2.2.

### 2.4 Isolated compile and simulation (`attempts/000/isolated_verification.json`)

- `candidate_origin: model_generated`, `rtl_screen: ok`, no `blocked_reason`.
- **Compile:**
  - in the container, `iverilog -g2005 -Wall -s tb_adder4 -o /scratch/sim.vvp /work/candidate/candidate.v /work/trusted/tb_adder4.v`;
  - exit 0, 0.009 s;
  - the only output is a stderr warning, "Some modules have no timescale … module adder4 declared here".
- **Simulation:**
  - `vvp -n /scratch/sim.vvp +checker_nonce=7f7422854c8d1c57`;
  - exit 0, 0.004 s;
  - stdout `CHECKER_RESULT nonce=7f7422854c8d1c57 checks=256 errors=0`.
- **Checker:** `verdict: pass`, `checks: 256`, `expected_checks: 256`, `errors: 0`, "checker confirmed 256/256 vectors with 0 errors".
- **Tool versions:** the worker's Icarus is 11.0, inside the qualified image. Host Icarus 13.0 was not used.
- **Receipt:**
  - `profile_id: docker-desktop-icarus-v1`, `profile_sha256: f7a96dc7…0e952`;
  - `image_digest: bfe3fe1360fa…`;
  - `candidate_sha256` equals `staged_candidate_sha256` equals the candidate hash above;
  - `trusted_files` and `trusted_files_after` for `trusted/tb_adder4.v` are both `0436fdfb…8774`, which matches `tests/fixtures/adder4/tb_adder4.v` in the repository, so the checker was unchanged;
  - `enforced`: network disabled, read-only root, non-root, capabilities dropped, no-new-privileges, 1 CPU, 512 MiB, 64 PIDs, 90 s deadline;
  - `cleanup_ok: true`; duration 0.60 s.

### 2.5 Inspection, ledger, cleanup and the page

- **`inspect_live_run(runs/demo/live-20261204-233813-f68b8f)`:** complete, no problems.
  - `final_verdict: pass`, `stop_reason: passed`, `final_category: none`;
  - `inference_calls: 1`, `token_count_calls: 1`, `repairs_invoked: 0`, `prepared_not_invoked: 0`, `transport_retries: 0`;
  - usage 379/78; final candidate `cand-b71b87abec0f4c99b89ff30cb0120e02`.
- **Real ledger** (`~/.verilog-copilot/live/spend_ledger.json`, read-only): four entries, all in session `demo-2026-12-03` and all `settled`.
  - The three earlier attempts from handoff R1 are at 0.
  - **`run-59a7639b…` is at `charged_microusd: 3076`**, the pricing table checked on 2026-11-23.
  - The estimate checks by hand: 379 × US$4/Mtok + 78 × US$20/Mtok = 1516 + 1560 = 3076 µUSD.
  - This is the program's estimate from the recorded usage and the configured pricing, **not an Anthropic invoice**.
  - The session and development totals are 3076 µUSD; there are no open reservations.
- **Workers:** `docker ps -a --filter label=verilog-copilot.isolated-worker -q` is empty.
- **Key scan:** no `sk-ant` text in this run, in `runs/live/` or `runs/preflight/`, or in the Live tab before or after.
- **The page after the run:**
  - caption "Live Claude command finished with exit status 0 (verified pass) after 6 s. The verdict below comes from the inspected evidence, not the exit status.";
  - PASS shown, with the 256-vector result;
  - budget lines `Committed: US$0.00 …`, `Remaining: US$5.00 …`, `Open reservations: 0` (see §4, item 1).

## 3. Review R1 follow-up

| Item | Disposition |
|---|---|
| **M3L6-LIVE-R1-N1** (token counting is not prompt-free) | **Addressed in this handoff, as recommended.** The token-count operation is **token-count-only; it generates nothing, but it does send the public prompt** (task description, ports, constraints and the `rtl-oneshot-v1` instructions) to the API. In this run it counted 379 input tokens. Only the keyless preflight dispatches nothing. Handoff R1 is unchanged. |
| R1 §5 criterion 1 (valid credential; readiness) | Met for this run: the user replaced the key and restarted the server; the token count and inference succeeded. |
| Criterion 2 (restart; keep ledger and session) | Met: the server was restarted (idle page), the ledger and its earlier entries were kept, and the session stayed `demo-2026-12-03`. |
| Criterion 3 (new explicit authorization; limits) | Met: one new trajectory was authorized; the US$1/US$5/US$25 limits held; no retry was made. |
| Criterion 4 (response, provenance, isolated evidence, inspection, usage, cleanup; repair only if real) | Met, as §2 shows. **No repair is claimed.** |
| Criterion 5 (keep evidence kinds distinct) | This is **actual model output** (`provider_kind: live`, `usage.simulated: false`, `provenance.source: live_response`). It is not a fixture, mock-HTTP or recorded result. |

## 4. Observations and limitations

1. **The page rounds spend to cents (pre-existing).** `demo/views.py:310-311` (`_usd`) formats with two decimals, so 3076 µUSD shows as "US$0.00 committed". The ledger, the CLI summary and this handoff record the exact amount. It is not changed here; a sub-cent display could be a small future follow-up.
2. **The manifest records absolute local paths (pre-existing).** `manifest.json` stores `config.output_dir` and `spend.ledger_dir` as absolute paths, which include the local username. The run directory is Git-ignored, and the page's downloads offer only the candidate and the summary. Before sharing a run directory outside the team, redact those two fields.
3. **This does not exercise repair.** The live repair path is covered by the automated tests linked in the runbook, but not by real model output. It would take a task where the first candidate fails.
4. **The evidence is narrow:** a single sample of one small task. A pass rate, the full LD-AC11 interpretation beyond this trajectory, full L6, physical FPGA G1/AC13–AC14 and full M3 remain for review and later work.
5. **Credits are confirmed only in practice.** The inference succeeded, which shows the account accepted a billed request. No account balance or quota figure was read.

## 5. Changed files

- `docs/reviews/M3L6_LIVE_RUN_HANDOFF_R2.md` (new; this file).
- `docs/DECISIONS.md`: one dated Q02 evidence note.
- `docs/reviews/README.md`: one status line and one handoff row.
- `docs/ROADMAP.md`: the claim row (now released) and one dated sentence.

**Git-ignored outputs (not committed):**
- `runs/preflight/run-2026-12-04b`;
- `runs/demo/live-20261204-233813-f68b8f`.

The real ledger was written only by the reviewed CLI.

## 6. Ownership and next bounded task

**Ownership released.** No active editing claim remains for this slice.

**Next:** Codex independently verifies this live evidence (rule 11), including whether it satisfies LD-AC11's stated scope. Any further live trajectory, for example one meant to exercise a real repair, needs a new explicit authorization under LD-D4.
