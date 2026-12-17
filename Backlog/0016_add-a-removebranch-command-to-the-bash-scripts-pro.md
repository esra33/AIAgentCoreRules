# Add a RemoveBranch command to the bash_scripts project

- **Priority:** Medium
- **Effort:** Small
- **Lane:** small_task
- **Status:** Resolved (2026-12-15)

## Problem
This should be a fairly simple command that deletes a branch from local and remote in a single pass.

## Resolution (2026-12-15)

"The bash_scripts project" is the separate personal shell-functions repo at
`~/Documents/Projects/bash_scripts` (not an AIAgentCoreRules tool) — an initial pass
mistakenly added this to `Tools/setup/install.py` in this repo instead; that was reverted
before implementing the real target.

Added `RemoveBranch <branch> [-f]` to `~/Documents/Projects/bash_scripts/GitCommands.sh`,
modeled on the existing local+remote branch-delete block already inline at the end of
`LandWorktree` (same file): deletes `<branch>` locally (`git branch -d`, or `-D` with `-f`)
and from `origin` if it exists there, in one pass, skipping whichever side is already
absent. Refuses the branch currently checked out, and refuses a branch still checked out
in a worktree (same `git worktree list --porcelain` scan `LandWorktree` already used),
telling the engineer to remove the worktree first. Errors only when the branch exists on
neither side.

`LandWorktree`'s own inline delete-local-then-delete-remote block was replaced with a call
to the new `RemoveBranch "$branch"`, removing the duplication, with no behavior change
(same safe `-d` delete, same remote-exists check before pushing `--delete`).

Verified with `bash -n` (syntax) and functional runs against throwaway temp repos (a local
repo + a bare "remote", never `~/Documents/Projects/bash_scripts`'s own history):
deletes local+remote together; refuses the checked-out branch; refuses an unmerged branch
without `-f` then succeeds with `-f`; refuses a branch checked out in a linked worktree;
errors on a branch that exists on neither side; and a full `LandWorktree` run (worktree +
push to a bare remote) still merges, pushes, removes the worktree, and deletes the branch
correctly through the refactored call.
