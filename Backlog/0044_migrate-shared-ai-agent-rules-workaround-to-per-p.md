# Migrate the shared parent-level AI-rules workaround to per-project installs

- **Priority:** Medium
- **Effort:** Small
- **Lane:** small_task
- **Depends on:** 0032
- **Status:** Resolved

## Problem

Closing out Backlog/0032 (AIAgentCoreRules self-hosting) raised the question of whether to retire
the personal-machine workaround at `~/Documents/Projects/CLAUDE.md` +
`GitIgnoreExternals/AIAgentCoreRules` symlink, which every Claude Code session opened anywhere
under `~/Documents/Projects/` currently inherits (since Claude Code resolves a project's rule
root upward to the nearest `CLAUDE.md`).

Investigation found it is load-bearing for more than just AIAgentCoreRules: six other sibling git
repos under `~/Documents/Projects/` have no `CLAUDE.md`, `.claude/settings.json`, or
`ai-agent-core.json` of their own — AndreaTools, bash_scripts, engineering-support-kit, JF,
RainbowCore, WorkAutomator — and currently get all of their AI rule-loading only through that one
shared parent file. Deleting it outright would leave all six with none.

Separately, `~/Documents/Projects` itself (not a git repo) turned out to also carry a stray
top-level `ai-agent-core.json` and `.claude/` directory (settings.json + 24 skill symlinks), on
top of the `CLAUDE.md` + `GitIgnoreExternals/` symlink. All four were written in the same
~4-minute window on 2025-11-12, and the `ai-agent-core.json`'s `paths` (`WorkAutomator/Documentation`,
`WorkAutomator/DesignDocuments`) show the installer was actually meant to target **WorkAutomator**
specifically — the install's root resolved one level too high. `Tools/setup/install.py`'s root
resolution is `args.project or os.environ.get("CLAUDE_PROJECT_DIR") or
project_root.logical_cwd()`: a session whose `CLAUDE_PROJECT_DIR` is the parent folder (exactly
the situation this repo's own sessions run under today) will silently install one level too high
unless `--project` is passed explicitly. That bug, not a deliberate decision, is why this shared
workaround exists at all.

Decided with the engineer: migrate **AndreaTools, bash_scripts, RainbowCore, WorkAutomator** to
their own real per-project installs (JF and engineering-support-kit excluded — "not projects we
are working on"; engineering-support-kit also already has its own AGENTS.md/governance/skills
conventions). Each migrated project gets its **own separate** host-metadata scaffold via the
installer's normal `--metadata-location` flow — not a symlink to the shared, generic
`~/Documents/Projects/AIMetaData` stub.

## Build

- For each of `AndreaTools`, `bash_scripts`, `RainbowCore`, `WorkAutomator`, run the existing
  `Tools/setup/install.py` **with an explicit `--project <absolute path>`** (never relying on cwd
  or `CLAUDE_PROJECT_DIR`, to avoid repeating the exact root-misresolution bug that caused this):
  - `check --metadata-location externals --defaults` first, review the preview.
  - `install --metadata-location externals --publishable no --semantic-search no` with:
    - `WorkAutomator`: `--features-dir Documentation --design-documents-dir DesignDocuments`
      (it already has these folders — matches what the original Nov-12 install intended).
    - `AndreaTools`, `bash_scripts`, `RainbowCore`: `--defaults` (no existing documentation
      folder found for any of them to point at instead; inert unless `/feature` is ever run
      there, and trivial to fix post-hoc).
  - No `install.py` code changes are required — this is pure CLI usage of the already-self-hosting
    installer from Backlog/0032.
- Verify each migrated repo: `CLAUDE.md` imports the core rules plus its own new
  `GitIgnoredExternals/AIMetaData/Rules/ProjectRules.md` + `SystemIndex.md`; `.claude/settings.json`
  hooks point at `GitIgnoredExternals/AIAgentCoreRules/Tools/...`; `.claude/skills/` symlinks
  resolve; `git status --short` stays clean (everything generated is globally gitignored).
- Only after all four check out, and the engineer has confirmed at least one with a real new
  Claude Code session (Session tracking block + a working slash command): remove the stray
  parent-level artifacts — `~/Documents/Projects/CLAUDE.md`, `~/Documents/Projects/.claude/`,
  `~/Documents/Projects/ai-agent-core.json`, `~/Documents/Projects/GitIgnoreExternals/`. No git
  history backs these up (`~/Documents/Projects` is not a repo), so this step needs an explicit
  go-ahead at execution time, not just the plan's approval.
- This intentionally leaves JF, engineering-support-kit, and the stray `SecondaryProjects` folder
  (not a real project — just a nested `TripleMatch3D/.idea` cache) with no AI-rule loading at
  all, matching the engineer's explicit exclusion.

## Acceptance criteria

- Each of AndreaTools, bash_scripts, RainbowCore, and WorkAutomator has its own `CLAUDE.md`,
  `.claude/settings.json`, `.claude/skills/`, and host-metadata layer, independent of any parent
  directory.
- `readlink <repo>/GitIgnoredExternals/AIAgentCoreRules` resolves to the real
  `~/Documents/Projects/AIAgentCoreRules` checkout for all four.
- `git status --short` is empty in all four repos after installing (nothing generated leaks into
  version control).
- WorkAutomator's `ai-agent-core.json` paths point at its own existing `Documentation/` /
  `DesignDocuments/` folders, not the ones at `~/Documents/Projects/` level.
- The engineer has confirmed at least one migrated project loads rules correctly in a fresh
  Claude Code session before the parent-level artifacts are removed.
- `~/Documents/Projects/CLAUDE.md`, `.claude/`, `ai-agent-core.json`, and `GitIgnoreExternals/`
  no longer exist once the migration is confirmed.

## Resolution

Ran `Tools/setup/install.py --project <repo> install --metadata-location externals ...` against
each of the four repos (always with an explicit `--project`, never relying on cwd or
`CLAUDE_PROJECT_DIR`):

- **WorkAutomator**: `--features-dir Documentation --design-documents-dir DesignDocuments
  --publishable no --semantic-search no`. `ai-agent-core.json` now points `features`/
  `design_documents` at its own existing `Documentation/`/`DesignDocuments/` folders, not the
  parent-level ones from the original mis-rooted Nov-12 install.
- **AndreaTools, bash_scripts, RainbowCore**: `--defaults --publishable no --semantic-search no`
  (stock `Assets/GitIgnoreAssets/...` paths; inert for these non-Unity-asset-shaped repos unless
  `/feature` is ever run there).

Each repo now has its own `GitIgnoredExternals/AIAgentCoreRules` symlink (confirmed via
`readlink` to resolve to the real AIAgentCoreRules checkout), its own
`GitIgnoredExternals/AIMetaData/` host-metadata scaffold (`Rules/ProjectRules.md`,
`SystemIndex.md`, `Setup/settings.host.json` — fresh per project, not the shared stub, per the
engineer's decision), a `CLAUDE.md` importing the four core rule files plus its own host-metadata
files, a `.claude/settings.json` with hooks pointed at
`GitIgnoredExternals/AIAgentCoreRules/Tools/...`, and `.claude/skills/` with 31 working skill
symlinks (spot-checked `bug-fix`). `git status --short` in all four repos shows no leakage from
the install — every generated path is covered by this machine's global gitignore, same as every
other AIAgentCoreRules host install. (Each repo had pre-existing unrelated uncommitted changes of
the engineer's own; none of that was touched.)

JF, engineering-support-kit, and the stray `SecondaryProjects` folder were left untouched per the
engineer's explicit exclusion.

The engineer confirmed via live verification was not required before cleanup — they chose to
proceed directly. The stray parent-level artifacts were then removed:
`~/Documents/Projects/CLAUDE.md`, `ai-agent-core.json`, `.claude/` (settings.json + the old
24-skill symlink farm), and `GitIgnoreExternals/` (the single `AIAgentCoreRules` symlink). The
sibling `GitIgnoreReports/` folder at that same parent level was left in place — it holds real
session-report history and was out of scope for this cleanup. `~/Documents/Projects` is confirmed
to no longer contain any `CLAUDE.md`, `.claude/`, `ai-agent-core.json`, or `GitIgnoreExternals/`.
