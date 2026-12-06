"""Demo v1 slice V1-D1: the result page of a version "2" custom run and History names
(contract ``docs/contracts/demo_v1/README.md`` §5.3, §8.5, §9).

Evidence types: FAKE PROVIDER (``test_live_service.FakeProvider``) through the real
service, writer and inspector; the real demo server on loopback with a FAKE CHILD
COMMAND recorder (``test_demo_app.FakePopen``), whose calls stay empty. The shared
``test_live_service`` guard refuses loopback too, so this file's own autouse guard
allows connections to 127.0.0.1 only, refuses any other address, name lookup and the
Anthropic adapter's child resolver, and blocks the Icarus entry points and any
``iverilog``/``vvp``/``docker`` process. The ``make`` fixture's API key is a test
sentinel that the fake provider never reads. No test makes a paid call, runs Icarus or
Docker, or starts a job. Mock rows are named from substituted views, because a real
mock run needs host Icarus.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import socket
import subprocess
import types
from pathlib import Path

import pytest

from test_demo_app import A, V, make  # noqa: F401  (the demo server fixture)
from test_live_service import COUNTER, TWO_FENCES, Blocked, FakeProvider, config
from test_live_service import run_custom, run as run_live
from verilog_copilot import custom_spec as CS
from verilog_copilot import live_models as L
from verilog_copilot import rtl
from verilog_copilot.live_service import run_live_demo

LOOPBACK = "127.0.0.1"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Loopback only (the demo server), no name lookup, no HDL tool and no Docker."""
    real_connect, real_lookup = socket.socket.connect, socket.getaddrinfo

    def connect(sock, address, *a):
        if not (isinstance(address, tuple) and address[0] == LOOPBACK):
            raise Blocked(f"connection to {address!r} attempted")
        return real_connect(sock, address, *a)

    def lookup(host, *a, **kw):
        if host != LOOPBACK:
            raise Blocked(f"name lookup of {host!r} attempted")
        return real_lookup(host, *a, **kw)

    def refuse(*a, **kw):
        raise Blocked("a provider child resolver or HDL tool path was used")
    from verilog_copilot.providers import anthropic as ADAPTER
    import verilog_copilot.tools.icarus as icarus
    import verilog_copilot.tools.simulation as simulation
    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setattr(ADAPTER, "resolve_in_child", refuse)
    monkeypatch.setattr(icarus, "find_tools", refuse)
    monkeypatch.setattr(simulation, "verify", refuse)
    real_popen = subprocess.Popen

    class WatchedPopen(real_popen):
        def __init__(self, argv, *args, **kwargs):
            name = Path(str(argv[0] if isinstance(argv, (list, tuple)) else argv)).name
            if name in ("iverilog", "vvp", "docker"):
                raise Blocked(f"{name} started")
            super().__init__(argv, *args, **kwargs)
    monkeypatch.setattr(subprocess, "Popen", WatchedPopen)


V2 = Path(__file__).resolve().parents[2] / "docs/contracts/demo_v1"
MS_SPEC = CS.from_record_json((V2 / "custom_spec_v2.model_selected.json").read_bytes())
DECL_SPEC = CS.from_record_json((V2 / "custom_spec_v2.declared.json").read_bytes())
TRAFFIC = """```verilog
module traffic_light_controller (
    input clk,
    input rst,
    output reg [1:0] ns_light,
    output reg [1:0] ew_light
);
    always @(posedge clk) begin
        if (rst) begin
            ns_light <= 2'd0;
            ew_light <= 2'd2;
        end
    end
endmodule
```
"""
NO_MODULE = "```verilog\nmodule something_else (input a, output b);\n    assign b = a;\nendmodule\n```\n"
VERDICT_BADGE = re.compile(r">\s*(PASS|FAIL|UNKNOWN|NO VERDICT)\s*<")
STAMP = "live-20261205-{:02d}{:02d}00-{:06x}"


def v2_spec(label: str, spec: CS.CustomSpecV2 = MS_SPEC, *, derive: bool = True) -> CS.CustomSpecV2:
    """``spec`` renamed; with ``derive`` the module name is derive-1's name for the new label."""
    record = {**spec.to_record(), "label": label}
    if derive:
        record.update(top_module=CS.derive_module_name(label, [p.name for p in spec.ports]),
                      top_module_origin="derived")
    return CS.validate_v2(record)


def write_run(runs: Path, name: str, spec, text: str, *, mtime: float | None = None):
    """A generate-only run written by the real service (fake provider) into a server-style folder name."""
    cfg = config(runs.parent / f"cfg-{name}", task_id=spec.task_id(), output_dir=runs / name)
    outcome = run_live_demo(cfg, session_id="rehearsal-1", provider=FakeProvider(text=text),
                            ledger_dir=runs.parent / "ledger", custom_spec=spec)
    if mtime is not None:
        os.utime(runs / name, (mtime, mtime))
    return outcome


def row_of(page: str, name: str) -> str:
    match = re.search(rf'<li><a href="/runs/{re.escape(name)}">(.*?)</li>', page, re.S)
    assert match, name
    return match.group(1)


def heading(page: str) -> str:
    return re.search(r'<h2 id="run-view-h">(.*?)</h2>', page, re.S).group(1)


def title(page: str) -> str:
    return re.search(r"<title>(.*?)</title>", page, re.S).group(1)


# --- §8.5: the v2 result page ---------------------------------------------------------------------------


def test_a_model_selected_run_is_named_by_its_label_with_the_models_ports(make):
    demo = make()
    name = STAMP.format(10, 30, 0xABCDEF)
    outcome = write_run(demo.runs, name, MS_SPEC, TRAFFIC)
    status, _, page = demo.get(f"/runs/{name}")
    assert status == 200 and heading(page) == "Traffic light controller"
    assert title(page) == "Traffic light controller · Verilog Copilot demo"
    assert '<span aria-current="page">Traffic light controller</span>' in page
    assert "GENERATED — NOT VERIFIED" in page and not VERDICT_BADGE.search(page)
    assert V.MODEL_SELECTED_NOTE in page and V.DECLARED_MATCH not in page
    table = re.search(r'<caption class="skip">Ports chosen by the model</caption>(.*?)</table>', page, re.S).group(1)
    assert re.findall(r"<code>(\w+)</code>", table) == ["clk", "rst", "ns_light", "ew_light"]
    assert "<td>[1:0]</td><td>2 bits</td>" in table
    assert "(derived from the name)" in page and "No ports were declared" in page
    # §8.5 folded details: run id, task id, spec hash, module identifier and origin, prompt version
    details = page[page.index("<summary>Run details</summary>"):]
    for fact in (name, outcome.result.task_id, MS_SPEC.spec_sha256(), "traffic_light_controller (derived)",
                 "rtl-custom-v2", "model-selected (read by observe-1)", "custom spec version 2"):
        assert fact in details, fact
    assert "Exit status" not in details  # no command of this server produced it
    assert f'href="/download/{name}/candidate-0"' in page and "data-copy" in page
    assert '<a href="/?mode=recorded">Back to History</a>' in page and '<a href="/">Back to Describe</a>' in page
    assert demo.popen.calls == []


def test_a_declared_v2_run_says_it_matches_the_declared_ports(make):
    demo = make()
    name = STAMP.format(11, 0, 1)
    write_run(demo.runs, name, DECL_SPEC, COUNTER)
    _, _, page = demo.get(f"/runs/{name}")
    assert heading(page) == "4-bit up counter" and V.DECLARED_MATCH in page and V.MODEL_SELECTED_NOTE not in page
    assert "counter4 (declared)" in page and "(your module name)" in page and "rtl-custom-v2" in page
    assert '<caption class="skip">Declared ports</caption>' in page and "Ports chosen by the model" not in page


def test_observed_ports_come_from_the_pages_own_reading_never_the_stage_message(make, monkeypatch):
    demo = make()
    name = STAMP.format(11, 5, 2)
    write_run(demo.runs, name, MS_SPEC, TRAFFIC)
    diag = "model-selected interface (observe-1): 4 ports"
    # the view's own reference only: the inspector keeps the real reader, so the run still inspects complete
    monkeypatch.setattr(V, "rtl", types.SimpleNamespace(read_interface=lambda data, task: dataclasses.replace(
        rtl.read_interface(data, task), status=V.m.InterfaceStatus.UNSUPPORTED, observed_ports=None)))
    view = V.load_view(demo.runs, name)
    assert view.complete and view.custom.observed_ports is None and not view.custom.interface_ok
    _, _, page = demo.get(f"/runs/{name}")
    assert A.esc(V.PORTS_NOT_SHOWN) in page and "Ports chosen by the model</caption>" not in page
    assert diag not in page  # the stored stage message is never a fallback
    assert json.loads(demo.get(f"/download/{name}/summary")[2])["custom"]["observed_ports"] is None


def test_a_model_selected_interface_problem_has_wording_true_without_a_declaration(make):
    demo = make()
    name = STAMP.format(11, 10, 3)
    write_run(demo.runs, name, MS_SPEC, NO_MODULE)
    view = V.load_view(demo.runs, name)
    assert view.complete and view.category == "interface_mismatch" and view.custom.headline == V.CUSTOM_UNUSABLE
    assert view.custom.reason == V._MODEL_SELECTED_REASONS["interface_mismatch"]
    assert "declared" not in view.custom.reason and view.custom.observed_ports is None
    _, _, page = demo.get(f"/runs/{name}")
    assert A.esc(V.PORTS_NOT_SHOWN) in page and V.NO_CODE_KEPT not in page and "Generated module" not in page


def test_a_model_selected_run_that_kept_no_code_does_not_blame_the_code(make):
    """An extraction error stores no candidate: the page says no code was kept, not that the code was unreadable."""
    demo = make()
    name = STAMP.format(11, 12, 0xD)
    write_run(demo.runs, name, MS_SPEC, TWO_FENCES)
    view = V.load_view(demo.runs, name)
    assert view.complete and view.category == "extraction_error" and view.custom.ports_note == V.NO_CODE_KEPT
    _, _, page = demo.get(f"/runs/{name}")
    assert V.NO_CODE_KEPT in page and A.esc(V.PORTS_NOT_SHOWN) not in page


def test_the_derived_name_mismatch_does_not_call_the_name_declared(make):
    spec = v2_spec("Counter four", DECL_SPEC)
    assert spec.top_module_origin == "derived" and spec.top_module != "counter4"
    demo = make()
    name = STAMP.format(11, 15, 4)
    write_run(demo.runs, name, spec, COUNTER)  # declares counter4, not the derived counter_four
    view = V.load_view(demo.runs, name)
    assert view.category == "interface_mismatch"
    assert view.custom.reason == "the module does not match the derived module name or your declared ports"


def test_a_view_whose_manifest_record_no_longer_binds_claims_nothing(make, monkeypatch):
    demo = make()
    name = STAMP.format(11, 20, 5)
    write_run(demo.runs, name, MS_SPEC, TRAFFIC)
    monkeypatch.setattr(V, "manifest_custom_spec_v2", lambda run_dir: v2_spec("Another name"))
    view = V.load_view(demo.runs, name)  # a different record gives a different task id and task
    assert not view.complete and view.custom is None and view.problems == (V.CUSTOM_V2_UNBOUND,)
    monkeypatch.setattr(V, "manifest_custom_spec_v2", lambda run_dir: None)
    assert V.load_view(demo.runs, name).problems == (V.CUSTOM_V2_UNBOUND,)


def test_the_exit_status_is_shown_only_for_this_servers_latest_command(make):
    demo = make()
    name = STAMP.format(11, 25, 6)
    write_run(demo.runs, name, MS_SPEC, TRAFFIC)
    snap = {"state": "finished", "run": name, "exit_code": 3, "exit_meaning": "generated, not verified"}
    app = types.SimpleNamespace(jobs=types.SimpleNamespace(snapshot=lambda: snap))
    assert A.run_exit_fact(app, name) == "3 (generated, not verified; this server's latest command)"
    assert A.run_exit_fact(app, "other") is None
    for change in ({"exit_code": 2}, {"state": "running"}, {"exit_code": None}):
        snap = {**snap, **change}
        assert A.run_exit_fact(types.SimpleNamespace(jobs=types.SimpleNamespace(snapshot=lambda: snap)), name) is None
    assert A.run_exit_fact(types.SimpleNamespace(jobs=types.SimpleNamespace(snapshot=lambda: None)), name) is None


def test_the_v2_summary_adds_its_fields_and_a_v1_summary_keeps_its_keys(make, tmp_path):
    demo = make()
    name = STAMP.format(11, 30, 7)
    write_run(demo.runs, name, MS_SPEC, TRAFFIC)
    custom = json.loads(demo.get(f"/download/{name}/summary")[2])["custom"]
    assert custom["custom_spec_version"] == "2" and custom["label"] == MS_SPEC.label
    assert custom["interface"] == "model_selected" and custom["top_module_origin"] == "derived"
    assert custom["prompt_version"] == "rtl-custom-v2" and custom["interface_note"] == V.MODEL_SELECTED_NOTE
    assert [p["name"] for p in custom["observed_ports"]] == ["clk", "rst", "ns_light", "ew_light"]
    v1 = tmp_path / "v1"
    v1.mkdir()
    run_custom(v1, FakeProvider(text=COUNTER))
    v1_custom = V.summary(V.load_view(v1, "run"))["custom"]
    assert set(v1_custom) == {"task_source", "description", "top_module", "ports", "clock", "reset", "spec_sha256",
                              "headline", "reason", "note"}  # exactly the keys it had before V1-D1


def test_a_v1_custom_and_a_registry_run_keep_their_page_and_gain_the_links(make, tmp_path):
    demo = make()
    run_custom(demo.runs.parent, FakeProvider(text=COUNTER))  # writes runs/../run; move it into the runs root
    os.rename(demo.runs.parent / "run", demo.runs / "run")
    _, _, page = demo.get("/runs/run")
    assert heading(page) == "Stored run <code>run</code>" and title(page) == "Run run · Verilog Copilot demo"
    assert "Your description" in page and "Declared interface: module <code>counter4</code>" in page
    assert "Run id" not in page and "Prompt version" not in page
    assert '<a href="/?mode=recorded">Back to History</a>' in page and '<a href="/">Back to Describe</a>' in page
    registry = demo.runs.parent / "registry"
    registry.mkdir()
    run_live(registry, FakeProvider())  # the adder4 registry task, generate-only
    os.rename(registry / "run", demo.runs / "adder")
    _, _, page = demo.get("/runs/adder")
    assert heading(page) == "Stored run <code>adder</code>" and title(page) == "Run adder · Verilog Copilot demo"
    assert ">UNKNOWN<" in page and "Run id" not in page
    assert '<a href="/?mode=recorded">Back to History</a>' in page and '<a href="/">Back to Describe</a>' in page


def test_user_chosen_names_wrap_instead_of_widening_the_result_page(make):
    """Review V1-D1 R1 I1. Layout is measured in headless Chrome for the handoff (scratch only); this
    pins the two parts that measurement depends on: a valid 80-character unbroken label lands in the
    heading and breadcrumb, and the stylesheet lets those (and module identifiers) wrap anywhere."""
    demo = make()
    spec = v2_spec("A" * 80)
    name = STAMP.format(12, 5, 0xE)
    write_run(demo.runs, name, spec, TRAFFIC.replace("traffic_light_controller", spec.top_module))
    _, _, page = demo.get(f"/runs/{name}")
    assert heading(page) == "A" * 80 and f'<span aria-current="page">{"A" * 80}</span>' in page
    assert f"Generated module <code>{spec.top_module}</code>" in page
    css = (Path(__file__).resolve().parents[2] / "demo/static/app.css").read_text()
    rule = re.search(r"^([^{}\n]*#run-view-h[^{}\n]*)\{([^}]*)\}", css, re.M)
    assert rule and "overflow-wrap: anywhere" in rule.group(2)
    selectors = {sel.strip() for sel in rule.group(1).split(",")}
    assert {"#run-view-h", ".crumbs", ".spec .small code", ".latest-head h3"} <= selectors


# --- §9: History names ----------------------------------------------------------------------------------


def test_history_names_each_kind_of_run(make, monkeypatch):
    demo = make()
    complete = STAMP.format(9, 0, 0xA)
    incomplete = STAMP.format(9, 1, 0xB)
    unbound = STAMP.format(9, 2, 0xC)
    finished = write_run(demo.runs, complete, MS_SPEC, TRAFFIC, mtime=1_000_003).result.finished_at
    write_run(demo.runs, incomplete, DECL_SPEC, COUNTER, mtime=1_000_002)
    (demo.runs / incomplete / "result.json").unlink()  # incomplete, manifest record still binds
    write_run(demo.runs, unbound, MS_SPEC, TRAFFIC, mtime=1_000_001)
    manifest = demo.runs / unbound / "manifest.json"
    data = json.loads(manifest.read_text())
    data["task_source"]["record"]["label"] = "Tampered"
    manifest.write_text(json.dumps(data))
    os.utime(demo.runs / unbound, (1_000_001, 1_000_001))
    v1 = demo.runs.parent / "v1"
    v1.mkdir()
    run_custom(v1, FakeProvider(text=COUNTER))
    os.rename(v1 / "run", demo.runs / "custom-20261204-080000-00000d")
    os.utime(demo.runs / "custom-20261204-080000-00000d", (1_000_000, 1_000_000))
    _, _, page = demo.get("/?mode=recorded")
    assert '<span class="run-name">Traffic light controller</span>' in row_of(page, complete)
    row = row_of(page, complete)  # the inspected finished_at takes precedence over the folder stamp (09:00)
    assert V.history_time(finished, complete) in row and "Dec 5, 2026 09:00:00 UTC" not in row
    assert "GENERATED — NOT VERIFIED" in row
    row = row_of(page, incomplete)
    assert '<span class="run-name">4-bit up counter</span>' in row and "Incomplete run" in row
    assert ">NO VERDICT<" in row and "Dec 5, 2026 09:01:00 UTC" in row  # from the folder stamp: no result
    row = row_of(page, unbound)
    assert '<span class="run-name">Incomplete run</span>' in row and "Tampered" not in page
    assert "Traffic light" not in row and "Dec 5, 2026 09:02:00 UTC" in row
    row = row_of(page, "custom-20261204-080000-00000d")
    assert '<span class="run-name">Described circuit · counter4</span>' in row
    # run ids stay in the link target only
    assert f">{complete}<" not in page and f">{incomplete}<" not in page


def test_registry_and_mock_rows_use_the_fixed_display_map(make, monkeypatch):
    demo = make()
    for name in ("live-20261201-000000-aaaaaa", "mock-20261202-000000-bbbbbb", "live-20261203-000000-cccccc"):
        (demo.runs / name).mkdir()
    views = {
        "live-20261201-000000-aaaaaa": V.RunView("x", V.Source.LIVE, True, (), "adder4", "pass",
                                                 finished_at="2026-12-01T12:00:00-05:00"),
        "mock-20261202-000000-bbbbbb": V.RunView("x", V.Source.MOCK, True, (), "adder4", "fail"),
        "live-20261203-000000-cccccc": V.RunView("x", V.Source.LIVE, False, ("missing result.json",)),
    }
    monkeypatch.setattr(V, "load_view", lambda root, name: views[name])
    rows = {r.name: r for r in V.history_rows(demo.runs, 25)}
    assert rows["live-20261201-000000-aaaaaa"].title == "4-bit adder (verified example)"
    assert rows["live-20261201-000000-aaaaaa"].time == "Dec 1, 2026 17:00:00 UTC"  # finished_at, converted to UTC
    assert rows["mock-20261202-000000-bbbbbb"].title == "4-bit adder · offline mock"
    assert rows["mock-20261202-000000-bbbbbb"].time == "Dec 2, 2026 00:00:00 UTC"  # folder stamp
    assert rows["live-20261203-000000-cccccc"].title == "Incomplete run"


def test_repeated_labels_are_told_apart_by_time_and_outcome(make):
    demo = make()
    first, second = STAMP.format(8, 0, 1), STAMP.format(8, 30, 2)
    write_run(demo.runs, first, MS_SPEC, TRAFFIC, mtime=1_000_000)
    write_run(demo.runs, second, MS_SPEC, NO_MODULE, mtime=1_000_001)
    rows = [r for r in V.history_rows(demo.runs, 25)]
    assert [r.title for r in rows] == ["Traffic light controller"] * 2
    assert [r.name for r in rows] == [second, first]
    assert rows[0].view.custom.headline != rows[1].view.custom.headline
    _, _, page = demo.get("/?mode=recorded")
    assert row_of(page, first) != row_of(page, second)  # by outcome: these two finished within seconds


def test_repeated_labels_with_one_outcome_are_told_apart_by_time(make, monkeypatch):
    demo = make()
    first, second = STAMP.format(8, 0, 1), STAMP.format(8, 30, 2)
    write_run(demo.runs, first, MS_SPEC, TRAFFIC, mtime=1_000_000)
    real = V.load_view(demo.runs, first)
    views = {first: dataclasses.replace(real, finished_at="2026-12-01T08:00:00+00:00"),
             second: dataclasses.replace(real, name=second, finished_at="2026-12-02T08:30:00+00:00")}
    (demo.runs / second).mkdir()
    os.utime(demo.runs / second, (1_000_001, 1_000_001))
    monkeypatch.setattr(V, "load_view", lambda root, name: views[name])
    _, _, page = demo.get("/?mode=recorded")
    a, b = row_of(page, first), row_of(page, second)
    assert "Traffic light controller" in a and "Traffic light controller" in b
    assert "Dec 1, 2026 08:00:00 UTC" in a and "Dec 2, 2026 08:30:00 UTC" in b and a.replace("Dec 1", "Dec 2").replace(
        "08:00:00", "08:30:00") == b  # identical except for the time


def test_repeated_labels_with_one_outcome_in_one_minute_are_told_apart_by_seconds(make, monkeypatch):
    """Review V1-D1 R1 N1: the reviewer's case, two runs of one name and one outcome finishing at
    12:30:01 and 12:30:40. Seconds make the visible rows differ; ids stay in the link target."""
    demo = make()
    first, second = STAMP.format(12, 30, 1), STAMP.format(12, 30, 2)
    write_run(demo.runs, first, MS_SPEC, TRAFFIC, mtime=1_000_000)
    real = V.load_view(demo.runs, first)
    views = {first: dataclasses.replace(real, finished_at="2026-12-05T12:30:01+00:00"),
             second: dataclasses.replace(real, name=second, finished_at="2026-12-05T12:30:40+00:00")}
    (demo.runs / second).mkdir()
    os.utime(demo.runs / second, (1_000_001, 1_000_001))
    monkeypatch.setattr(V, "load_view", lambda root, name: views[name])
    _, _, page = demo.get("/?mode=recorded")
    a, b = row_of(page, first), row_of(page, second)
    assert a != b and "Dec 5, 2026 12:30:01 UTC" in a and "Dec 5, 2026 12:30:40 UTC" in b
    assert a.replace("12:30:01", "12:30:40") == b  # the seconds are the only visible difference
    assert first not in a and second not in b  # ids are not shown as text


def test_rows_beyond_the_window_read_nothing(make, monkeypatch):
    """The two oldest of 27 runs are real v2 runs whose manifests would name them (one complete, one
    incomplete): neither label may appear, and neither run directory is opened."""
    demo = make()
    names = [STAMP.format(i // 60, i % 60, i) for i in range(27)]
    write_run(demo.runs, names[0], v2_spec("Hidden old complete"), TRAFFIC)
    write_run(demo.runs, names[1], v2_spec("Hidden old incomplete"), TRAFFIC)
    (demo.runs / names[1] / "result.json").unlink()
    for i, name in enumerate(names):
        (demo.runs / name).mkdir(exist_ok=True)
        os.utime(demo.runs / name, (1_000_000 + i, 1_000_000 + i))
    viewed, manifests = [], []
    real_view, real_manifest = V.load_view, V.manifest_custom_spec_v2

    def counted_view(root, name):
        viewed.append(name)
        return real_view(root, name)

    def counted_manifest(run_dir):
        manifests.append(Path(run_dir).name)
        return real_manifest(run_dir)
    monkeypatch.setattr(V, "load_view", counted_view)
    monkeypatch.setattr(V, "manifest_custom_spec_v2", counted_manifest)
    _, _, page = demo.get("/?mode=recorded")
    assert len(viewed) == A.MAX_RECORDED_INSPECTED and set(viewed) == set(names[2:])
    assert not set(manifests) & set(names[:2])
    assert "Hidden old" not in page
    for name in names[:2]:
        row = row_of(page, name)
        assert '<span class="run-name">Saved run</span>' in row and "open to inspect" in row
    assert "Dec 5, 2026 00:00:00 UTC" in row_of(page, names[0])  # the folder stamp, read from the name only
    assert page.count('<span class="run-name">Saved run</span>') == 2
    assert real_manifest(demo.runs / names[1]).label == "Hidden old incomplete"  # control: it would name the row


def test_labels_are_escaped_everywhere_they_appear(make):
    demo = make()
    label = 'Mux <b> & "co"'
    spec = v2_spec(label)
    name = STAMP.format(12, 0, 9)
    write_run(demo.runs, name, spec, TRAFFIC)
    safe = "Mux &lt;b&gt; &amp; &quot;co&quot;"
    _, _, listed = demo.get("/?mode=recorded")
    assert f'<span class="run-name">{safe}</span>' in row_of(listed, name) and "<b>" not in listed
    _, _, page = demo.get(f"/runs/{name}")
    assert heading(page) == safe and title(page) == f"{safe} · Verilog Copilot demo" and "<b>" not in page
    assert json.loads(demo.get(f"/download/{name}/summary")[2])["custom"]["label"] == label


@pytest.mark.parametrize("finished_at, name, shown", [
    ("2026-12-05T10:30:59+00:00", "x", "Dec 5, 2026 10:30:59 UTC"),
    ("2026-12-05T05:30:00-05:00", "x", "Dec 5, 2026 10:30:00 UTC"),
    ("2026-12-05T10:30:00", "live-20261204-235959-abcdef", "Dec 4, 2026 23:59:59 UTC"),  # naive: not trusted
    ("<script>", "mock-20261204-000100-abcdef", "Dec 4, 2026 00:01:00 UTC"),
    ("2026-12-05T10:30:00+00:00" + " " * 60, "x", "time unknown"),  # over 64 characters
    (None, "live-20261304-000000-abcdef", "time unknown"),  # month 13
    (None, "live-20261204-000000-ABCDEF", "time unknown"),  # not the server's lower-case hex
    (None, "custom-20261204-000000-abcdef-x", "time unknown"),
    (None, "run", "time unknown"),
    (12, "x", "time unknown"),
    ("0001-01-01T00:00:00+01:00", "x", "time unknown"),  # outside the datetime range in UTC (OverflowError)
    ("9999-12-31T23:59:59-01:00", "x", "time unknown"),
])
def test_history_times_are_parsed_not_echoed(finished_at, name, shown):
    assert V.history_time(finished_at, name) == shown


@pytest.mark.parametrize("argv", [["docker", "version"], ["/usr/local/bin/iverilog", "-V"], ["vvp", "-V"]])
def test_this_modules_guard_refuses_docker_and_hdl_launches_before_they_start(argv):
    """Review V1-C2 R1 N1's acceptance: a stronger guard needs its own refusal test. The trap raises
    before ``Popen.__init__`` runs, so nothing is executed."""
    with pytest.raises(Blocked, match="started"):
        subprocess.Popen(argv)


def test_this_modules_guard_refuses_other_addresses_and_name_lookups():
    with socket.socket() as sock, pytest.raises(Blocked):
        sock.connect(("192.0.2.1", 443))  # TEST-NET-1: refused before any packet
    with pytest.raises(Blocked):
        socket.getaddrinfo("api.anthropic.com", 443)
