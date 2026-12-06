"""Demo v1 slice V1-D2: the three tabs, the Describe form, the verified example, the job
view and navigation (contract ``docs/contracts/demo_v1/README.md`` §7, §8.1–§8.5; review
M3-V1A-R1-N2).

Evidence types: the real demo server on loopback with a FAKE CHILD COMMAND
(``test_demo_app.FakePopen``: the argv the job manager would run is recorded, and a
small Python script stands in for the CLI). Stored runs are written in-process by the
real service with the FAKE PROVIDER. This module reuses ``test_demo_v1_display``'s
autouse guard (loopback only, no name lookup, no HDL tool or Docker process). The
``make`` fixture's API key is a test sentinel that no fake child or provider reads. No
test makes a paid call, runs Icarus or Docker, or touches the real ledger.

What these tests cannot show: what a real browser does with its own Back button, form
restoration or ``required``/``maxlength`` enforcement. Those are native observations for
V1-E; here the HTTP behaviour behind them is pinned.
"""

from __future__ import annotations

import json
import re
import secrets
import time
import urllib.parse
from pathlib import Path

import pytest

from test_demo_app import A, EXIT, REFUSED, SLEEP, FakePopen, cancel_fields, job_url, make  # noqa: F401
from test_demo_v1_display import MS_SPEC, TRAFFIC, offline, v2_spec, write_run  # noqa: F401
from test_custom_v2_runs import ASCII_ESCAPED_MAX_LABEL, BODY_BYTES, WORST_FORM_DESCRIPTION
from verilog_copilot import custom_spec as CS
from verilog_copilot import live_models as L

DESCRIPTION = "A traffic light controller for two roads, changing every 8 clock cycles."
UNTRACKED = A.esc(A.JOB_UNTRACKED)
SNAPSHOT_KEYS = {"job_id", "kind", "run", "state", "exit_code", "exit_meaning", "started_at", "elapsed_s",
                 "cancel_steps"}  # /api/status's job object before V1-D2 (§8.2: unchanged)


def tokens(page: str) -> dict:
    return {"token": re.search(r'name="token" value="([^"]+)"', page).group(1),
            "nonce": re.search(r'name="nonce" value="([^"]+)"', page).group(1)}


def describe(demo, **fields):
    """Name and Description only, as a browser sends them with Advanced untouched (all four empty)."""
    base = {**tokens(demo.get("/")[2]), "mode": "describe", "confirm": "yes", "label": "Traffic light",
            "description": DESCRIPTION, "top_module": "", "ports": "", "clock": "", "reset": ""}
    return {k: v for k, v in {**base, **fields}.items() if v is not None}


def spec_of(demo, index=-1) -> CS.CustomSpecV2:
    argv = demo.popen.calls[index][0]
    return CS.from_record_json(Path(argv[argv.index("--spec") + 1]).read_bytes())


def nothing_started(demo, tmp_path) -> bool:
    return demo.popen.calls == [] and demo.jobs.snapshot() is None and list(demo.runs.iterdir()) == [] \
        and not (tmp_path / "ledger").exists()


def ticked(html: str) -> bool:
    """Whether any control is pre-ticked (the attribute, not the word in the page's prose)."""
    return re.search(r"<input[^>]*\schecked", html) is not None


def current_tab(page: str) -> str:
    return re.search(r'<a href="/\?mode=([a-z]+)" aria-current=page>', page).group(1)


def example_open(page: str) -> bool:
    return '<details class="more example" id="verified-example" open>' in page


# --- §8.1: three tabs and the legacy URLs ---------------------------------------------------------------


def test_there_are_exactly_three_primary_tabs_and_describe_is_the_default(make):
    demo = make(live_session="demo-1")
    page = demo.get("/")[2]
    nav = re.search(r'<nav class="modes" aria-label="Demo mode">(.*?)</nav>', page, re.S).group(1)
    tabs = re.findall(r'<a href="/\?mode=([a-z]+)"[^>]*>.*?<span>([^<]+)</span></a>', nav, re.S)
    assert tabs == [("describe", "Describe"), ("mock", "Mock"), ("recorded", "History")]
    assert current_tab(page) == "describe" and "Live Claude</span>" not in nav
    assert "<title>Describe · Verilog Copilot demo</title>" in page


@pytest.mark.parametrize("query, tab, opened", [
    ("", "describe", False), ("?mode=describe", "describe", False), ("?mode=custom", "describe", False),
    ("?mode=live", "describe", True), ("?mode=mock", "mock", False), ("?mode=recorded", "recorded", False),
    ("?mode=history", "recorded", False), ("?mode=nonsense", "describe", False), ("?mode=", "describe", False),
    ("?mode=LIVE", "describe", False), ("?notice=busy", "describe", False),
])
def test_old_and_new_urls_resolve_and_start_nothing(make, tmp_path, query, tab, opened):
    demo = make(live_session="demo-1")
    status, _, page = demo.get(f"/{query}")
    assert status == 200 and current_tab(page) == tab
    assert example_open(page) == opened
    assert ('id="verified-example"' in page) == (tab == "describe")
    assert nothing_started(demo, tmp_path)


def test_no_get_route_starts_cancels_or_reserves_anything(make, tmp_path):
    demo = make(live_session="demo-1")
    for path in ("/", "/?mode=live", "/?mode=mock", "/?mode=recorded", "/?mode=history", "/jobs",
                 f"/jobs/{secrets.token_hex(8)}", "/jobs/x", "/cancel", "/api/status", "/runs/x"):
        assert demo.get(path)[0] in (200, 404), path
        assert demo.request("HEAD", path)[0] in (200, 404), path
    assert nothing_started(demo, tmp_path)


# --- §8.3: the Describe form ------------------------------------------------------------------------------


def test_the_describe_form_requires_only_name_and_description(make):
    demo = make(live_session="demo-1")
    page = demo.get("/")[2]
    form = page[page.index('<input type="hidden" name="mode" value="describe">'):]
    form = form[:form.index("</form>")]
    required = set(re.findall(r'<(?:input|textarea) id="cs-([a-z_]+)"[^>]*\srequired', form))
    assert required == {"label", "description"}  # an untouched Advanced section never blocks a submit
    assert re.search(r'<details class="more advanced" id="advanced">\s*<summary>Advanced options \(optional\)',
                     form)  # collapsed
    for name in ("top_module", "ports", "clock", "reset"):  # each Advanced field sits inside it
        assert form.index('id="advanced"') < form.index(f'id="cs-{name}"') < form.index("</details>"), name
    assert form.index('id="cs-label"') < form.index('id="cs-description"') < form.index('id="advanced"')
    assert not ticked(form) and "<form" not in form  # unticked consent; no form nested in it


def test_every_legal_name_fits_the_names_maxlength(make):
    """HTML counts UTF-16 units: a legal name (80 code points, 256 bytes) can need up to 138 of them."""
    widest = "\U0001F600" * 58 + "a" * 22
    assert (len(widest), len(widest.encode())) == (80, 254)
    assert len(widest.encode("utf-16-le")) // 2 == 138
    demo = make(live_session="demo-1")
    page = demo.get("/")[2]
    limit = int(re.search(r'<input id="cs-label" name="label" maxlength="(\d+)"', page).group(1))
    assert limit == 2 * CS.MAX_LABEL_CHARS >= 138
    assert demo.post("/jobs", describe(demo, label=widest))[0] == 303
    assert spec_of(demo).label == widest


def test_name_and_description_alone_start_one_model_selected_generate_only_job(make, tmp_path):
    demo = make(live_session="demo-1")
    status, headers, _ = demo.post("/jobs", describe(demo))
    assert status == 303 and headers["Location"] == job_url(demo) and re.fullmatch(r"/jobs/[0-9a-f]{16}",
                                                                                     headers["Location"])
    assert len(demo.popen.calls) == 1
    argv, kw = demo.popen.calls[0]
    assert argv[1:4] == ["-m", "verilog_copilot", "live-generate"] and "live-verify" not in argv
    spec = spec_of(demo)
    assert spec == CS.from_describe_form({"label": "Traffic light", "description": DESCRIPTION})
    assert (spec.model_selected, spec.top_module, spec.top_module_origin) == (True, "traffic_light", "derived")
    assert spec.ports == () and spec.clock is None and spec.reset is None  # no hidden adder defaults
    config = L.load_live_config(json.loads(Path(argv[argv.index("--config") + 1]).read_text()))
    assert config.mode is L.LiveMode.GENERATE_ONLY and config.task_id == spec.task_id()
    assert demo.jobs.job.kind == "custom" and demo.jobs.label(demo.jobs.job.job_id) == "Traffic light"


def test_absent_advanced_fields_count_as_empty(make):
    demo = make(live_session="demo-1")
    fields = describe(demo, top_module=None, ports=None, clock=None, reset=None)
    assert set(fields) == {"token", "nonce", "mode", "confirm", "label", "description"}
    assert demo.post("/jobs", fields)[0] == 303
    assert spec_of(demo) == CS.from_describe_form({"label": "Traffic light", "description": DESCRIPTION})


def test_declared_advanced_fields_reach_the_spec(make):
    demo = make(live_session="demo-1")
    ports = "input clk\ninput rst\noutput [1:0] ns\noutput [1:0] ew"
    assert demo.post("/jobs", describe(demo, top_module="tlc", ports=ports, clock="clk", reset="rst"))[0] == 303
    spec = spec_of(demo)
    assert (spec.interface, spec.top_module, spec.top_module_origin) == ("declared", "tlc", "declared")
    assert [p.name for p in spec.ports] == ["clk", "rst", "ns", "ew"] and (spec.clock, spec.reset) == ("clk", "rst")


@pytest.mark.parametrize("change, field, message", [
    ({"label": ""}, "label", "name is empty"),
    ({"label": "   "}, "label", "name is empty"),
    ({"label": "x" * 81}, "label", "name is longer than 80 characters"),
    ({"label": "\U0001F600" * 65}, "label", "name is longer than 256 UTF-8 bytes"),
    ({"description": ""}, "description", "description is empty"),
    ({"clock": "clk"}, "clock", "clock needs declared ports"),
    ({"reset": "rst"}, "reset", "reset needs declared ports"),
    ({"top_module": "module"}, "top_module", "reserved Verilog-2005 word"),
    ({"ports": "input a"}, "ports", "declare at least one output"),
    ({"ports": "input clk\noutput q", "clock": "missing"}, "clock", "clock must name a declared"),
    ({"confirm": None}, "confirm", "Tick this box to confirm the paid run."),
])
def test_a_describe_field_error_re_renders_the_form_and_starts_nothing(make, tmp_path, change, field, message):
    demo = make(live_session="demo-1")
    fields = describe(demo, **change)
    status, headers, page = demo.post("/jobs", fields)
    assert status == 422 and "Location" not in headers and "The form has problems" in page
    errors = re.search(rf'<ul class="field-error" id="cs-{field}-err">(.*?)</ul>', page, re.S)
    assert errors and message in re.sub(r"<[^>]+>", "", errors.group(1)), field
    advanced = field in ("top_module", "ports", "clock", "reset")
    assert ('<details class="more advanced" id="advanced" open>' in page) == advanced  # the error is visible
    assert not ticked(page) and current_tab(page) == "describe"  # consent is never ticked for the user
    assert tokens(page)["nonce"] != fields["nonce"]
    assert nothing_started(demo, tmp_path)


def test_a_used_advanced_section_stays_open_with_its_values_after_another_fields_error(make):
    demo = make(live_session="demo-1")
    status, _, page = demo.post("/jobs", describe(demo, description="", top_module="tlc"))
    assert status == 422 and '<details class="more advanced" id="advanced" open>' in page
    assert '<input id="cs-top_module" name="top_module"' in page and 'value="tlc"' in page
    assert 'value="Traffic light"' in page  # the name is shown again (display-safe, escaped)


@pytest.mark.parametrize("label, code", [
    ("my key sk-ant-" + "A1b2C3d4E5f6G7h8", "credential"),
    ("Traffic‮light", "control characters"),
    ("Traffic\x07light", "control characters"),
])
def test_an_unsafe_name_is_cleared_and_never_reflected(make, tmp_path, capfd, label, code):
    demo = make(live_session="demo-1")
    status, headers, page = demo.post("/jobs", describe(demo, label=label))
    assert status == 422 and code in page
    assert label not in page and A.esc(label) not in page and label not in json.dumps(headers)
    assert re.search(r'<input id="cs-label" name="label"[^>]* value=""', page)
    out, err = capfd.readouterr()
    assert label not in out + err
    assert nothing_started(demo, tmp_path)


# --- §7: the verified example is its own POST kind -------------------------------------------------------


@pytest.mark.parametrize("mode", ["example", "live"])
@pytest.mark.parametrize("field", CS.DESCRIBE_FORM_FIELDS)
def test_an_example_post_carrying_any_describe_field_is_refused(make, tmp_path, mode, field):
    demo = make(live_session="demo-1")
    fields = {**tokens(demo.get("/")[2]), "mode": mode, "confirm": "yes", field: "adder4"}
    status, headers, _ = demo.post("/jobs", fields)
    assert status == 303 and headers["Location"] == "/?notice=invalid"
    assert nothing_started(demo, tmp_path)


@pytest.mark.parametrize("mode", ["example", "live"])
def test_the_example_runs_the_unchanged_verified_command(make, mode):
    demo = make(live_session="demo-1")
    fields = {**tokens(demo.get("/?mode=live")[2]), "mode": mode, "confirm": "yes", "label": "", "ports": ""}
    status, headers, _ = demo.post("/jobs", fields)  # empty Describe fields are absent fields (§8.3)
    assert status == 303 and headers["Location"] == job_url(demo)
    argv, _ = demo.popen.calls[0]
    assert argv[1:4] == ["-m", "verilog_copilot", "live-verify"] and "--spec" not in argv
    config = L.load_live_config(json.loads(Path(argv[argv.index("--config") + 1]).read_text()))
    assert config.task_id == "adder4" and config.mode is L.LiveMode.VERIFY_ISOLATED
    assert demo.jobs.job.kind == "live" and demo.jobs.label(demo.jobs.job.job_id) is None


def test_an_unconfirmed_example_returns_to_the_open_example_with_a_notice(make, tmp_path):
    demo = make(live_session="demo-1")
    status, headers, _ = demo.post("/jobs", {**tokens(demo.get("/")[2]), "mode": "example"})
    assert status == 303 and headers["Location"] == "/?mode=live&notice=confirm#verified-example"
    _, _, page = demo.get(headers["Location"])
    assert example_open(page) and "The verified example needs the confirmation box ticked." in page
    assert nothing_started(demo, tmp_path)


def test_a_described_copy_of_adder4_stays_custom_and_generate_only(make):
    from verilog_copilot.benchmarks import local_tasks
    task = local_tasks.get_task_spec("adder4")
    ports = "\n".join(f"{p.direction.value} {'signed ' if p.signed else ''}[{p.msb}:{p.lsb}] {p.name}"
                      for p in task.ports)
    demo = make(live_session="demo-1")
    status, _, _ = demo.post("/jobs", describe(demo, label="adder4", description=task.description,
                                               top_module="adder4", ports=ports))
    assert status == 303
    argv, _ = demo.popen.calls[0]
    assert argv[3] == "live-generate" and "live-verify" not in argv
    spec = spec_of(demo)
    assert spec.task_id().startswith(CS.CUSTOM_TASK_PREFIX) and spec.task_id() != "adder4"
    assert demo.jobs.job.kind == "custom"


@pytest.mark.parametrize("mode", ["custom", "verify", ""])
def test_the_old_custom_form_and_unknown_modes_are_refused(make, tmp_path, mode):
    demo = make(live_session="demo-1")
    fields = describe(demo, mode=mode, label=None)  # e.g. exactly the old five-field custom form
    status, headers, _ = demo.post("/jobs", fields)
    assert status == 303 and headers["Location"] == "/?notice=invalid"
    assert nothing_started(demo, tmp_path)


# --- §8.2 and custom_spec v1 §8.2: body size, end to end ---------------------------------------------------


def largest_fields():
    ports = "output\ta" + "\t" * (CS.MAX_PORT_TEXT_BYTES - 8)
    return {"label": ASCII_ESCAPED_MAX_LABEL, "description": WORST_FORM_DESCRIPTION,
            "top_module": "top".ljust(64, "x"), "ports": ports, "clock": "", "reset": ""}


def test_the_largest_legal_describe_body_starts_one_job_through_the_server(make):
    """The V1-C2 pin (test_custom_v2_runs, re-pinned for mode=describe), now through the page itself."""
    demo = make(live_session="demo-1")
    found = tokens(demo.get("/")[2])
    assert (len(found["token"]), len(found["nonce"])) == (43, 22)  # what BODY_BYTES assumes
    body = urllib.parse.urlencode({**found, "mode": "describe", "confirm": "yes", **largest_fields()})
    assert len(body) == BODY_BYTES <= A.MAX_JOBS_BODY_BYTES
    status, headers, _ = demo.request("POST", "/jobs", body)
    assert status == 303 and headers["Location"] == job_url(demo) and len(demo.popen.calls) == 1
    assert spec_of(demo) == CS.from_describe_form(largest_fields())


@pytest.mark.parametrize("mode, pad, code", [("describe", A.MAX_JOBS_BODY_BYTES, 413), ("custom", 0, 413),
                                             ("example", 0, 413), ("mock", 0, 413)])
def test_only_a_describe_body_may_pass_4_kib_and_none_may_pass_32_kib(make, tmp_path, mode, pad, code):
    demo = make(live_session="demo-1")
    fields = {**tokens(demo.get("/")[2]), "mode": mode, "confirm": "yes", "description": "x" * 4500 + "y" * pad}
    body = urllib.parse.urlencode(fields)
    assert len(body) > (A.MAX_JOBS_BODY_BYTES if pad else A.MAX_BODY_BYTES)
    assert demo.request("POST", "/jobs", body)[0] == code
    assert nothing_started(demo, tmp_path)


# --- §8.4: the job view -----------------------------------------------------------------------------------


HOSTILE = 'Traffic <b>light</b> & "quotes"'


def test_a_running_job_view_shows_its_escaped_label_progress_cancel_and_the_way_back(make):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", describe(demo, label=HOSTILE))
    status, _, page = demo.get(job_url(demo))
    assert status == 200 and "<b>light</b>" not in page
    assert f'<h2 id="job-h">{A.esc(HOSTILE)}</h2>' in page and f"<title>Job: {A.esc(HOSTILE)} ·" in page
    assert f'data-active="true" data-job="{demo.jobs.job.job_id}"' in page and "Cancel job" in page
    assert A.JOB_KEEPS_RUNNING in page and '<a href="/">Back to Describe</a>' in page
    assert '<a href="/?mode=recorded">History</a>' in page and f'href="{job_url(demo)}">Refresh status</a>' in page
    status_json = json.loads(demo.get("/api/status")[2])
    assert set(status_json["job"]) == SNAPSHOT_KEYS and "Traffic" not in json.dumps(status_json)
    assert len(demo.popen.calls) == 1


def test_while_a_job_runs_describe_links_it_and_disables_every_start(make):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", describe(demo))
    page = demo.get("/?mode=live")[2]
    assert f'<a href="{job_url(demo)}">View progress</a>' in page and "<strong>A job is running</strong>" in page
    buttons = re.findall(r'<button type="submit"[^>]*>', page)
    assert len(buttons) == 2 and all(b.endswith(" disabled>") for b in buttons)  # Generate and the example
    assert 'data-active="true"' not in page  # Describe never polls or reloads (a draft is kept)
    status, headers, _ = demo.post("/jobs", describe(demo))
    assert headers["Location"] == "/?mode=describe&notice=busy" and len(demo.popen.calls) == 1


def test_an_ordinary_complete_ending_redirects_the_job_url_to_its_result(make):
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    demo.post("/jobs", describe(demo))
    demo.wait()
    run, spec = demo.jobs.job.run_name, spec_of(demo)
    write_run(demo.runs, run, spec, TRAFFIC.replace("traffic_light_controller", spec.top_module))
    for _ in range(2):  # a refresh of the job URL lands on the result too
        status, headers, _ = demo.get(job_url(demo))
        assert status == 303 and headers["Location"] == f"/runs/{run}"
    _, _, result = demo.get(f"/runs/{run}")
    assert '<h2 id="run-view-h">Traffic light</h2>' in result and "GENERATED — NOT VERIFIED" in result
    assert '<a href="/">Back to Describe</a>' in result and '<a href="/?mode=recorded">Back to History</a>' in result
    assert len(demo.popen.calls) == 1


@pytest.mark.parametrize("script, stored, needle, linked", [
    (REFUSED, False, "The command refused the run (exit status 2).", False),
    (EXIT.format(code=3), False, "The command ended without creating a run directory.", False),
    (EXIT.format(code=3), "incomplete", "stored evidence is incomplete or inconsistent", True),
    (EXIT.format(code=0), "complete", "The command did not end normally; read its message.", True),
], ids=["refused", "no-run", "incomplete", "impossible-exit"])
def test_a_finished_job_that_needs_attention_stays_on_its_view(make, script, stored, needle, linked):
    demo = make(FakePopen(script), live_session="demo-1")
    demo.post("/jobs", describe(demo))
    demo.wait()
    run, spec = demo.jobs.job.run_name, spec_of(demo)
    if stored:
        write_run(demo.runs, run, spec, TRAFFIC.replace("traffic_light_controller", spec.top_module))
        if stored == "incomplete":
            for result in (demo.runs / run).rglob("result.json"):
                result.unlink()
    status, _, page = demo.get(job_url(demo))
    assert status == 200 and needle in page and '<h2 id="job-h">Traffic light</h2>' in page
    assert ("check the ledger" in page.lower()) and '<a class="button-link" href="/">Back to Describe</a>' in page
    assert '<a class="button-link" href="/?mode=recorded">History</a>' in page
    assert (f'href="/runs/{run}">View result</a>' in page) == linked
    assert '<details class="more" open><summary>Its message</summary>' in page
    assert len(demo.popen.calls) == 1


@pytest.mark.parametrize("job_id", [
    "0123456789abcdef", "0123456789ABCDEF", "0123456789abcde", "0123456789abcdef0", "g123456789abcdef",
    "%2e%2e", "..", "x",
])
def test_an_untracked_or_malformed_job_id_is_a_read_only_404(make, tmp_path, job_id):
    demo = make(live_session="demo-1")
    status, _, page = demo.get(f"/jobs/{job_id}")
    assert status == 404 and UNTRACKED in page and '<header class="top">' in page
    assert '<a href="/">Back to Describe</a>' in page and '<a href="/?mode=recorded">History</a>' in page
    assert nothing_started(demo, tmp_path)


def test_a_replaced_job_id_is_untracked_and_its_successor_is_not_disturbed(make):
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    demo.post("/jobs", describe(demo))
    demo.wait()
    first = job_url(demo)
    demo.post("/jobs", describe(demo, label="Second"))
    demo.wait()
    second = job_url(demo)
    assert first != second
    status, _, page = demo.get(first)
    assert status == 404 and UNTRACKED in page
    assert demo.get(second)[0] == 200 and len(demo.popen.calls) == 2


def test_a_restarted_server_does_not_know_an_earlier_job(make, tmp_path):
    first = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    first.post("/jobs", describe(first))
    first.wait()
    url = job_url(first)
    first.close()
    (tmp_path / "runs").rename(tmp_path / "runs-old")
    (tmp_path / "work").rename(tmp_path / "work-old")
    second = make(live_session="demo-1")  # a new process: a new token, nonces and job manager
    status, _, page = second.get(url)
    assert status == 404 and UNTRACKED in page and second.popen.calls == []


# --- §8.5 and review M3-V1A-R1-N2: Back, refresh and resubmission ---------------------------------------


def test_resubmitting_an_accepted_describe_form_starts_nothing_more(make):
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    fields = describe(demo)
    assert demo.post("/jobs", fields)[0] == 303
    demo.wait()
    for _ in range(2):  # a refresh after the redirect, or a double click: the same body again
        status, headers, _ = demo.post("/jobs", fields)
        assert status == 303 and headers["Location"] == "/?notice=duplicate"
    assert len(demo.popen.calls) == 1


def test_resubmitting_a_rejected_describe_form_starts_nothing(make, tmp_path):
    """A browser refresh of the 422 page sends the same body, with its already consumed nonce."""
    demo = make(live_session="demo-1")
    fields = describe(demo, clock="clk")
    assert demo.post("/jobs", fields)[0] == 422
    status, headers, _ = demo.post("/jobs", {**fields, "clock": ""})  # even once the field is "fixed"
    assert status == 303 and headers["Location"] == "/?notice=duplicate"
    assert nothing_started(demo, tmp_path)


def test_resubmitting_a_cancel_cancels_nothing_more_and_starts_nothing(make):
    demo = make(FakePopen(SLEEP), live_session="demo-1")
    demo.post("/jobs", describe(demo))
    time.sleep(0.3)
    cancel = cancel_fields(demo)  # V1-D2 R2: the job view's form, which now names its job
    status, headers, _ = demo.post("/cancel", cancel)
    assert status == 303 and headers["Location"] == job_url(demo)
    steps = demo.wait()["cancel_steps"]
    status, headers, _ = demo.post("/cancel", cancel)
    assert status == 303 and headers["Location"] == "/?notice=duplicate"
    assert demo.jobs.snapshot()["cancel_steps"] == steps and len(demo.popen.calls) == 1


def test_back_to_describe_is_a_fresh_empty_unconfirmed_form(make):
    demo = make(FakePopen(EXIT.format(code=3)), live_session="demo-1")
    fields = describe(demo, label=HOSTILE, top_module="tlc")
    demo.post("/jobs", fields)
    demo.wait()
    run, spec = demo.jobs.job.run_name, spec_of(demo)
    write_run(demo.runs, run, spec, TRAFFIC.replace("traffic_light_controller", spec.top_module))
    for path in (job_url(demo), f"/runs/{run}", "/?mode=recorded", f"/runs/{run}", job_url(demo)):
        assert demo.get(path)[0] in (200, 303), path  # history traversal: reads only
    status, _, page = demo.get("/")
    assert status == 200 and tokens(page)["nonce"] != fields["nonce"] and not ticked(page)
    assert re.search(r'<input id="cs-label" name="label"[^>]* value=""', page)
    assert re.search(r'<textarea id="cs-description"[^>]*>\n</textarea>', page)
    assert A.esc(HOSTILE) not in page and 'value="tlc"' not in page  # nothing old is put back in the form
    assert '<details class="more advanced" id="advanced">' in page
    assert len(demo.popen.calls) == 1


# --- V1-E walkthrough: the browser must not re-tick a paid-consent box ------------------------------------------


def test_every_paid_consent_box_opts_out_of_browser_form_restoration(make):
    """V1-E (added, declared). In headless Chrome over CDP, Generate -> result -> browser Back re-fetched Describe
    with a fresh nonce, and Chrome's form-state restoration then ticked the consent box again: typing a name and
    pressing Generate started a second (fake) paid run. With autocomplete="off" the same steps left the box unticked
    and the browser's required check stopped the submit. The browser behaviour itself is native evidence only; this
    pins the server's part of it on every page that renders the boxes."""
    demo = make(live_session="demo-1")
    pages = [demo.get(path)[2] for path in ("/", "/?mode=live", "/?mode=live&notice=confirm")]
    status, _, rerender = demo.post("/jobs", describe(demo, clock="clk"))  # a 422 re-render
    assert status == 422
    for page in (*pages, rerender):
        boxes = re.findall(r'<input type="checkbox" name="confirm"[^>]*>', page)
        assert len(boxes) == 2 and all(' autocomplete="off"' in box for box in boxes), boxes
