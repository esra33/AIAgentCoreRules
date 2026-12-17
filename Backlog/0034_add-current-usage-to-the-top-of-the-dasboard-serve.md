# Add current usage to the top of the dashboard server

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem

Add the current model usage data to the top of the dashboard server (`Tools/dashboard/dashboard_server.py`),
above the tab bar, as two side-by-side bars — the same shape as Claude Code's own `/usage` display:

```
Current usage
Plan limits, captured 3 min ago
5-hour limit resets Tue 12:10 PM     57%
7-day limit resets Sun 02:00 AM      38%
```

Confirmed against the live tooling: this data and this exact UI already exist, just not on the
dashboard. `Tools/session-lifecycle/session_lifecycle.py`'s `statusline` subcommand (the
`statusLine` hook) already saves Claude's `rate_limits` (five-hour, seven-day, spend) to
`<reports root>/plan_usage.json` on every assistant reply (`save_plan_usage`,
`session_lifecycle.py:1905-1907`). `Tools/doc-review/perf_view.py::_plan()` (lines 113-134)
already parses that file into `{"captured_at", "age_seconds", "stale", "windows": [...]}`, dropping
expired windows and flagging a capture over 30 minutes old (`PLAN_STALE_SECONDS`) as stale.
`Tools/doc-review/review_server.py::perfCurrent()` (lines 947-982) already renders it, nearly
verbatim to the mockup above ("Current usage" / "Plan limits, captured N min ago" / per-window
label, reset date, and a percentage bar), using CSS classes already defined inline in the shared
`PAGE_TEMPLATE` (`.perf-limit`, `.perf-limit .row`, `.perf-limit .bar`, `.perf-limit .bar span`,
`.perf-limit.high`, around line 713) — the dashboard inherits this template from
`review_server.py`, so the classes are already available to it.

This is a wiring job, not new data plumbing: `dashboard_server.py` never imports `perf_view` and
never calls `current_usage()`/`_plan()`, and the shared `PAGE_TEMPLATE` has no slot between
`<header>` (line 141) and `<div class="tabs">` (line 142) for a banner to sit in — `build_page()`
(line 1371) only exposes `extra_head` (head only) and `extra_header_actions` (inside `<header>`,
next to Exit/Config). The dashboard also differs from `review_server.py`'s existing single-project
Performance tab in one respect worth deciding up front: it aggregates sessions across every
registered project (`Tools/dashboard/dashboard_projects.known_roots()`, used by `sessions_view.py`),
while `plan_usage.json` is written per reports-root by whichever project's session last answered
the statusline hook — the rate-limit values themselves are account-wide, not per-project, so the
freshest capture across all known roots is the right one to show, not just the dashboard's own
repo root.

## Build

- Add a banner-rendering function to `Tools/dashboard/dashboard_server.py` (or a small new module
  alongside the existing `*_view.py` files) that imports `Tools/doc-review/perf_view.py` the same
  way `dashboard_server.py` already imports `review_server as view`, and calls `current_usage()`
  against every root from `dashboard_projects.known_roots(repo_root)` (plus the repo root itself),
  picking the window set from the capture with the latest `captured_at`.
- Reuse `perfCurrent()`'s existing markup/CSS verbatim (`.perf-limit`, `.perf-limit .row`,
  `.perf-limit .bar`, `.perf-limit.high`) rather than writing new styles — only the two plan
  windows (`five_hour`, `seven_day`) are in scope for "over the tabs"; leave burn/spend data to the
  existing Performance tab.
- Insert the rendered banner between `<header>` and `<div class="tabs">` without changing the
  shared `PAGE_TEMPLATE`/`build_page()` used by `review_server.py` and `project_server.py`: either
  inject it via `extra_head`'s existing hook as a small script that prepends a DOM node right after
  `<header>` on load, or add a new optional `build_page()` parameter (e.g. `extra_top_banner`) if a
  template slot is cleaner — state which approach was taken, since the second touches shared code
  other servers also use.
- Add a small polling endpoint (or reuse an existing one if `dashboard_server.py` already polls
  for live refresh) so the banner's "captured N min ago" and percentages update without a full page
  reload, matching how the Performance tab already refreshes.
- Treat a missing or stale (`stale: true`) capture the same way `perfCurrent()` already does: show
  the existing "unavailable"/age-flagged state rather than inventing a zero or hiding the banner
  silently.
- Add or extend tests alongside `Tools/dashboard/tests/test_dashboard_views.py` covering the new
  banner's data assembly (freshest-capture selection across multiple known roots, stale handling,
  no-capture handling).

## Acceptance criteria

- Loading the dashboard shows a "Current usage" banner above the tab bar with two side-by-side
  bars for the 5-hour and 7-day plan limits, each showing its label, reset time, and percentage,
  matching `review_server.py`'s existing Performance-tab rendering of the same data.
- When multiple projects are registered (`dashboard_projects.known_roots()` returns more than one
  root) and their `plan_usage.json` captures differ in age, the banner shows the freshest capture,
  not an arbitrary or always-first root.
- A stale (>30 min old) or missing `plan_usage.json` is shown as stale/unavailable rather than
  omitted or shown as a fabricated 0%.
- `Tools/doc-review/review_server.py`'s `PAGE_TEMPLATE`/`build_page()` signature is unchanged for
  its other callers (`project_server.py`, per-feature doc-review pages) unless a new optional
  parameter was the chosen approach, in which case those callers still render exactly as before
  when it is omitted.
- New tests cover the freshest-capture selection, stale handling, and no-capture handling.

## Resolution

Wired without touching `review_server.py`'s `PAGE_TEMPLATE`/`build_page()` at all -- the chosen
approach was the `extra_head` script hook, not a new `build_page()` parameter:

- Added `Tools/dashboard/usage_view.py`: `freshest_plan(repo_root, now=None)` calls
  `perf_view._plan()` (not the full `current_usage()`, to avoid re-scanning every known root's
  session transcripts for `burn` data the banner never shows) against
  `<root>/GitIgnoreReports/Sessions/plan_usage.json` for every root in
  `dashboard_projects.known_roots(repo_root)`, picking the one with the latest `captured_at`.
  `current_usage(repo_root, now=None)` wraps that as `{"plan": ...}`, the shape
  `review_server.py`'s client-side `perfCurrent()` already expects.
- `dashboard_server.py`: added a GET `/api/usage` route returning
  `{"current": usage_view.current_usage(self.repo_root)}`, and appended
  `usage_view.BANNER_SCRIPT` to the page's existing `extra_head` concatenation (same slot
  `RESUME_SCRIPT`/`REFRESH_SCRIPT`/`COMPILE_META_RETRO_SCRIPT` already use).
- `BANNER_SCRIPT` is a plain `<script>` (no shared-template change) that, on `DOMContentLoaded`,
  inserts a `<div id="usage-banner" class="perf-view">` right after `<header>` and renders it by
  calling the page's own global `perfCurrent()`/`escapeHtml()` (defined in `PERF_SCRIPT`, which
  `build_page()` already always inlines, tab or no tab) -- no markup/CSS duplicated. Though the
  script tag itself sits in `<head>` (parsed/executed before body), its `DOMContentLoaded`
  listener only *runs* after the body's inline script (which defines `perfCurrent`/`escapeHtml`)
  has already executed, so the ordering is safe. Polls `/api/usage` every 30s (slower than the
  dashboard's 1s tab-content poll: plan limits only move once per assistant reply with the status
  line).
- A missing/stale capture renders exactly as `perfCurrent()` already handles it (`plan: None` ->
  "Plan limits unavailable" message; `stale: true` -> inline note), since the banner reuses that
  function verbatim -- no separate handling needed here.
- Tests: `Tools/dashboard/tests/test_dashboard_views.py::UsageViewTests` (freshest-capture
  selection across multiple known roots, missing capture on one root, stale flagging) and
  `Tools/dashboard/tests/test_dashboard_server.py::UsageRouteTests` (`/api/usage` over a live
  server, no-capture and real-plan-data cases). Full suite: `python3 -m unittest discover -s
  Tools/dashboard/tests -p 'test_*.py'` (113 tests, OK).
- Verified against real data: copied a real `plan_usage.json` (from a registered project on this
  machine) into two synthetic project roots with different `captured_at` timestamps, registered
  them via `DASHBOARD_CONFIG_DIR`, and confirmed `usage_view.freshest_plan()` and a live
  `/api/usage` request both returned the fresher capture's exact percentages, not the older one's.
  Also confirmed the served `/` page contains the `usage-banner` wiring and that `perfCurrent`/
  `escapeHtml` are defined before the banner's listener fires. `review_server.py` and
  `project_server.py` are untouched, so every other `build_page()` caller renders exactly as
  before.
