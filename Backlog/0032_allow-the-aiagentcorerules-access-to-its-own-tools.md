# Allow the AIAgentCoreRules access to its own tools

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Open

## Problem
The AIAgentCoreRules was originally designed with the goal of being a support and portable toolkit that would be added to other projects, but it has evolved into a project in its own right. Therefore, it would be useful if it could access its own internal rules and tools to improve itself.

Confirmed against the live repo: session tracking and the dashboard already self-host —
`Tools/dashboard/dashboard_projects.py`'s `known_roots()` explicitly lists "repo_root itself
first (the framework checkout, for the dogfood case where it has no registry entry of its own)",
and `Tools/session-lifecycle/session_lifecycle.py` has its own "self-hosting fallback" for
`import_roots`. That's why this repo already has `Backlog/GitIgnoreReports/Sessions/...` and a
feature-review server iterated on against itself (Backlog 0020/0022/0023/0025/0026) — none of
that is in scope here.

What's actually missing is the CLAUDE.md / Skills / install bootstrap. There is no root
`CLAUDE.md` in this repo, and `.claude/` here holds only `settings.local.json` and `worktrees/` —
no `.claude/skills/`. The reason slash commands and rule routing currently "work" at all when
developing on this repo is a manual, out-of-git workaround one directory up:
`~/Documents/Projects/CLAUDE.md` imports `@GitIgnoreExternals/AIAgentCoreRules/Rules/MetaRouter.md`
etc., where `~/Documents/Projects/GitIgnoreExternals/AIAgentCoreRules` is a symlink that points
straight back at this same checkout, treating every project under `~/Documents/Projects`
(including unrelated ones) as one shared "host." That setup is personal-machine state, not
reproducible by another engineer who clones this repo fresh, and it only exists because
`Tools/setup/install.py`'s `link_core()` hard-refuses to self-install: it explicitly raises
`"{root} is the {CORE_NAME} checkout itself — run from inside your project or pass --project
<path>"` (confirmed live: `python3 Tools/setup/install.py check` from the repo root fails with
exactly that error). Even past that guard, `install_claude_md`'s generated imports are hardcoded
to the externals-symlink shape (`@GitIgnoreExternals/AIAgentCoreRules/Rules/...`), which is wrong
when the core *is* the project root — self-install needs root-relative imports
(`@Rules/MetaRouter.md`) instead, with no externals indirection at all.

Separately, there's no `ai-agent-core.json` at the repo root, so `Tools/setup/project_config.py`
falls back to the default `Assets/GitIgnoreAssets/Features` / `DesignDocuments` paths, which don't
exist here — this repo uses `Backlog/` directly rather than the CreateFeature/GDD flow. That's a
real gap but a separate decision (create vs. explicitly defer) from the CLAUDE.md/Skills bootstrap
above, and shouldn't be silently assumed either way.

## Build
- Add a self-hosting branch to `Tools/setup/install.py`: when the resolved target project root
  *is* `CORE_ROOT` (the AIAgentCoreRules checkout itself), skip `link_core()`'s current hard
  refusal and instead treat the repo root as the one true layer — no
  `GitIgnoreExternals/AIAgentCoreRules` symlink, no externals indirection.
- In that branch, generate a root `CLAUDE.md` whose imports are relative to the root itself
  (`@Rules/MetaRouter.md`, `@Rules/StopAndVerify.md`, `@Rules/CoreTags.md`, plus whatever
  project-rules/system-index equivalents this repo wants for itself), instead of
  `install_claude_md`'s current hardcoded externals-prefixed form.
- Create `.claude/skills/` wired to this repo's own `Skills/` directory the same way `install.py`
  wires it for a host project, so slash commands (`/feature`, `/bug-fix`, `/small-task`, etc.)
  work when Claude Code is opened directly at the AIAgentCoreRules root.
- Decide, and record the decision, on whether `ai-agent-core.json` is created at the repo root
  (pointing `features`/`design_documents` at `Backlog/` or an equivalent) or explicitly deferred —
  do not let it silently fall back to the nonexistent `Assets/GitIgnoreAssets/...` defaults.
- Leave the existing session-tracking/dashboard self-hosting fallbacks and the feature-review
  server work (Backlog 0020/0022/0023/0025/0026) untouched — this item is scoped to the
  CLAUDE.md/Skills/install bootstrap gap only.
- Once the self-hosting install path works, retire the manual workaround at
  `~/Documents/Projects/CLAUDE.md` + the `GitIgnoreExternals/AIAgentCoreRules` symlink, replacing
  it with the repo's own generated, in-git setup.

## Acceptance criteria
- Running the self-hosting install path (e.g. `python3 Tools/setup/install.py check` from the
  AIAgentCoreRules repo root) no longer raises `"{root} is the {CORE_NAME} checkout itself"` and
  instead reports or produces a valid self-hosted setup.
- A fresh clone of AIAgentCoreRules — with no `~/Documents/Projects/CLAUDE.md` workaround and no
  `GitIgnoreExternals` symlink — gets a working root `CLAUDE.md` that imports
  `Rules/MetaRouter.md` (and the other core rule files) by a path relative to its own root, and
  `Rules/MetaRouter.md`'s routing/classification works correctly when loaded that way.
- `.claude/skills/` exists in-repo (not only via the parent-folder symlink farm), and at least one
  slash command (e.g. `/bug-fix`) is confirmed working with Claude Code's cwd at the
  AIAgentCoreRules root and no external project wrapping it.
- The `ai-agent-core.json` decision (create vs. explicitly defer) is recorded in the resolution,
  not left ambiguous.
- Existing host-project installs (`install.py` run against a real host project, e.g.
  TripleMatch3D) are unaffected — the new branch only activates when the target root resolves to
  `CORE_ROOT` itself.
