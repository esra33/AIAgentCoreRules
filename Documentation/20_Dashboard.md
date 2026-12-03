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
  (title, lane, work type, inaccuracies, iterations) and active features from
  `session_lifecycle.py features --json`.
- **Tools manual** — every `Tools/by-domain/*/README.md` entry plus `command_catalog.py`'s
  routed tools, each with a lazy, click-triggered `--help` fetch.

Each tab is pre-rendered server-side HTML passed through as if it were markdown source — the
same trick the doc-review preview's own Home tab uses — so only the Tools manual tab needs any
client-side script, for its `--help` click handler.

## Tests

```bash
python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
```

---

← [[19_Deimagify|Deimagify]] · [[00_Overview|Overview]]
