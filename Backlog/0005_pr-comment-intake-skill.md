# 0005 — PR-comment intake/triage skill

- **Priority:** Medium
- **Effort:** Small
- **Lane:** small_task
- **Depends on:** none

## Problem

`Skills/pr-review` produces *outbound* adversarial review only — findings the
agent generates against an open PR. There is no AIAgentCoreRules equivalent
for *inbound* review: classifying comments a human reviewer left on a PR
before starting work on them.

JF (`~/Documents/Projects/JF`) has `pr_comment_intake.sh` / `pr_reply_pack.sh`,
which classify incoming review threads (code-fix vs. doc-update vs.
reply-only) before work starts, alongside `review_checklist.py` and
`review_loop_guard.py`.

## Build

- New `Skills/pr-comment-intake/SKILL.md` — pulls review threads for a given
  PR via `gh` (reuse the same `gh api repos/foo/bar/pulls/123/comments` shape
  `Skills/feature-pr` already uses), classifies each thread as
  code-fix / doc-update / reply-only, and writes the classified list into
  wherever `/feature-pr`'s "review notes" already live for that feature, or
  into `Skills/publish-batch`'s per-batch change table when there's no
  feature tie.

## Acceptance criteria

- Running `/pr-comment-intake <PR>` against a real PR with mixed comment
  types produces a correctly bucketed list (spot-check a few threads by
  hand).
- The output integrates with `/feature-pr`'s existing addressed-notes
  mechanism without requiring a new storage location.
