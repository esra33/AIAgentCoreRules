# Dashboard

A single local server that visualizes this repo's own internal mechanisms — one tab per
system — built on the same page shell, tab/panel switching, mtime-poll live refresh and static
asset serving as the [[12_DocReview|doc-review preview server]]. Unlike the preview server, only
one instance is ever allowed to run: a second launch refuses and reports the running instance
instead of reusing or restarting it silently.

Code: `Tools/dashboard/` (details in its `README.md`).

## Commands

| Command | What it does |
|---|---|
| `dashboard-control.sh start` | Starts the server (detached, survives the session ending) and prints its URL, or refuses and prints the running instance's URL and PID |
| `dashboard-control.sh status` | Shows the URL, or `Stopped` |
| `dashboard-control.sh stop` | Stops the server |

If any `Tools/dashboard/*.py` file is newer than the running instance's recorded start time,
`start` stops that instance first, prints `restarted (tool code changed)`, then starts a fresh
one — the port may change, so report the URL printed after that line. Runtime PID, URL and log
live in `GitIgnoreReports/Dashboard/`. Used by [[Skills/start-dashboard/SKILL|/start-dashboard]]
and [[Skills/stop-dashboard/SKILL|/stop-dashboard]].

## Cross-project registry

The dashboard itself is framework-rooted: its `repo_root` is always the `AIAgentCoreRules`
checkout, which is correct for the Rules/Processes/Skills/Tools/Governance tabs — framework-owned
content, identical in every project. Sessions and retros are different: they're host-project-owned
data, written under whichever project the engineer was actually in (`session_lifecycle.py`'s
`reports_root()`), which is a different directory than the framework checkout whenever
`AIAgentCoreRules` is vendored into a host project via `GitIgnoreExternals/` rather than worked on
directly.

`Tools/dashboard/dashboard_projects.py` keeps a small registry at `~/.dashboard_config/projects.json`
(`{"schema_version": 1, "roots": [...]}`) of every host project this core layer has been installed
into. `Tools/setup/install.py` registers a project's root there on a successful (non-dry-run)
install, deduped by realpath; re-running install is a no-op. The Sessions & metrics and Retros
tabs aggregate `GitIgnoreReports/Sessions` across every registered root plus the framework
checkout itself (the "dogfood" case, with no registry entry of its own). `DASHBOARD_CONFIG_DIR`
overrides the registry's location — used by the tool's own tests to avoid touching a developer's
real `~/.dashboard_config`.

The Sessions tab's "Refresh paths" button (`POST /api/refresh-paths`) removes registered roots
whose directory no longer exists on disk. It only needs to prune the registry file — the
`/api/state` poll that drives every `md`-kind tab's live refresh already rebuilds each tab's HTML
from scratch every cycle and diffs by content hash (`review_server.py`'s `_tab_mtime`), so a newly
registered or pruned project surfaces on the next poll with no extra plumbing.

## Feature Review button

A header-level **Feature Review** button starts (or reuses, if already running and not stale)
this checkout's own managed [[12_DocReview|doc-review]] preview server — the same
`preview_control.py` `feature-tracker` mechanism `/start-preview-server` uses for a host
project — and opens its URL in a browser tab named `feature-review`, so a second click
re-focuses that tab instead of opening a duplicate. This is the server backlog items that
outgrow `/large-task` and move into `/feature` use for their own Progress/TDD/diagram
tracking.

## Tabs

- **Rules & tags** — every `Rules/*.md` file's `## apply:` classification (always, or on-demand
  with its loader), and `CoreTags.md`'s tag table cross-referenced with a per-rule-file usage
  count.
- **Processes & routing** — `MetaRouter.md`'s `mode_fork`, `routing` and `commands` blocks, and
  each `Processes/*.md` file's embedded YAML block count.
- **Skills & commands** — every `Skills/*/SKILL.md`'s frontmatter, cross-referenced against
  `MetaRouter.md`'s `commands:` block and [[08_Commands|08_Commands.md]], flagging any command
  missing from one of the three.
- **Sessions & metrics** — the most recent `GitIgnoreReports/Sessions/*/session.json` entries
  (title, project, lane, work type, inaccuracies, iterations) and active features from
  `session_lifecycle.py features --json`. Aggregated across every project in the dashboard's
  cross-project registry (see below), not just the AIAgentCoreRules checkout itself. A "Refresh
  paths" button prunes registered projects that no longer exist on disk.
- **Retros** — master-detail: one row per session with a `retro.md` (any registered project, not
  just this checkout), newest first, with a green "done" or yellow "N pending" pill from
  `retro_page.statuses()` and a Project column naming which one it came from. Clicking a row loads its
  `retro.html` into an inline iframe next to the list (served from `/retro?folder=<id>` so the
  page's Implement buttons can call back into this same server) instead of navigating away; the
  most recent retro is preselected, and the title link still opens it in a new tab too.
  "Implement" (per pending proposal) and "Implement all" open a new terminal through Terminal.app
  on macOS or `x-terminal-emulator` on Linux Mint and run the project's preferred coding agent,
  `claude --model haiku` or `codex`,
  detected from `CLAUDE.md`/`AGENTS.md` presence at the project root, falling back to the
  session's own recorded `agent` field — against that proposal's text. Opened as a bare file
  outside the dashboard, the same buttons fall back to copying the equivalent command to the
  clipboard, since a `file://` page can't spawn a terminal. `/end-session`'s `open` command
  prefers handing off to an already-running dashboard instead of opening that bare file in the
  first place (`?tab=Retros&folder=<name>`, preselecting the row), falling back to the file only
  when no dashboard is running. A header-level **Compile meta retro** button (`POST
  /api/compile-meta-retro`) spawns a single, model-pinned agent session covering every currently
  open proposal across *every* registered project — uncapped by this tab's own 50-session table
  limit — with a prompt to consolidate/dedupe/flag-conflicts, delegate each surviving proposal to
  its own subagent, and mark resolved ones via `retro --mark`; the dashboard process itself never
  touches a `retro.md`. Distinct from `/generate-meta-review`'s own periodic, engineer-run
  session-cost audit (`Processes/MetaReview.md`) — same underlying `retro_page.py` data, different
  cadence and scope.
- **Backlog** — master-detail list of `Backlog/*.md` items (same row-click-into-iframe pattern as
  Retros), with a priority column and a status pill (green once closed). A "+ New backlog item"
  button opens a dialog (title, description, Priority/Effort/Lane) with two submit actions:
  **Submit** writes a minimal `Backlog/NNNN_slug.md` with `Status: Open`, and **Compliment Using
  AI** does the same, then also opens a terminal running the configured coding agent to research
  the idea and flesh out Build/Acceptance-criteria sections. Each open item's detail panel has
  **Implement** (same terminal-spawn pattern as Retros' proposals) and **Disregard**, which
  rewrites only the `Status:` line to `Skipped` — non-destructive, the file and its history stay.
  A skipped item's detail panel instead shows **Remove**, which permanently deletes the file; it
  only ever appears once an item is already skipped, so a single click can't destroy an item that
  was never reviewed first. `POST /api/create-backlog-item`, `/api/disregard-backlog` and
  `/api/remove-backlog` all guard on the same Host/Origin/Content-Type check as `/api/config`.
- **Tools manual** — every `Tools/by-domain/*/README.md` entry plus `command_catalog.py`'s
  routed tools, each with a lazy, click-triggered `--help` fetch.
- **Governance** — `Tools/governance/policy.json`'s deny/ask rules, replayed live through
  `policy_engine` against their own hit/miss examples, cross-referenced with recent
  `audit.py` decision outcomes and timestamps per rule.
- **Routing + Governance graph** — a node/edge graph combining `MetaRouter.md`'s
  `mode_fork`/`routing` tables with `policy.json`'s deny/ask rules. Routing and governance are
  independent axes over the same request — routing decides which rule/process files load based
  on what the task looks like, governance intercepts every Bash tool call regardless of which
  mode or routing path produced it — and the graph exists to show the one place they meet: any
  Bash call funnels through the same governance choke point no matter the lane. Click a node to
  highlight its connections and open a detail panel; filter by name; pan/zoom.

Each tab is pre-rendered server-side HTML passed through as if it were markdown source — the
same trick the doc-review preview's own Home tab uses — so most tabs need no client-side script
at all. The Tools manual tab's `--help` click handler (`static/review_ui.js`) is one exception;
the graph tab is the other, and reads its data from a `<script type="application/json">` island
embedded in its own tab content (survives the page shell's `innerHTML` assignment where an actual
`<script>` tag would not run) and hands it to `static/graph_react.js`, which mounts a real
[React Flow](https://reactflow.dev) graph (dagre layout, real pan/drag/zoom, minimap) loaded via
a pinned **CDN-ESM import map** — no bundler, no `package.json`, no Node dependency added
anywhere in this repo or its installer; only that one tab needs network access to load. See
`Backlog/0009_dashboard-visualization-library-investigation.md` for the decision record.

## Tests

```bash
python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
```

---

← [[19_Deimagify|Deimagify]] · [[00_Overview|Overview]] · [[21_DocDrift|Doc Drift Tool]] →

## Report presentation

The Sessions tab labels work type and session state with pills. Active feature status uses the same palette. In progress means no end time was recorded.
