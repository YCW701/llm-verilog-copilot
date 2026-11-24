# M2 acceptance command correction

**Date:** November 22, 2026  
**Addresses:** M2G-R1-N1 in the [M2 review](M2_REVIEW_R1.md) and Appendix B of the [original handoff](M2_HANDOFF_R1.md#appendix-b-public-cli-acceptance-runs).

Run the block from the source checkout with the existing `.venv`, `iverilog` and `vvp`. It supplies fresh `--output` paths for the two fenced mock cases and both replay errors. The helper checks the expected exit code for each run, including `3` for saved but unverified RTL and recorded provider errors. The original Appendix B remains the historical evidence.

```bash
set -e
export PYTHONDONTWRITEBYTECODE=1
acc=$(mktemp -d "${TMPDIR:-/tmp}/verilog-copilot-m2.XXXXXX")

run_expected() {
    expected=$1
    shift
    if "$@"; then actual=0; else actual=$?; fi
    if [ "$actual" -ne "$expected" ]; then
        printf 'Expected exit %s, got %s\n' "$expected" "$actual" >&2
        return 1
    fi
}

cli() {
    .venv/bin/python -m verilog_copilot generate --task adder4 "$@"
}

run_expected 0 cli --provider mock --case raw-correct --mode verify \
    --output "$acc/mock-raw-correct"
run_expected 0 cli --provider mock --case fenced-correct --mode verify \
    --output "$acc/mock-fenced-verify"
run_expected 3 cli --provider mock --case fenced-correct --mode generate-only \
    --output "$acc/mock-fenced-generate-only"

set -- "$acc"/mock-raw-correct/tasks/adder4/samples/*/attempts/000/response.json
test "$#" -eq 1
test -f "$1"
record=$1
run_expected 3 cli --provider replay --record "$record" --mode generate-only \
    --output "$acc/replay-generate-only"

set -- "$acc"/replay-generate-only/tasks/adder4/samples/*/attempts/000/response.json
test "$#" -eq 1
test -f "$1"
run_expected 3 cli --provider replay --record "$1" --mode generate-only \
    --output "$acc/replay-second-hop"
run_expected 3 cli --provider replay --record "$record" --model-label other --mode generate-only \
    --output "$acc/replay-wrong-model"
printf 'Acceptance evidence saved under %s\n' "$acc"
```

The two successful verification runs write `pass` with 256 checks. The two generate-only runs write `generation_only` and `unknown`. In each error run, inspect `response.json` for its `error.code`. The second hop records `replay_record_invalid`. The changed model label records `replay_fingerprint_mismatch`.
