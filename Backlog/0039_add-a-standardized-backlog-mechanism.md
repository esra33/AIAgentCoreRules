# Add a standardized backlog mechanism

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0029, 0037, 0030)
- **Status:** Resolved

## Problem
Add a standardized backlog mechanism for when we implement backlog tabs in micro servers.

This should be a fairly standardized process that should reduce the necessary work on the agent to reimplement from scratch.

The end result should mirror the way the current backlog for the dashboard works.

There are a few approaches we can take:
1. Code generator mechanism that is applied to target project.
2. Shared and configurable runnable component that gets instantiated and populated by target project.

Confirmed against the live tool: the canonical implementation is `Tools/dashboard/backlog_view.py`
(264 lines) — `read_item`, `create_item`, `disregard_item`, `remove_item`, `_next_number`/`_slugify`,
and the `PRIORITIES`/`EFFORTS`/`LANES` tuples that define the `Priority`/`Effort`/`Lane`/`Status`
metadata-line format every `Backlog/*.md` item follows. That core logic is stdlib-only (`html`,
`re`, `urllib.parse`) but it is bundled in the same module as this Dashboard's own rendering —
`render_html`/`render_detail`, the `dash-section`/`retro-cols`/`backlog-frame` iframe sub-page
chrome, `ADD_DIALOG`'s literal HTML, `_toolbar_html()`/`_sort_header()` (wired to
`static/review_ui.js`'s `initSortableFilterableTable()`, added by Backlog 0030), and a hard import
of this repo's `retro_page` module for Markdown rendering — plus `dashboard_server.py`'s route
handlers (`_handle_create_backlog_item` etc., lines 289-365), which add a `Host`/`Origin`/
`Content-Type` same-origin check the module itself doesn't enforce.

No standardized mechanism exists yet — two already-open items show the two ends of the gap this
item is meant to close, neither of which reuses a packaged, dependency-free version of the core
logic: [[0029]] (`AndreaTools — DocumentsAndPlans microserver`, a separate repo) plans to
hand-reimplement `read_item`/`create_item`/`disregard_item`/`remove_item` from scratch locally in
`docs_dashboard.py`, because that repo is deliberately standalone and cannot import across repos;
[[0037]] (the mermaid-graph server, same repo) plans to `sys.path`-import `backlog_view.py`
directly, reaching into a module that still carries the Dashboard's own rendering assumptions
bundled in with the logic it actually needs. [[0030]]'s own resolution explicitly declined building
a shared Python module as "the standardization" for exactly this cross-repo reason, and scoped
itself to only the client-side table markup/JS contract (`data-table`, `data-sort-key`,
`initSortableFilterableTable()`) — leaving the underlying read/write mechanism exactly as
unstandardized as it is today.

## Build

- Split `Tools/dashboard/backlog_view.py` into two modules:
  - A new, dependency-free core module (e.g. `Tools/dashboard/backlog_core.py`) holding only the
    file-format logic: `ITEM_NAME`/`METADATA` parsing, `PRIORITIES`/`EFFORTS`/`LANES`, `read_item`,
    `create_item`, `disregard_item`, `remove_item`, `_slugify`, `_next_number`. Stdlib-only — no
    `retro_page` import (Markdown rendering stays a caller concern, not baked into the core).
  - `backlog_view.py` keeps only the Dashboard-specific HTML rendering (`render_html`,
    `render_detail`, `ADD_DIALOG`, `_toolbar_html`, `_sort_header`, `item_url`) and imports the new
    core module instead of duplicating its logic.
- Document a same-origin route-validation recipe (the `Host`/`Origin`/`Content-Type` check pattern
  already in `dashboard_server.py:289-365`) as a short, copyable snippet — not a hard framework
  dependency, since target servers vary in dispatch shape (`docs_dashboard.py`'s plain
  `http.server`, mermaid-graph's `ThreadingHTTPServer`) — so a new integration starts from a
  known-correct check instead of re-deriving (or, as flagged in 0029/0037's own text, omitting) it.
- Build the "code generator" approach (approach 1 from the Problem) as a small scaffold tool, e.g.
  `Tools/dashboard/scaffold_backlog.py`, that:
  - Copies `backlog_core.py` verbatim, plus the route-validation snippet and `ADD_DIALOG`'s field
    set as a template, into a caller-supplied target path — no cross-repo import, satisfying 0029's
    own "must stay standalone" constraint while still removing the "reimplement from scratch" cost
    the Problem names.
  - Refuses (or clearly warns) rather than silently overwriting when the target path already has a
    file there, so a second run can't clobber a project's own customizations.
  - Emits a short checklist of what's still owed by hand (the tab/panel UI and its routes), since
    0029 (single-page master-detail) and 0037 (toggle-panel) already show the UI shape genuinely
    differs per host tool — the scaffold standardizes the data/validation layer, not the per-project
    UI.
- For the same-repo case (0037-style), `backlog_core.py` stays directly importable via `sys.path`,
  same as `backlog_view.py` is today — the module split in the first step is the only change needed
  there.
- Re-point `backlog_view.py` and `dashboard_server.py`'s existing calls at `backlog_core` so the
  Dashboard itself is the first and reference consumer of the split, keeping "mirror the way the
  current backlog for the dashboard works" literally true rather than a second, divergent copy.
- Move `backlog_view.py`'s current logic-level tests in
  `Tools/dashboard/tests/test_dashboard_views.py` to exercise `backlog_core` directly, and add tests
  for the scaffold tool (fresh target, existing-file collision).
- Document the mechanism — what `backlog_core.py` provides, how to run the scaffold tool, the
  route-validation recipe to pair with it — in a short `Tools/dashboard/README` section or a new
  `Rules/` file, and update [[0029]] and [[0037]]'s own text (or leave a follow-up note on each) to
  point at this mechanism instead of their originally-planned from-scratch reimplementation / direct
  `backlog_view.py` import.
- Register the new scaffold tool in `Tools/governance/capabilities.json` (it writes files into
  another project's tree) with an accurate `kind` and `human_judgment` entry.

## Acceptance criteria

- `Tools/dashboard/backlog_core.py` exists, imports nothing beyond the stdlib (no `retro_page` or
  any Dashboard-rendering import), and exposes `read_item`/`create_item`/`disregard_item`/
  `remove_item`/`PRIORITIES`/`EFFORTS`/`LANES` with behavior identical to today's
  `backlog_view.py` — same validation errors, same file format written.
- `backlog_view.py` imports from `backlog_core` instead of duplicating the logic, and the
  Dashboard's existing Backlog tab (list, detail, create, disregard, remove) behaves identically —
  confirmed by `test_dashboard_views.py`'s backlog tests passing with only import-level changes,
  not behavior changes.
- Running the scaffold tool against a scratch target directory produces a working, standalone
  `backlog_core.py` with zero AIAgentCoreRules-specific imports — verified by executing the copied
  file's `read_item`/`create_item` in isolation, with no `sys.path` reference back to this repo.
- The scaffold tool's output includes the same-origin route-validation recipe, matching
  `dashboard_server.py`'s existing `Host`/`Origin`/`Content-Type` check shape.
- Running the scaffold tool a second time against a target path that already has the file refuses
  or clearly warns instead of silently overwriting — verified directly.
- New tests cover `backlog_core.py`'s functions directly and the scaffold tool's copy behavior
  (fresh target, existing-file collision), runnable via the existing
  `python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'`.
- A short doc (`Tools/dashboard/README` section or a new `Rules/` file) describes the mechanism and
  how to use it for a new microserver backlog tab.
- `Tools/governance/capabilities.json` has an entry for the new scaffold tool with an accurate
  `kind` and `human_judgment` description.

## Resolution

Built as planned (approach 2, core-module split, plus approach 1, the scaffold tool), 8 files
changed/added, no lane escalation needed.

- `Tools/dashboard/backlog_core.py` (new): the stdlib-only split-out of `backlog_view.py`'s
  file-format logic — `ITEM_NAME`/`METADATA`/`STATUS_LINE`/`SKIPPED`/`SLUG_INVALID`/
  `NUMBER_PREFIX`, `PRIORITIES`/`EFFORTS`/`LANES`, `read_item`/`create_item`/`disregard_item`/
  `remove_item`/`_slugify`/`_next_number`/`_rewrite_status` — moved verbatim, no `retro_page` or
  any other non-stdlib import.
- `Tools/dashboard/backlog_view.py`: now imports `backlog_core` and keeps only
  `render_html`/`render_detail`/`ADD_DIALOG`/`_toolbar_html`/`_sort_header`/`item_url` — the
  Dashboard-specific HTML.
- `Tools/dashboard/dashboard_server.py`: the five backlog route handlers
  (`_handle_backlog`, `_handle_implement_backlog`, `_handle_create_backlog_item`,
  `_handle_disregard_backlog`, `_handle_remove_backlog`) now call `backlog_core.read_item`/
  `create_item`/`disregard_item`/`remove_item` directly instead of going through
  `backlog_view`; `backlog_view.render_detail`/`item_url` calls are unchanged. This makes the
  Dashboard itself the first and reference consumer of the split, per the Build section's intent.
- `Tools/dashboard/scaffold_backlog.py` (new): `scaffold(target)` copies `backlog_core.py`
  verbatim plus two generated files — `same_origin_check.py` (the `Host`/`Origin`/
  `Content-Type` route-validation recipe matching `dashboard_server.py`'s own backlog routes,
  written as a snippet to adapt, not a module to import, since dispatch shape varies per
  project) and `backlog_add_fields.py` (the Add-item field set/option sets, mirroring
  `ADD_DIALOG`) — into a caller-supplied target directory. Refuses and writes nothing if any of
  the three files already exist there (`FileExistsError` naming every collision), and prints a
  by-hand checklist (panel/tab UI, routes, Add form) afterward. CLI: `python3
  Tools/dashboard/scaffold_backlog.py <target>`.
- `Tools/dashboard/tests/test_backlog_core.py` (new): the logic-level tests moved out of
  `test_dashboard_views.py`, now exercising `backlog_core` directly, plus a new
  `read_item` rejection test for unknown filename shapes.
- `Tools/dashboard/tests/test_dashboard_views.py`: `BacklogViewTests` trimmed to rendering only
  (`render_html`/`render_detail`), building fixtures via `backlog_core.read_item`.
- `Tools/dashboard/tests/test_scaffold_backlog.py` (new): fresh-target copy (file set, verbatim
  content match), existing-file collision refusal (nothing written, pre-existing content
  untouched), the copied module actually running standalone in a subprocess with no
  `AIAgentCoreRules`/`Tools/dashboard` path reference, and the CLI's nonzero exit on collision.
- `Tools/dashboard/README.md`: new "Standardized backlog mechanism" section documenting the
  split and the scaffold tool's usage/output/checklist.
- `Tools/governance/capabilities.json`: added `dashboard.backlog_core` (`deterministic`) and
  `dashboard.scaffold_backlog` (`explicit-write`, since it writes into another project's tree);
  updated `dashboard.backlog_view`'s `human_judgment` to reflect it is now rendering-only.
- Left a "Follow-up note" section (not a rewrite) on [[0029]] and [[0037]] pointing at
  `backlog_core.py`/`scaffold_backlog.py` instead of their originally-planned from-scratch
  reimplementation (0029) / direct `backlog_view.py` import (0037). Both items are still Open
  and unimplemented, so this is a pointer for whoever picks them up next, not a plan rewrite.

Verified: `python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'` — 122 tests
pass (up from 117; net +5 after moving 6 logic tests and adding 1 read_item test to
`test_backlog_core.py`, and adding 5 scaffold tests). `python3
Tools/setup/validate_capabilities.py` reports no drift for any file this item touched (the
tool's other pre-existing MISSING rows are unrelated to this item and were not introduced by
it). `backlog_view.render_html()` run against a scratch copy of this repo's real `Backlog/`
tree (never the original) confirms the served HTML is unchanged in shape
(`data-table="backlog"`, the toolbar, row counts). The scaffold tool was run twice by hand
against a scratch target: first run writes all three files and prints the checklist; second
run refuses with every colliding filename named and a non-zero exit, writing nothing.
