# Tools

Run `bash Tools/tools.sh -h` to see every callable method. Use
`bash Tools/tools.sh <method> [arguments]` from the project root, or
call `Tools/tools.sh` by absolute path from another directory. The dispatcher
passes arguments unchanged and does not alter the working directory. A method's
`-h` shows its detailed CLI. `TOOLS_PYTHON` selects the interpreter for methods
that invoke Python directly; existing Bash wrappers retain their own interpreter
settings.

The dispatcher lists engineer-facing commands. [by-domain](by-domain/) groups
the tool directories for browsing. Skills and local servers continue to call
underlying tools through stable direct paths.

| Category | Tool directories | Primary use |
| --- | --- | --- |
| [code](by-domain/code/) | `code-graph` | Graph browser and index refresh |
| [documents](by-domain/documents/) | `feature-tracker` (in `doc-review`), `mermaid-graph`, `deimagify`, `docs-export`, `doc-drift` | Feature server, diagrams, image descriptions, export, doc drift check |
| [project](by-domain/project/) | `setup`, `publish`, `dashboard` | Project integration, publishing, and the repo's internal dashboard |

Examples:

```bash
bash Tools/tools.sh code-graph start --project .
bash Tools/tools.sh feature-tracker start --project .
bash Tools/tools.sh feature-tracker list
bash Tools/tools.sh setup check --agent codex
bash Tools/tools.sh dashboard start
```

The full command map below is generated from `command_catalog.py`, which also drives
`tools.sh -h` and command routing. Regenerate it with
`python3 Tools/command_catalog.py readme`.

<!-- command-catalog:start -->
```text
code-graph <start|status|stop> [--project DIR] — Control the code graph browser
  start [--project DIR] — Start browser
  status [--project DIR] — Check browser
  stop [--project DIR] — Stop browser
feature-tracker <start|stop|status|list> [--project DIR] — Manage project feature servers
  start [--project DIR] — Start project feature server
  stop [TARGET|--project DIR] — Stop project feature server
  status [--project DIR] — Show project server status
  list — List active project servers
mermaid-graph <create|generate|start|list|stop> ... — Edit class diagrams
  create [options] — Create diagram
  generate [options] — Generate diagram
  start [options] — Start editor
  list [options] — List editors
  stop [options] — Stop editor
deimagify <check|store|forget|list> ... — Cache image descriptions
  check FILE — Check cache
  store FILE DESCRIPTION — Store description
  forget FILE — Remove cache entry
  list — List cache entries
docs-export [options] SOURCE — Export docs for Confluence
doc-drift [--doc PATH] [--json] [--unregistered] [--confirm DOC --note TEXT] — Check Documentation/*.md pages for drift
setup <command> ... — Manage project integration
  install [--agent AGENT] — Install integration
  check [--agent AGENT] — Preview install
  prepare-worktree DIR — Link worktree directories
  worktrees [--project DIR] — List worktrees
config [--project DIR] get KEY — Resolve project paths
  get KEY — Read configured path
publish <check|publish|status> ... — Manage Git publication
  check [options] — Check request
  publish [options] — Publish request
  status [options] — Show status
dashboard <start|stop|status> — Repo rules/processes/skills/sessions/tools dashboard
  start — Start dashboard
  stop — Stop dashboard
  status — Show dashboard status
```
<!-- command-catalog:end -->

Commands that write files or start servers keep the behavior and safety checks
described in their individual READMEs. The `-h` listing is safe to run; it
does not launch a tool.
