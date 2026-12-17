# Open Feature Review server for the AIAgentCoreRules

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem
We should add a button to the AIAgentCoreRules dashboard that can be used to open or bring into focus the `Feature Review` server for `AIAgentCoreRules` which is used for backloged items that are larget than a large task

## Resolution

Added a header-level **Feature Review** button to the AIAgentCoreRules dashboard
(`Tools/dashboard/dashboard_server.py`):

- A new `POST /api/feature-review` route (guarded by the same Host/Origin check as the other
  mutating dashboard routes) calls `Tools/doc-review/preview_control.py`'s `control('start', ...)`
  for this checkout — the same `feature-tracker` mechanism `/start-preview-server` already drives
  for a host project's own features — capturing its printed URL via `redirect_stdout` (the
  established pattern `test_preview_control.py` already uses to read `control()`'s result, since
  it is CLI/print-oriented rather than return-value-oriented) and returning it as JSON.
- The button's `onclick` handler fetches that URL and opens it with
  `window.open(url, "feature-review")` — the same fixed-window-name pattern
  `review_server.py`'s own `openMermaidEditor` button uses — so a second click re-focuses the
  already-open tab instead of stacking a duplicate, and a stopped/restarted server (tool code
  changed) is picked up transparently since `control()` already handles that staleness check.

Verified live (not just unit tests) against a disposable temp-directory project: the endpoint
started a real managed preview server, returned a working URL (`/api/health` responded), and a
second click returned the same URL without spawning a second process; `preview_control.py stop`
cleaned it up afterward. Added `FeatureReviewRouteTests` to
`Tools/dashboard/tests/test_dashboard_server.py` (origin guard, success path via a mocked
`control()`, and error path). Documented the button in `Tools/dashboard/README.md` and
`Documentation/20_Dashboard.md`. Full dashboard test suite (116 tests) and the existing
`test_preview_control.py` suite both pass unchanged.
