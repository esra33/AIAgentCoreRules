# 0007 — Branch/merge hygiene preflight checks

- **Priority:** Medium
- **Effort:** Small
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

## Problem

Neither merge-marker scanning, branch-name convention checks, nor diff-scope
checks exist anywhere in AIAgentCoreRules today.
`engineering-support-kit` (`~/Documents/Projects/engineering-support-kit`) has
all three as report-only checks (a branch-cleanup advisor that "reports only,
never deletes").

## Build

- `Tools/publish/branch_hygiene.py` — three report-only checks:
  1. merge-marker scan (`<<<<<<<`, `=======`, `>>>>>>>` left in tracked files),
  2. branch-name convention check (match whatever convention this repo
     already follows — confirm during implementation rather than inventing
     one),
  3. diff-scope check (flag a diff that touches files outside the stated
     task's declared scope).
- Call it as a preflight step from `Skills/publish-work/SKILL.md` and
  `Skills/land-worktree/SKILL.md`, surfacing findings before the actual
  publish/merge action — never auto-fixing or auto-deleting, matching ESK's
  non-destructive stance.

## Acceptance criteria

- Running `/publish-work` or `/land-worktree` against a branch with a left-in
  merge marker surfaces it before any push/merge happens.
- The checks never modify or delete anything themselves — report-only,
  verified by reading `branch_hygiene.py` for any write/delete calls.

## Resolution

Built `Tools/publish/branch_hygiene.py`: one CLI combining all three checks,
modelled on `engineering-support-kit`'s separate `merge_marker_check.py`,
`branch_name_check.py` and `diff_scope_summary.py` scripts.

- **Merge-marker scan** reads each file's blob at `--ref` via `git show
  <ref>:<path>` (works on an unmerged branch without checking it out), scoped
  to the whole tree or, with `--base`, to files changed since that ref.
  Detects `<<<<<<<`, `=======` (only inside a conflict), `>>>>>>>`, and
  `|||||||`; binary/undecodable blobs are skipped.
- **Branch-name convention**: confirmed during implementation that this repo
  has exactly one *stated* convention — `agent/<name>` for agent-created
  worktree branches (`Processes/SmallTask.md:63`,
  `Skills/land-worktree/SKILL.md:25`, `Skills/end-session/SKILL.md:189`).
  Existing branches otherwise follow no single documented pattern
  (`feature/work`, a legacy `worktree-<name>`), so the tool enforces a
  universal character rule (lowercase/digits/`_`/`.`/`/`) always, and an
  allowed-prefix rule only when `--prefix` is passed — never inventing a
  default beyond what's documented. Callers pass `--prefix agent/` exactly
  where that convention actually applies.
- **Diff-scope check**: compares `git diff --name-only base...ref` against
  `fnmatch` patterns from `--scope` and/or a `--scope-file` JSON's `files`
  list (the same shape as a `publish-work` `request.json`), flagging any
  changed file outside it. Skipped (not failed) when no base+scope is given.

All three are read-only: every `subprocess.run` call is `git show`/`diff`/
`ls-tree`, no write, delete, commit, or push call exists in the file
(confirmed by grep and by running it against a scratch repo with a planted
marker, a non-conforming branch name, and an out-of-scope file — findings
were reported correctly and the scratch repo's history/working tree were
unchanged afterward).

Wired in as a preflight step, report-only, never auto-blocking:
- `Skills/publish-work/SKILL.md` — new step 4 of "Prepare once", called with
  `--scope-file <request.json>` before `publish`/`check` ever runs.
- `Skills/land-worktree/SKILL.md` — replaced the narrower inline
  `git grep -nE '^(<<<<<<<|>>>>>>>)( |$)'` precondition with a call to the
  tool (`--prefix agent/`, since the landed branch is always an agent
  worktree branch here), which also now catches `=======`/`|||||||` and adds
  the branch-name check for free.

Both acceptance criteria verified: a planted merge marker is surfaced before
any merge/push in the scratch-repo test above, and the no-write/no-delete
claim is verified by reading the file (grep for `subprocess.run`, `os.remove`,
git mutation verbs — none found outside read-only git plumbing).

## Update 2026-12-12 — relocated to `bash_scripts`

The checker has no LLM/agent-specific logic, so on review it made more sense
to live in the engineer's own `~/Documents/Projects/bash_scripts` toolkit than
in this rules repo — moved there as `branch_hygiene.py` (repo root, matching
that project's flat layout; it is not an AIAgentCoreRules artifact anymore).
`Tools/publish/branch_hygiene.py` is deleted; `Skills/publish-work/SKILL.md`
and `Skills/land-worktree/SKILL.md` now call the `bash_scripts` copy by
absolute path instead, with a documented fallback (say so and skip the step)
if that toolkit isn't present on the machine running the agent.

While relocating, added an `--on-disk` mode (scans given paths straight off
disk instead of a committed ref's blob) so the check could also gate
`bash_scripts`' own `CommitAndPush` — the ref/`git show`-based scan can't see
content that isn't committed yet. Also fixed a real bug the move's testing
caught: the branch-name character rule ported from `engineering-support-kit`
(`^[a-z0-9_/.]+$`) rejected hyphens, which this repo's own branches use
throughout (`agent/publish-batch-closeout`,
`worktree-resume-button-query-path-fix`); widened to
`^[a-z0-9_./-]+$`. Caught because the first hygiene-check run in `GitCommands.sh`
testing used a hyphenated worktree branch name and flagged it incorrectly.

`bash_scripts/GitCommands.sh` now:
- runs the hygiene check (merge-marker scan, `--on-disk` over the exact files
  about to be committed) inside `CommitAndPush`, blocking the commit on any
  finding;
- runs it (ref-tree scan over the worktree branch) inside `LandWorktree`,
  blocking the merge on any finding — superseding that function's narrower
  inline conflict-marker-only check;
- adds a new `CheckBranchHygiene [branch] [-b <base>] [--prefix ...]
  [--scope-file ...]` command for ad hoc/manual use, documented with the
  file's standard `# Usage:` block so it shows up in `ARESHelp`.

Verified in scratch repos (never the real `bash_scripts` or `AIAgentCoreRules`
history): `CheckBranchHygiene` on a clean repo reports clean; `CommitAndPush`
blocks on a planted marker and leaves the file untracked/uncommitted;
`CommitAndPush` still commits normally when clean; `LandWorktree` blocks on a
worktree branch with a committed marker (no merge, no cleanup, worktree left
intact) and lands a clean hyphenated-name branch normally.
