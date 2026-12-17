# Add filters and sorting mechanisms to the backlogs

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

## Problem
Add filters and sorting mechanisms to the backlogs:
Dashboard
Any future backlog controllers made (we may want to standardize how to do them so that it is easier to implement moving on)

Confirmed against the live tool: the Dashboard's Backlog tab is `Tools/dashboard/backlog_view.py`
(`render_html`, `:157-188`), a stdlib-only, server-rendered `<table class="dash-table">` with one
`<tr class="retro-row backlog-row">` per `Backlog/*.md` file, always sorted by filename (i.e. item
number) ascending via plain `sorted(...)` (`:160`). It shows only three columns today — Item,
Priority, Status — and has no Effort or Lane column, no text filter, no per-column sort, and no
"All/Open/Closed" view toggle; a closed (`Resolved`/`Skipped`) item stays in the same flat list as
an open one, distinguished only by its status pill color. There is no embedded JSON blob the way
`sessions_view`/`retros_view`'s tabs sometimes use — the detail panel is a same-origin `<iframe>`
pointed at `/backlog?item=...` (`backlog_view.item_url`), not a client-side re-render — so any
filter/sort has to operate on the already-rendered `<tr>` rows in place, not by re-rendering from a
data blob.

There is no existing precedent for a sortable/filterable plain HTML table anywhere in this repo's
tooling. The closest relative is `Tools/dashboard/graph_view.py`'s `rg-search` text input
(`:206`), but that filters a React Flow node graph through React-specific state
(`static/graph_react.js:210`) — not reusable for a stdlib-rendered `<table>`. `static/review_ui.js`
(already loaded by both the Dashboard list page and `backlog_view.render_detail`'s standalone
detail page) and `static/review_ui.css` are the shared, framework-free files any new behavior
belongs in.

On "any future backlog controllers": two are already identified elsewhere in this backlog and
both read/write the *same* `Backlog/NNNN_slug.md` Markdown convention (`Priority`/`Effort`/`Lane`/
`Status` metadata lines) that `backlog_view.py` defines, but neither imports it —
Backlog 0029 explicitly reimplements `read_item`/`create_item`/etc. locally in a different repo's
`docs_dashboard.py` to stay standalone, and Backlog 0020 is a different data shape (features, not
Markdown backlog items) entirely. Given that, "standardize" here cannot mean a shared Python
function — it means a markup/behavior convention (a `data-table="backlog"` table with documented
`data-*` row attributes and `data-sort-key` header buttons) that a future port can copy verbatim
into its own vanilla JS, the same way 0029 already copies `backlog_view.py`'s file-format
constants without importing the module.

## Build

- Add `Effort` and `Lane` columns to `backlog_view.render_html`'s table (`:184`, alongside the
  existing Item/Priority/Status/New-tab columns), since both are already parsed into
  `item['metadata']` (`read_item`, `:29`) but never surfaced in the list view today.
- Add `data-title`, `data-priority`, `data-effort`, `data-lane`, and `data-status` attributes to
  each `<tr class="retro-row backlog-row">` (`:174`), sourced from the same `item` dict already
  built per row, so client-side JS can filter/sort/reorder the existing rows without re-parsing
  rendered text or needing a second JSON blob.
- Add a toolbar above the table: a `<input type="search">` free-text filter over `data-title`
  (mirroring `graph_view.py`'s `rg-search` placeholder/behavior pattern, `:206`, adapted to a
  plain table instead of a node graph) plus four `<select>` filters — Priority, Effort, Lane,
  Status — each defaulting to "All" with options drawn from `backlog_view.PRIORITIES`,
  `EFFORTS`, `LANES`, and the existing open/closed split (`item['closed']`) respectively.
- Make the Priority/Effort/Lane/Status `<th>` cells sortable: wrap each header's text in a
  `<button type="button" class="dash-sort" data-sort-key="priority">` (etc.), toggling
  `aria-sort="ascending"/"descending"` on click; keep Item (title) sortable the same way for
  symmetry even though it is already the default order.
- Implement the actual filter/sort/reorder logic as one small, generic function added to
  `static/review_ui.js` — e.g. `initSortableFilterableTable()` — keyed purely off
  `data-table="backlog"` on the `<table>`, the row `data-*` attributes, and the header
  `data-sort-key` attributes, with no reference to `backlog_view.py` internals. This is the
  concrete form of "standardize": a future controller (0029's AndreaTools port, or any other
  Markdown-backlog-style table) opts in by emitting the same markup shape and loading this same
  JS file (or copying the one function, consistent with 0029's own no-cross-repo-import
  constraint), rather than re-deriving its own filter/sort code from scratch.
- Sort Priority and Effort by their defined rank order (`PRIORITIES = ('High', 'Medium', 'Low')`,
  `EFFORTS = ('Small', 'Medium', 'Large')`), via a small rank lookup mirrored in JS — not
  alphabetically, which would misorder both (`High` < `Low` < `Medium` alphabetically). Sort
  Item/Lane/Status alphabetically.
- Update filtering/sorting to act by hiding (`hidden` attribute) and reordering (`insertBefore`)
  the existing `<tr>` elements in place — no table re-render, no network request, and the
  detail `<iframe>`'s currently-open item is left alone (a filtered-out row only disappears
  visually; it does not change which item is shown in the panel).
- Update the `<h2>Backlog (%d)</h2>` header (`:182`) to show "Backlog (N of M)" while any filter
  is active and the plain "Backlog (N)" when none is, so a narrowed view is distinguishable from
  an empty backlog.
- Add a "Reset" control that clears the text input and all four selects back to their defaults
  and restores the original (unsorted-by-user, filename-order) row order.
- No new POST routes, no server-side filtering/sorting, and no `Tools/governance/capabilities.json`
  changes — this is read-only client-side presentation over data the page already renders, not a
  new write path or action.

## Acceptance criteria

- The Backlog tab's table shows Effort and Lane columns alongside the existing Item/Priority/
  Status columns, for every row.
- Typing in the filter text box narrows the visible rows to those whose title matches, live, with
  no page reload or network request.
- Choosing a non-"All" value in the Priority, Effort, Lane, or Status dropdown shows only matching
  rows; combining two or more filters narrows to their intersection — confirmed with a seeded
  backlog covering at least one item per Priority/Effort/Lane combination plus one closed
  (Skipped or Resolved) item.
- Clicking a sortable column header reorders the currently visible rows by that column, toggling
  ascending/descending on repeated clicks; Priority and Effort sort by High/Medium/Low and
  Small/Medium/Large rank order rather than alphabetically — verified with a fixture whose
  insertion order would produce a different result under plain alphabetical sort.
- Clicking "Reset" clears every filter and restores the original filename-ordered row list.
- The header count reads "N of M" while a filter narrows the list and reverts to the plain count
  once filters are cleared.
- The detail panel's currently displayed item is unaffected by filtering/sorting — it only ever
  changes when a row's "Open"/inspect control is clicked.
- `Tools/dashboard/tests/test_dashboard_views.py`'s existing backlog tests still pass, plus new
  tests asserting `render_html`'s output includes the new Effort/Lane columns, the per-row
  `data-*` attributes, the filter toolbar, and the sortable header buttons for a non-empty
  backlog (the JS filter/sort/reorder behavior itself is outside this repo's Python test suite
  and should be confirmed by hand in a running `/start-dashboard` session).
- The new `initSortableFilterableTable()` helper in `static/review_ui.js` is generic over
  `data-table`/row `data-*`/header `data-sort-key` attributes, with no `backlog_view.py`-specific
  logic, so a future backlog-style controller (e.g. Backlog 0029) can adopt the same table markup
  and reuse or copy this function instead of writing its own.

## Resolution

Built as planned, no lane escalation needed (stayed within `backlog_view.py`,
`static/review_ui.js`, `static/review_ui.css`, and the test file — 4 files).

- `Tools/dashboard/backlog_view.py`: `render_html` now emits Effort/Lane `<td>`s, per-row
  `data-title`/`data-priority`/`data-effort`/`data-lane`/`data-status` attributes (`data-status`
  is the existing `item['closed']` open/closed split, not the raw status string), a
  `_toolbar_html()` toolbar (`data-table-toolbar="backlog"`, a `data-filter-text="title"` search
  box, four `data-filter-field` selects populated from `PRIORITIES`/`EFFORTS`/`LANES` plus a
  fixed Open/Closed pair), and `_sort_header()` buttons (`data-sort-key`, with
  `data-sort-order="High,Medium,Low"` / `"Small,Medium,Large"` on Priority/Effort so JS ranks
  instead of alphabetizing). The `<h2>` carries `data-table-count="backlog"
  data-count-label="Backlog"` so JS can rewrite "Backlog (N)" to "Backlog (N of M)" without the
  Python side knowing about filtering.
- `Tools/dashboard/static/review_ui.js`: added `initSortableFilterableTable()`, generic over
  `data-table` + row `data-*` + header `data-sort-key`/`data-sort-order`, wired to any
  `data-table-toolbar`/`data-filter-text`/`data-filter-field`/`data-table-reset` found nearby. It
  hides non-matching rows (`hidden`) and reorders via `appendChild` in sorted order — no
  re-render, no network call, the detail iframe is untouched. Auto-initializes every
  `table[data-table]` on the page at module load (the page's `<script type="module">` is already
  deferred, so the DOM is parsed first). A future Markdown-backlog controller (Backlog 0029)
  reuses or copies this one function plus the markup shape; nothing here names
  `backlog_view.py`.
- `Tools/dashboard/static/review_ui.css`: `.dash-toolbar`/`.dash-select`/`.dash-sort` plus an
  `aria-sort`-driven ▲/▼ indicator; reused `.rg-toolbar`/`.rg-search`/`.rg-panel-toggle` as-is
  since they carry no graph-specific behavior.
- `Tools/dashboard/tests/test_dashboard_views.py`: added cases asserting the Effort/Lane columns,
  row `data-*` attributes (including the open/closed collapse), the toolbar's filter/reset
  attributes, the rank-ordered sort headers, and the count header's label/total — all 111 tests
  pass (`python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'`).

Verified: `render_html()` run against a scratch copy of this repo's real 30-item `Backlog/`
(never the original), and separately through a live `dashboard_server.serve_dashboard()` instance
pointed at a full scratch copy of the repo — confirmed the served page (not just the Python
return value) carries the toolbar, `data-table="backlog"`, every `data-sort-key`/`data-sort-order`
pair, and "Backlog (30)". The client-side filter/sort/reorder interaction itself (typing in the
search box, clicking headers, Reset) is, per this item's own acceptance criteria, outside the
Python test suite and left for a by-hand check in a running `/start-dashboard` session.
