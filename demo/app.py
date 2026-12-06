"""Local demo webpage for the Verilog copilot (live demo L5).

Run from the repository root::

    .venv/bin/python -m demo.app                           # offline mock + recorded runs
    .venv/bin/python -m demo.app --live-session demo-1     # also offers live runs (paid, opt-in)

A thin, standard-library HTTP server on 127.0.0.1 over the reviewed CLI and
readers (``demo.jobs``, ``demo.views``); there is no second repair engine here.

Request protections (this server has no framework, so they are its own):

* listens on loopback only; every request must name ``127.0.0.1:<port>`` or
  ``localhost:<port>`` as its Host (DNS-rebinding defence);
* GET never starts, cancels or reserves anything; refresh, navigation, polling,
  the job view and downloads are read-only. Only two POSTs change state (start,
  cancel);
* a POST must be same-origin (``Origin`` and ``Sec-Fetch-Site`` when sent; an
  ``Origin: null`` is refused), carry this server's random page token and a
  one-time form nonce, and be a small url-encoded body. Once those checks pass,
  the nonce is consumed before any field is validated or anything is started or
  cancelled, so the same body sent again (a refresh, a double click, a browser
  resubmitting) is refused as a duplicate and starts nothing. An accepted start
  or cancel is answered with a 303 redirect to the job view ``/jobs/<job_id>``
  (Post/Redirect/Get); a Describe field error is answered with the form itself
  (422, a fresh nonce, the box unticked), not a redirect (contract demo_v1 §8.2,
  §8.5, review M3-V1A-R1-N2). What a browser's own Back button shows is the
  browser's choice; resubmitting a form that was already submitted sends a used
  nonce;
* a cancel names its job: the job view's Cancel form carries the job's id, and
  the job manager cancels only if that id is still the tracked running job,
  checked under the lock that starts and replaces jobs. A form left over from an
  older job never cancels a newer one (review M3-V1D2-R1-I1); a missing or
  malformed id is a 400 and cancels nothing;
* there are three tabs, Describe, Mock and History (contract demo_v1 §8.1); old
  ``?mode=`` links still resolve and never start anything;
* a paid run additionally needs ``--live-session`` at startup, the key in the
  server's environment and an explicit confirmation box on the form. Describe
  (``mode=describe``, custom spec version "2") is always a generate-only run of
  a user-described circuit: its result is never PASS, FAIL or UNKNOWN but
  "Generated — not verified" or "No usable candidate", and the stored admission
  outcome appears only in the run details. Only the verified adder example
  (``mode=example``, which carries no description or interface field) runs the
  trusted checker (§7). Only ``/jobs`` accepts up to 32 KiB (and only a Describe
  form may use more than 4 KiB), at most 12 fields from a fixed allowlist,
  percent-decoded as strict UTF-8. Field errors re-render the form (422) with
  fixed messages and a fresh nonce; credential-like or control-character text
  is cleared, never shown again, logged or stored;
* every response carries a strict Content-Security-Policy (no inline script or
  style, no external origin), ``nosniff``, ``Referrer-Policy: same-origin``, frame
  denial and no-store; all stored and model text is HTML-escaped; the script writes
  ``textContent`` only. The referrer policy must not be ``no-referrer``: under it
  browsers send ``Origin: null`` with the page's own form posts, which the origin
  check (rightly) refuses. ``same-origin`` keeps the real origin on this server's
  own requests and sends nothing to any other site;
* stopping the server (Ctrl-C, SIGTERM or SIGHUP) first stops a running or
  cancelling job and waits for its command, within the cancel grace periods.
"""

from __future__ import annotations

import argparse
import hmac
import html
import json
import os
import re
import secrets
import signal
import stat
import sys
import tempfile
import threading
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from demo import jobs as J
from demo import views as V
from verilog_copilot import custom_spec as CS

REPO_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
HOST = "127.0.0.1"
MAX_BODY_BYTES = 4096
# custom_spec v1 §8.2: /jobs only, and only a Describe form may use more than MAX_BODY_BYTES.
MAX_JOBS_BODY_BYTES = 32 * 1024
MAX_JOBS_FIELDS = 12
# demo_v1 §8.3: the Describe names replace the old five custom field names (each of which is also a Describe name)
JOBS_FIELDS = frozenset({"token", "nonce", "mode", "sequence", "confirm", *CS.DESCRIBE_FORM_FIELDS})
JOB_ID = re.compile(r"[0-9a-f]{16}")  # JobManager's secrets.token_hex(8)
# A "%" not followed by two hex digits: parse_qs keeps it as literal text, so a malformed escape would reach the
# form as data. §8.3 makes it a transport error (review M3L7-C2A-R1-I1). Linear: one lookahead per "%".
MALFORMED_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")
MAX_NONCES = 256
MODES = ("describe", "mock", "recorded")  # demo_v1 §8.1: exactly three primary tabs, Describe the default
# Old and alternative ?mode= values (§8.1): (tab, open the verified-example section). Anything else is Describe.
MODE_ALIASES = {"custom": ("describe", False), "live": ("describe", True), "history": ("recorded", False)}
# Where a refused POST /jobs sends the browser back to, by the form's mode; fixed values, never the request's text.
POST_TABS = {"describe": "describe", "example": "live", "live": "live", "mock": "mock"}
NOTICES = {  # fixed texts only: no request text is ever reflected into a page
    "busy": ("error", "A job is already running. Wait for it to finish or cancel it first."),
    "duplicate": ("error", "That form was already submitted or has expired, so nothing new was started. "
                           "Reload the page to submit again."),
    "confirm": ("error", "The verified example needs the confirmation box ticked. Nothing was started."),
    "unavailable": ("error", "Paid runs are unavailable on this server. Nothing was started."),
    "invalid": ("error", "The submitted form was not valid. Nothing was started."),
    "nojob": ("error", "There is no running job to cancel."),
    "stale": ("error", "That job is no longer running, so nothing was cancelled. A newer job, if any, keeps "
                       "running."),
    "failed": ("error", "The job could not be started. Check the server's terminal."),
    "fields": ("error", "The form has problems, so nothing was started. Fix the marked fields and submit again."),
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
       "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
SECURITY_HEADERS = (
    ("Content-Security-Policy", CSP), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin"),
    ("X-Frame-Options", "DENY"), ("Cache-Control", "no-store"), ("Cross-Origin-Opener-Policy", "same-origin"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)
ICONS = {  # inline SVG paths (Lucide-style strokes); decorative only, every status also has a text label
    "pass": '<path d="M20 6 9 17l-5-5"/>',
    "fail": '<path d="M18 6 6 18M6 6l12 12"/>',
    "unknown": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14"/>'
               '<path d="M12 17.5v.01"/>',
    "live": '<circle cx="12" cy="12" r="3"/><path d="M6.3 6.3a8 8 0 0 0 0 11.4M17.7 6.3a8 8 0 0 1 0 11.4"/>',
    "neutral": '<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>',
    "mock": '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3"/><path d="M7.5 15h9"/>',
    "recorded": '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9"/>'
                '<path d="M10 13h4"/>',
    "chip": '<rect x="7" y="7" width="10" height="10" rx="1.5"/><path d="M9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4'
            'M17 9h4M17 15h4"/>',
    "generate": '<path d="m12 3 1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9z"/><path d="M19 15l.8 2.2L22 18'
                'l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
    "verify": '<path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "feedback": '<path d="M21 12a8 8 0 0 1-11.8 7L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M8.5 11h7M8.5 14h4"/>',
    "repair": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "play": '<path d="M7 4v16l13-8z"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="1.5"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.01"/>',
    "alert": '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17v.01"/>',
    "empty": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M8 15h3"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
}

esc = html.escape


def icon(name: str) -> str:
    return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS[name]}</svg>')


def badge(kind: str, label: str, extra: str = "") -> str:
    return f'<span class="badge {kind}{(" " + extra) if extra else ""}">{icon(kind)}{esc(label)}</span>'


def verdict_badge(verdict: str | None, *, big: bool = False) -> str:
    kind = {"pass": "pass", "fail": "fail", "unknown": "unknown"}.get(verdict or "", "neutral")
    label = {"pass": "PASS", "fail": "FAIL", "unknown": "UNKNOWN"}.get(verdict or "", "NO VERDICT")
    return badge(kind, label, "big" if big else "")


# Evidence labels: every result says where it came from (live API, offline fixtures or a stored run).
SOURCES = {"live": ("live", "Live Claude", "Real Claude Messages API output"),
           "mock": ("mock", "Offline mock", "Reviewed fixture responses stood in for the model")}
CUSTOM_SOURCE = ("live", "Custom · Live Claude")
# The source sentence follows what the stored run shows was sent (review M3L7-C2B-R1-N1): it never claims a reply
# when no generation request was made, or output when the provider returned none.
CUSTOM_SOURCE_SENT = {
    "not_sent": "No generation request was sent to the Claude Messages API for this described circuit",
    # neutral: a provider failure can happen before the adapter dispatches anything (review M3L7-C2B-R2-N1)
    "no_reply": "The generation attempt for this described circuit produced no usable reply",
    "reply": "Real Claude Messages API reply for a described circuit",
}
# custom_spec v1 §7 headlines: (tone, icon, badge label). Never PASS, FAIL or UNKNOWN.
CUSTOM_HEADLINES = {V.CUSTOM_GENERATED: ("generated", "generate", "GENERATED — NOT VERIFIED"),
                    V.CUSTOM_UNUSABLE: ("neutral", "alert", "NO USABLE CANDIDATE")}
NOT_CHECKED = "Not compiled, simulated or checked: there is no trusted checker for this design."
STORED_OUTCOME = "Stored outcome (admission check; nothing was simulated)"
REJECTED_OUTPUT = "Rejected output (not usable)"


def source_badge(view: V.RunView) -> str:
    src = CUSTOM_SOURCE if view.custom is not None else SOURCES.get(view.source or "")
    return badge(src[0], src[1]) if src else badge("neutral", "Not inspected")


def custom_badge(custom: V.CustomView, *, big: bool = False) -> str:
    tone, mark, label = CUSTOM_HEADLINES[custom.headline]
    return f'<span class="badge {tone}{" big" if big else ""}">{icon(mark)}{esc(label)}</span>'


# --- application state ------------------------------------------------------------------------------


class DemoApp:
    def __init__(self, runs_root: Path, jobs: J.JobManager, port: int, ledger_dir: Path) -> None:
        self.runs_root, self.jobs, self.port, self.ledger_dir = Path(runs_root), jobs, port, Path(ledger_dir)
        self.token = secrets.token_urlsafe(32)
        self._nonces: OrderedDict[str, None] = OrderedDict()
        self._nonce_lock = threading.Lock()
        self.static = {
            "/static/app.css": ((STATIC_DIR / "app.css").read_bytes(), "text/css; charset=utf-8"),
            "/static/app.js": ((STATIC_DIR / "app.js").read_bytes(), "text/javascript; charset=utf-8"),
        }

    @property
    def allowed_hosts(self) -> frozenset[str]:
        return frozenset({f"{HOST}:{self.port}", f"localhost:{self.port}"})

    def issue_nonce(self) -> str:
        nonce = secrets.token_urlsafe(16)
        with self._nonce_lock:
            self._nonces[nonce] = None
            while len(self._nonces) > MAX_NONCES:
                self._nonces.popitem(last=False)
        return nonce

    def consume_nonce(self, nonce: str) -> bool:
        with self._nonce_lock:
            if nonce not in self._nonces:
                return False
            del self._nonces[nonce]
            return True

    # --- ledger (full page renders only, never while a job runs, never created here) ----------------

    def budget_state(self) -> tuple[list[tuple[str, str]], str | None]:
        """The budget figures, and why another paid run cannot fit (None when it can, or when the ledger was
        not read). Display only: the current US$20 policy (LD-D7, contract demo_v1 §10); the ledger is never
        changed here, and the reservation itself still refuses a run that does not fit."""
        from verilog_copilot import live_models as L
        from verilog_copilot.live_ledger import LedgerBusy, LedgerError, SpendLedger
        policy = L.CURRENT_SPEND_POLICY
        total, per_session = policy.development_ceiling_microusd, policy.session_ceiling_microusd
        reservation = policy.trajectory_reservation_microusd
        facts = [("Local project budget", f"{V._usd(total)} in total, {V._usd(per_session)} per session "
                                          "(an estimate kept on this machine, not an Anthropic account balance)"),
                 ("Reserved per run", V._usd(reservation))]
        session = self.jobs.live_session
        if not session:
            return facts, None
        try:
            if not stat.S_ISDIR(os.lstat(self.ledger_dir).st_mode):
                return facts + [("Committed", "the ledger is not a plain directory")], None
        except FileNotFoundError:
            return facts + [("Committed", "no spend recorded yet")], None
        except OSError:
            return facts + [("Committed", "the ledger could not be read")], None
        if self.jobs.busy():
            return facts + [("Committed", "shown when no job is running")], None
        try:
            with SpendLedger(self.ledger_dir).acquire() as held:
                totals = held.totals(session)
        except LedgerBusy:
            return facts + [("Committed", "the ledger is in use by another live run")], None
        except LedgerError:
            return facts + [("Committed", "the ledger could not be read")], None
        used_total, used_session = totals.development_committed_microusd, totals.session_committed_microusd
        facts += [
            ("Committed", f"{V._usd(used_session)} this session ({session}), {V._usd(used_total)} in total"),
            ("Remaining", f"{V._usd(max(0, per_session - used_session))} this session, "
                          f"{V._usd(max(0, total - used_total))} in total"),
            ("Open reservations", f"{totals.open_entries}" + (" (held until reconciled, e.g. after an interrupt)"
                                                             if totals.open_entries else "")),
        ]
        blocked = None
        if used_total > total:
            blocked = (f"{V._usd(used_total)} is already committed, more than the {V._usd(total)} local project "
                       "budget")
        elif used_total + reservation > total:
            blocked = (f"another {V._usd(reservation)} reservation cannot fit in the {V._usd(total)} local project "
                       f"budget ({V._usd(used_total)} committed)")
        elif used_session + reservation > per_session:
            blocked = (f"another {V._usd(reservation)} reservation cannot fit in this session's "
                       f"{V._usd(per_session)} ceiling ({V._usd(used_session)} committed in {session})")
        return facts, blocked


# --- rendering ------------------------------------------------------------------------------------------
# Server-rendered HTML only. Every stored, model or command text goes through esc(); the script adds no markup
# from data (textContent only). Design (UI redesign R2): a restrained, light, task-first page (dark when the
# system asks). The mode switch and the one primary action come first; explanations, settings, budget detail,
# attempts and logs sit in collapsed <details>. DOM order is visual order (no CSS reordering), and each status
# carries a text label and an icon shape, never color alone.

MODE_TABS = {"describe": ("generate", "Describe"), "mock": ("mock", "Mock"), "recorded": ("recorded", "History")}
JOB_KINDS = {"live": ("live", "Live Claude"), "custom": ("live", "Custom · Live Claude"),
             "mock": ("mock", "Offline mock")}
FEATURED_SEQUENCES = ("syntax-error-then-correct", "wrong-behavior-then-correct", "pass-first",
                      "repeat-wrong-behavior")
MAX_RECORDED_INSPECTED = 25  # the newest runs get an inspected verdict in the list; older ones are links only


def page(app: DemoApp, title: str, body: str) -> bytes:
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{esc(title)} · Verilog Copilot demo</title>
<link rel="stylesheet" href="/static/app.css">
<script src="/static/app.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap top-row">
<a class="brand" href="/"><span class="logo">{icon("chip")}</span>Verilog Copilot</a>
<span class="host">Local demo · {esc(HOST)}:{app.port}</span>
</div></header>
<main id="main" class="wrap">
{body}
</main>
<footer class="wrap"><p>Rutgers ECE Capstone, Group 62. Generated RTL is always labelled model_generated. A complete
inspection means the stored evidence is consistent; it grants no new pass and permits no execution. FPGA acceptance
is separate and not shown here.</p></footer>
</body>
</html>"""
    return doc.encode("utf-8")


def notice_html(code: str | None) -> str:
    if code not in NOTICES:
        return ""
    kind, text = NOTICES[code]
    role = "alert" if kind == "error" else "status"
    return f'<div class="notice {kind}" role="{role}">{icon("alert" if kind == "error" else "info")}<p>{esc(text)}</p></div>'


def workflow_html() -> str:
    """How a run works, and how to read a verdict. Static text: it never says a repair happened."""
    steps = (("generate", "Generate", "The model (or, offline, a reviewed fixture) writes a Verilog module from the "
                                      "public task description and ports."),
             ("verify", "Verify", "The candidate is compiled and simulated against the trusted 256-vector checker. "
                                  "Live candidates run only inside the isolated Docker worker."),
             ("feedback", "Feedback", "Only if verification fails with a repairable error: compiler or simulation "
                                      "results become sanitized feedback. The checker source is never sent."),
             ("repair", "Repair", "Up to 2 repair attempts, each verified again. A candidate that passes first time "
                                  "is never repaired; each run shows its own attempts."))
    items = "".join(f'<li class="flow-step"><span class="flow-icon">{icon(k)}</span><div><h3>{i + 1}. {esc(t)}</h3>'
                    f'<p>{esc(d)}</p></div></li>' for i, (k, t, d) in enumerate(steps))
    legend = (("pass", "pass", "PASS:", "the trusted checker confirmed every vector."),
              ("fail", "fail", "FAIL:", "a definite failure; the final candidate did not verify."),
              ("unknown", "unknown", "UNKNOWN:", "no definite pass or failure was established (for example a "
                                                 "provider error or a timeout)."),
              ("neutral", "neutral", "NO VERDICT:", "nothing is claimed. For a run: its stored evidence is "
                                                    "incomplete or inconsistent. For one attempt: it reached no "
                                                    "verification result."),
              ("generated", "generate", "GENERATED — NOT VERIFIED:", "a described circuit only. A module was "
                                                                     "generated and saved; nothing compiled, "
                                                                     "simulated or checked it."),
              ("neutral", "alert", "NO USABLE CANDIDATE:", "a described circuit only. The reply could not be used, "
                                                           "or no request was sent. This is not a hardware "
                                                           "failure."))
    keys = "".join(f'<li><span class="legend-mark {k}">{icon(i)}</span><span><strong>{esc(t)}</strong> {esc(d)}'
                   f'</span></li>' for k, i, t, d in legend)
    return f"""<details class="help-box"><summary>How a run works and how to read a result</summary>
<section class="flow" aria-labelledby="flow-h">
<h2 id="flow-h">How a run works</h2>
<ol class="flow-steps">{items}</ol>
<h2>How to read a result</h2>
<ul class="legend" aria-label="How to read a verdict">{keys}</ul>
</section></details>"""


def task_head() -> str:
    """The fixed example task, stated plainly: only it is verified (a described circuit is generation only)."""
    return f"""<div class="card-head"><p class="eyebrow">Fixed example task · <code>{esc(J.TASK_ID)}</code></p>
<h2 id="run-h">4-bit adder</h2></div>"""


def task_html() -> str:
    from verilog_copilot.benchmarks import local_tasks
    task = local_tasks.get_task_spec(J.TASK_ID)
    rows = "".join(f"<tr><td>{esc(p.direction.value)}</td><td><code>{esc(p.name)}</code></td>"
                   f"<td>[{p.msb}:{p.lsb}]</td><td>{p.msb - p.lsb + 1} bits</td></tr>" for p in task.ports)
    constraints = "".join(f"<li>{esc(c)}</li>" for c in task.constraints)
    return f"""<details class="more"><summary>Task description, ports and constraints</summary>
<p class="small">{esc(task.description)} Module <code>{esc(task.top_module)}</code>.</p>
<div class="table-wrap"><table class="ports"><caption class="skip">Ports</caption><thead><tr><th scope="col">Direction</th>
<th scope="col">Name</th><th scope="col">Range</th><th scope="col">Width</th></tr></thead><tbody>{rows}</tbody></table></div>
<ul class="tags" aria-label="Constraints">{constraints}</ul>
<p class="help">Verified only by the unchanged trusted 256-vector adder4 checker. Only this one fixed task is
verified; a circuit you describe on the Describe tab is generated only, never verified.</p></details>"""


def hidden(app: DemoApp) -> str:
    return (f'<input type="hidden" name="token" value="{esc(app.token)}">'
            f'<input type="hidden" name="nonce" value="{esc(app.issue_nonce())}">')


def facts_dl(facts, cls: str = "facts") -> str:
    return f'<dl class="{cls}">' + "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in facts) + "</dl>"


def modes_nav(mode: str) -> str:
    links = "".join(f'<a href="/?mode={m}"{" aria-current=page" if m == mode else ""}>'
                    f'{icon(MODE_TABS[m][0])}<span>{esc(MODE_TABS[m][1])}</span></a>' for m in MODES)
    return f'<nav class="modes" aria-label="Demo mode">{links}</nav>'


def resolve_mode(raw: str | None) -> tuple[str, bool]:
    """demo_v1 §8.1: the tab a ``?mode=`` value shows, and whether the verified-example section opens. Unknown
    and missing values show Describe; nothing here starts anything."""
    if raw in MODES:
        return raw, False
    return MODE_ALIASES.get(raw or "", ("describe", False))


def mode_panel(app: DemoApp, mode: str, describe_form: tuple[dict, dict] | None = None,
               example_open: bool = False) -> str:
    busy = app.jobs.busy()
    disabled = " disabled" if busy else ""
    busy_note = ('<p class="help busy-note">A job is running; starting another is disabled until it ends.</p>'
                 if busy else "")
    if mode == "describe":
        body = describe_panel(app, describe_form, example_open, disabled, busy_note)
    elif mode == "mock":
        from verilog_copilot.benchmarks import repair_sequences
        ids = repair_sequences.sequence_ids()
        featured = [s for s in FEATURED_SEQUENCES if s in ids]
        others = [s for s in ids if s not in featured]

        def option(seq: str) -> str:
            spec = repair_sequences.get_sequence(seq)
            summary = f": {spec.summary}" if spec is not None else ""
            selected = " selected" if seq == "syntax-error-then-correct" else ""
            return f'<option value="{esc(seq)}"{selected}>{esc(seq + summary)}</option>'

        evidence = (f'<p class="evidence mock">{icon("mock")}<span><strong>Offline evidence.</strong> Reviewed fixture '
                    'responses stand in for the model. No API call, no spend.</span></p>')
        body = f"""{task_head()}{evidence}<form class="run" method="post" action="/jobs">{hidden(app)}
<input type="hidden" name="mode" value="mock">
<label class="field" for="sequence">Fixture sequence</label>
<select id="sequence" name="sequence"{disabled}>
<optgroup label="Featured">{"".join(option(s) for s in featured)}</optgroup>
<optgroup label="More reviewed sequences">{"".join(option(s) for s in others)}</optgroup>
</select>
<div class="actions"><button type="submit"{disabled}>{icon("play")}Start offline mock run</button></div>{busy_note}
</form>{task_html()}"""
    else:
        body = recorded_html(app)
    return f'<section class="card" aria-labelledby="run-h">{body}</section>'


# --- Describe (contract demo_v1 §8.3, custom spec version "2") -------------------------------------------

# (name, label, control, help); every help text is fixed, and the server's checks decide. Only Name and
# Description are required; the four Advanced fields may stay empty (§8.3).
DESCRIBE_FIELDS = (
    ("label", "Name", "input",
     "A name for this design, shown in History and on its result: 1 to 80 characters, any language. It is stored "
     "with the run; unless you set a module name under Advanced, the module name is derived from it."),
    ("description", "Description", "textarea",
     "What the module should do, in plain words: 1 to 2,000 characters and at most 4,000 bytes, counted by the "
     "server after line endings are normalized (the browser's own count is only a hint). Mention widths, timing "
     "and reset behaviour if they matter. Do not include secrets."),
)
ADVANCED_FIELDS = (
    ("top_module", "Module name", "input",
     "Leave empty to derive one from the name. Otherwise a Verilog identifier, for example counter4: letters, digits "
     "and _, up to 64 characters, not a reserved word."),
    ("ports", "Ports", "textarea",
     "Leave empty to let the model choose the ports. Otherwise one port per line: input or output, then optionally "
     "signed, then optionally a range [N:0] with N from 1 to 63, then the name. At least one output, at most 32 "
     "ports, no inout. Example:"),
    ("clock", "Clock", "input", "Needs declared ports: the name of a 1-bit unsigned input port, or leave empty."),
    ("reset", "Reset", "input", "Needs declared ports: the name of a 1-bit unsigned input port, or leave empty."),
)
REQUIRED_FIELDS = frozenset({"label", "description"})
# HTML maxlength counts UTF-16 code units. A legal label or description has at most its limit in code points of
# at most 2 units each, so twice that admits every legal value (review M3L7-C2A-R1-I2); the server's own limits
# (code points and UTF-8 bytes) decide. The other fields are ASCII, where units equal characters.
CUSTOM_HINT_LIMITS = {"label": 2 * CS.MAX_LABEL_CHARS, "description": 2 * CS.MAX_DESCRIPTION_CHARS,
                      "top_module": CS.MAX_IDENTIFIER_CHARS, "ports": CS.MAX_PORT_TEXT_BYTES,
                      "clock": CS.MAX_IDENTIFIER_CHARS, "reset": CS.MAX_IDENTIFIER_CHARS}
PORTS_EXAMPLE = "input clk\ninput rst\ninput en\noutput [3:0] q"
# §8.3: a field holding credential-like or control-character text is cleared and gets a fixed message.
CLEARED_MESSAGES = {
    CS.CREDENTIAL: "This field looks like it contains a credential; it was cleared. Remove it and try again.",
    CS.UNSAFE_TEXT: "This field contained control characters or invalid text; it was cleared. Remove them and try "
                    "again.",
}
CONFIRM_NEEDED = "Tick this box to confirm the paid run."
CUSTOM_CONFIRM = ("I am authorized to make one paid live run. Up to US$1.00 is reserved in the local spend ledger "
                  "before any request. Your description, the module name and any declared ports are sent to the "
                  "Claude API; everything entered here is stored in this demo's runs directory. Do not include "
                  "secrets.")
EXAMPLE_CONFIRM = ("I am authorized to make one paid live run. Up to US$1.00 is reserved in the local spend ledger "
                   "before any request.")
# Both paid-consent boxes carry autocomplete="off": without it, Chrome's form-state restoration ticks the box again
# when browser Back re-fetches the page, so a fresh nonce arrives with consent already given (V1-E walkthrough).


def describe_submission(form: dict[str, str]) -> tuple[CS.CustomSpecV2 | None, tuple[dict, dict]]:
    """Validate a Describe form (§8.3). Returns the version "2" spec, or None with the values that may be shown
    again and the fixed messages per field. A cleared field is emptied; every other value passed the spec's own
    credential and control-text checks, so it is display-safe (it is still escaped when rendered)."""
    values = {name: form.get(name, "") for name in CS.DESCRIBE_FORM_FIELDS}
    errors: dict[str, list[str]] = {}
    spec = None
    try:
        spec = CS.from_describe_form(values)
    except CS.CustomSpecError as exc:
        for problem in exc.problems:
            key = problem.field if problem.field in CS.DESCRIBE_FORM_FIELDS else "form"
            message = CLEARED_MESSAGES.get(problem.code, problem.message)
            if message not in errors.setdefault(key, []):
                errors[key].append(message)
        for name in exc.fields_to_clear():
            if name in values:
                values[name] = ""
    if form.get("confirm") != "yes":
        errors["confirm"] = [CONFIRM_NEEDED]
    return (None if errors else spec), (values, errors)


def field_errors(fid: str, messages: list[str]) -> str:
    if not messages:
        return ""
    items = "".join(f"<li>{icon('alert')}<span>{esc(m)}</span></li>" for m in messages)
    return f'<ul class="field-error" id="{fid}-err">{items}</ul>'


def custom_field(name: str, label: str, control: str, help_text: str, value: str, messages: list[str],
                 disabled: str) -> str:
    fid = f"cs-{name}"
    described = f"{fid}-help" + (f" {fid}-example" if name == "ports" else "") + (f" {fid}-err" if messages else "")
    prose = name in ("label", "description")
    attrs = (f'id="{fid}" name="{name}" maxlength="{CUSTOM_HINT_LIMITS[name]}" aria-describedby="{described}"'
             f' spellcheck="{"true" if prose else "false"}"'
             + (' required' if name in REQUIRED_FIELDS else "")
             + (' aria-invalid="true"' if messages else "") + disabled)
    if control == "textarea":
        rows = 6 if name == "description" else 5
        cls = ' class="mono"' if name == "ports" else ""
        # the newline after the tag is dropped by HTML parsing, so a value's own leading newline survives
        widget = f"<textarea {attrs} rows=\"{rows}\"{cls}>\n{esc(value)}</textarea>"
    else:
        cls = "" if prose else ' class="mono"'
        widget = f'<input {attrs} type="text" autocomplete="off"{cls} value="{esc(value)}">'
    example = f'<pre class="example" id="{fid}-example">{esc(PORTS_EXAMPLE)}</pre>' if name == "ports" else ""
    return (f'<div class="form-field"><label class="field" for="{fid}">{esc(label)}</label>'
            f'<p class="help" id="{fid}-help">{esc(help_text)}</p>{example}{field_errors(fid, messages)}{widget}</div>')


def budget_blocked_notice(blocked: str | None) -> str:
    """Shown when another US$1 reservation cannot fit (contract demo_v1 §10 item 5). The start controls are
    disabled as well; the server's reservation still refuses such a run on its own."""
    if blocked is None:
        return ""
    return (f'<div class="notice blocked" role="status">{icon("lock")}<p><strong>Budget exhausted.</strong> '
            f'{esc(blocked[0].upper() + blocked[1:])}. Paid runs are disabled; nothing will be sent or reserved.'
            '</p></div>')


def remaining_line(budget: list[tuple[str, str]]) -> str:
    known = dict(budget)
    return (f"Remaining budget: {known['Remaining']}." if "Remaining" in known else
            f"Budget: {known['Committed']}." if "Committed" in known else "")


def describe_panel(app: DemoApp, describe_form: tuple[dict, dict] | None, example_open: bool, disabled: str,
                   busy_note: str) -> str:
    """Describe (§8.1, §8.3): Name and Description, optional Advanced, the paid confirmation, then the verified
    adder example as its own sibling form (§7). The budget is read once for both forms."""
    head = ('<div class="card-head"><p class="eyebrow">Your circuit · generation only</p>'
            '<h2 id="run-h">Describe a circuit</h2></div>')
    evidence = (f'<p class="evidence live">{icon("generate")}<span><strong>Generation only.</strong> A real, paid '
                'Claude API call writes one module from your description. It is never compiled, simulated or '
                'checked: there is no trusted checker for a design you describe, so the result is never PASS or '
                'FAIL.</span></p>')
    reason = app.jobs.live_unavailable()
    if reason is not None:
        blocked_html = (f'<div class="notice blocked" role="status">{icon("lock")}<p><strong>Paid runs are '
                        f'unavailable.</strong> {esc(reason)}. Nothing will be sent or reserved. The Mock tab works '
                        'without a key.</p></div>')
        return f"{head}{evidence}{blocked_html}{example_section(app, example_open, None)}"
    values, errors = describe_form if describe_form is not None else ({}, {})

    def fields(table) -> str:
        return "".join(custom_field(name, label, control, help_text, values.get(name, ""), errors.get(name, []),
                                    disabled) for name, label, control, help_text in table)
    advanced_used = any(values.get(name) or errors.get(name) for name, *_ in ADVANCED_FIELDS)
    budget, blocked = app.budget_state()
    pay = " disabled" if disabled or blocked else ""
    confirm_messages = errors.get("confirm", [])
    confirm_attrs = (' aria-describedby="cs-confirm-err" aria-invalid="true"' if confirm_messages else "")
    config = [("Model / effort", "claude-opus-5-5 / high"), ("Mode", "generate_only (no HDL tool runs)"),
              ("Calls", "1 inference call at most after a token count; no repair, no retries")]
    advanced_attrs = ' class="more advanced" id="advanced"' + (" open" if advanced_used else "")
    form = f"""<form class="run custom" method="post" action="/jobs">{hidden(app)}
<input type="hidden" name="mode" value="describe">{field_errors("cs-form", errors.get("form", []))}
{fields(DESCRIBE_FIELDS)}
<details{advanced_attrs}><summary>Advanced options (optional)</summary>
<p class="help">Leave these empty and the model chooses the ports, and the module name is derived from the name.
Declared ports are compared exactly with the generated module; clock and reset need declared ports.</p>
{fields(ADVANCED_FIELDS)}</details>
<p class="cost">{icon("lock")}<span>{esc(remaining_line(budget))}</span></p>{budget_blocked_notice(blocked)}{field_errors("cs-confirm", confirm_messages)}
<label class="check"><input type="checkbox" name="confirm" value="yes" autocomplete="off" required{confirm_attrs}{pay}>
<span>{esc(CUSTOM_CONFIRM)}</span></label>
<div class="actions"><button type="submit"{pay}>{icon("generate")}Generate</button></div>{busy_note}
</form>"""
    settings = f"""<details class="more"><summary>Settings, budget and what is stored</summary>
{facts_dl(config)}<h3>Budget <span class="muted small">(local spend ledger)</span></h3>
{facts_dl(budget, "facts budget-facts")}
<ul class="plain small">
<li>The name, description and any Advanced fields are stored with the run in this demo's runs directory. The
description, the module name and any declared ports are sent to the Claude API. The name itself is not sent, but a
module name derived from it is.</li>
<li>Nothing generated here is compiled, simulated or checked. Only the verified adder example below is verified.</li>
<li>The API key stays in the server's environment; it is never typed into or shown on this page.</li>
</ul></details>"""
    return f"{head}{evidence}{form}{settings}{example_section(app, example_open, (budget, blocked, disabled))}"


def example_section(app: DemoApp, example_open: bool, state: tuple | None) -> str:
    """The verified adder example inside Describe (§7): a separate form whose fields are exactly token, nonce,
    mode and confirm, so no description or interface can travel with it. ``state`` is (budget, blocked, disabled),
    or None when paid runs are unavailable (then the section only describes the example)."""
    evidence = (f'<p class="evidence live">{icon("verify")}<span><strong>Live evidence, verified.</strong> A real, '
                'paid Claude API call writes the fixed 4-bit adder; the trusted 256-vector checker decides PASS or FAIL '
                'inside the isolated Docker worker, with up to 2 repairs.</span></p>')
    if state is None:
        form = ""
    else:
        budget, blocked, disabled = state
        pay = " disabled" if disabled or blocked else ""
        busy_note = ('<p class="help busy-note">A job is running; starting another is disabled until it ends.</p>'
                     if disabled else "")
        form = f"""<form class="run" method="post" action="/jobs">{hidden(app)}
<input type="hidden" name="mode" value="example">
<p class="cost">{icon("lock")}<span>{esc(remaining_line(budget))}</span></p>
<label class="check"><input type="checkbox" name="confirm" value="yes" autocomplete="off" required{pay}>
<span>{esc(EXAMPLE_CONFIRM)}</span></label>
<div class="actions"><button type="submit"{pay}>{icon("play")}Run the verified example</button></div>{busy_note}
</form>"""
    config = [("Task", f"{J.TASK_ID} (fixed; its text cannot be edited)"), ("Model / effort", "claude-opus-5-5 / high"),
              ("Mode", "verify_isolated (Docker Icarus worker)"),
              ("Repairs", "up to 2 (3 inference calls at most, no retries)")]
    return f"""<details class="more example" id="verified-example"{" open" if example_open else ""}>
<summary>Try the verified adder example</summary>
<h3 id="example-h">4-bit adder (verified example)</h3>{evidence}
<p class="help">This runs only the registered adder4 task. To change the circuit, describe it above instead: a
described circuit is generated only, never verified.</p>{form}{facts_dl(config)}
<ul class="plain small">
<li>The server measures the Docker isolation profile first. If the gate is closed, the run is refused with no paid
call.</li>
<li>At most 3 inference calls (1 initial, up to 2 repairs), no retries, a 600-second deadline.</li>
</ul>{task_html()}</details>"""


def recorded_html(app: DemoApp) -> str:
    runs = V.list_runs(app.runs_root)
    head = ('<div class="card-head"><p class="eyebrow">Stored runs, newest first</p><h2 id="run-h">History</h2></div>'
            f'<p class="evidence recorded">{icon("recorded")}<span><strong>Recorded evidence.</strong> Opening a '
            'stored run reads its evidence only: no inference, no execution.</span></p>' + latest_command_html(app))
    if not runs:
        return (f'{head}<div class="empty">{icon("empty")}<p><strong>No stored runs yet</strong> in this demo\'s '
                'runs directory.</p><p class="help">Start an <a href="/?mode=mock">offline mock run</a>; its stored '
                'evidence appears here when it ends.</p></div>')
    rows = []
    for row in V.history_rows(app.runs_root, MAX_RECORDED_INSPECTED):  # demo_v1 §9: names from inspected runs only
        view = row.view
        if view is None:
            meta = '<span class="muted small">open to inspect</span>'
        elif view.complete and view.custom is not None:
            meta = source_badge(view) + custom_badge(view.custom)
        else:
            meta = source_badge(view) + verdict_badge(view.verdict if view.complete else None)
        if row.labelled_incomplete:
            meta = f'<span class="muted small">{esc(V.INCOMPLETE_RUN)}</span>' + meta
        rows.append(f'<li><a href="/runs/{esc(row.name)}"><span class="run-name">{esc(row.title)}</span></a>'
                    f'<span class="run-meta"><span class="run-time small muted">{esc(row.time)}</span>{meta}</span>'
                    '</li>')
    older = (f'<p class="help">The newest {MAX_RECORDED_INSPECTED} runs show their name and inspected verdict here; '
             'open an older "Saved run" to inspect it.</p>' if len(runs) > MAX_RECORDED_INSPECTED else "")
    return f'{head}<ul class="runs" aria-label="Stored runs, newest first">{"".join(rows)}</ul>{older}'


LATEST_COMMAND = "/?mode=recorded#latest-command"  # History's "Latest command details" (no new route)
NORMAL_EXITS = (0, 1, 3)


def job_panel(app: DemoApp, mode: str) -> str:
    """The workspace tabs' one line about the current job (demo_v1 §8.4). A running job is a link to its job view,
    where its progress and Cancel are; a finished one is a compact notice on Describe and Mock. A finished job's
    result is never repeated here: it is linked (M3_DEMO_HISTORY_PLAN). Idle renders nothing, and nothing here
    polls or reloads, so a draft typed on Describe is never thrown away."""
    snap = app.jobs.snapshot()
    if snap is None:
        return ""
    if snap["state"] != "finished":
        return (f'<div class="notice info job-line" role="status">{icon("info")}<p><strong>A job is running</strong>'
                f' — <a href="/jobs/{esc(snap["job_id"])}">View progress</a></p></div>')
    return "" if mode == "recorded" else finished_notice(app, snap)


JOB_TITLES = {"live": V.REGISTRY_TITLES[J.TASK_ID], "mock": V.MOCK_TITLES[J.TASK_ID], "custom": "Described circuit"}
JOB_UNTRACKED = ("This job is not tracked by this server (it may have been replaced, or the server restarted). "
                 "Saved runs are in History.")
JOB_KEEPS_RUNNING = "The job keeps running; return here from Describe."
JOB_LINKS = ('<p class="run-links"><a href="/">Back to Describe</a> <a href="/?mode=recorded">History</a></p>')


def job_title(app: DemoApp, snap: dict) -> str:
    """The job's name: a Describe job's validated label, else a fixed name by kind. Plain text; escape it."""
    return app.jobs.label(snap["job_id"]) or JOB_TITLES.get(snap["kind"], JOB_TITLES["mock"])


def running_panel(app: DemoApp, snap: dict) -> str:
    """The job view of a running or cancelling job (§8.4): progress, Cancel, and Back to Describe, which leaves the
    job running. The script polls /api/status and reloads this URL when the job ends."""
    kind_icon, kind = JOB_KINDS.get(snap["kind"], JOB_KINDS["mock"])
    paid = snap["kind"] in ("live", "custom")
    job_url = f"/jobs/{esc(snap['job_id'])}"
    cancel = ("" if snap["state"] == "cancelling" else
              f'<form method="post" action="/cancel">{hidden(app)}'
              f'<input type="hidden" name="job" value="{esc(snap["job_id"])}">'  # review M3-V1D2-R1-I1
              f'<button class="secondary danger" type="submit">{icon("stop")}Cancel job</button></form>')
    live_note = ('<p class="help">Cancelling a live run leaves its spend reservation open until reconciled; '
                 'the partial evidence is kept.</p>' if paid else "")
    return f"""<section class="card job" aria-labelledby="job-h"><p class="eyebrow">Current job</p>
<h2 id="job-h">{esc(job_title(app, snap))}</h2>
<div id="job-status" data-active="true" data-job="{esc(snap['job_id'])}">
<div class="verdict running">{badge(kind_icon, kind)}<span class="pulse" aria-hidden="true"></span>
<span role="status" aria-atomic="true"><span id="job-state">{esc(snap['state'].capitalize())}</span>,
<span id="job-elapsed">{snap['elapsed_s']:.0f} s</span></span></div>
<div class="actions">{cancel}<a class="button-link" href="{job_url}">Refresh status</a></div>{live_note}
<ol class="steps" id="job-steps"><li>Starting…</li></ol>
<p class="small muted">Run <code>{esc(snap['run'])}</code>, started {esc(snap['started_at'])}</p>
<details class="more"><summary>Command output</summary>
<pre class="code log" id="job-output">{esc(app.jobs.log_tail()) or "(no output yet)"}</pre></details>
</div>
<p class="help">{esc(JOB_KEEPS_RUNNING)}</p>{JOB_LINKS}
</section>"""


def attention_panel(app: DemoApp, snap: dict, view: V.RunView | None, what: str) -> str:
    """The job view of a finished job that needs attention (§8.4, in the History review R2 priority order): the
    caption, the warning, the command's own message open, View result only when a run exists, Back and History."""
    result = (f'<a class="button-link" href="/runs/{esc(snap["run"])}">View result</a>' if view is not None else "")
    return f"""<section class="card job" aria-labelledby="job-h"><p class="eyebrow">Finished job</p>
<h2 id="job-h">{esc(job_title(app, snap))}</h2>
<p id="job-status" data-active="false">{finished_caption(snap, view)}</p>
<div class="notice blocked" role="status">{icon("alert")}<div><p><strong>{esc(what)}</strong></p>
{cancel_steps_html(snap)}</div></div>
<p class="small muted">Run <code>{esc(snap['run'])}</code>, started {esc(snap['started_at'])}</p>
<details class="more" open><summary>Its message</summary>
<pre class="code log">{esc(app.jobs.log_tail()) or "(none)"}</pre></details>
<div class="actions">{result}<a class="button-link" href="/">Back to Describe</a>
<a class="button-link" href="/?mode=recorded">History</a></div>
</section>"""


def job_page(app: DemoApp, job_id: str) -> tuple[int, bytes, str | None]:
    """GET /jobs/<job_id> (§8.4): (status, body, redirect location). Read-only. Only the job this server tracks
    now (the current or most recent one, in memory) has a view; every other id, well formed or not, gets the same
    404 page. An ordinary complete ending redirects to its result, so a refresh lands there too."""
    snap = app.jobs.snapshot()
    if not JOB_ID.fullmatch(job_id) or snap is None or snap["job_id"] != job_id:
        body = f"""<section class="card job" aria-labelledby="job-h"><h2 id="job-h">Job not found</h2>
<div class="notice blocked" role="status">{icon("info")}<p>{esc(JOB_UNTRACKED)}</p></div>{JOB_LINKS}</section>"""
        return HTTPStatus.NOT_FOUND, page(app, "Job not found", body), None
    if snap["state"] != "finished":
        return HTTPStatus.OK, page(app, f"Job: {job_title(app, snap)}", running_panel(app, snap)), None
    view = finished_view(app, snap)
    what = attention_text(snap, view)
    if what is None:  # attention_text is None only for a complete run view
        return HTTPStatus.SEE_OTHER, b"", f"/runs/{snap['run']}"
    return HTTPStatus.OK, page(app, f"Job: {job_title(app, snap)}", attention_panel(app, snap, view, what)), None


def finished_view(app: DemoApp, snap: dict) -> V.RunView | None:
    """The finished job's run, or None. An exit-2 refusal never links a run: its output path may belong to
    another command (reviews M3L6-R1-N1, M3L6-R2-N1), so nothing is inferred from it."""
    return None if snap["exit_code"] == 2 else V.load_view(app.runs_root, snap["run"])


def attention_text(snap: dict, view: V.RunView | None) -> str | None:
    """Why a finished job needs a look before the next run, or None. Fixed texts only. Exit 2 is not evidence of
    what was reserved: a live refusal can follow a reservation that stays open, so the page names the ledger
    instead of guessing."""
    paid = snap["kind"] in ("live", "custom")
    ledger = " Check the ledger's open reservations before retrying." if paid else ""
    if snap["exit_code"] == 2:
        if paid:
            return ("The command refused the run (exit status 2). Exit 2 alone does not show whether a spend "
                    "reservation was written: read its message, and check the ledger's open reservations "
                    "before retrying.")
        return "The command refused the run (exit status 2)."
    if view is None:
        return "The command ended without creating a run directory." + ledger
    if snap["cancel_steps"]:
        return "The job was cancelled; its partial evidence is kept." + ledger
    if not view.complete:  # review M3-HISTORY-R1-I1: an ordinary exit code does not make the evidence complete
        return ("The run's stored evidence is incomplete or inconsistent, so it shows NO VERDICT; open the result "
                "to see what is missing." + ledger)
    if snap["exit_code"] not in NORMAL_EXITS or (snap["kind"] == "custom" and snap["exit_code"] == 0):
        return "The command did not end normally; read its message." + ledger
    return None


def finished_caption(snap: dict, view: V.RunView | None) -> str:
    _, kind = JOB_KINDS.get(snap["kind"], JOB_KINDS["mock"])
    where = ""
    if view is not None:
        where = (" The stored outcome comes from the result's inspected evidence; nothing was compiled or simulated."
                 if snap["kind"] == "custom" else
                 " The verdict comes from the result's inspected evidence, not the exit status.")
    return (f"{esc(kind)} command finished with exit status {esc(str(snap['exit_code']))} "
            f"({esc(snap['exit_meaning'] or '')}) after {snap['elapsed_s']:.0f} s.{esc(where)}")


def cancel_steps_html(snap: dict) -> str:
    steps = "".join(f"<li>{esc(s)}</li>" for s in snap["cancel_steps"])
    return f'<ul class="plain small">{steps}</ul>' if steps else ""


def finished_notice(app: DemoApp, snap: dict) -> str:
    """Describe and Mock after a job ends (§8.4; plan item 4, no Last job card). An ordinary ending is one small
    row (review M3-HISTORY-R1-N1); a job that needs attention is one visible warning, with its text, that links
    the job view, where the caption, the command's message and View result (only for a run that exists) are."""
    view = finished_view(app, snap)
    what = attention_text(snap, view)
    if what is None:
        _, kind = JOB_KINDS.get(snap["kind"], JOB_KINDS["mock"])
        return (f'<div class="actions job-done"><p id="job-status" data-active="false" class="small">'
                f'{esc(kind)} run finished.</p><a class="button-link small" href="/runs/{esc(snap["run"])}">View '
                f'result</a><a class="button-link small" href="{LATEST_COMMAND}">History</a></div>')
    return (f'<div class="notice blocked" role="status">{icon("alert")}<div><p id="job-status" data-active="false">'
            f'<strong>The last job needs attention.</strong> {esc(what)}</p>'
            f'<p><a href="/jobs/{esc(snap["job_id"])}">View job</a></p></div></div>')


def latest_command_html(app: DemoApp) -> str:
    """History's "Latest command details": the finished job's exit status, cancel steps and output. Collapsed
    normally; open when attention is needed, so a refusal's own message is not folded away (as the existing
    refused-run test requires). Transient state of the current server only, not a stored history."""
    snap = app.jobs.snapshot()
    if snap is None or snap["state"] != "finished":
        return ""
    view = finished_view(app, snap)
    what = attention_text(snap, view)
    output = esc(app.jobs.log_tail()) or "(none)"
    result = (f'<p><a href="/runs/{esc(snap["run"])}">View result</a></p>' if view is not None else
              '<p class="muted">No run is linked to this command.</p>')
    return f"""<details class="more latest-command" id="latest-command"{" open" if what else ""}>
<summary>Latest command details</summary>
<p>{finished_caption(snap, view)}</p>
<p class="small muted">Run <code>{esc(snap['run'])}</code>, started {esc(snap['started_at'])}</p>
{f'<p><strong>{esc(what)}</strong></p>' if what else ""}{cancel_steps_html(snap)}
<p>Its message:</p><pre class="code log">{output}</pre>{result}
</details>"""


def run_body(view: V.RunView, name: str, *, exit_fact: str | None = None) -> str:
    src = SOURCES.get(view.source or "")
    source = source_badge(view)
    if view.complete and view.custom is not None:
        return custom_run_body(view, view.custom, name, exit_fact=exit_fact)
    if not view.complete:
        problems = "".join(f"<li>{esc(p)}</li>" for p in view.problems)
        return f"""<div class="result neutral"><div class="verdict">{verdict_badge(None, big=True)}{source}</div>
<p>No verdict is shown: the stored evidence is incomplete, inconsistent or not a supported run. This is expected
after a cancelled or refused job.</p></div>
<h3>Inspection problems</h3><ul class="plain small">{problems}</ul>"""
    what = {"pass": f"Verified pass by the trusted {view.task_id} checker.",
            "fail": "Definite failure: the final candidate did not verify.",
            "unknown": "Verdict unknown: no definite pass or failure was established."}.get(view.verdict or "", "")
    # a repair counts only if its request was actually made: an attempt can be prepared and then stopped before
    # the call (outcome not_invoked, e.g. a deadline or prompt budget), and that is not a repair
    made = sum(1 for a in view.attempts if a.index > 0 and a.outcome != "not_invoked")
    unsent = sum(1 for a in view.attempts if a.index > 0 and a.outcome == "not_invoked")
    repair_line = ("No repair request was made in this run." if made == 0 else
                   f"{made} repair request{'s were' if made != 1 else ' was'} made after the initial generation; "
                   "each attempt shows its own stages and result.")
    if unsent:
        repair_line += (f" {unsent} further repair attempt{'s were' if unsent != 1 else ' was'} prepared but not "
                        "sent (outcome not_invoked).")
    timeline = "".join(f'<li>{"Initial" if a.index == 0 else f"Repair {a.index}"}{verdict_badge(a.verdict)}</li>'
                       for a in view.attempts) if len(view.attempts) > 1 else ""
    facts = [("Task", view.task_id or "-"), ("Stop reason", view.stop_reason or "-"),
             ("Final category", view.category or "-")] + list(view.facts)
    if view.profile_sha256:
        facts.append(("Execution profile", view.profile_sha256))
    # the newest attempt that stored a candidate is shown up front, with that attempt's own verdict (it is not
    # necessarily a passing candidate); every attempt stays available below
    shown = next((a for a in reversed(view.attempts) if a.candidate_text is not None), None)
    latest = ""
    if shown is not None:
        title = "Initial generation" if shown.index == 0 else f"Repair {shown.index}"
        latest = (f'<section class="latest" aria-labelledby="latest-h"><div class="latest-head">'
                  f'<h3 id="latest-h">Latest candidate: attempt {shown.index} ({esc(title)})</h3>'
                  f'{verdict_badge(shown.verdict)}</div>{code_block(shown, name)}</section>')
    attempts = "".join(attempt_html(a, name) for a in view.attempts)
    return f"""<div class="result {esc(view.verdict or 'neutral')}">
<div class="verdict">{verdict_badge(view.verdict, big=True)}{source}<span>{esc(what)}</span></div>
<p class="small">{esc(src[2] if src else "")}{". " if src else ""}{esc(repair_line)}</p>
{f'<ol class="timeline" aria-label="Attempts">{timeline}</ol>' if timeline else ""}
</div>
{latest}
<details class="more"><summary>All attempts, stages and feedback ({len(view.attempts)})</summary>{attempts}</details>
<details class="more"><summary>Run details</summary>{facts_dl(facts)}
<p><a class="button-link small" href="/download/{esc(name)}/summary" download>{icon("download")}Download public summary (JSON)</a></p></details>"""


def custom_source_sentence(view: V.RunView) -> str:
    """Which of CUSTOM_SOURCE_SENT applies: a not-invoked attempt sent nothing (the matrix's not-sent rows), a
    provider failure got no usable reply, and every other matrix row stored a model reply."""
    if any(a.outcome == "not_invoked" for a in view.attempts):
        return CUSTOM_SOURCE_SENT["not_sent"]
    if view.stop_reason == "provider_failure":
        return CUSTOM_SOURCE_SENT["no_reply"]
    return CUSTOM_SOURCE_SENT["reply"]


def ports_table(ports: tuple, caption: str) -> str:
    rows = "".join(f"<tr><td>{esc(d)}</td><td><code>{esc(n)}</code></td>"
                   f"<td>{'scalar' if hi is None else f'[{hi}:{lo}]'}</td>"
                   f"<td>{'1 bit' if hi is None else f'{hi - lo + 1} bits'}</td>"
                   f"<td>{'signed' if s else 'unsigned'}</td></tr>" for d, s, hi, lo, n in ports)
    return f"""<div class="table-wrap"><table class="ports"><caption class="skip">{esc(caption)}</caption><thead><tr>
<th scope="col">Direction</th><th scope="col">Name</th><th scope="col">Range</th><th scope="col">Width</th>
<th scope="col">Sign</th></tr></thead><tbody>{rows}</tbody></table></div>"""


def custom_v2_interface(custom: V.CustomView) -> str:
    """demo_v1 §5.3/§8.5: the wording comes from the specification (declared or model-selected), never from a
    stored stage message. Model-selected ports are the page's own reading of the verified candidate bytes and
    appear only when that reading and the stored interface stage are both ok."""
    origin = "derived from the name" if custom.top_module_origin == "derived" else "your module name"
    roles = [f"module <code>{esc(custom.top_module)}</code> ({origin})"]
    roles += [f"{r} <code>{esc(v)}</code>" for r, v in (("clock", custom.clock), ("reset", custom.reset)) if v]
    if custom.interface == "model_selected":
        ports = (ports_table(custom.observed_ports, "Ports chosen by the model")
                 if custom.observed_ports is not None else f'<p class="help">{esc(custom.ports_note or V.PORTS_NOT_SHOWN)}</p>')
        return f"""<section class="spec" aria-labelledby="iface-h"><h3 id="iface-h">Interface</h3>
<p class="small">No ports were declared: {", ".join(roles)}.</p>
<p class="note">{esc(V.MODEL_SELECTED_NOTE)}.</p>{ports}</section>"""
    match = f'<p class="note">{esc(V.DECLARED_MATCH)}.</p>' if custom.interface_ok else ""
    return f"""<section class="spec" aria-labelledby="iface-h"><h3 id="iface-h">Declared interface</h3>
<p class="small">{", ".join(roles)}.</p>{match}{ports_table(custom.ports, "Declared ports")}</section>"""


def custom_run_body(view: V.RunView, custom: V.CustomView, name: str, *, exit_fact: str | None = None) -> str:
    """A complete custom run (custom_spec v1 §7, §8.4): its headline, the description and declared ports, and
    the generated module with its not-checked note. No verdict badge or checker wording; the stored verdict and
    category appear only in the run details, labelled as an admission check. Rejected output stays inside the
    attempt details. A version "2" run (demo_v1 §8.5) adds its interface section and folded technical details."""
    tone = CUSTOM_HEADLINES[custom.headline][0]
    sentence = custom.reason[:1].upper() + custom.reason[1:] + "."
    v2 = custom.version == "2"
    if v2:
        spec = (f'<section class="spec" aria-labelledby="spec-h"><h3 id="spec-h">Your description</h3>'
                f'<p class="spec-text">{esc(custom.description)}</p></section>{custom_v2_interface(custom)}')
    else:
        roles = [f"module <code>{esc(custom.top_module)}</code>"]
        roles += [f"{r} <code>{esc(v)}</code>" for r, v in (("clock", custom.clock), ("reset", custom.reset)) if v]
        spec = f"""<section class="spec" aria-labelledby="spec-h"><h3 id="spec-h">Your description</h3>
<p class="spec-text">{esc(custom.description)}</p>
<p class="small">Declared interface: {", ".join(roles)}.</p>
{ports_table(custom.ports, "Declared ports")}</section>"""
    generated = ""
    usable = next((a for a in view.attempts if a.candidate_sha256 is not None), None)
    if custom.headline == V.CUSTOM_GENERATED and usable is not None:
        body = (code_block(usable, name, label="generated module · model_generated · not verified")
                if usable.candidate_text is not None else "")
        if usable.candidate_note:
            body += f'<p class="help">{esc(usable.candidate_note)}</p>'
        generated = (f'<section class="latest" aria-labelledby="latest-h"><div class="latest-head">'
                     f'<h3 id="latest-h">Generated module <code>{esc(custom.top_module)}</code></h3>'
                     f'{custom_badge(custom)}</div><p class="note">{esc(NOT_CHECKED)}</p>{body}</section>')
    facts = [("Task", view.task_id or "-"), ("Source", f"custom description (spec sha256 {custom.spec_sha256})"),
             ("Stop reason", view.stop_reason or "-"),
             (STORED_OUTCOME, f"{view.verdict or '-'} / {view.category or 'none'}")] + list(view.facts)
    if v2:  # demo_v1 §8.5's folded technical details; the run id appears here, not in the heading
        facts = [("Run id", name), ("Specification", "custom spec version 2"),
                 ("Module identifier", f"{custom.top_module} ({custom.top_module_origin})"),
                 ("Interface", "model-selected (read by observe-1)" if custom.interface == "model_selected"
                  else "declared"),
                 ("Prompt version", custom.prompt_version or "-")] + facts
        if exit_fact:
            facts.append(("Exit status", exit_fact))
    attempts = "".join(attempt_html(a, name, custom=custom) for a in view.attempts)
    return f"""<div class="result {tone}">
<div class="verdict">{custom_badge(custom, big=True)}{source_badge(view)}<span>{esc(sentence)}</span></div>
<p class="small">{esc(custom_source_sentence(view))}. Generation only: one inference request at most, no repair; nothing was
compiled, simulated or checked.</p>
</div>
{spec}
{generated}
<details class="more"><summary>Attempt details ({len(view.attempts)})</summary>{attempts}</details>
<details class="more"><summary>Run details</summary>{facts_dl(facts)}
<p><a class="button-link small" href="/download/{esc(name)}/summary" download>{icon("download")}Download public summary (JSON)</a></p></details>"""


def verilog_html(text: str) -> str:
    """Escaped Verilog, one span per line (numbered by CSS, not copied). Plain escaping only: linear in the
    bounded preview whatever it contains, and no input can produce markup (review M3L6-UI-R1-I1)."""
    lines = text.split("\n")
    trailing = len(lines) > 1 and lines[-1] == ""  # a final newline ends the last line; it starts no new one
    out = [f'<span class="line">{esc(line)}</span>' for line in (lines[:-1] if trailing else lines)]
    return "\n".join(out) + ("\n" if trailing else "")


def code_block(a: V.AttemptView, name: str, *, label: str = "candidate.v · model_generated") -> str:
    return (f'<div class="code-head"><span>{icon("chip")}{esc(label)}</span>'
            f'<a class="button-link small" href="/download/{esc(name)}/candidate-{a.index}" download>'
            f'{icon("download")}Download candidate.v</a></div>'
            f'<pre class="code verilog" tabindex="0" data-copy aria-label="{esc(label)}, attempt {a.index}"><code>'
            f"{verilog_html(a.candidate_text or '')}</code></pre>")


def attempt_html(a: V.AttemptView, name: str, *, custom: V.CustomView | None = None) -> str:
    stages = "".join(stage_html(stage, status, category) for stage, status, category in a.stages)
    feedback = ('<div class="feedback"><h4>' + icon("feedback") + 'Sanitized feedback sent with this repair request'
                '</h4><ul class="plain small">' + "".join(f"<li><code>{esc(f)}</code></li>" for f in a.feedback)
                + "</ul></div>") if a.feedback else ""
    facts = [("Outcome", a.outcome), ("Category", a.category or "-")]
    if custom is not None:  # §7: the stored verdict and category appear only in the run details; no badge here
        facts = [("Outcome", a.outcome)]
    if a.checker:
        facts.append(("Checker", a.checker))
    if a.halt_reason:
        facts.append(("Halted", a.halt_reason))
    if a.usage:
        facts.append(("Usage", a.usage))
    if a.candidate_sha256:
        facts.append(("Candidate sha256", a.candidate_sha256))
    label = "candidate.v · model_generated"
    if custom is not None:
        label = ("generated module · model_generated · not verified" if custom.headline == V.CUSTOM_GENERATED
                 else REJECTED_OUTPUT)
    code = code_block(a, name, label=label) if a.candidate_text is not None else ""
    if a.candidate_note:
        code += f'<p class="help">{esc(a.candidate_note)}</p>'
    title = "Initial generation" if a.index == 0 else f"Repair {a.index}"
    if custom is not None:
        title = "Generation (custom description)"
    mark = verdict_badge(a.verdict) if custom is None else ""
    return f"""<article class="attempt" aria-labelledby="att-{a.index}"><header>
<h3 id="att-{a.index}">Attempt {a.index}: {esc(title)}</h3>{mark}</header>
<ol class="stages" aria-label="Stages">{stages}</ol>{facts_dl(facts)}{feedback}{code}</article>"""


def stage_html(stage: str, status: str, category: str | None) -> str:
    """One stage chip: the outcome category when the stage reported one, else its status."""
    shown = category if category and category != "none" else status
    kind = "ok" if shown in ("ok", "pass") else ("skip" if shown == "not_run" else "warn")
    mark = {"ok": icon("pass"), "skip": icon("neutral"), "warn": icon("alert")}[kind]
    return f'<li class="stage {kind}">{mark}<span class="name">{esc(stage)}</span> {esc(shown)}</li>'


def index_page(app: DemoApp, mode: str, notice: str | None, describe_form: tuple[dict, dict] | None = None,
               example_open: bool = False) -> bytes:
    intro = """<section class="hero"><h1>Generate and verify Verilog</h1>
<p class="lede">Claude writes the module; a trusted checker, not the model, decides PASS or FAIL. A repairable
failure sends sanitized feedback back for up to 2 repairs.</p></section>"""
    if mode == "describe":
        intro = """<section class="hero"><h1>Generate Verilog from a description</h1>
<p class="lede">Name your design and describe it; Claude writes one module. Nothing is compiled or simulated, so the
result is never PASS or FAIL. The verified adder example below is checked by a trusted checker.</p></section>"""
    body = (f"{intro}{notice_html(notice)}{modes_nav(mode)}{job_panel(app, mode)}"
            f"{mode_panel(app, mode, describe_form, example_open)}{workflow_html()}")
    return page(app, MODE_TABS[mode][1], body)


def run_exit_fact(app: DemoApp, name: str) -> str | None:
    """The exit status, only for the run of this server's latest finished command (never for exit 2, whose output
    path is not trusted). Exit statuses are not stored with runs, so other runs show none."""
    snap = app.jobs.snapshot()
    if snap is None or snap["state"] != "finished" or snap["run"] != name or snap["exit_code"] in (None, 2):
        return None
    return f"{snap['exit_code']} ({snap['exit_meaning'] or ''}; this server's latest command)"


def run_page(app: DemoApp, name: str) -> bytes | None:
    view = V.load_view(app.runs_root, name)
    if view is None:
        return None
    custom = view.custom if view.complete else None
    label = custom.label if custom is not None and custom.version == "2" and custom.label else None
    if label is not None:  # demo_v1 §8.5: the heading is the label; the run id moves to the folded details
        crumb, heading, title = esc(label), f"{esc(label)}", label
    else:
        crumb, heading, title = esc(name), f"Stored run <code>{esc(name)}</code>", f"Run {name}"
    body = f"""<nav class="crumbs" aria-label="Breadcrumb"><a href="/?mode=recorded">History</a>
<span aria-hidden="true">/</span> <span aria-current="page">{crumb}</span></nav>
<section class="card" aria-labelledby="run-view-h">
<h2 id="run-view-h">{heading}</h2>
<p class="evidence recorded">{icon("recorded")}<span><strong>Recorded result:</strong> viewing reads stored evidence
only. No new inference and no execution.</span></p>
{run_body(view, name, exit_fact=run_exit_fact(app, name))}
<p class="run-links"><a href="/">Back to Describe</a> <a href="/?mode=recorded">Back to History</a></p></section>"""
    return page(app, title, body)


# --- HTTP -----------------------------------------------------------------------------------------------


class Handler(BaseHTTPRequestHandler):
    server_version = "VerilogCopilotDemo"
    sys_version = ""
    app: DemoApp  # set on the subclass made by make_server

    def log_message(self, fmt: str, *args: Any) -> None:  # method and path only, no query or bodies
        sys.stderr.write(f"demo: {self.command} {urlsplit(self.path).path} -> {args[1] if len(args) > 1 else ''}\n")

    def _send(self, status: int, body: bytes, content_type: str = "text/html; charset=utf-8",
              extra: tuple[tuple[str, str], ...] = ()) -> None:
        self.send_response(status)
        for name, value in SECURITY_HEADERS + extra:
            self.send_header(name, value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _error(self, status: int, text: str) -> None:
        body = (f"<!doctype html><html lang=en><meta charset=utf-8><title>{status}</title>"
                f"<p>{esc(text)}</p><p><a href=\"/\">Back</a></p></html>").encode()
        self._send(status, body)

    def _redirect(self, location: str) -> None:
        self._send(HTTPStatus.SEE_OTHER, b"", extra=(("Location", location),))

    def _host_ok(self) -> bool:
        return self.headers.get("Host", "") in self.app.allowed_hosts

    # --- GET: read-only -------------------------------------------------------------------------------

    def do_GET(self) -> None:
        if not self._host_ok():
            return self._error(HTTPStatus.MISDIRECTED_REQUEST, "This demo answers only on its loopback address.")
        url = urlsplit(self.path)
        parts = [p for p in url.path.split("/") if p]
        query = parse_qs(url.query, max_num_fields=4)
        if url.path in self.app.static:
            body, ctype = self.app.static[url.path]
            return self._send(HTTPStatus.OK, body, ctype)
        if url.path == "/":
            mode, example_open = resolve_mode(query.get("mode", [None])[0])
            notice = query.get("notice", [None])[0]
            return self._send(HTTPStatus.OK, index_page(self.app, mode, notice, example_open=example_open))
        if len(parts) == 2 and parts[0] == "jobs":
            status, body, location = job_page(self.app, parts[1])
            if location is not None:
                return self._redirect(location)
            return self._send(status, body)
        if url.path == "/api/status":
            snap = self.app.jobs.snapshot()
            data: dict[str, Any] = {"job": snap}
            if snap is not None:
                run_dir = V.resolve_run(self.app.runs_root, snap["run"])
                data["progress"] = V.progress(run_dir) if run_dir is not None else None
                data["output"] = self.app.jobs.log_tail()
            return self._send(HTTPStatus.OK, json.dumps(data).encode(), "application/json")
        if len(parts) == 2 and parts[0] == "runs":
            body = run_page(self.app, parts[1])
            if body is None:
                return self._error(HTTPStatus.NOT_FOUND, "No such run.")
            return self._send(HTTPStatus.OK, body)
        if len(parts) == 3 and parts[0] == "download":
            found = V.download(self.app.runs_root, parts[1], parts[2])
            if found is None:
                return self._error(HTTPStatus.NOT_FOUND, "Nothing to download here.")
            filename, data_bytes, ctype = found
            return self._send(HTTPStatus.OK, data_bytes, ctype,
                              (("Content-Disposition", f'attachment; filename="{filename}"'),))
        return self._error(HTTPStatus.NOT_FOUND, "Not found.")

    do_HEAD = do_GET

    # --- POST: the only state changes -----------------------------------------------------------------

    def do_POST(self) -> None:
        if not self._host_ok():
            return self._error(HTTPStatus.MISDIRECTED_REQUEST, "This demo answers only on its loopback address.")
        origins = {f"http://{h}" for h in self.app.allowed_hosts}
        origin = self.headers.get("Origin")
        if origin is not None and origin not in origins:
            return self._error(HTTPStatus.FORBIDDEN, "Cross-origin requests are refused.")
        if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
            return self._error(HTTPStatus.FORBIDDEN, "Cross-site requests are refused.")
        if not self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded"):
            return self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Form submissions only.")
        path = urlsplit(self.path).path
        jobs = path == "/jobs"
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._error(HTTPStatus.LENGTH_REQUIRED, "Content-Length is required.")
        if not 0 <= length <= (MAX_JOBS_BODY_BYTES if jobs else MAX_BODY_BYTES):  # before anything is read
            return self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The form is too large.")
        try:
            raw = self.rfile.read(length).decode("ascii")
            if jobs and MALFORMED_PERCENT.search(raw):  # the raw encoding, before anything is decoded
                raise ValueError("malformed percent escape")
            fields = parse_qs(raw, keep_blank_values=True, strict_parsing=True,
                              max_num_fields=MAX_JOBS_FIELDS if jobs else 8, encoding="utf-8",
                              errors="strict" if jobs else "replace")
        except (UnicodeDecodeError, ValueError):
            return self._error(HTTPStatus.BAD_REQUEST, "The form could not be read.")
        if length > MAX_BODY_BYTES and fields.get("mode") != ["describe"]:  # only a Describe form may be larger
            return self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The form is too large.")
        if any(len(v) != 1 for v in fields.values()):
            return self._error(HTTPStatus.BAD_REQUEST, "Each form field may appear once.")
        if jobs and not set(fields) <= JOBS_FIELDS:
            return self._error(HTTPStatus.BAD_REQUEST, "The form could not be read.")
        form = {k: v[0] for k, v in fields.items()}
        if not hmac.compare_digest(form.get("token", "").encode(), self.app.token.encode()):
            return self._error(HTTPStatus.FORBIDDEN, "The page token is missing or wrong. Reload the page.")
        if path not in ("/jobs", "/cancel"):
            return self._error(HTTPStatus.NOT_FOUND, "Not found.")
        if not self.app.consume_nonce(form.get("nonce", "")):
            return self._redirect("/?notice=duplicate")
        if path == "/cancel":
            target = form.get("job", "")
            if not JOB_ID.fullmatch(target):  # a missing or altered target never selects another job
                return self._error(HTTPStatus.BAD_REQUEST, "The form could not be read.")
            try:
                job = self.app.jobs.cancel(target)  # checked against the tracked job under the manager's lock
            except J.StaleJobError:
                return self._redirect("/?notice=stale")
            except J.JobError:
                return self._redirect("/?notice=nojob")
            return self._redirect(f"/jobs/{job.job_id}")  # §8.2: the cancelled job's own view
        mode = form.get("mode")
        tab = POST_TABS.get(mode or "")  # a fixed value; "custom", the old five-field form, is not in it (§8.3)
        if tab is None:
            return self._redirect("/?notice=invalid")
        try:
            if mode == "mock":
                job = self.app.jobs.start_mock(form.get("sequence", ""))
            elif mode in ("example", "live"):  # §7: the only start that runs the trusted checker
                if any(form.get(name, "") for name in CS.DESCRIBE_FORM_FIELDS):  # never an "edited example"
                    return self._redirect("/?notice=invalid")
                if self.app.jobs.live_unavailable() is not None:  # §8.1: land on the example the notice is about
                    return self._redirect(f"/?mode={tab}&notice=unavailable#verified-example")
                if form.get("confirm") != "yes":
                    return self._redirect(f"/?mode={tab}&notice=confirm#verified-example")
                job = self.app.jobs.start_live()
            else:  # describe: always custom, generate-only, whatever its text
                if self.app.jobs.live_unavailable() is not None:
                    return self._redirect(f"/?mode={tab}&notice=unavailable")
                spec, state = describe_submission(form)
                if spec is None:  # field errors: the form again, with a fresh nonce; nothing written or started
                    return self._send(HTTPStatus.UNPROCESSABLE_ENTITY,
                                      index_page(self.app, "describe", "fields", state))
                job = self.app.jobs.start_custom(spec)
        except J.JobError as exc:
            if self.app.jobs.busy():
                return self._redirect(f"/?mode={tab}&notice=busy")
            sys.stderr.write(f"demo: {exc}\n")
            return self._redirect(f"/?mode={tab}&notice={'invalid' if 'unknown' in str(exc) else 'failed'}")
        return self._redirect(f"/jobs/{job.job_id}")  # §8.2: Post/Redirect/Get to the job view

    def do_PUT(self) -> None:
        self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    do_DELETE = do_PATCH = do_OPTIONS = do_PUT


class DemoServer(ThreadingHTTPServer):
    daemon_threads = True


def make_server(app: DemoApp) -> DemoServer:
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = DemoServer((HOST, app.port), handler)
    if app.port == 0:
        app.port = server.server_address[1]
    return server


def main(argv: list[str] | None = None) -> int:
    from verilog_copilot.cli import default_ledger_dir
    parser = argparse.ArgumentParser(prog="python -m demo.app", description="Local demo webpage (127.0.0.1 only).")
    parser.add_argument("--port", type=int, default=8765, help="Loopback port (default 8765).")
    parser.add_argument("--runs-dir", type=Path, default=REPO_ROOT / "runs" / "demo",
                        help="Directory for new and recorded runs (default runs/demo).")
    parser.add_argument("--live-session", default=None,
                        help="Enable live runs under this rehearsal/demo session ID (per-session spend ceiling). "
                             "Without it, live runs are unavailable.")
    parser.add_argument("--ledger-dir", type=Path, default=None,
                        help="Spend ledger directory (default: the CLI's ~/.verilog-copilot/live).")
    args = parser.parse_args(argv)
    runs_root = args.runs_dir.resolve()
    runs_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if runs_root.is_symlink() or not runs_root.is_dir():
        print("error: the runs directory must be a plain directory", file=sys.stderr)
        return 2
    ledger_dir = args.ledger_dir if args.ledger_dir is not None else default_ledger_dir()
    work_dir = Path(tempfile.mkdtemp(prefix="vc-demo-jobs-"))
    jobs = J.JobManager(runs_root, work_dir, repo_root=REPO_ROOT, ledger_dir=ledger_dir,
                        live_session=args.live_session)
    app = DemoApp(runs_root, jobs, args.port, ledger_dir)
    try:
        server = make_server(app)
    except OSError as exc:
        print(f"error: could not listen on {HOST}:{args.port}: {exc}", file=sys.stderr)
        return 2

    def stop(signum: int, _frame: object) -> None:
        raise KeyboardInterrupt
    for signum in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, stop)
    reason = jobs.live_unavailable()
    print(f"Verilog Copilot demo on http://{HOST}:{app.port}/  (runs: {runs_root})")
    print("live runs: " + ("available (paid; each needs the confirmation box)" if reason is None
                           else f"unavailable: {reason}"))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return stop_server(server, jobs)


def stop_server(server: DemoServer, jobs: J.JobManager) -> int:
    """Stop the job (if any) before the server exits. Further Ctrl-C, SIGTERM or
    SIGHUP only print a note: cutting this wait short would abandon the command
    and its cleanup (worker container, spend reservation) without the page."""
    def hold(_signum: int, _frame: object) -> None:
        print("still stopping: waiting for the job's command to finish its cleanup", file=sys.stderr)
    if threading.current_thread() is threading.main_thread():
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, hold)
    snap = jobs.snapshot()
    if snap is not None and snap["state"] != "finished":
        limit = 2 * jobs.grace_s + 2 * J.SHUTDOWN_MARGIN_S
        print(f"stopping: cancelling the {snap['kind']} job and waiting for its command (at most {limit:.0f} s) ...",
              file=sys.stderr)
    stopped = jobs.shutdown()
    server.server_close()
    if not stopped:
        job = jobs.job
        print(f"error: the job's command (pid {job.process.pid if job else '?'}) could not be confirmed stopped. "
              "Check for it, and for worker containers labelled verilog-copilot.isolated-worker, before the next "
              "run.", file=sys.stderr)
        return 1
    print("stopped.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
