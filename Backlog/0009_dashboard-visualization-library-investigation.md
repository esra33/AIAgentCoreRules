# 0009 — Investigate richer visualization libraries for the dashboard

- **Priority:** Low
- **Effort:** Small
- **Lane:** investigation
- **Status:** Resolved — see [Resolution](#resolution) below. Shipped on
  `feature/backlog_implementation` (`1006d22`, merged `3a1d30a`): React Flow via a pinned
  CDN-ESM import map, no build step.
- **Depends on:** 0001 (the Governance tab built there is the concrete baseline to compare
  against — ship it vanilla first, then use this investigation to decide if it's worth outgrowing)

## Problem

`Tools/dashboard/` (`/start-dashboard`) is a zero-build stdlib Python HTTP server: each tab is a
`render_html(repo_root)` function returning a plain HTML string, served by
`Tools/doc-review/review_server.py`'s shared page shell, styled with a small shared
`static/review_ui.css` and a handful of vanilla-JS click handlers in `static/review_ui.js`. There
is no JS framework, no bundler, no `node_modules`, anywhere in this repo today.

The sibling project JF has a structurally similar need already solved differently:
`Tools~/flow_views/` is a separate Vite + React SPA ("Flow Views") with 12 tabs, each pairing a
Python/Node data-builder script (writes JSON to `public/data/`) with a lazy-loaded React
component. Its Governance tab in particular (`Tools~/flow_views/src/Governance.jsx`) renders an
interactive node-graph (`@xyflow/react`) — client → policy → decision-bucket → rule → example —
with auto-layout, pan/zoom, and click-through detail panels.

Backlog 0001 (the blocking governance hook) adds a Governance tab to AIAgentCoreRules's own
dashboard, deliberately built vanilla (plain HTML/CSS/JS, reusing `.dash-table`/`.dash-pill`) —
see that item's direction notes for why: the v1 policy is a small, flat, Bash-only rule set with
no multi-client routing or scenario-coverage matrix, so it doesn't yet have the graph topology
that would justify a layout engine. That was a "not yet," not a "never" — this item is the
follow-up to actually evaluate the question on its own merits rather than leaving it assumed.

This repo should not treat "we've never used npm here" as a reason to avoid it — a new
dependency or build step is worth taking on when the problem genuinely calls for it. This
investigation exists to make that call deliberately, with evidence, rather than by default in
either direction.

## Questions to answer

- Once a dashboard tab's data has real graph topology (e.g. multiple clients/rule-routing, a
  scenario-coverage matrix, or another tab candidate with similar shape — not just a flat rule
  list), does a graph-layout library measurably improve clarity/usability over hand-laid-out
  HTML/CSS/SVG? Use the vanilla Governance tab from 0001 as the concrete baseline to compare
  against, not a hypothetical.
- What would it cost to introduce a build step into `Tools/dashboard/`: a `package.json`/lockfile,
  a build command before `/start-dashboard` can serve the tab, how a Python stdlib server would
  embed a Vite-built bundle (iframe? static build output served as a file? something else?), and
  ongoing maintenance (dependency updates, Node version pinning) relative to the rest of this
  repo's Python-only tooling.
- Is React Flow the right tool even if the answer is "yes, use a library"? Survey at least one or
  two lighter alternatives that don't require a full React/Vite stack (e.g. a no-build
  graph-drawing library usable via a plain `<script>` tag/CDN import, which would fit this repo's
  existing zero-build convention much more cheaply than adopting React) before defaulting to
  React Flow just because JF already uses it.
- Would a chosen library change how other tabs are built, or stay isolated to tabs that actually
  need it (i.e., does adopting this fragment the dashboard into "vanilla tabs" + "JS-framework
  tabs," and is that an acceptable split)?

## Acceptance criteria

- A short written recommendation (Investigation Mode output — a document, not code): adopt /
  don't adopt (yet), which library if adopting, and what triggering condition (not just "when it
  feels complex") would justify revisiting this again later if the recommendation is "not yet."
- The recommendation is grounded in the actual vanilla Governance tab built in 0001, not purely
  hypothetical comparison.

## Resolution

Adopted: **React + `@xyflow/react` (React Flow), loaded via a pinned CDN-ESM import map** —
no bundler, no `package.json`, no `node_modules`, no Node dependency added to
`Tools/setup/install.py`. The browser fetches React, `@xyflow/react` and `@dagrejs/dagre`
straight from esm.sh/jsdelivr at page load (`graph_view.py`'s `head_extra()`), the same way the
shared page shell already loads `marked`/`mermaid`/`svg-pan-zoom` via plain `<script src>` tags —
just `type="module"` + an import map instead of a UMD global. `static/graph_react.js` replaces
the hand-rolled layered-column SVG layout in `static/review_ui.js` with a real dagre auto-layout
pass and React Flow's own pan/drag/zoom/minimap.

Explicitly rejected: a parallel Vite+React SPA mirroring JF's `Tools~/flow_views/` pattern. That
would mean a second server process/port, its own `package.json`/lockfile, and a new
Node-prerequisite convention this installer doesn't have today (confirmed: `install.py` only
assumes stock `python3`). Disproportionate to this dashboard's single-process, multi-tab
architecture for the one tab that needs it — and would fragment the dashboard into "vanilla
tabs" + "separate app" rather than "vanilla tabs" + "one CDN-loaded tab," which the questions
above flagged as a real risk to weigh.

The decision to invest now (rather than defer again) was the engineer's call: the dashboard is
expected to move toward more interactive/rich graphs generally, not just for this one tab, so
the cost of a real graph library is worth taking on ahead of the next tab that needs it, not
only once one does.

Trigger for revisiting *this* decision again: if a future tab needs the CDN-ESM approach's
ceiling — e.g. offline/no-network use, bundling/code-splitting, or genuinely heavy per-tab
JS that outgrows a single import-map-loaded module — re-evaluate the parallel-Vite-app option
this item rejected, rather than stacking more CDN modules indefinitely.
