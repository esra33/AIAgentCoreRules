# Setup

How to install the core framework in a local checkout of a project. The core framework remains
local to your machine. On first install, choose whether the host project's AI metadata stays
local or lives in the project repository.

## 1. Clone the repository and run the installer

Clone **AIAgentCoreRules** outside the game project, then run its installer from the project:

```bash
git clone git@github.com:aramirezJC/AIAgentCoreRules.git <path to>/AIAgentCoreRules
cd <game project root>
<path to>/AIAgentCoreRules/Tools/setup/install.sh check   # preview
<path to>/AIAgentCoreRules/Tools/setup/install.sh         # apply
```

On the first run the installer links the clone as `GitIgnoredExternals/AIAgentCoreRules`, then
does everything in steps 2–4. Run `install.sh` with any shell; do not `source` it. Inside a
Claude Code session (`!` prefix or a hook), `CLAUDE_PROJECT_DIR` takes precedence over the cwd,
so the installer targets the session's project; pass `--project <path>` to install into another
project from there.

Run the first install yourself in a terminal. It asks where the metadata goes, and Claude's
shell has no TTY to answer. It also writes the hooks and permissions in `.claude/settings.json`,
and Claude Code must be restarted to load them. Claude can run `install.sh check` and explain
the preview, or re-run the installer for an update. Linking by hand
still works and is left alone:

```bash
mkdir -p GitIgnoredExternals
ln -s <path to>/AIAgentCoreRules GitIgnoredExternals/AIAgentCoreRules
```

`GitIgnoredExternals/`, `CLAUDE.md`, `.claude/` and `GitIgnoreReports/` should be ignored by
your **global** gitignore (for example the patterns `*GitIgnore*` and `*CLAUDE*`). Never add
them to the game repository's `.gitignore`.

## 2. Choose the host metadata location

The installer (steps 1 and 4) handles this. On a new install, it offers a picker:

1. `GitIgnoredExternals/AIMetaData/` (or `GitIgnoreExternals/AIMetaData/`) for local metadata.
2. `AIMetaData/` at the project root for metadata that can be committed with the project.

It creates starter `Rules/ProjectRules.md`, `SystemIndex.md`, and
`Setup/settings.host.json` files. Existing host layers stay where they are. A project with
`Documentation/AIMetaData/` is discovered directly on reinstall; no root-level symlink is
needed. Separate host layers in `Documentation/AIMetaData/` and root `AIMetaData/` conflict,
while a symlink to the same folder is accepted. In a script, pass
`install --metadata-location externals` or `install --metadata-location project`. The root
option requires git ignore rules that allow `AIMetaData/` to be committed.

## 3. Create CLAUDE.md

At the project root, import the three always-on core files, followed by the host project's
always-on files:

```markdown
@GitIgnoredExternals/AIAgentCoreRules/Rules/MetaRouter.md
@GitIgnoredExternals/AIAgentCoreRules/Rules/StopAndVerify.md
@GitIgnoredExternals/AIAgentCoreRules/Rules/CoreTags.md
@AIMetaData/Rules/ProjectRules.md
@AIMetaData/SystemIndex.md
```

Use the chosen host metadata path in these imports. On a new install, the installer creates
`CLAUDE.md` with the correct imports. Keep this list short — every always-on file costs context.

## 4. Run the installer

After the first install, re-run it through the linked copy:

```bash
GitIgnoredExternals/AIAgentCoreRules/Tools/setup/install.sh check   # preview
GitIgnoredExternals/AIAgentCoreRules/Tools/setup/install.sh         # apply
```

`install.sh` runs `install.py` with the same arguments; `python3 …/install.py` still works.

It merges `Tools/setup/settings.core.json` into `.claude/settings.json` (session hooks and the
worktree settings below), then each host layer's `Setup/settings.host.json`; links every layer's
skills into `.claude/skills/` (re-linking a skill that moved between layers, whose old link is now
dangling); and creates `CLAUDE.md` with the core and new host imports if it is missing.
It only adds or updates what the fragments define, backs `settings.json` up to
`settings.json.bak` before changing it, and is safe to re-run — run it again after pulling
AIAgentCoreRules or the host layer. Details: [[Tools/setup/README|setup README]].

On a real terminal, if the optional local embeddings backend for `Tools/semantic-search/` (see
[[22_SemanticSearch|Semantic Search]]) isn't already set up, the installer offers once to
install and configure it. Decline, or run non-interactively with neither `--semantic-search
yes` nor `--semantic-search no`, and it is skipped for this project with no other effect —
`install --semantic-search no` / `install --semantic-search yes` decide it without a prompt.

The installer also asks whether this project publishes its TDD/GDD/diagrams externally via
Confluence/Miro (see [[Processes/ExternalDocPass.md|ExternalDocPass]]) — answering no (or
`--publishable no` non-interactively) disables the doc-review preview's Republish control
(Backlog/0013, [[12_DocReview]]) for this project; a non-interactive install with neither
`--publishable yes` nor `--publishable no` defaults to publishable. This is asked once: on a new
install, and again on the first `install`/`check` run against a project whose `ai-agent-core.json`
predates this field (re-running install is this setting's only install-time touchpoint for an
already-installed project). Once `publishable` is recorded, re-running install never prompts
again — edit it in `ai-agent-core.json` directly to change it later.

The session hooks never block a session — if tracking fails, Claude Code carries on. The one
deliberate exception is the synchronous `Stop` check: after a `.cs` edit with no later
`typecheck.py` run it blocks the stop once and tells the agent to run it. Session
folders are written to `GitIgnoreReports/Sessions/`; override with `SESSION_REPORTS_ROOT`. The
async `Stop` hook keeps metrics current for sessions that never exit. The `Edit|Write` hooks take
a typecheck baseline on the first `.cs` edit and run `cslint.py` on every one.


## Codex setup

Claude remains the default. Select Codex explicitly to link every layer's existing skill folders
into `.agents/skills/` and create a minimal `AGENTS.md` only when it does not already exist:

```bash
GitIgnoredExternals/AIAgentCoreRules/Tools/setup/install.sh check --agent codex
GitIgnoredExternals/AIAgentCoreRules/Tools/setup/install.sh install --agent codex
```

Use the actual externals folder spelling: both `GitIgnoredExternals/` and `GitIgnoreExternals/`
are supported, but having both is reported as ambiguous. Pass `--project <host-root>` before the
subcommand to select a host explicitly. `--agent both` configures both hosts; `--agent claude`
is the default and preserves existing Claude behavior. Existing instruction files and skill
link conflicts are preserved. `check` and `install --dry-run` do not write files.

Codex invokes these skills as `$discover`, `$audit`, `$resume-work`, etc. Existing skill links
pick up updates from the shared checkout. New skill directories need new links in the host
project's `.agents/skills/`. After updating the shared checkout, run the installer's
`check --agent codex` from the host project. Run `install --agent codex` if the check reports
missing links. Restart Codex if the linked skills do not appear. See [Build skills](https://learn.chatgpt.com/docs/build-skills).

The Codex path does not merge `.claude/settings.json`, install Claude hooks, or create CLAUDE.md.
The shared skill instructions still contain Claude-specific assumptions: adapt tool names to
available equivalents, and use natural-language workflow requests where appropriate. Claude
session metrics/transcript parsing and Claude session-launch commands are not made Codex-compatible
by this installer. Do not claim those hooks or tracking ran in Codex. Existing AGENTS.md should
state these host adaptations and any project-specific scope exceptions.

## 5. Agent worktrees

Background agents work in git worktrees under `.claude/worktrees/`. The installer sets:

- `worktree.baseRef: "head"` — a new worktree branches from your current branch, not from the
  default branch, so its work merges back cleanly.
- `worktree.symlinkDirectories` — `GitIgnoredExternals`, `GitIgnoreReports`, `.claude/skills`,
  plus whatever the host layer adds. A worktree then has the rules, tools and skills, and its
  session reports land in the main checkout instead of being deleted with the worktree.

Test agent work in the project you already have open, not by opening the worktree: run
`/land-worktree` to merge the branch, test it, then remove the worktree and branch. For a
worktree made by hand with `git worktree add`, run `install.sh prepare-worktree <path>` to add
the symlinks.

## 6. Verify

Start a new Claude Code session in the project. You should see a **Session tracking (started)**
block in the agent's context, and `/feature`, `/end-session` and the other commands should be
available.

## Self-hosting (improving AIAgentCoreRules itself)

Running the installer from inside the AIAgentCoreRules checkout itself — `python3
Tools/setup/install.py check` (or `install`) with no `--project` — is a supported dogfood case,
not a refusal: `link_core` recognises `root == CORE_ROOT` and treats the checkout as the one true
layer instead of symlinking it under `GitIgnoredExternals/`. The generated `CLAUDE.md` imports the
core rules by a path relative to the repo root (`@Rules/MetaRouter.md`, `@Rules/StopAndVerify.md`,
`@Rules/CoreTags.md`, `@Rules/GovernancePolicy.md`), `.claude/settings.json`'s hook commands drop
the externals indirection (`python3 Tools/session-lifecycle/session_lifecycle.py hook-start`,
not a `GitIgnoredExternals/AIAgentCoreRules/...`-prefixed one), and `.claude/skills/` links
directly to the repo's own `Skills/`. There is no host-metadata layer or `ai-agent-core.json` for
this case (Backlog/0032): the framework has no project-rules/system-index equivalent of its own
and already uses `Backlog/` directly instead of the Features/DesignDocuments flow those would
configure — both are skipped with a log line rather than silently scaffolded. `CLAUDE.md`,
`.claude/settings.json`, `.claude/skills/` stay local and gitignored exactly as they are for any
other host project.

## Requirements

- Claude Code (CLI, desktop or IDE extension), or Codex for the skill/instruction setup described above
- Stock `python3` — the session-lifecycle tooling needs no third-party packages

On Linux Mint, the desktop launch actions use `x-terminal-emulator` from the system terminal
package. Popups use `notify-send` from `libnotify-bin` and dialogs use Tk from `python3-tk`.

**Source files:** [[Tools/setup/README|setup README]] · [[Tools/session-lifecycle/README|session-lifecycle README]] · [[Skills/land-worktree/SKILL|/land-worktree]]

---

← [[00_Overview|Overview]] · [[02_WorkModes|Work Modes and Routing]] →

## Project document-path configuration

Install creates `ai-agent-core.json` at the host project root. Commit it so every computer
uses the same document roots. Paths are relative to that project, independent of shell cwd:

```json
{
  "schema_version": 1,
  "paths": {
    "features": "GitIgnoreAIOutput",
    "design_documents": ".",
    "doc_drift": "Documentation/AI/Drift"
  }
}
```

On an interactive first install, the terminal prompts separately for features, design
documents, and the doc-drift registry. Each prompt offers three choices.

1. `ProjectRoot` stores the output directly in the project root and records the path as `.`.
2. `ProjectRoot/GitIgnoreAIOutput` stores the output in that subfolder. Press Enter to select it.
3. Enter a path relative to the project root. The directory may be created later by the tool
   that writes to it.

To set a target from a script, pass `--features-dir`, `--design-documents-dir`, or
`--doc-drift-dir`. Noninteractive installs and `--defaults` use the legacy locations
under `Assets/GitIgnoreAssets/` for any target without an explicit flag:

```bash
python3 <core>/Tools/setup/install.py install --agent codex --features-dir Assets/Documentation/Features --design-documents-dir Assets/Documentation/DesignDocuments
python3 <core>/Tools/setup/install.py install --agent codex --defaults
python3 <core>/Tools/setup/project_config.py --project <project-root> get features
python3 <core>/Tools/setup/project_config.py --project <project-root> get design_documents
```

Existing configuration is preserved on reinstall. Explicit flags that conflict with existing
values fail rather than overwriting them. `check` and `install --dry-run` neither prompt nor
write files. CLI feature-root overrides and `SESSION_FEATURES_ROOT` take precedence over
configuration. Older configs fill missing output paths from the legacy defaults, and reinstall
preserves unknown fields. Invalid configuration fails clearly when it is consulted. An
explicit feature-root override bypasses config lookup and validation.
Reports and server runtime locations are unchanged.

The resolver prints an absolute path. Without `--project`, it finds the working checkout from
its invocation directory, keeping per-worktree configuration local. Pass `--project` when
running elsewhere or from within the shared rules repository.

### Migrate an existing project

Run the migration to preview your new paths and the files it will move from the legacy
`Assets/GitIgnoreAssets/` directories. Stop tools that write to these outputs before rerunning
with `--apply`.

```bash
python3 <core>/Tools/setup/migrate_output_paths.py --project <project-root> --features-dir GitIgnoreAIOutput --design-documents-dir . --doc-drift-dir Documentation/AI/Drift
```

The migration moves complete feature folders and their existing `.meta` sidecars. It checks
for destination collisions before moving anything and saves all three output paths in
`ai-agent-core.json` after the moves succeed. Omitted flags use the project's current paths,
including legacy defaults for missing keys. Run with `--apply` and no path flags to save the
current paths without relocating output.

For a custom or shared source directory, relocate the relevant files yourself, then use
`--config-only --apply` with the destination flags. Commit `ai-agent-core.json` and any moves
to tracked files together. For destinations under `Assets`, let Unity generate any missing
`.meta` files and commit them with the moved files. Ignore runtime `.feature-state.lock` files.

After editing feature paths or relocating feature folders, explicitly stop and start the
persistent preview with `preview-control.sh stop`, then `preview-control.sh start`. Calling
`start` alone reuses a healthy server: automatic restart watches preview/feature-state Python
files, not project configuration or the setup resolver.

## System-index contract (Backlog 0003)

`Tools/setup/project.schema.json` is the JSON Schema for `ai-agent-core.json`: `schema_version`
and `paths` as above, plus an optional `systems` section that `Tools/setup/validate_system_index.py`
reads. Absent entirely (the default for every existing install), the check is enabled, uses the
host layer's `SystemIndex.md` at its conventional location, and scans the whole project:

```json
{
  "schema_version": 1,
  "paths": { "features": "Assets/GitIgnoreAssets/Features", "design_documents": "Assets/GitIgnoreAssets/DesignDocuments" },
  "systems": {
    "enabled": true,
    "index": "AIMetaData/SystemIndex.md",
    "systems_dir": "Assets/Scripts",
    "exclude": ["ThirdPartyVendor"]
  }
}
```

- `enabled: false` turns the check off (e.g. a non-game host project with no `.asmdef` system
  boundaries).
- `index` overrides the `SystemIndex.md` path when it isn't at a conventional host-layer location.
- `systems_dir` scopes the `.asmdef` scan to one project-relative folder instead of the whole
  project — useful when several unrelated git repositories share one workspace root.
- `exclude` adds extra directory names to prune, beyond the built-in defaults (`Library`, `Temp`,
  `obj`, `bin`, `Logs`, `UserSettings`, `node_modules`, `PackageCache`, `Plugins`, and both
  externals-layer directory names).

A "system" is one `.asmdef` subassembly (`Rules/ArchitecturalPrinciples.md`'s own system-boundary
rule); a `.Tests`/`.Editor`/`.EditorTests` companion assembly folds into its parent system's name.
The check runs automatically at session start (`Tools/session-lifecycle/session_lifecycle.py`'s
`cmd_hook_start`, via `system_index_hint`) and stays silent in the "Session tracking" block when
there is nothing to report; a schema violation or a system with no `Systems/<Name>` or `[[Name]]`
mention in `SystemIndex.md`'s text appears as an explicit line. Run it by hand with
`python3 Tools/setup/validate_system_index.py [--project DIR]`.
