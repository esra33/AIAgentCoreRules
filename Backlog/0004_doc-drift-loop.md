# 0004 — Git-tied documentation drift/coverage loop

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (independent of 0001-0003)

## Problem

`Documentation/` in this repo is a static, hand-mirrored copy of the source
Rules/Processes/Skills with no drift detection — and it is demonstrably stale
right now: `Documentation/00_Overview.md` still describes the legacy 8-phase
`CreateFeature` process, not the current 4-phase v2 at
`Processes/CreateFeature/index.md` (the legacy variant is retained separately
as `legacy-index.md`). This exact staleness is independently flagged by
`Reports/Audit_2026-11-10.md` and both external audits comparing this repo.

JF (`~/Documents/Projects/JF`) solves this with a git-tied drift ledger:
`doc_reviews.json`, written by `flow_views/scripts/build_impact_graph.py
--review`, records which docs were re-confirmed valid against which commit
SHAs — tied to a SHA pair, not a timestamp, which is stronger than a stale
"last reviewed: date" convention.

## Build

- `Tools/doc-drift/doc_reviews.json` — schema recording, per
  `Documentation/*.md` page, which source file(s) it mirrors and the commit
  SHA it was last confirmed valid against.
- `Tools/doc-drift/check_drift.py` — for each `Documentation/*.md` page,
  diffs its paired source file's current state against the recorded SHA and
  flags drift (report-only, does not auto-fix).
- Surface drift flags in the existing `Tools/doc-review/review_server.py`
  preview (the `start-preview-server` skill already renders a Progress tab,
  TDD, diagrams — add a drift indicator there rather than building a new
  viewer).
- First tracked entry and first real fix: resync `Documentation/00_Overview.md`
  to describe `Processes/CreateFeature/index.md`'s v2 process, and record
  that resync as the registry's first confirmed-valid entry.

## Acceptance criteria

- `check_drift.py` run today (before any other changes) flags
  `Documentation/00_Overview.md` as drifted relative to
  `Processes/CreateFeature/index.md`.
- After the `00_Overview.md` fix, a re-run of `check_drift.py` shows it as
  clean.
- `start-preview-server`'s preview visibly surfaces at least one drift flag
  when one exists (verify by reverting the `00_Overview.md` fix temporarily
  and reloading the preview).
