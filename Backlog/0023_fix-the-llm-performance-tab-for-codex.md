# Fix the LLM Performance tab for Codex

- **Priority:** High
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Resolved

## Problem

The feature review server's LLM Performance tab can show a Codex session as uncompiled
and omit its recent token use even when the session report contains valid totals. This
makes it hard to tell whether usage is missing or only the detailed breakdown is unavailable.

In `Tools/session-lifecycle/session_lifecycle.py`, `compile_folder()` saves the Codex token
report but deliberately writes a breakdown error because detailed attribution and comparison
are unsupported. `Tools/doc-review/perf_view.py` already includes recorded totals in
`_overview()`, but `_session()` derives the compiled flag from `breakdown.total` alone.
Separately, `_burn()` relies on `token_breakdown.timed_calls()`, which reads assistant
messages with usage and skips Codex `event_msg` records carrying `token_count`.

## Build

- Distinguish recorded usage, pending compilation and unavailable attribution in the
  performance model and tab. Show existing Codex totals, turns and tokens per turn where
  available, including for previously compiled reports with the unsupported breakdown error.
  Keep genuine report failures visible.
- Label the coverage of breakdown statistics in mixed sessions. Keep recorded usage
  separate from estimated category totals. Detailed Codex attribution and session
  comparison are outside this fix.
- Include timestamped Codex usage in the existing last-hour, last-five-hours and today
  windows. Derive increments from cumulative counters before filtering by time. Ignore
  repeated snapshots and avoid assigning an unknown opening balance to a recent window.
- Extend `Tools/doc-review/tests/test_perf_view.py` and the session lifecycle tests using
  the Codex rollout format in `Tools/session-lifecycle/tests/test_codex_tracking.py`.

## Acceptance criteria

- A compiled Codex report with 175 recorded tokens and no breakdown shows 175 once in
  its session row and scoped usage total. The tab identifies the unavailable breakdown
  without prompting the user to compile again.
- Switching between the selected feature and all sessions includes only the matching
  reports in each overview. Adding a Codex report increases recorded usage while leaving
  Claude-only category totals and averages unchanged.
- For cumulative readings of 100 just before the last hour and 175 twice within it,
  the last hour gains 75 tokens. Tests also cover the five-hour and local midnight
  boundaries. Switching features leaves these project-wide windows unchanged.
- A session without usage data shows an unavailable or pending state and contributes
  no invented zero to averages. Existing Claude usage and breakdown tests still pass.

## Resolution — 2026-12-13

The Performance tab now shows recorded tokens, turns and tokens per turn independently
of estimated category coverage. Existing Codex reports show unavailable attribution.
Pending sessions and report failures remain visible. Project-wide usage windows count
timestamped increments from cumulative Codex snapshots and skip unknown opening balances.

Verified the served renderer against a copied 2,026,127-token Codex report and a
175-token fixture. All 45 focused tests passed, including feature scope, mixed averages,
duplicate snapshots, the 75-token last-hour increment, five hours and local midnight.
The full suites passed 346 of 351 tests. Both page-contract failures and all three
resume-launch failures also reproduced on unchanged HEAD.
