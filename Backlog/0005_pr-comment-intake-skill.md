# 0005 — PR-comment intake/triage skill

- **Priority:** Medium
- **Effort:** Small
- **Lane:** small_task
- **Depends on:** none
- **Status:** Resolved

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

## Resolution

Built on the existing `pr_notes.py` module (used by `/feature-pr` and `doc_review.py pr-notes`)
rather than adding a parallel GraphQL-based fetcher like JF's `pr_comment_intake.sh`, since this
repo already fetches PR comments through the plain REST shape
(`gh api repos/<owner>/<repo>/pulls/<n>/comments` + `gh pr view --json comments,reviews`) that
the backlog item asked to reuse.

- `Tools/doc-review/pr_notes.py` — added `classify_bucket(location)`: `doc-update` for an inline
  comment on a `.md`/`.mdx` file, `code-fix` for any other file, `reply-only` for a conversation
  comment or review body with no file attached. Every note (`_note`) and thread (`_thread`) now
  carries a `bucket` field, so `pr-notes`, `pr-pull`'s draft JSON, and `/feature-pr`'s existing
  read step all get it for free — no second fetch, no new file.
- `Tools/doc-review/doc_review.py` — `pr-notes`'s text output now prefixes each line with
  `[bucket]`.
- `Tools/doc-review/tests/test_pr_review.py` — unit test for `classify_bucket` plus bucket
  assertions on the existing fetch/pull fixtures (8/8 pass; full `Tools/doc-review` suite:
  203 run, 2 pre-existing failures in `test_page_contract.py` unrelated to this change, from the
  already-modified-in-the-working-tree `Tools/dashboard` front-end).
- `Skills/pr-comment-intake/SKILL.md` (new) — the `/pr-comment-intake <PR>` skill: fetches notes
  via the `pr-notes --json` CLI, groups by bucket (code-fix, then doc-update, then reply-only),
  checks whether the PR is already tied to a feature (same lookup `/feature-pr` uses) and, if so,
  points at `/feature-pr <PR> <FeatureName>` instead of keeping a second copy of the notes
  anywhere; report only, no new storage, ever. Documents that this REST shape has no
  `isResolved` field (GraphQL-only), unlike JF's `pr_comment_intake.sh`.
- `Documentation/08_Commands.md` — added the command row and source-file link (doc sync, not
  counted toward the SmallTask file limit).

Verification: no PR in this repo currently carries review comments to exercise end-to-end
against real data, so `classify_bucket` was spot-checked against a hand-built fixture modeling
all four real comment/review shapes this repo's PRs can produce (a `.cs`-file inline comment, a
`.md`-file inline comment, a conversation comment, and a review body) — each bucketed correctly —
and `doc_review.py pr-notes 12 --repo-dir .` was run against a real (comment-free) PR in this
repo to confirm no crash on empty data.
