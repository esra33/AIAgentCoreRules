# Add shared backlog for the mermaid diagram server

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Open

## Problem
Add a shared backlog for the mermaid diagram server to use so that we can apply improvements directly on/through it keeping the work contextual

Confirmed against the live tool: "the mermaid diagram server" is `Tools/mermaid-graph/server.py`
(`Handler.do_GET`/`do_POST`/`do_PUT`), a loopback `ThreadingHTTPServer` the `launcher.py`/
`mermaid-graph.sh` CLI spins up one-per-open-`.mmd`-file (registered in
`~/.mermaid-graph/servers.json`), serving a single-page editor (`index.html`/`editor.js`/
`editor.css`) with three togglable panels — Nodes, Details, Source
(`index.html:16-18`, `editor.js:524-530`'s `toggle-*` buttons and `$("right-panel").hidden`
visibility logic). It has no persistence of its own beyond the one `.mmd` file it was started
against (`server.py`'s `snapshot`/`replace`), and no concept of a backlog today.

This repo already has exactly one canonical backlog mechanism: the `Backlog/` directory plus
`Tools/dashboard/backlog_view.py` (`PRIORITIES`/`EFFORTS`/`LANES` tuples, `read_item`/
`create_item`/`disregard_item`/`remove_item`, the `Priority`/`Effort`/`Lane`/`Status` metadata-line
format every item in this directory already follows), surfaced today only through the Dashboard's
Backlog tab (`/start-dashboard`). Because `Tools/mermaid-graph/` lives in this same repo (unlike
Backlog 0029's AndreaTools port, which is a separate repo forced to reimplement
`backlog_view.py`'s logic locally to stay standalone), the mermaid-graph server can import
`Tools/dashboard/backlog_view.py` directly — the "shared" in "shared backlog" is this: one backlog
directory and one parsing/writing module, read and written from two tools in the same repo, not a
second backlog store invented for mermaid-graph alone. "Apply improvements directly on/through it,
keeping the work contextual" reads as: while already working inside a diagram-editing session, see
and log backlog items without alt-tabbing to the separate Dashboard process.

One real constraint this surfaces: a mermaid-graph server instance is started against an arbitrary
`.mmd` path, often one that is *not* under this repo at all (the README's own "Scaffold Unity C#
from a diagram" section implies diagrams commonly live inside a host game project's `Assets/`
tree). So the backlog the panel talks to has to be resolved from `server.py`'s own install
location, not the edited diagram's location or project root.

## Build

- Add a `Backlog` toggle button to `index.html`'s header actions
  (`<button id="toggle-backlog" aria-controls="backlog-panel">`), matching the existing
  `toggle-nodes`/`toggle-details`/`toggle-source` pattern, plus a new `<aside id="backlog-panel">`
  alongside `node-browser`/`details-panel`/`source-panel`. Extend `editor.js`'s panel-toggle
  handler (`:524-530`) so `backlog-panel` participates the same way the others already do.
- In `server.py`, resolve the repo root from the script's own location
  (`Path(__file__).resolve().parents[2]`, since `Tools/mermaid-graph/server.py` is two levels
  under this repo's root) rather than from `self.server.file` (the edited `.mmd`'s path), so the
  panel still works correctly when the open diagram lives in a different project entirely.
- Add `sys.path` access to `Tools/dashboard` and import `backlog_view` directly (same repo, no
  cross-repo reimplementation the way Backlog 0029's AndreaTools port had to do) for
  `read_item`/`create_item` and the `PRIORITIES`/`EFFORTS`/`LANES` tuples.
- Add `GET /api/backlog` to `do_GET`: list every `Backlog/*.md` item (filename, title, Priority,
  Effort, Lane, Status) via `backlog_view.read_item`, returned as one JSON blob for the panel to
  render client-side — no iframe/sub-page, consistent with this editor's existing single-page,
  no-framework architecture (plain DOM updates in `editor.js`, not Cytoscape, for this panel).
- Add `POST /api/backlog` to `do_POST`, gated by the same `editor_request()` same-origin check
  (`Host`/`Origin`/`X-Mermaid-Editor`) the editor's other POST routes already use (`:128`,
  `/api/exit`, `/api/parse`, `/api/edit`). It calls `backlog_view.create_item(repo_root, title,
  description, priority, effort, lane)`, reusing its existing validation and `_next_number`/
  `_slugify` numbering to write `Backlog/NNNN_slug.md` with `Status: Open`.
- In the new panel, render the list (title + Priority/Effort/Lane/Status) and an inline detail
  view on row click (rendered body text, no need for `backlog_view.render_html`/`render_detail`'s
  dashboard-page chrome), plus an "Add" form with the same five fields as the Dashboard's
  `ADD_DIALOG` (title, description, Priority/Effort/Lane selects from the same three option sets),
  posting to `/api/backlog`.
- Out of scope for this pass: Disregard and Remove. The Problem asks to surface and log items
  contextually, not duplicate the Dashboard's full item-lifecycle controls — closing or deleting
  an item stays a Dashboard-only action (`/start-dashboard`) for now.
- Update the existing `mermaid-graph.server` entry in `Tools/governance/capabilities.json`
  (already `kind: explicit-write`) so its `human_judgment` text also covers the new backlog-item
  write path, instead of leaving the registry silent about it.

## Follow-up note (from Backlog 0039)

`Backlog/0039` split `Tools/dashboard/backlog_view.py`'s file-format logic into
`Tools/dashboard/backlog_core.py` (stdlib-only: `read_item`/`create_item`/`disregard_item`/
`remove_item`/`PRIORITIES`/`EFFORTS`/`LANES`) and re-pointed `dashboard_server.py` at it, so the
`sys.path` import this item planned (`import backlog_view` for its logic) should target
`backlog_core` instead — the same module, now without the Dashboard's own rendering
(`render_html`/`render_detail`/`ADD_DIALOG`) bundled in. No other change to this item's plan.

## Acceptance criteria

- A "Backlog" toggle button and panel appear in the mermaid-graph editor, shown/hidden the same
  way as the existing Nodes/Details/Source panels and participating in the same right-panel
  visibility logic.
- Opening the panel lists every item under this repo's `Backlog/` directory (title, Priority,
  Effort, Lane, Status) via a new `GET /api/backlog` route built on `backlog_view.read_item` —
  confirmed by starting an editor against a scratch `.mmd` file located *outside* this repo and
  seeing this repo's backlog items still listed correctly.
- Submitting the panel's Add form with a title, description, and Priority/Effort/Lane writes a new
  `Backlog/NNNN_slug.md` with `Status: Open` and a unique, non-colliding number via
  `POST /api/backlog` — confirmed by adding two items back to back — and the new item appears in
  the panel's list without restarting the editor server.
- `POST /api/backlog` is rejected (403) when the request is missing or mismatches the same
  `Host`/`Origin`/`X-Mermaid-Editor` same-origin check already enforced on the editor's other POST
  routes.
- Submitting the Add form with an invalid Priority/Effort/Lane value is rejected with a clear error
  instead of writing a malformed item.
- `Tools/governance/capabilities.json`'s `mermaid-graph.server` entry's `human_judgment` mentions
  the new backlog-item write path.
- No Disregard or Remove controls are added in this panel; closing or deleting an item remains a
  Dashboard-only action.
- New tests in `Tools/mermaid-graph/tests/` cover `GET`/`POST /api/backlog`'s success path, the
  same-origin rejection, and the invalid-metadata rejection, runnable via the existing
  `python3 -B -m unittest discover -s Tools/mermaid-graph/tests`.
