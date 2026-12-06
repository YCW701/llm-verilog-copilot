# M3 Live Demo L7 — Custom-Specification Contract Handoff R2

**Date:** December 4, 2026 (America/New_York)
**Implementer:** Claude Code
**Addresses:** [M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md](M3L7_CUSTOM_SPEC_CONTRACT_REVIEW_R1.md) (CHANGES REQUIRED: I1–I4, N1–N2)
**Previous handoff:** [M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md](M3L7_CUSTOM_SPEC_CONTRACT_HANDOFF_R1.md) (unchanged)
**Status:** contract revision 2, documentation only. It awaits independent Codex review. It is not an adoption, an approval or an implementation, and no C1 code or prompt box exists.

## 1. What changed

- **[docs/contracts/custom_spec_v1/README.md](../contracts/custom_spec_v1/README.md):** revised in place as revision 2, following the precedent of the `live_demo_v1` contract revisions. Review R1's line references point to revision 1. That text was saved before editing in the session scratchpad (`l7/README.R1-reviewed.md`, sha256 prefix `35291613886e0e91`); the scratchpad is not part of the repository.
- **[docs/DECISIONS.md](../DECISIONS.md):** in the L7 subsection, LD-P29, LD-P30, LD-P32, LD-P34, LD-P35 and LD-P36 are reworded to match, each marked "revised after review R1", and the status line now links both reviews. These are still **proposals**.

## 2. Issue status (claimed; Codex must verify)

| ID | Claimed status | Where | Change |
| --- | --- | --- | --- |
| M3L7-C0-R1-I1 | **Corrected** | Contract §6.4, §7 and §9.6; LD-P34, LD-P35 | The stored records keep the **existing** generate-only semantics, with no enum, outcome table or validator change. The inspector refuses only a stored `pass` and accepts the existing `fail` and `unknown` admission records. A normative **outcome matrix** covers success, extraction rejection, a candidate that is too large, interface mismatch, an unsupported interface, policy rejection, provider errors, not-sent stops, interruption, refusal and storage errors. For each it gives the stored verdict and category, the stop reason, the CLI exit status and the custom page headline. Admission `fail` is shown only in the run details, labelled "admission check; nothing was simulated", never as a FAIL badge. |
| M3L7-C0-R1-I2 | **Corrected** | Contract §2.1–§2.5, §4.1 and §9.3; LD-P30, LD-P32 | See "I2 details" below. |
| M3L7-C0-R1-I3 | **Corrected** | Contract §8.3 and §9.9; LD-P36 | A normative error policy separates three cases: generic, never-reshown **transport** errors; 422 **field** errors that show display-safe values again with a fresh nonce; and **credential-like or unsafe** fields, which are detected with `secret_like_problems` *before* rendering and **cleared**. Rejected text never reaches a redirect, URL, log, job output or file. |
| M3L7-C0-R1-I4 | **Corrected** | Contract §4.2, §6.2–§6.5 and §9.4; LD-P32, LD-P34 | See "I4 details" below. |
| M3L7-C0-R1-N1 | **Corrected** | Contract §2.1; LD-P30 | `custom_spec` may import the existing pure scan `live_models.secret_like_problems`; the patterns are not duplicated. The acyclic import graph is stated. |
| M3L7-C0-R1-N2 | **Corrected** | Contract §5 | The "about 3,000 tokens" claim is removed. C1a will record measured prompt bytes, and the real token-count preflight stays authoritative. |
| Q-C1 to Q-C4 | **Recorded as reviewer recommendations, not adopted** | Contract §11; LD-P36 | Q-C1: accept (32 KiB and 12 fields, limits enforced before reading). Q-C2: modified per I3. Q-C3: preview **deferred**. Q-C4: accept (2,000 code points and 4,000 bytes). None is promoted to an adopted decision. |

### I2 details

- **One semantic validator with two adapters.** The file adapter requires an already-canonical description and is never silently rewritten. The form adapter canonicalizes and parses the line grammar.
- **Exact schema.** Six top-level keys and five port keys, with explicit `null`s, strict boolean and integer types (a bool is never accepted as an int), `msb` from 1 to 63 and `lsb` exactly 0 or `null`.
- **The `--spec` file** is read with the existing `_read_regular` (non-blocking, no final symlink, regular files only), capped at 32 KiB, then parsed with `parse_strict_json`. Every refusal exits 2 before reservation, output creation or any provider or SDK call. The `--allow-paid-call` refusal still comes first.
- **Hash** is `sha256(models.canonical_json_bytes(record))`, with a **normative example vector** (§2.4).
- **Limits.** The common semantic limits are kept separate from the transport caps. The port-text cap was raised from 2,048 to **4,096 bytes**, because the largest legal port list written as text measures 2,721 bytes. Every legal record therefore stays expressible from the form.

### I4 details

- **Pairing table** (§4.2) for configuration id, spec, mode, profile and verifier. A custom id without a spec, a registry id with a spec, an id mismatch, a malformed id, and any verification combination are all refused before reservation. There is never a fallback to the registry.
- **Reader table** (§6.2) for manifest source against task id. An absent source is legacy **registry only**. Unknown sources, versions or key sets are refused.
- **Custom runs** need **full** derived-`TaskSpec` equality.
- **Registry runs** bind attempt 0 to the registry task and `rtl-oneshot-v1`. Repair attempts keep `rtl-repair-v1` and their existing checks.
- **Compatibility acceptance** names repaired histories explicitly.

## 3. Executed evidence

Documentation slice. **No repository test suite was run**, because no application or test file changed. Checks actually run:

### Normative vector and size measurements

```sh
.venv/bin/python <scratchpad>/l7/vectors.py
```

`vectors.py` is a scratch script outside the repository. It uses the repository's `models.canonical_json_bytes`.

| Measurement | Result |
| --- | --- |
| Example record (the §2.4 counter) | 528 canonical bytes, `spec_sha256` `9c1fc4999e2bd1f60445488a484f4d875f5c82ff5b691e431ed3097c7590cb01`, task id `custom-9c1fc4999e2bd1f6` |
| Worst-case legal record, canonical | 9,722 bytes |
| Worst-case legal record, indented with ASCII escapes | 16,678 bytes (32 KiB cap) |
| The same 32 ports as port text | 2,721 bytes |
| Worst percent-encoded form body | 15,396 bytes (32 KiB cap) |

### Port-line pattern check

The pattern was tested in a scratch script:
- **Accepted:** `input clk`, `output [3:0] q`, `output signed [63:0] x;`, an indented `input [1:0] a,` and a TAB separator.
- **Rejected:** `[0:0]`, `[64:0]`, `inout`, `[3:1]`, `[03:0]`, two names, a leading digit and `Input`.
- **One accepted by the pattern alone:** `input signed` matches with the name `signed`. The contract now states that the reserved-word rule refuses it (§2.3).

### Code facts read in the working tree

- `cli._load_live_config` uses `repair_storage._read_regular` and `parse_strict_json` with a 64 KiB cap.
- Exit statuses are `EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_UNKNOWN, EXIT_INTERRUPTED = 0, 1, 2, 3, 130`, and the final verdict maps to 0, 1 or 3.
- `models.GENERATION_OUTCOMES` and `ADMISSION_REJECTION_OUTCOME` make:
  - extraction, interface and policy rejections **fail**;
  - size, unsupported-interface and provider problems **unknown**;
  - generation-only **unknown**.
- In `live_service`, generate-only extraction and interface failures stop with `non_repairable_outcome`, and provider failures with `provider_failure`.
- `canonical_json_bytes` sorts keys, uses compact separators, `ensure_ascii=False` and `allow_nan=False`.
- `live_models` imports only the standard library and `models`.

### Other checks

- **Links:** every relative link in the revised contract, this handoff and the DECISIONS subsection resolves (see the review-index row).
- **Preservation:** no file under `src/`, `demo/` or `tests/`, and no fixture, gate, run or ledger, changed. The application hashes still equal the UI R2 values.
- **Not done:** no API call, paid request, HDL execution, install, FPGA work, commit or push.

## 4. Limitations

- **Proposal only.** The vector and sizes are measured, but the parser, prompt, service, inspector, CLI and UI do not exist yet. Every acceptance test in §9 is planned, not run.
- **Prompt size.** Prompt bytes and tokens for the worst case are not measured, because the custom renderer does not exist; C1a measures them.
- **Registry binding risk.** The new attempt-0 binding (`prompt_text == render_prompt(task)`) assumes `render_prompt` has not changed since the stored adder4 runs were made. C1b's compatibility test on copies of `runs/demo` must confirm this before the binding is relied on.
- **Still open:** real live repair and physical FPGA acceptance, as in UI review R2.

## 5. Ownership

- **Claimed and edited:**
  - `docs/contracts/custom_spec_v1/README.md`;
  - this handoff (new);
  - `docs/DECISIONS.md` (the L7 subsection only);
  - `docs/reviews/README.md` (one status line and one handoff row);
  - `docs/ROADMAP.md` (the claim row and one dated sentence).
- **Ownership is released.**

**Next bounded task:** Codex re-review of contract revision 2. After approval and team adoption of the proposals, C1a (records and prompt) goes under its own claim, then C1b, C1c and C2, each reviewed separately. No paid call is authorized.
