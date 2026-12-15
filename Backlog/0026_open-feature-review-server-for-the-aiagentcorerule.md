# Open Feature Review server for the AIAgentCoreRules

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem
We should add a button to the AIAgentCoreRules dashboard that can be used to open or bring into focus the `Feature Review` server for `AIAgentCoreRules` which is used for backloged items that are larget than a large task

## Resolution

Added **Feature Review** beside Config in the dashboard header. It starts or reuses
the managed preview for the dashboard's own checkout. Clicking again focuses the
review tab opened by the dashboard and preserves its current view.

All 106 dashboard tests passed. In Chromium with copied feature data, the first
click started the correct project and displayed CognitiveReporting. The second
click reused the same PID and tab without reloading the page.
