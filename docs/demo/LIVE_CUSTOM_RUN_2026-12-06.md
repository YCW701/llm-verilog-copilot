# First stored live Describe result — December 6, 2026

**Evidence note:** read-only release inspection by Codex, December 6, 2026 (America/New_York). This records a user-initiated run discovered during publication, after the V1-E review. It is not a new code review, a new API request, functional verification or approval of the full M3 milestone. Earlier dated reports retain their original evidence snapshots.

## Stored evidence

The local, Git-ignored run is `runs/demo/custom-20261206-074109-46f551`; run ID `run-05b99b6421374e08af0468021931d72f`. It started at `2026-12-06T07:41:09.903342+00:00` and finished at `2026-12-06T07:41:15.469514+00:00` (02:41 on December 6 in New York).

The reviewed `inspect_live_run` reader reports **complete**, with no problems. Stored records show:

| Field | Recorded value |
| --- | --- |
| Mode | `generate_only`, custom task |
| Provider | `claude-opus-5-5`; successful non-simulated response usage |
| Token count | 1 SDK dispatch, outcome `ok` |
| Generation | 1 SDK dispatch, outcome `ok`, served model `claude-opus-5-5`, stop `end_turn` |
| Repairs | 0 |
| Candidate | One stored candidate; output admitted by extraction/interface/policy checks |
| Stop | `generated_not_verified` |
| Stored verdict/category | `unknown` / `generation_only` |
| Tokens | 438 input, 144 output |
| Local estimated charge | 4,632 microusd = US$0.004632, under the stored pricing policy; not a provider invoice |

This supports a single live custom-generation example. **The RTL was not compiled, simulated, synthesized or checked for intended behavior.** Neither completeness nor an inferred interface establishes that the design works. Actual live repair and FPGA demonstration remain unproven by this run. This note does not close the person-operated browser checklist.

## Reproducibility and publication boundary

Read-only inspection command (from the existing local environment):

```sh
env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 .venv/bin/python - <<'PY'
from pathlib import Path
from verilog_copilot.live_inspection import inspect_live_run
inspection = inspect_live_run(Path('runs/demo/custom-20261206-074109-46f551'))
print(inspection.complete, list(inspection.problems))
PY
```

Observed: `True []`. No provider or tool is invoked by inspection.

| Artifact | SHA-256 at inspection |
| --- | --- |
| `manifest.json` | `46ad93d3aebeb47a305c40dbe38c368f5bb10f5b2aaf42fc78829f52178a3f7e` |
| `result.json` | `9635ad27bb41081e4200a1baf6039798a2a96a0b0141d554f40887e63a6036d5` |
| Attempt 0 `provider_calls.json` | `1bcfec9491b65e7f35dc7d0d42237dbf39d95b74f9c4636956da13abb8f73295` |

The run, its input/response/candidate, local paths in the manifest and spend ledger stay local and excluded from Git. Only this summary is published. Original records were not edited, and this publication task made no paid request. These are stored-record observations, not independent observation of network traffic or an aggregate performance result.
