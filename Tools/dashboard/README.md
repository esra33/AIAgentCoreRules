# Dashboard

A single local server that visualizes this repo's own internal mechanisms — one tab per
system, built on the same page shell, tab/panel switching and mtime-poll live refresh as the
doc-review preview server (`Tools/doc-review/review_server.py`). Unlike the preview server,
only one instance is ever allowed to run: a second `start` refuses and reports the running
instance instead of reusing or restarting it silently.

```bash
bash Tools/dashboard/dashboard-control.sh start
bash Tools/dashboard/dashboard-control.sh status
bash Tools/dashboard/dashboard-control.sh stop
```

Also routed through the compound CLI as `bash Tools/tools.sh dashboard <start|stop|status>`
(`project` category in `Tools/command_catalog.py`).

`start` prints the URL and detaches; the server survives the launching session ending. If
already running, `start` refuses and prints that instance's URL and PID. If any
`Tools/dashboard/*.py` file is newer than the running instance's start time, `start` stops the
stale instance first, prints `restarted (tool code changed)`, then starts a fresh one (the
port may change — use the URL printed after that line). Runtime PID, URL, and log live in
`GitIgnoreReports/Dashboard/` (gitignored). Used by `/start-dashboard` and `/stop-dashboard`.

## Tabs

| Tab | Module | Shows |
|---|---|---|
| Rules & tags | `rules_view.py` | Every `Rules/*.md` file's `## apply:` classification (always / on-demand + loader), and `CoreTags.md`'s tag table cross-referenced with a per-file usage count |
| Processes & routing | `processes_view.py` | `MetaRouter.md`'s `mode_fork`, `routing` and `commands` YAML blocks, plus each `Processes/*.md` file's embedded YAML block count |
| Skills & commands | `skills_view.py` | Every `Skills/*/SKILL.md`'s frontmatter, cross-referenced against `MetaRouter.md`'s `commands:` block and `Documentation/08_Commands.md`, flagging any command missing from one of the three |
| Sessions & metrics | `sessions_view.py` | The most recent `GitIgnoreReports/Sessions/*/session.json` entries (title, project, lane, work type, inaccuracies, iterations) and active features from `session_lifecycle.py features --json`, aggregated across every registered project (see "Cross-project registry" below). A "Refresh paths" button prunes registered projects that no longer exist |
| Retros | `retros_view.py` | Master-detail: one row per session with a `retro.md` (any registered project, newest first), a green "done" or yellow "N pending" pill from `retro_page.statuses()`, and a Project column. Clicking a row (wired in `static/review_ui.js`) loads that session's `retro.html` into an inline `<iframe>` next to the list instead of navigating away; the title cell's link still opens `/retro?folder=<id>` in a new tab for anyone who wants that instead. The most recent retro is preselected |
| Tools manual | `tools_view.py` | Every `Tools/by-domain/*/README.md` entry plus `command_catalog.py`'s routed tools, each with a lazy, click-triggered `--help` fetch |
| Backlog | `backlog_view.py` | Every numbered Markdown item in this checkout's `Backlog/`, with priority, status, and a side-by-side document preview. **Implement** opens the configured agent in the framework checkout for the selected open item. Closed items remain available to inspect. |
| Governance | `governance_view.py` | `Tools/governance/policy.json`'s deny/ask rules, replayed live against `policy_engine`, cross-referenced with recent `audit.py` history |
| Routing + Governance graph | `graph_view.py` | A node/edge graph combining `MetaRouter.md`'s mode_fork/routing tables with `policy.json`'s deny/ask rules -- routing decides what loads, governance decides what runs, and the graph shows the one place they meet: any Bash tool call, regardless of mode |

Each tab is pre-rendered server-side HTML (`kind: 'md'` with a `content` string) — the same
trick `Tools/doc-review/project_server.py`'s own Home tab uses, relying on marked.js passing
raw HTML straight through instead of re-parsing it as markdown source. Most tabs need no
client-side renderer at all; `static/review_ui.js` only wires up the Tools manual tab's `--help`
click-to-fetch. The Routing + Governance graph tab reads a `<script type="application/json">`
data island graph_view.py embeds in its tab's HTML (survives the innerHTML assignment
renderMarkdown() uses — unlike an actual `<script>` tag, which the browser never executes when
inserted that way) and hands it to `static/graph_react.js` for layout, click-to-highlight and
search.

`graph_react.js` mounts a real [React Flow](https://reactflow.dev) graph (dagre auto-layout,
pan/drag/zoom, minimap) instead of hand-rolled SVG — this is the one place in the dashboard that
isn't plain vanilla JS. It's loaded via a pinned **CDN-ESM import map**
(`graph_view.py`'s `head_extra()`), the same mechanism the shared page shell already uses for
`marked`/`mermaid`/`svg-pan-zoom` via plain `<script src>` tags, just `type="module"` instead of
a UMD global. **No bundler, no `package.json`, no `node_modules`, no Node dependency added to
`Tools/setup/install.py`** — the browser fetches React, `@xyflow/react` and `@dagrejs/dagre`
straight from esm.sh/jsdelivr at page load. The one new cost: that tab specifically needs network
access to render; every other tab stays fully local. See
`Backlog/0009_dashboard-visualization-library-investigation.md` for why this was chosen over
hand-rolling a second library feature or standing up a separate Vite+React app (JF's
`Tools~/flow_views/` pattern).

No PyYAML in this environment — `processes_view.py`'s YAML-block extraction is targeted
line-based parsing, not a generic parser; see its module docstring for the shape it assumes.

## Standardized backlog mechanism

The Backlog tab's file-format logic — parsing, creating, disregarding, and removing a
`Backlog/NNNN_slug.md` item, plus the `Priority`/`Effort`/`Lane`/`Status` metadata-line format
and the `PRIORITIES`/`EFFORTS`/`LANES` option sets — lives in `backlog_core.py`, stdlib-only
(`read_item`/`create_item`/`disregard_item`/`remove_item`/`_slugify`/`_next_number`). This
Dashboard is its first consumer: `backlog_view.py` keeps only the HTML rendering
(`render_html`/`render_detail`/`ADD_DIALOG`/`item_url`/the sortable-table toolbar) and
`dashboard_server.py`'s backlog routes call `backlog_core` directly.

For a new microserver's own backlog tab or panel (same repo or a different one), run:

```bash
python3 Tools/dashboard/scaffold_backlog.py /path/to/target/project/backlog_mechanism
```

This copies `backlog_core.py` verbatim (no cross-repo import — the copy is standalone from
that point on) plus `same_origin_check.py` (the `Host`/`Origin`/`Content-Type`
route-validation recipe `dashboard_server.py`'s own backlog routes use, as a snippet to adapt
to the target's own request-dispatch shape rather than a module to import) and
`backlog_add_fields.py` (the Add-item field set, mirroring `ADD_DIALOG`) into the given
directory. It refuses — prints every colliding filename and writes nothing — if any of those
three files already exist there, so a second run can't clobber a project's own customizations.
It prints a checklist of what's still owed by hand: the list/detail panel or tab itself (its
shape genuinely differs per host tool — a single-page master-detail, a toggle panel, a
sub-page/iframe) and the GET/POST routes wiring `backlog_core`'s functions behind the copied
validation recipe.

## Launch settings

Use **Config** in the dashboard header to choose the agent and default model for dashboard
and feature review launches. Settings are saved in `~/.dashboard_config/config.json` and
take effect on the next launch. `DASHBOARD_CONFIG_DIR` overrides the directory for both servers.

**Auto** uses project and session detection and keeps existing model recommendations.
An explicitly selected model overrides the feature phase recommendation. With an explicit
agent and an **Automatic** model, Resume uses a phase recommendation if it is a built-in
model choice for that agent. Otherwise launches use the agent's default
(`haiku` for Claude Code, the CLI’s configured default for Codex).

The Config dialog also carries two more model slots alongside Default Model: **Smallest
Model** and **Frontier Model**. Both are config-only today — nothing resolves a launch
against them yet, so they have no effect on Resume/Implement. Frontier Model's **Automatic**
option is labeled with the most advanced preset for the selected agent (e.g. "Automatic
(uses opus)" for Claude Code) to show what "unset" means for that field, without wiring any
actual selection logic — see `Backlog/0015_add-smallest-model-to-the-aiagentcorerules-config.md`.

## Implement buttons (Retros tab + retro.html)

`retro.html` (rendered by `Tools/session-lifecycle/retro_page.py`, served by this dashboard at
`/retro?folder=<id>`) carries an "Implement" button per pending proposal and an "Implement all"
button, wired to `POST /api/implement` (handled by `agent_launch.py`). A click opens a new
terminal through Terminal.app on macOS or `x-terminal-emulator` on Linux Mint. The launcher
changes to the project directory and runs the project's preferred coding agent,
`claude --model haiku "<prompt>"` or `codex "<prompt>"` — against that
proposal's text. Codex opens an interactive session so terminal users can respond to approval prompts. Both agents reuse `Tools/new-session/new_session.py`'s launcher-script mechanism.
With Agent Source set to Auto, the agent is detected per project: `CLAUDE.md` present → claude, `AGENTS.md` present →
codex, neither → the session's own recorded `agent` field in `session.json` (this repo's own
sessions have neither file, since it's the framework source rather than an installed host
project, so they always fall through to that last case).

`retro.html` is also opened as a bare file outside the dashboard (e.g. by `/end-session`'s
`open` command) — a `file://` page's JS cannot spawn a terminal, so the same buttons there fall
back to copying an equivalent command to the clipboard. That fallback (`detect_agent_for_copy`/
`implement_copy_command` in `retro_page.py`) deliberately duplicates `agent_launch.py`'s
detection and command-building rather than importing it, so `retro_page.py` stays usable
independent of whether the dashboard tool is even installed — keep the two in sync by hand if
either changes (model aliases, detection order).

`session_lifecycle.py`'s `open`/`retro --open` commands check `dashboard_control.running_url()`
first (`retro_open_target()`): when a dashboard is already running for this checkout, they open
it directly to the new retro instead (`<dashboard-url>/?tab=Retros&folder=<name>` — the Retros
tab preselects that row via `review_ui.js`'s `folder=` deep-link handling, and
`review_server.py`'s shared page script handles the generic `?tab=<title>` activation). Only
when no dashboard is running does it fall back to opening the bare `retro.html` file, so the
clipboard-copy fallback above still matters for that case.

## Feature Review button

A header-level **Feature Review** button (`POST /api/feature-review`) starts — or reuses, if
already running and current — this checkout's own managed `doc-review` preview server via
`preview_control.control('start', ...)` (the same `feature-tracker` mechanism
`/start-preview-server` drives for a host project's features), then opens its URL in a
browser tab named `feature-review`. Clicking it again re-focuses that same tab instead of
stacking a new one — the same `fetch` → `window.open(url, name)` pattern
`review_server.py`'s own `openMermaidEditor` button uses. This is the server backlog items
escalated past `/large-task` into `/feature` use for their own Progress/TDD/diagram tracking.

## Tests

```bash
python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
```

**Source files:** `Tools/dashboard/` · `Tools/doc-review/review_server.py` (shared server core)
· `Documentation/20_Dashboard.md`
