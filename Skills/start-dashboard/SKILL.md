---
name: start-dashboard
description: Open the AIAgentCoreRules dashboard - a single local server with one tab per internal mechanism (Rules & tags, Processes & routing, Skills & commands, Sessions & metrics, Tools manual). Use when the engineer runs /start-dashboard or asks to see, open or browse the dashboard, or to check which rule tags/commands/tools exist or have drifted.
---

# Start Dashboard

Resolve `<tools>` to AIAgentCoreRules/Tools and run from the AIAgentCoreRules repo root (or a
worktree of it — the dashboard always reads and serves this checkout's own Rules/Processes/
Skills/Tools files, there is no `--project` target for those). Sessions & metrics and Retros are
different: they aggregate across every project `install.py` has registered in
`~/.dashboard_config/projects.json`, not just this checkout (see `Documentation/20_Dashboard.md`'s
"Cross-project registry" section) — no action needed here, registration happens at install time.

1. Run `bash <tools>/dashboard/dashboard-control.sh start`.
   - If no dashboard is running, it starts one (detached, survives this session ending) and
     prints its URL.
   - If a healthy instance is already running, it refuses and prints that instance's URL and
     PID instead of reusing or restarting it silently — report that URL to the engineer rather
     than starting a second one.
   - If any `Tools/dashboard/*.py` file changed since the running instance started, it stops
     that instance first, prints `restarted (tool code changed)`, then starts fresh — the port
     may change, so report the new URL.
2. Open the returned URL with an available browser-opening tool, reporting failure without
   claiming it opened.
3. Report the fixed tabs: Rules & tags, Processes & routing, Skills & commands, Sessions &
   metrics, Tools manual. Each tab polls and refreshes on its own underlying files changing,
   same as the doc-review preview.
4. To stop it, use `$stop-dashboard` or `bash <tools>/dashboard/dashboard-control.sh stop`.
