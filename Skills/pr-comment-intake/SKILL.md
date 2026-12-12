---
name: pr-comment-intake
description: Classify the review threads on a PR as code-fix / doc-update / reply-only before starting work on them - inbound triage, the companion to /pr-review's outbound adversarial review. Pulls the PR's comments, review bodies and inline notes with pr_notes.py (the same gh api repos/<owner>/<repo>/pulls/<n>/comments shape /feature-pr already uses) and prints each bucket as a grouped list. Ties into /feature-pr's existing review-notes mechanism when the PR is already recorded under a feature, with no new storage. Use when the engineer runs /pr-comment-intake <PR>, or wants to triage review feedback before picking what to work on.
argument-hint: "<PR number or URL>"
---

# PR Comment Intake

Paths are relative to the AIAgentCoreRules root (the parent of the `Rules/` folder that holds
MetaRouter.md). Run from a folder inside the PR's git repository (gh resolves owner/repo from
its remote).

```yaml
cli: "<core>/Tools/doc-review/doc_review.py pr-notes <PR> --repo-dir <dir> --json"
```

## Steps

```yaml
steps:
  - "PR: the argument, a number or GitHub PR URL (take the number). None -> `gh pr view --json number` for the current branch's open PR; none open -> ask and stop."
  - "Fetch: run the cli above. Every note already carries a `bucket`, classified by pr_notes.classify_bucket from the file an inline comment is attached to: `code-fix` (a non-Markdown file), `doc-update` (a `.md`/`.mdx` file), `reply-only` (a conversation comment or review body - no file attached, so no code or doc change is implied)."
  - "gh failing (not logged in, wrong repo) -> report its error line and stop; suggest `! gh auth login`."
  - "Group the notes by bucket and print one short list per bucket, `code-fix` first, then `doc-update`, then `reply-only`: author, date, file:line (or the note kind when there is none), and a one-line clip of the body. Do not paste the raw JSON."
  - "Feature tie: check the PR number against every feature's `pull_requests` block the same way `/feature-pr` resolves its feature argument (list the folders with a progress file whose header lists this PR). Tied -> say so by name and point at `/feature-pr <PR> <FeatureName>` - that skill reads these same notes and tracks addressed ones in the feature's Checkpoint; this skill does not write a second copy of them anywhere."
  - "No feature tie -> the grouped list above is the full output. A `code-fix` item is scoped-in work for whichever batch or PR addresses it next (its one-line clip belongs in that work's own `Why` column, e.g. `/publish-batch`'s change table, when the time comes - this skill does not create that table itself); a `doc-update` item is a direct edit; a `reply-only` item needs a reply, not a change - draft one with `gh pr view <PR> --json comments,reviews` once the thread is tied to a feature, or by hand otherwise."
  - "End with the counts per bucket and, if every bucket is empty, say so plainly instead of printing nothing."
```

## Rules

```yaml
rules:
  - "Report only - this skill never edits code, never posts a reply, never resolves a thread."
  - "This REST shape has no `isResolved` field (that is a GraphQL-only concept) - if the engineer asks to filter out already-resolved threads, say this skill cannot tell resolved from unresolved and that the full note list is what is shown."
  - "Never invent a new file or draft to hold the classified list - it is derived fresh from `pr-notes` on every run, exactly like `/feature-pr`'s read step."
```
