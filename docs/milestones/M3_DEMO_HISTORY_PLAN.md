# Demo UI: Separate History from the Workspace

**Date:** December 5, 2026  
**Requested by:** user — completed/previous jobs should appear elsewhere, keeping the demo simple.  
**Implementation:** Claude Code; Codex reviews the handoff. This is a presentation follow-up, not a new engineering milestone.  
**Status:** implementation work order only; application unchanged by this plan.

## Desired experience

- **Workspace:** the selected mode's input form and primary action. No full “Last job” panel, old description, RTL or attempt history above the form.
- **While running:** keep progress and Cancel visible, with matching visual/keyboard order. Starting another job stays disabled. This request concerns completed jobs; preserve working cancellation.
- **After completion:** remain in the selected mode and show a short status with **View result** and **History** links. Opening either is read-only. Do not automatically start or rerun anything.
- **History:** rename the existing Recorded tab to **History**, preserving `?mode=recorded` and `/runs/<name>` URLs. Show the existing run list, newest first. Opening an entry shows its full result/code/downloads on the existing detail page.
- Keep the most recent command's exit status, cancellation messages and output available under a collapsed **Latest command details** disclosure in History. Do not duplicate its full result above the list; link to the existing result page instead.

For a refusal, interruption or command that created no run, **View result must not point to a nonexistent run**. Link to the current command details in History. Preserve stopped/refused wording, exit-status distinctions and any warning to inspect open reservations before retrying. A compact main-page warning must remain visible when attention is needed; simplicity must not hide accounting uncertainty. This is the existing transient latest-command state, not a request to build a new persistent command-history database.

## Inspected starting points

- `demo/app.py::index_page` currently inserts `job_panel(app)` before every mode panel.
- `job_panel` renders both active and finished jobs, including the full previous result.
- `recorded_html` and `run_page` already provide history and result routes.
- Existing polling reloads the selected mode after completion. Retain that flow unless a concrete test requires a narrowly claimed change.

## Bounded implementation

Read the latest closeout review and shared contracts; claim exact files before edits. Expected application scope: `demo/app.py`, affected presentation cases in `tests/unit/test_demo_app.py`, and the layout paragraph in `demo/README.md`. Claim `demo/static/app.css` only if styling changes are necessary. Reuse the current server-rendered UI; no new framework, route family, storage format, backend policy or provider behavior.

Preserve paid consent, persistent budgets, nonce/origin checks, one-job locking, output escaping, inspection-based outcomes, restricted downloads and custom generation-only semantics. Do not alter trusted checkers, fixtures, execution gates or historical reviews. Do not delete runs or call the real API. Earlier acceptance evidence remains dated; the new layout needs its own evidence.

## Acceptance and verification

1. Idle or finished workspace shows the input form without embedded previous results; at most a compact completion/warning notice appears.
2. A running/cancelling job remains understandable, Cancel remains usable and a second job cannot start.
3. Completed mock, live and custom jobs remain accessible through History/detail links; results and downloads retain their existing meaning. Custom runs never gain functional verdict badges.
4. Exit-2 refusal, cancellation/incomplete evidence and no-run failures retain accessible command messages, honest reservation guidance and valid links. No completed result is inferred from exit status alone.
5. History navigation, refresh, polling and downloads create no new jobs. Input errors retain existing field behavior.
6. Update affected presentation tests without dropping safety assertions; add only missing behavioral coverage. Run the existing demo suite with the real API key removed:

   ```sh
   env -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 \
   .venv/bin/python -m pytest -p no:cacheprovider -q -rs \
   tests/unit/test_demo_app.py tests/integration/test_demo_server_exit.py \
   tests/integration/test_demo_mock_icarus.py
   ```

   Disclose unavailable-tool skips. Broaden testing only if changes/failures justify it. Use fake children for a native browser check of form → running → compact completion → History → result, plus a refusal/no-run case and keyboard focus. No paid model call is needed.

Save a unique implementation handoff under `docs/reviews/`, update its index and release ownership. Codex independently reviews before technical approval. Restart the demo server after implementation to load the changed code; refreshing an old server cannot load new Python functions.

**Planning validation:** source and current layout inspected. Skill searches returned generic heading/navigation guidance rather than a directly matching history pattern; the design above follows the user's request and existing routes. No application edit, test execution, browser rehearsal or deployment is claimed by this plan.
