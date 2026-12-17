# Add a backlog tab similar to the dashboard one to `AndreaTools — DocumentsAndPlans microserver`

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

## Problem
Add a backlog tab similar to the dashboard one to `AndreaTools — DocumentsAndPlans microserver`

Confirmed against the live tools: the microserver is
`/Users/aramirez/Documents/Projects/AndreaTools/Tools/docs_dashboard.py` (~545 lines, a plain
stdlib `http.server` process, single-page: one `<main>` with a client-side-switched `.tab-panel`
per tab, today just "Action Items" plus one tab per `DocumentsAndPlans/*.md` doc,
`render_page()`/`PAGE_JS`). It has no concept of a Markdown-file backlog at all — its only
structured-item store is `DocumentsAndPlans/action_items.json` (`REQUIRED_ITEM_FIELDS`: `id, name,
section, tldr, benefit, industry_example, resources, full_description, done`), read/written by
`load_items`/`set_item_done`. `Backlog/0028` already added (not yet built) a "Research More
Subjects" intake into that same JSON/Action-Items tab — a different, narrower thing from this item,
which asks for the *other* dashboard concept: a dedicated Backlog tab modeled on this repo's own
`Tools/dashboard/backlog_view.py` (one Markdown file per item, `Priority`/`Effort`/`Lane`/`Status`
front-matter lines, `## Problem`/`## Build`/`## Acceptance criteria` body, a numbered-slug filename
under a `Backlog/` directory). AndreaTools has no `Backlog/` directory, no governance/capabilities
registry, and no test suite for `docs_dashboard.py` today — none of those exist to extend, only to
add alongside the Markdown-based pattern this repo already uses in `Tools/dashboard/backlog_view.py`
(`read_item`, `create_item`/`_next_number`/`_slugify`, `disregard_item`, `remove_item`,
`ADD_DIALOG`) and `Tools/dashboard/dashboard_server.py` (`_handle_create_backlog_item`,
`_handle_disregard_backlog`, `_handle_remove_backlog`, `_handle_implement_backlog`,
lines 289-365).

Two things differ deliberately from a straight port: (1) `docs_dashboard.py` is a single
server-rendered page with client-side tab switching (no `/backlog?item=` sub-page or iframe, the
way `backlog_view.render_html`/`render_detail` work in this repo) — the Action Items tab already
shows the right shape to copy (a list + an inline detail panel, both driven by one JSON blob
embedded in the page and re-rendered by `PAGE_JS`), so the new Backlog tab should follow that same
master-detail-in-one-page pattern, not the iframe/sub-page one. (2) `docs_dashboard.py`'s own
docstring is explicit about staying standalone — modeled on this repo's dashboard views but never
importing across repos — so the new Backlog logic (item read/create/disregard/remove, slugify,
numbering) needs its own local implementation in `docs_dashboard.py`, reusing only what's already
local there (`render_markdown`, the `_write_launcher`/`_spawn_terminal` osascript mechanism if an
"Implement" launch is included) rather than importing `backlog_view.py` itself.

Also worth flagging: `docs_dashboard.py`'s existing POST routes (`/api/complete`, `/api/investigate`)
only check a request-size cap (`0 < length <= 4096`) — unlike this repo's own backlog routes
(`dashboard_server.py:289-365`), which also check `Host`/`Origin`/`Content-Type` before acting.
`Backlog/0028` already flagged this same gap for its own new route; this item's new routes
(especially the destructive `remove`) should not be left a weaker-validated outlier either.

## Build

- Add a `Backlog/` directory convention to `docs_dashboard.py`: `REPO_ROOT / 'Backlog'`, alongside
  the existing `DOCS_DIR`/`ITEMS_PATH` constants.
- Port the Markdown-item logic from `Tools/dashboard/backlog_view.py` into `docs_dashboard.py` as
  local functions (no cross-repo import, matching how `investigate_item` was reimplemented rather
  than imported): `read_item` (parse `# Title`, the `- **Priority/Effort/Lane/Status:**` metadata
  block, and the body), `create_item` (validate title/description/priority/effort/lane against the
  same `PRIORITIES`/`EFFORTS`/`LANES` tuples, `_next_number`/`_slugify`, write
  `Backlog/NNNN_slug.md` with `Status: Open`), `disregard_item` (rewrite `Status` to `Skipped`
  in place, refusing an already-closed item), and `remove_item` (delete the file, refusing unless
  the item is already `Skipped`) — same validation rules as `backlog_view.py:20-118`, since this is
  the same file format and the same non-destructive-then-destructive two-step the dashboard already
  relies on.
- Render each item's `## Problem`/`## Build`/`## Acceptance criteria` body with the module's own
  `render_markdown()` (already handles headings, lists, tables, inline emphasis) instead of adding
  a second Markdown renderer — `docs_dashboard.py` already has everything the detail view needs.
- Add a "Backlog" tab following the Action Items tab's existing structure
  (`render_page()`'s `tab_ids`/`tab_buttons`/`panels` and `PAGE_JS`'s `renderActionList`/
  `renderActionDetail` pair): a list panel (one row per `Backlog/*.md`, title + Priority pill +
  Status pill, grouped or sorted the way `action-list`'s `section-heading` groups items today) and
  an inline detail panel showing the rendered body plus Disregard/Remove controls, both driven by
  one embedded JSON blob of items (mirroring `action-items-data`) so no sub-page or iframe is
  needed.
- Add an "add" dialog mirroring `backlog_view.ADD_DIALOG`'s fields (title, description, Priority/
  Effort/Lane selects with the same three option sets) placed near the Backlog tab's header, same
  shape as the existing per-tab header controls.
- Add `POST /api/create-backlog-item`, `/api/disregard-backlog`, and `/api/remove-backlog` routes
  to `do_POST`, matching `docs_dashboard.py`'s existing route-dispatch shape
  (`do_POST`'s path allow-list, length-capped JSON body read, `(ValueError, TypeError, OSError,
  RuntimeError)` caught and returned as `{'error': ...}` with status 400) but adding the same
  `Host`/`Origin`/`Content-Type` same-origin check `dashboard_server.py`'s backlog routes use
  (`dashboard_server.py:290-294` et al.), since `remove` is destructive and should not be a
  weaker-validated outlier next to this repo's equivalent routes — apply the same check to
  `Backlog/0028`'s planned `/api/add-subject` route too if that item lands first.
- Do not add an "Implement" launch button for this pass unless it's trivial to wire onto the
  existing `_spawn_terminal`/`AGENTS` mechanism already used by `/api/investigate` — the Problem
  only asks for a backlog tab, not a launch-an-agent-to-implement-it flow; keep this item scoped to
  list/create/disregard/remove.
- Scope this entirely to the AndreaTools repo (`Tools/docs_dashboard.py` and its control
  script/static assets) — no changes to AIAgentCoreRules' own `Tools/dashboard/backlog_view.py` or
  `dashboard_server.py` are needed or in scope.

## Follow-up note (from Backlog 0039)

`Backlog/0039` split `Tools/dashboard/backlog_view.py`'s file-format logic into a new,
stdlib-only `Tools/dashboard/backlog_core.py` and shipped `Tools/dashboard/scaffold_backlog.py`,
which copies that module (plus a same-origin route-validation recipe and the Add-item field
template) verbatim into a target directory — no cross-repo import, satisfying this item's own
"must stay standalone" constraint. Before hand-reimplementing `read_item`/`create_item`/
`disregard_item`/`remove_item` locally in `docs_dashboard.py` as originally planned above, run
`python3 Tools/dashboard/scaffold_backlog.py <target>` from this repo and adapt the copied
`backlog_core.py`/`same_origin_check.py`/`backlog_add_fields.py` instead.

## Acceptance criteria

- A new "Backlog" tab appears alongside "Action Items" and the per-doc tabs; it lists every
  `Backlog/*.md` item with its title, Priority, and Status, and selecting one shows its rendered
  Problem/Build/Acceptance-criteria body in an inline detail panel (no sub-page or iframe).
- Submitting the add dialog with a title, description, and Priority/Effort/Lane writes a new
  `Backlog/NNNN_slug.md` with `Status: Open` and a unique, non-colliding number — confirmed by
  adding two items back to back — and it appears in the tab's list on refresh without a server
  restart.
- Clicking Disregard on an open item sets its `Status` to `Skipped` in place and the file is not
  deleted; clicking Remove is only possible on an already-`Skipped` item and permanently deletes
  the file; attempting either on an item that doesn't meet that precondition is refused with a
  clear error instead of silently succeeding.
- The three new POST routes enforce the same request-size cap already used by
  `docs_dashboard.py`'s existing POST routes, plus a same-origin (`Host`/`Origin`/`Content-Type`)
  check matching this repo's own backlog routes — verified by a request missing or mismatching
  those headers being rejected with 403 rather than acting.
- No files under AIAgentCoreRules' `Tools/dashboard/` are modified by this change.
- New tests cover `read_item`/`create_item`/`disregard_item`/`remove_item` and the three new routes
  (success path, the disregard/remove precondition refusals, and the same-origin rejection).
