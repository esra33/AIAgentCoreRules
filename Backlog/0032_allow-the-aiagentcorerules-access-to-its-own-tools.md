# Allow the AIAgentCoreRules access to its own tools

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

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

## Resolution

`Tools/setup/install.py` now has a self-hosting branch, activated only when the resolved project
root equals `CORE_ROOT` (the checkout `install.py` itself runs from):

- `link_core` no longer raises `"{root} is the {CORE_NAME} checkout itself"` for this case — it
  returns `(CORE_NAME, root)` as the planned core layer directly, with a `core: self-hosting —
  ...` log line. The old raise is kept, reworded, for the genuinely-different case of running
  install from *inside* the core checkout's own tree without being the checkout root itself.
- New `is_self_hosting(root, layers)` / `core_import_prefix(root, layers)` helpers detect this
  case and compute a root-relative (`@Rules/MetaRouter.md`, not
  `@GitIgnoredExternals/AIAgentCoreRules/Rules/MetaRouter.md`) import prefix, used by
  `install_claude_md` and `install_agents_md`.
- `install_settings` collapses the `GitIgnoredExternals/AIAgentCoreRules/` prefix out of every
  hook command fragment (`cd "$CLAUDE_PROJECT_DIR" && python3 Tools/session-lifecycle/...`
  instead of the externals-prefixed form) and drops the now-meaningless `GitIgnoredExternals`
  entry from `worktree.symlinkDirectories`, while leaving `GitIgnoreReports`/`.claude/skills` in
  place. `statusLine` is unaffected (already absolute-path based via `CORE_ABS_PLACEHOLDER`).
- `cmd_install` skips `choose_host_location`/`scaffold_host`/`project_config.prepare_install`/
  `write_install` entirely for the self-hosting case, logging
  `"host metadata: skipped — self-hosting core has no host layer of its own"` and
  `"ai-agent-core.json: skipped — self-hosting core uses Backlog/, not the Features/
  DesignDocuments flow"`. **Decision recorded:** no `ai-agent-core.json` and no host-metadata
  scaffold for the core's own checkout — AIAgentCoreRules has no project-rules/system-index
  layer distinct from its own `Rules/`, and already tracks work via `Backlog/` directly rather
  than the CreateFeature GDD/Features flow that config would otherwise point at.
- `install_skills` needed no changes — it already resolves `Skills/` relative to each layer's own
  path, which is `root` itself in the self-hosting case.

Tests: `Tools/setup/test_install_metadata.py`'s old
`test_install_from_the_core_checkout_itself_is_refused` became
`test_install_from_the_core_checkout_itself_self_hosts` (asserts `check` from the real checkout
now succeeds and logs `"core: self-hosting"`, instead of asserting the old refusal). Added a new
`SelfHostingTests` class (`CORE_ROOT` monkeypatched to a throwaway git repo so a real, non-dry-run
install can be exercised safely) covering: the self-host link succeeds; `CLAUDE.md`'s imports are
root-relative with no `GitIgnoredExternals`/`GitIgnoreExternals` anywhere in it; settings hooks
drop the externals prefix and `worktree.symlinkDirectories` drops `GitIgnoredExternals` but keeps
`.claude/skills`; host metadata and `ai-agent-core.json` are both skipped and logged; the repo's
own `Skills/` link correctly into `.claude/skills/`; and `check` previews without writing. All 82
tests in `Tools/setup/` pass (29 in `test_install_metadata.py`).

Verified against the live repo, not just the test suite: `python3 Tools/setup/install.py check`
from the AIAgentCoreRules root previewed the full self-hosted setup with no error, then
`python3 Tools/setup/install.py install --semantic-search no` applied it for real — producing a
root `CLAUDE.md` (`@Rules/MetaRouter.md`, `@Rules/StopAndVerify.md`, `@Rules/CoreTags.md`,
`@Rules/GovernancePolicy.md`), a `.claude/settings.json` with root-relative hook commands, and
`.claude/skills/` containing real symlinks (`bug-fix -> ../../Skills/bug-fix`, 31 total) resolving
into the repo's own `Skills/`. Re-running `check` afterward reported no further changes beyond the
unconditional self-hosting/skip log lines (idempotent). `git status --short` stayed clean
throughout — `CLAUDE.md`, `.claude/settings.json`, `.claude/skills/`, and `ai-agent-core.json`
are all covered by this machine's global gitignore (`*CLAUDE*`, `*ai-agent-core.json`), the same
as for every other host project install, so none of this shows up as a repo change. Confirming
a slash command (e.g. `/bug-fix`) resolves in a brand-new Claude Code session rooted directly at
this checkout is the engineer's to do (a literal new session, not reproducible from inside this
one) — the generated `Skills/bug-fix` symlink and `MetaRouter.md`'s routing table both check out
statically.

The manual workaround at `~/Documents/Projects/CLAUDE.md` + the `GitIgnoreExternals` symlink was
**not** retired as part of this item: it turned out to also backstop six other sibling repos with
no AI-rules setup of their own (AndreaTools, bash_scripts, engineering-support-kit, JF,
RainbowCore, WorkAutomator), so deleting it outright would have cut their rule-loading entirely.
That retirement, plus migrating the sibling repos that need it to their own proper per-project
installs, is tracked separately in Backlog/0044.
