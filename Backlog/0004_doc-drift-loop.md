# 0004 — Git-tied documentation drift/coverage loop

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (independent of 0001-0003)
- **Status:** Resolved (2026-12-08)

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

## Resolution (2026-12-08)

Built `Tools/doc-drift/`: `doc_reviews.json` (schema: `doc`, `sources` (repo-relative
paths the page mirrors), `confirmed_sha`, `date`, `note`), `check_drift.py` (report-only
CLI — `--json`, `--doc`, `--unregistered`, `--confirm <doc> --note "..."` to pin an
existing entry's `confirmed_sha` to `HEAD`; exit 1 if anything checked is drifted),
`doc_drift_view.py` (the tab's view-model builder) and `tests/test_check_drift.py` (8
tests, run against a throwaway temp git repo, never the real history). Added a **Doc
Drift** tab to `Tools/doc-review/review_server.py`'s existing tab system (same
auto-added-when-applicable pattern as its Progress/Performance tabs), wired as a
stdlib-only sibling import registered in `test_page_contract.py`'s
`IN_REPO_TOOL_MODULES` (the established pattern other cross-tool-directory imports
already use) — silent for any doc without a registry entry, including a host project's
own docs served by the same portable tool. New page `Documentation/21_DocDrift.md`
documents the tool; `00_Overview.md`'s Contents list now links it.

**The backlog's own named demo target had already been resolved independently.**
Commit `6423ddb` ("Added rework for the feature process changes for V3", 2026-12-03)
reworked `CreateFeature` to a v3 four-phase flow and resynced `Documentation/
03_CreateFeature.md` to describe it — *after* this backlog item was filed (`e34be77`,
2026-12-02) but *before* this session started it. `Documentation/00_Overview.md` itself
never described CreateFeature's phases (it only links to `03_CreateFeature.md`), so
there was nothing substantive to resync there either. Re-verifying today: both pages are
accurate against the current sources (`Processes/CreateFeature/index-v3.md`/`index.md`/
`legacy-index.md`, and `Rules/MetaRouter.md`/`README.md` respectively) — seeded as
confirmed-clean registry entries rather than forcing a redundant content edit to match
the backlog's now-stale wording.

**Substituted a genuine, currently-real instance of drift for the acceptance-criteria
demo**: `Documentation/09_CodingRules.md`'s "Rule tags" table was missing the `BEHAV`
tag, which `Rules/CoreTags.md` has defined since commit `2f0ba35` (2026-10-16) —
`09_CodingRules.md` was edited several times after that commit and still never added
it (confirmed via `git log`, not assumed). Seeded its registry entry at the pre-`BEHAV`
SHA (`3b2ab84`, the last point the two were actually in sync), confirmed
`check_drift.py` flagged it drifted, added the missing row, then `--confirm`ed the
entry at `HEAD` and confirmed a re-run shows clean. Verified the preview's Doc Drift tab
live over HTTP for all three states (drifted pre-fix, clean post-fix, re-drifted when
the registry was reset to simulate the pre-fix state, then restored) — `curl`'d
`/api/sources` against a running `doc_review.py serve` instance each time, since this
is a headless session with no browser available.

**Also fixed while here**: `00_Overview.md`'s Contents list was itself missing entries
for five existing pages (`13_FeatureState`, `17_Publishing`, `18_TagCandidates`,
`19_Deimagify`, `20_Dashboard`) — the exact kind of staleness this backlog is about,
independently flagged by `Reports/Audit_2026-11-10.md` §S9. Added all five, plus the
new `21_DocDrift` entry. This TOC-completeness gap is a different kind of drift than
`check_drift.py` detects (a missing *link*, not a stale *mirror* of one source file) and
is out of scope for the registry; fixed directly since it was found along the way.

19 Documentation pages remain unregistered (`check_drift.py --unregistered`) — expected:
this backlog built the mechanism and seeded it with the 3 pages this task actually
verified by hand, not a full-registry backfill of every page (a separate, larger pass;
registering a page is a judgment call about which source(s) it mirrors, deliberately
left to whoever reads that page next, not inferred).

Verified: `python3 -m unittest discover -s Tools/doc-drift/tests -p 'test_*.py'` (8/8
pass); `python3 -m unittest discover -s Tools/doc-review/tests -p 'test_*.py'` (195/197
pass — the 2 failures pre-exist this change, confirmed via `git stash`).
