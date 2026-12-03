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
| Sessions & metrics | `sessions_view.py` | The most recent `GitIgnoreReports/Sessions/*/session.json` entries (title, lane, work type, inaccuracies, iterations) and active features from `session_lifecycle.py features --json` |
| Tools manual | `tools_view.py` | Every `Tools/by-domain/*/README.md` entry plus `command_catalog.py`'s routed tools, each with a lazy, click-triggered `--help` fetch |

Each tab is pre-rendered server-side HTML (`kind: 'md'` with a `content` string) — the same
trick `Tools/doc-review/project_server.py`'s own Home tab uses, relying on marked.js passing
raw HTML straight through instead of re-parsing it as markdown source. None of the five tabs
needs its own client-side renderer; `static/review_ui.js` only wires up Tab 5's `--help`
click-to-fetch.

No PyYAML in this environment — `processes_view.py`'s YAML-block extraction is targeted
line-based parsing, not a generic parser; see its module docstring for the shape it assumes.

## Tests

```bash
python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
```

**Source files:** `Tools/dashboard/` · `Tools/doc-review/review_server.py` (shared server core)
· `Documentation/20_Dashboard.md`
