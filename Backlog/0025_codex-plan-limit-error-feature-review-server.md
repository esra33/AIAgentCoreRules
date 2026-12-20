# Codex plan limit error feature review server

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

## Problem
Plan limits unavailable: no capture yet. Set up the status line once — python3 <core>/Tools/setup/install.py install adds it automatically (skips it if you already have one of your own), or add it by hand per Tools/session-lifecycle/README.md. Needs a Pro or Max plan; starts showing after your next reply in any session.

## Build

- Read Codex rate-limit snapshots from the project's tracked rollouts and display their
  5-hour and 7-day windows in the feature review server's Performance tab.
- Label captures by provider and explain the data sources when limits are unavailable.

## Acceptance criteria

- A tracked Codex rollout with both windows shows the reported percentages and reset times
  without requiring a Claude Code status-line capture.
- Expired windows are omitted, stale captures are labeled, and missing captures show guidance
  for both providers.
- Claude Code captures still display in Claude-only and mixed projects.

## Resolution

The Performance tab now reads the latest usable Codex rate-limit snapshot across the project's
tracked rollouts and displays it alongside any Claude Code capture, with each provider labeled.
Rollout updates are watched for live refresh. Related item 0023 was already resolved.

Verified the live preview against rate-limit records copied from a real Codex rollout. Both
percentages and reset timestamps matched the source. Additional checks covered an incomplete
rollout record, expired windows, stale and missing captures, and Claude-only and mixed data.
All 34 focused Performance model tests passed.
