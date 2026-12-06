"""Live demo L2b: the ``live-generate`` command (no SDK, no network, no paid call).

The provider factory is replaced by the fake provider of the service suite,
except in one test that uses the real adapter with no key, which stops before
any request. The service suite's autouse guard (network, name lookup, HDL
tools, environment) applies here too.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from verilog_copilot import cli
from verilog_copilot.live_ledger import LEDGER_FILE, SpendLedger
from verilog_copilot.live_storage import LiveRun, LiveStorageError
from verilog_copilot import live_models as L

from test_live_service import FakeProvider, guard  # noqa: F401  (guard is an autouse fixture)

EXAMPLE = Path(__file__).resolve().parents[2] / "docs/contracts/live_demo_v1/live_config.generate_only.json"


def example_data():
    """The L1 example as a new-run configuration under the current US$20 policy. The file itself keeps
    LD-D4's historical US$25 total, which a new run refuses (V1-B, declared change)."""
    data = json.loads(EXAMPLE.read_text())
    data["spend"]["development_ceiling_microusd"] = L.CURRENT_SPEND_POLICY.development_ceiling_microusd
    return data


def write_config(tmp_path, **changes):
    data = example_data()
    data["output_dir"] = str(tmp_path / "run")
    data.update(changes)
    path = tmp_path / "live.json"
    path.write_text(json.dumps(data))
    return path


def main(tmp_path, *extra, allow=True, ledger=True):
    argv = ["live-generate", "--config", str(write_config(tmp_path)), "--session", "rehearsal-1", *extra]
    if ledger:
        argv += ["--ledger-dir", str(tmp_path / "ledger")]
    if allow:
        argv.append("--allow-paid-call")
    return cli.main(argv)


@pytest.fixture
def fake(monkeypatch):
    made = []

    def factory(limits):
        made.append(FakeProvider())
        return made[-1]
    monkeypatch.setattr(cli, "_live_provider", factory)
    return made


def test_without_the_paid_call_flag_nothing_happens(tmp_path, fake, capsys):
    assert main(tmp_path, allow=False) == cli.EXIT_USAGE
    assert "--allow-paid-call" in capsys.readouterr().err
    assert fake == [] and not (tmp_path / "ledger").exists() and not (tmp_path / "run").exists()


def test_a_generate_only_run_exits_unknown_and_reports_its_evidence(tmp_path, fake, capsys):
    assert main(tmp_path) == cli.EXIT_UNKNOWN  # like offline generate-only: saved, never verified
    out = capsys.readouterr().out
    assert "stop:      generated_not_verified" in out and "origin:    model_generated" in out
    assert "ledger settled, estimate" in out
    assert (tmp_path / "run" / "result.json").is_file() and (tmp_path / "ledger" / LEDGER_FILE).is_file()


@pytest.mark.parametrize("content", [
    None,  # missing file
    b"{not json",
    json.dumps({"task_id": "adder4", "mode": "generate_only", "output_dir": "x", "api_key": "anything"}).encode(),
    json.dumps({"task_id": "adder4", "mode": "verify_isolated", "output_dir": "x",
                "execution_profile_id": "worker-1"}).encode(),
    b"[]",
])
def test_bad_configurations_are_usage_errors(tmp_path, fake, capsys, content):
    path = tmp_path / "bad.json"
    if content is not None:
        path.write_bytes(content)
    code = cli.main(["live-generate", "--config", str(path), "--session", "s", "--ledger-dir",
                     str(tmp_path / "ledger"), "--allow-paid-call"])
    assert code == cli.EXIT_USAGE and "error:" in capsys.readouterr().err
    assert not (tmp_path / "ledger" / LEDGER_FILE).exists()
    assert "anything" not in capsys.readouterr().err


def test_a_busy_ledger_is_a_usage_error(tmp_path, fake, capsys):
    with SpendLedger(tmp_path / "ledger").acquire():
        assert main(tmp_path) == cli.EXIT_USAGE
    assert "another live run is active" in capsys.readouterr().err and fake[0].calls == []


def test_an_unavailable_budget_is_a_usage_error(tmp_path, fake, capsys):
    for i in range(5):
        with SpendLedger(tmp_path / "ledger").acquire() as held:
            held.reserve(run_id=f"run-old-{i}", session_id="rehearsal-1", policy=L.PROPOSED_SPEND_POLICY)
    assert main(tmp_path) == cli.EXIT_USAGE
    assert "ceiling" in capsys.readouterr().err and not (tmp_path / "run").exists()


def test_an_interrupted_run_reports_the_open_reservation(tmp_path, monkeypatch, capsys):
    def interrupted(limits):
        def stop():
            raise KeyboardInterrupt
        return FakeProvider(on_generate=stop)
    monkeypatch.setattr(cli, "_live_provider", interrupted)
    assert main(tmp_path) == cli.EXIT_INTERRUPTED
    err = capsys.readouterr().err
    assert "no result written" in err and "reservation stays open" in err


def test_a_storage_failure_exits_unknown(tmp_path, fake, monkeypatch, capsys):
    def fail(self, result):
        raise LiveStorageError("scripted")
    monkeypatch.setattr(LiveRun, "write_result", fail)
    assert main(tmp_path) == cli.EXIT_UNKNOWN
    assert "could not be stored" in capsys.readouterr().err


def test_the_default_ledger_lives_under_the_home_directory(tmp_path, fake, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert cli.default_ledger_dir() == tmp_path / "home" / ".verilog-copilot" / "live"
    assert main(tmp_path, ledger=False) == cli.EXIT_UNKNOWN
    assert (tmp_path / "home" / ".verilog-copilot" / "live" / LEDGER_FILE).is_file()


def test_the_real_adapter_without_a_key_sends_nothing(tmp_path, capsys):
    """The production factory, with no key in the environment: the token count
    fails before any SDK or network use, and the run settles at zero."""
    assert main(tmp_path) == cli.EXIT_UNKNOWN
    out = capsys.readouterr().out
    assert "stop:      token_count_failed" in out and "calls:     0 inference" in out
    assert "ledger settled, estimate 0" in out


def test_a_ledger_failure_after_publication_exits_with_the_verdict_and_warns(tmp_path, fake, monkeypatch, capsys):
    from verilog_copilot.live_ledger import HeldLedger, LedgerError

    def fail_settle(self, *args, **kwargs):
        raise LedgerError("scripted")
    monkeypatch.setattr(HeldLedger, "settle", fail_settle)
    assert main(tmp_path) == cli.EXIT_UNKNOWN
    assert "stays open" in capsys.readouterr().err and (tmp_path / "run" / "result.json").is_file()


# --- review M3L2B-R1-I1/I2/N1 ----------------------------------------------------------------------

import os  # noqa: E402

from test_live_ledger import within  # noqa: E402
from test_live_service import _fail_ledger_replace  # noqa: E402


def _live(config, tmp_path):
    return cli.main(["live-generate", "--config", str(config), "--session", "s", "--ledger-dir",
                     str(tmp_path / "ledger"), "--allow-paid-call"])


def test_a_fifo_configuration_is_refused_at_once(tmp_path, fake, capsys):
    os.mkfifo(tmp_path / "live.json")
    with within():
        assert _live(tmp_path / "live.json", tmp_path) == cli.EXIT_USAGE
    assert "regular file" in capsys.readouterr().err and not (tmp_path / "ledger").exists()


def test_a_symlinked_configuration_is_refused(tmp_path, fake, capsys):
    target = write_config(tmp_path)
    os.symlink(target, tmp_path / "link.json")
    assert _live(tmp_path / "link.json", tmp_path) == cli.EXIT_USAGE
    assert "not a symlink" in capsys.readouterr().err and fake == []


def test_a_real_settlement_failure_keeps_the_verdict_exit_and_warns(tmp_path, fake, monkeypatch, capsys):
    _fail_ledger_replace(monkeypatch, on_call=2)
    assert main(tmp_path) == cli.EXIT_UNKNOWN
    captured = capsys.readouterr()
    assert "warning:" in captured.err and "internal error" not in captured.err
    assert "stop:      generated_not_verified" in captured.out and (tmp_path / "run" / "result.json").is_file()


def test_an_interruption_after_publication_reports_the_saved_result(tmp_path, fake, monkeypatch, capsys):
    from verilog_copilot.live_ledger import HeldLedger

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt
    monkeypatch.setattr(HeldLedger, "settle", interrupt)
    assert main(tmp_path) == cli.EXIT_INTERRUPTED
    err = capsys.readouterr().err
    assert (tmp_path / "run" / "result.json").is_file()
    assert "already completed" in err and "no result written" not in err


def test_an_interruption_before_any_file_reports_no_run_directory(tmp_path, fake, monkeypatch, capsys):
    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt  # while the run directory is being created
    monkeypatch.setattr(LiveRun, "create", interrupt)
    assert main(tmp_path) == cli.EXIT_INTERRUPTED
    assert "no run directory" in capsys.readouterr().err


def test_a_terminal_temporary_file_left_behind_is_a_printed_warning(tmp_path, fake, monkeypatch, capsys):
    from test_live_service import _fail_unlink
    _fail_unlink(monkeypatch, ".result.json.")
    assert main(tmp_path) == cli.EXIT_UNKNOWN
    err = capsys.readouterr().err
    assert "warning: result.json was published" in err and (tmp_path / "run" / "result.json").is_file()


# --- live-verify (live demo L4b): the verify_isolated path of the same service ----------------------------

from verilog_copilot.live_inspection import inspect_live_run  # noqa: E402
from verilog_copilot.live_service import HostVerifier  # noqa: E402
from verilog_copilot.tools import isolation as isolation_tools  # noqa: E402
from test_live_verify import (BUNDLE, CORRECT, PROFILE, SYNTAX, VERIFIER, WRONG, WRONG_AGAIN,  # noqa: E402
                              ScriptedProvider, launch)  # noqa: F401 (launch is a fixture)


def write_verify_config(tmp_path, **changes):
    data = {"task_id": "adder4", "mode": "verify_isolated", "output_dir": str(tmp_path / "run"),
            "execution_profile_id": PROFILE.profile_id, **changes}
    path = tmp_path / "verify.json"
    path.write_text(json.dumps(data))
    return path


@pytest.fixture
def host(monkeypatch):
    """Replaces the host measurement and the provider; records each use."""
    state = {"measured": 0, "verifier": VERIFIER, "note": None, "texts": [CORRECT], "providers": []}

    def measure(task_id):
        state["measured"] += 1
        return state["verifier"], state["note"]

    def factory(limits):
        state["providers"].append(ScriptedProvider(state["texts"]))
        return state["providers"][-1]
    monkeypatch.setattr(cli, "_host_verifier", measure)
    monkeypatch.setattr(cli, "_live_provider", factory)
    return state


def verify_main(tmp_path, *extra, allow=True, config=None):
    argv = ["live-verify", "--config", str(config or write_verify_config(tmp_path)), "--session", "rehearsal-1",
            "--ledger-dir", str(tmp_path / "ledger"), *extra]
    return cli.main(argv + (["--allow-paid-call"] if allow else []))


def test_live_verify_without_the_paid_call_flag_measures_and_reserves_nothing(tmp_path, host, capsys):
    assert verify_main(tmp_path, allow=False) == cli.EXIT_USAGE
    assert "--allow-paid-call" in capsys.readouterr().err
    assert host["measured"] == 0 and host["providers"] == [] and not (tmp_path / "ledger").exists()


def test_each_live_command_refuses_the_other_mode(tmp_path, host, fake, capsys):
    assert verify_main(tmp_path, config=write_config(tmp_path)) == cli.EXIT_USAGE  # a generate_only config
    assert "live-verify runs verify_isolated configurations" in capsys.readouterr().err
    assert host["measured"] == 0
    argv = ["live-generate", "--config", str(write_verify_config(tmp_path)), "--session", "s",
            "--ledger-dir", str(tmp_path / "ledger"), "--allow-paid-call"]
    assert cli.main(argv) == cli.EXIT_USAGE
    assert "live-generate runs generate_only configurations" in capsys.readouterr().err
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "run").exists()


@pytest.mark.parametrize("verifier, note", [
    (HostVerifier(None, None, BUNDLE), "no Docker CLI or daemon socket was found"),
    (HostVerifier(dataclasses.replace(PROFILE, image_digest="f" * 64), VERIFIER.runtime, BUNDLE), None),
])
def test_live_verify_on_an_unqualified_host_exits_usage_before_any_spend(tmp_path, host, launch, capsys, verifier,
                                                                         note):
    worker = launch()
    host.update(verifier=verifier, note=note)
    assert verify_main(tmp_path) == cli.EXIT_USAGE
    err = capsys.readouterr().err
    assert "gate is closed" in err and (note is None or note in err)
    assert host["providers"][0].calls == [] and worker.launches == []
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "run").exists()


@pytest.mark.parametrize("texts, kinds, code, stop", [
    ([SYNTAX, CORRECT], ("compile_error", "pass"), cli.EXIT_PASS, "passed"),
    ([SYNTAX, WRONG, WRONG_AGAIN], ("compile_error", "mismatch", "mismatch"), cli.EXIT_FAIL,
     "repair_budget_exhausted"),
    ([CORRECT], ("crash",), cli.EXIT_UNKNOWN, "non_repairable_outcome"),
])
def test_live_verify_exits_by_the_final_verdict_and_stores_an_inspectable_run(tmp_path, host, launch, capsys, texts,
                                                                              kinds, code, stop):
    launch(*kinds)
    host["texts"] = texts
    assert verify_main(tmp_path) == code
    out = capsys.readouterr().out
    assert f"stop:      {stop}" in out and f"attempt {len(texts) - 1}:" in out
    assert L.execution_profile_sha256(PROFILE) in out
    assert host["measured"] == 1 and len(host["providers"]) == 1
    inspection = inspect_live_run(tmp_path / "run")
    assert inspection.complete, inspection.problems


def test_an_interrupted_live_verify_reports_the_open_reservation(tmp_path, host, launch, capsys):
    def cancel():
        raise KeyboardInterrupt
    launch("pass", before=cancel)
    assert verify_main(tmp_path) == cli.EXIT_INTERRUPTED
    assert "reservation stays open" in capsys.readouterr().err
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        assert [e.status.value for e in held.entries()] == ["reserved"]


def test_the_host_measurement_reports_what_it_could_not_find(monkeypatch):
    monkeypatch.setattr(isolation_tools, "find_docker", lambda: None)
    verifier, note = cli._host_verifier("adder4")
    assert (verifier.profile, verifier.runtime, note) == (None, None, "no Docker CLI or daemon socket was found")

    def unavailable(runtime, work_dir, **kw):
        raise isolation_tools.IsolationError("image missing")
    monkeypatch.setattr(isolation_tools, "find_docker", lambda: VERIFIER.runtime)
    monkeypatch.setattr(isolation_tools, "proposed_profile", unavailable)
    verifier, note = cli._host_verifier("adder4")
    assert verifier.profile is None and verifier.runtime == VERIFIER.runtime and "image missing" in note
    assert verifier.bundle.task_id == "adder4"


# --- L7 slice C1c: live-generate --spec (custom_spec v1 §4.1, §4.2, §7, §9.3-§9.6) ----------------------

from verilog_copilot import custom_spec as CS  # noqa: E402
from verilog_copilot import models as m  # noqa: E402
from test_live_service import COUNTER, TWO_FENCES, VECTOR_SPEC, pre_send_error  # noqa: E402

SPEC_ERROR = "invalid custom specification"


def write_spec(tmp_path, data=None, name="spec.json"):
    """The canonical record bytes, as the webpage server will write them (§4.1)."""
    path = tmp_path / name
    path.write_bytes(VECTOR_SPEC.canonical_bytes() if data is None else data)
    return path


def write_custom_config(tmp_path, spec=VECTOR_SPEC, **limits):
    data = example_data()
    data.update(task_id=spec.task_id(), output_dir=str(tmp_path / "run"))
    data["limits"].update(limits)
    path = tmp_path / "custom.json"
    path.write_text(json.dumps(data))
    return path


def custom_main(tmp_path, *, spec_path=None, config=None, allow=True):
    argv = ["live-generate", "--config", str(config or write_custom_config(tmp_path)), "--session", "rehearsal-1",
            "--ledger-dir", str(tmp_path / "ledger"), "--spec", str(spec_path or write_spec(tmp_path))]
    return cli.main(argv + (["--allow-paid-call"] if allow else []))


@pytest.fixture
def scripted(monkeypatch):
    """The provider factory with chosen FakeProvider arguments; records each provider."""
    state = {"kw": {}, "made": []}

    def factory(limits):
        state["made"].append(FakeProvider(**state["kw"]))
        return state["made"][-1]
    monkeypatch.setattr(cli, "_live_provider", factory)
    return state


def nothing_reserved_or_written(tmp_path):
    return not (tmp_path / "ledger").exists() and not (tmp_path / "run").exists()


# §7: the stored record, the exit status and a complete inspection, row by row. No HDL tool runs
# (the autouse guard fails any start) and a custom run never exits 0.
@pytest.mark.parametrize("provider_kw, limits, verdict, category, stop, code", [
    ({"text": COUNTER}, {}, "unknown", "generation_only", "generated_not_verified", cli.EXIT_UNKNOWN),
    ({"text": TWO_FENCES}, {}, "fail", "extraction_error", "non_repairable_outcome", cli.EXIT_FAIL),
    ({"text": COUNTER}, {"max_candidate_bytes": 150}, "unknown", "candidate_too_large", "non_repairable_outcome",
     cli.EXIT_UNKNOWN),
    ({"text": CORRECT}, {}, "fail", "interface_mismatch", "non_repairable_outcome", cli.EXIT_FAIL),
    ({"text": COUNTER.replace("    always", '    initial $display("hi");\n    always')}, {}, "fail",
     "candidate_policy_violation", "non_repairable_outcome", cli.EXIT_FAIL),
    ({"response": pre_send_error}, {}, "unknown", "provider_error", "provider_failure", cli.EXIT_UNKNOWN),
    ({"counted": None}, {}, "unknown", "None", "token_count_failed", cli.EXIT_UNKNOWN),
    ({"counted": 20_000}, {}, "unknown", "None", "prompt_budget_exceeded", cli.EXIT_UNKNOWN),
], ids=["generated", "extraction", "too-large", "interface", "policy", "provider-error", "token-count-failed",
        "over-token-limit"])
def test_custom_outcomes_exit_as_the_contract_matrix(tmp_path, scripted, guard, capsys, provider_kw, limits, verdict,
                                                      category, stop, code):
    scripted["kw"] = provider_kw
    assert custom_main(tmp_path, config=write_custom_config(tmp_path, **limits)) == code != cli.EXIT_PASS
    out = capsys.readouterr().out
    assert f"task:      {VECTOR_SPEC.task_id()}" in out
    assert f"source:    custom specification {VECTOR_SPEC.spec_sha256()} (generation only" in out
    assert f"verdict:   {verdict}" in out and f"category:  {category}" in out and f"stop:      {stop}" in out
    inspection = inspect_live_run(tmp_path / "run")
    assert inspection.complete, inspection.problems
    assert inspection.result.task_id == VECTOR_SPEC.task_id() and inspection.result.final_verdict is not m.Verdict.PASS
    manifest = json.loads((tmp_path / "run" / "manifest.json").read_text())
    assert manifest["task_source"] == {"kind": "custom", "custom_spec_version": "1",
                                       "spec_sha256": VECTOR_SPEC.spec_sha256()}
    assert not {"iverilog", "vvp", "docker"} & set(guard)


def test_a_registry_run_prints_no_source_line(tmp_path, fake, capsys):
    assert main(tmp_path) == cli.EXIT_UNKNOWN
    out = capsys.readouterr().out
    assert "source:" not in out and "task:      adder4\nmode:      generate_only\n" in out


def test_a_custom_interruption_keeps_the_reservation_open(tmp_path, monkeypatch, capsys):
    def interrupted(limits):
        def stop():
            raise KeyboardInterrupt
        return FakeProvider(on_generate=stop)
    monkeypatch.setattr(cli, "_live_provider", interrupted)
    assert custom_main(tmp_path) == cli.EXIT_INTERRUPTED
    assert "reservation stays open" in capsys.readouterr().err
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        assert [e.status.value for e in held.entries()] == ["reserved"]


def test_a_custom_storage_failure_exits_unknown(tmp_path, scripted, monkeypatch, capsys):
    def fail(self, result):
        raise LiveStorageError("scripted")
    monkeypatch.setattr(LiveRun, "write_result", fail)
    assert custom_main(tmp_path) == cli.EXIT_UNKNOWN
    assert "could not be stored" in capsys.readouterr().err


def test_the_real_adapter_without_a_key_stores_a_custom_run_at_zero_spend(tmp_path, capsys):
    """Why C1c needs the interim demo guard: with no key the token count fails before
    any request, and a complete custom run is still stored."""
    assert custom_main(tmp_path) == cli.EXIT_UNKNOWN
    out = capsys.readouterr().out
    assert "stop:      token_count_failed" in out and "calls:     0 inference" in out
    assert "ledger settled, estimate 0" in out and inspect_live_run(tmp_path / "run").complete


def _record(**changes):
    record = VECTOR_SPEC.to_record()
    record.update(changes)
    return json.dumps(record).encode()


MARK = "zzMARKzz"  # a value placed in each refused file; it must never be printed
SECRET = "sk-ant-" + "A1b2C3d4E5f6G7h8"
BAD_SPEC_FILES = {  # name: (file bytes, the reason it must be refused for)
    "oversize": (b" " * (CS.MAX_SPEC_FILE_BYTES + 1), "regular file of at most 32768 bytes"),
    "exactly-over-with-a-valid-record": (VECTOR_SPEC.canonical_bytes().ljust(CS.MAX_SPEC_FILE_BYTES + 1, b" "),
                                         "regular file of at most 32768 bytes"),
    "empty": (b"", "not valid JSON"),
    "invalid-utf8": (b'{"description": "\xff' + MARK.encode() + b'"}', "not valid UTF-8"),
    "not-json": (b"{" + MARK.encode(), "not valid JSON"),
    "duplicate-key": (VECTOR_SPEC.canonical_bytes()[:-1] + b',"top_module":"' + MARK.encode() + b'"}',
                      "repeats a JSON key"),
    "unknown-key": (_record(**{MARK: 1}), "must be an object with exactly the keys"),
    "nan": (_record(clock=float("nan")), "NaN or Infinity"),
    "infinity": (_record(reset=float("inf")), "NaN or Infinity"),
    "huge-int": (_record().replace(b'"msb": 3', b'"msb": ' + b"9" * 30), "too many digits"),
    "wrong-type": (_record(top_module=[MARK]), "module name must be a string"),
    "bool-as-int": (_record().replace(b'"msb": 3', b'"msb": true'), "msb must be null or an integer"),
    # V1-C1 (declared change): version "2" now has its own validator, which refuses this six-key record by its
    # key set; it is still refused before anything is built, reserved or written.
    "wrong-version": (_record(custom_spec_version="2"), "must be an object with exactly the keys clock, "
                                                        "custom_spec_version, description, interface, label"),
    "unknown-version": (_record(custom_spec_version="3"), 'custom_spec_version must be "1"'),
    "int-version": (_record(custom_spec_version=1), 'custom_spec_version must be "1"'),
    "non-canonical-description": (_record(description=f"{MARK} counter\r\nline two"), "description is not canonical"),
    "trailing-space-description": (_record(description=f"{MARK} counter "), "description is not canonical"),
    "array": (b"[]", "must be an object with exactly the keys"),
    "credential": (_record(description=f"A counter. My key is {SECRET}."), "looks like it contains a credential"),
    "reserved-module": (_record(top_module="module"), "reserved Verilog-2005 word"),
}


@pytest.mark.parametrize("data, reason", BAD_SPEC_FILES.values(), ids=BAD_SPEC_FILES.keys())
def test_a_refused_spec_file_reserves_constructs_and_writes_nothing(tmp_path, fake, capsys, data, reason):
    assert custom_main(tmp_path, spec_path=write_spec(tmp_path, data)) == cli.EXIT_USAGE
    out, err = capsys.readouterr()
    assert SPEC_ERROR in err and reason in err and out == ""
    assert MARK not in err and SECRET not in err and "�" not in err
    assert fake == [] and nothing_reserved_or_written(tmp_path)  # refused before the provider is even built


def _symlink(tmp_path):
    os.symlink(write_spec(tmp_path, name="target.json"), tmp_path / "spec.json")
    return tmp_path / "spec.json"


def _fifo(tmp_path):
    os.mkfifo(tmp_path / "spec.json")
    return tmp_path / "spec.json"


def _directory(tmp_path):
    (tmp_path / "spec.json").mkdir()
    return tmp_path / "spec.json"


def _unreadable(tmp_path):
    path = write_spec(tmp_path)
    path.chmod(0)
    return path


@pytest.mark.parametrize("make_path, needle", [
    (_symlink, "not a symlink"), (_fifo, "regular file"), (_directory, "regular file"),
    (lambda tmp_path: Path("/dev/null"), "regular file"), (lambda tmp_path: tmp_path / "missing.json", "cannot read"),
    (_unreadable, "cannot read"),
])
def test_only_a_bounded_regular_spec_file_is_read(tmp_path, fake, capsys, make_path, needle):
    path = make_path(tmp_path)
    with within():  # a FIFO must be refused at once, never block
        assert custom_main(tmp_path, spec_path=path) == cli.EXIT_USAGE
    err = capsys.readouterr().err
    assert SPEC_ERROR in err and needle in err
    assert fake == [] and nothing_reserved_or_written(tmp_path)


def test_the_paid_call_refusal_still_comes_first(tmp_path, fake, capsys):
    with within():
        assert custom_main(tmp_path, spec_path=_fifo(tmp_path), allow=False) == cli.EXIT_USAGE
    err = capsys.readouterr().err
    assert "--allow-paid-call" in err and SPEC_ERROR not in err
    assert fake == [] and nothing_reserved_or_written(tmp_path)


@pytest.mark.parametrize("config", ["verify", "missing", "invalid"])
def test_the_spec_is_refused_before_the_configuration_is_used(tmp_path, fake, capsys, config):
    path = {"verify": lambda: write_verify_config(tmp_path, task_id=VECTOR_SPEC.task_id()),
            "missing": lambda: tmp_path / "absent.json",
            "invalid": lambda: write_spec(tmp_path, b"{", name="bad-config.json")}[config]()
    assert custom_main(tmp_path, spec_path=write_spec(tmp_path, b"[]"), config=path) == cli.EXIT_USAGE
    err = capsys.readouterr().err
    assert SPEC_ERROR in err and "configuration" not in err.replace("invalid custom specification", "")
    assert fake == [] and nothing_reserved_or_written(tmp_path)


def test_the_largest_legal_spec_is_accepted(tmp_path, scripted, capsys):
    def name(prefix, i):
        return (prefix + f"{i:02d}").ljust(64, "x")
    ports = [{"name": name("o", i), "direction": "output", "signed": False, "msb": 63, "lsb": 0} for i in range(30)]
    ports += [{"name": name(r, 0), "direction": "input", "signed": False, "msb": None, "lsb": None}
              for r in ("clk", "rst")]
    largest = CS.validate({"custom_spec_version": "1", "description": "\U0001F600" * 1000,
                           "top_module": name("top", 0), "ports": ports, "clock": name("clk", 0),
                           "reset": name("rst", 0)})
    assert len(largest.canonical_bytes()) <= CS.MAX_SPEC_FILE_BYTES
    assert CS.from_record_json(largest.canonical_bytes()) == largest  # the file adapter agrees
    code = custom_main(tmp_path, spec_path=write_spec(tmp_path, largest.canonical_bytes()),
                       config=write_custom_config(tmp_path, largest))
    assert code == cli.EXIT_FAIL  # the fake reply is adder4, so the interface check rejects it
    assert "category:  interface_mismatch" in capsys.readouterr().out
    assert [c.operation for c in scripted["made"][0].calls] == ["count_tokens", "generate"]  # it was sent
    assert inspect_live_run(tmp_path / "run").complete


OTHER_SPEC = CS.from_form({"description": "A 4-bit down counter.", "top_module": "counter4",
                           "ports": "input clk\ninput rst\ninput en\noutput [3:0] q", "clock": "clk", "reset": "rst"})


@pytest.mark.parametrize("case, needle", [
    ("custom-id-without-spec", "a custom task needs its specification"),
    ("registry-id-with-spec", "a specification is only for custom task ids"),
    ("different-derived-id", "the custom specification and the configuration name different tasks"),
])
def test_spec_and_configuration_must_pair(tmp_path, fake, capsys, case, needle):
    if case == "custom-id-without-spec":
        argv = ["live-generate", "--config", str(write_custom_config(tmp_path)), "--session", "s",
                "--ledger-dir", str(tmp_path / "ledger"), "--allow-paid-call"]
        assert cli.main(argv) == cli.EXIT_USAGE
    elif case == "registry-id-with-spec":
        assert custom_main(tmp_path, config=write_config(tmp_path)) == cli.EXIT_USAGE
    else:
        assert custom_main(tmp_path, config=write_custom_config(tmp_path, OTHER_SPEC)) == cli.EXIT_USAGE
    assert needle in capsys.readouterr().err
    assert len(fake) == 1 and fake[0].calls == [] and nothing_reserved_or_written(tmp_path)


def test_live_verify_refuses_a_custom_task_before_measuring(tmp_path, host, capsys):
    config = write_verify_config(tmp_path, task_id=VECTOR_SPEC.task_id())
    assert verify_main(tmp_path, config=config) == cli.EXIT_USAGE
    assert "a custom task runs only in generate_only mode" in capsys.readouterr().err
    assert host["measured"] == 0 and host["providers"] == [] and nothing_reserved_or_written(tmp_path)


def test_live_verify_has_no_spec_option(tmp_path, host, capsys):
    with pytest.raises(SystemExit) as exc:
        verify_main(tmp_path, "--spec", str(write_spec(tmp_path)))
    assert exc.value.code == cli.EXIT_USAGE and "--spec" in capsys.readouterr().err
    assert host["measured"] == 0 and host["providers"] == [] and nothing_reserved_or_written(tmp_path)


# --- demo v1 V1-B: the current US$20 policy for every new invocation (contract demo_v1 §10) ---------------

OLD_CAP_REFUSAL = ("spend.development_ceiling_microusd must be a positive integer no larger than the current "
                   "new-run bound (20000000 µUSD)")


def write_raw_example(tmp_path, name="old.json", **changes):
    """The unmodified L1 example (LD-D4's US$25 total), pointed at this test's run directory."""
    data = {**json.loads(EXAMPLE.read_text()), "output_dir": str(tmp_path / "run"), **changes}
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def seed_ledger(tmp_path):
    with SpendLedger(tmp_path / "ledger").acquire() as held:
        held.reserve(run_id="run-earlier", session_id="rehearsal-1", policy=L.CURRENT_SPEND_POLICY)
    return (tmp_path / "ledger" / LEDGER_FILE).read_bytes()


@pytest.mark.parametrize("seeded", [False, True], ids=["no-ledger", "existing-ledger"])
def test_an_old_us25_configuration_is_refused_before_any_spend(tmp_path, fake, capsys, seeded):
    before = seed_ledger(tmp_path) if seeded else None
    argv = ["live-generate", "--config", str(write_raw_example(tmp_path)), "--session", "rehearsal-1",
            "--ledger-dir", str(tmp_path / "ledger"), "--allow-paid-call"]
    assert cli.main(argv) == cli.EXIT_USAGE
    assert capsys.readouterr().err == f"error: invalid live configuration: {OLD_CAP_REFUSAL}\n"
    assert fake == [] and not (tmp_path / "run").exists()  # no provider was constructed, nothing written
    if seeded:
        assert (tmp_path / "ledger" / LEDGER_FILE).read_bytes() == before
    else:
        assert not (tmp_path / "ledger").exists()


def test_an_old_us25_custom_configuration_is_refused_before_any_spend(tmp_path, scripted, capsys):
    config = write_raw_example(tmp_path, task_id=VECTOR_SPEC.task_id())
    assert custom_main(tmp_path, config=config) == cli.EXIT_USAGE
    assert OLD_CAP_REFUSAL in capsys.readouterr().err
    assert scripted["made"] == [] and nothing_reserved_or_written(tmp_path)


def test_an_old_us25_verify_configuration_is_refused_before_measuring(tmp_path, host, capsys):
    config = write_verify_config(tmp_path, spend={"development_ceiling_microusd": 25_000_000})
    assert verify_main(tmp_path, config=config) == cli.EXIT_USAGE
    assert OLD_CAP_REFUSAL in capsys.readouterr().err
    assert host["measured"] == 0 and host["providers"] == [] and not (tmp_path / "ledger").exists()


def test_a_lower_development_cap_is_still_allowed(tmp_path, fake, capsys):
    config = write_raw_example(tmp_path, spend={"development_ceiling_microusd": 10_000_000})
    argv = ["live-generate", "--config", str(config), "--session", "rehearsal-1",
            "--ledger-dir", str(tmp_path / "ledger"), "--allow-paid-call"]
    assert cli.main(argv) == cli.EXIT_UNKNOWN
    assert json.loads((tmp_path / "run" / "result.json").read_text())["spend"][
        "development_ceiling_microusd"] == 10_000_000


# --- demo v1 V1-C2: version "2" spec files run (declared change; V1-C1 pinned their refusal) -------------

DEMO_V1 = Path(__file__).resolve().parents[2] / "docs/contracts/demo_v1"


@pytest.mark.parametrize("name, text", [("model_selected", "TRAFFIC"), ("declared", "COUNTER")])
def test_a_version_2_spec_file_runs_generate_only_and_inspects_complete(tmp_path, scripted, capsys, name, text):
    from test_custom_v2_runs import TRAFFIC
    data = (DEMO_V1 / f"custom_spec_v2.{name}.json").read_bytes()
    spec = CS.from_record_json(data)
    assert isinstance(spec, CS.CustomSpecV2)
    scripted["kw"] = {"text": TRAFFIC if text == "TRAFFIC" else COUNTER}
    code = custom_main(tmp_path, spec_path=write_spec(tmp_path, data), config=write_custom_config(tmp_path, spec))
    assert code == cli.EXIT_UNKNOWN  # generation only: a candidate was saved, nothing is verified
    out = capsys.readouterr().out
    assert f"source:    custom specification {spec.spec_sha256()}" in out and "generation_only" in out
    [provider] = scripted["made"]
    assert [c.operation for c in provider.calls] == ["count_tokens", "generate"]
    manifest = json.loads((tmp_path / "run" / "manifest.json").read_text())
    assert manifest["task_source"]["record"] == json.loads(data) and manifest["prompt"]["version"] == "rtl-custom-v2"
    assert inspect_live_run(tmp_path / "run").complete


def test_a_malformed_version_2_spec_file_is_still_refused_before_any_spend(tmp_path, scripted, capsys):
    record = {**json.loads((DEMO_V1 / "custom_spec_v2.model_selected.json").read_bytes()), "clock": "clk"}
    data = json.dumps(record).encode()
    code = custom_main(tmp_path, spec_path=write_spec(tmp_path, data))
    assert code == cli.EXIT_USAGE
    assert "clock needs declared ports" in capsys.readouterr().err
    assert scripted["made"] == [] and nothing_reserved_or_written(tmp_path)
