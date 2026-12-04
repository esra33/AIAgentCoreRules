# 0007 — Branch/merge hygiene preflight checks

- **Priority:** Medium
- **Effort:** Small
- **Lane:** small_task
- **Depends on:** none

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
