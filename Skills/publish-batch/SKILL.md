---
name: publish-batch
description: Publish a CreateFeature task's C# code in small reviewable batches - plan the batches, commit and push each one on the task's own worktree branch, open a GitHub PR against the engineer's user branch with a table of files/types changed, what and why, then wait for the merge before starting the next batch. Records batch N of M in the feature's <FeatureName>_Progress.md. Use when the engineer runs /publish-batch, when Phase 4 starts a task, when a batch is ready for review, or when the engineer says a batch PR was merged.
argument-hint: "[plan|publish|status|finish] [FeatureName] [task id]"
---

# Publish Batch

## Authoritative feature state

Read `Processes/FeatureState.md` for the shared tool contract. `state.json` is authoritative;
Progress Markdown is generated. All legacy references below to editing progress mean tool
operations, never direct Markdown/JSON edits. Use focused `get`, revision-checked mutations,
and explicit migration for legacy features. Preserve engineer approval gates.


Use `batch` for batch state, `pr` for PR linkage, and `checkpoint` for acknowledgments/session membership. If writes are unavailable, supply the operation and payload for the engineer; never suggest pasting generated Markdown.


Paths are relative to the AIAgentCoreRules root (the parent of the `Rules/` folder that holds
MetaRouter.md). Run commands from the project root, or from the task's worktree once it exists.

Applies to C# and related files only: `.cs`, `.asmdef`, generated parsers, config JSON, and the
`.meta` files of those. Python tools, Markdown and agent metadata are exempt — they follow the
lane's normal flow. Unity serialized assets are never edited by the agent (host project rule).

```yaml
paths:
  features_root: "Run python3 <core>/Tools/setup/project_config.py --project <project-root> get features (CLI/env/config/legacy precedence)"
  progress_file: "<features_root>/<FeatureName>/<FeatureName>_Progress.md"
  tdd:           "<features_root>/<FeatureName>/<FeatureName>_TDD.md"

names:
  task_id:   "The TDD '#' column under '## Development plan' (e.g. T3); else the TaskList {id:}. No id → ask and stop; never invent one."
  id_column: "The doc-review Progress tab shows a TDD's '### V<n>' phases INSTEAD of the task list, and matches batches: entries by the TDD '#' column. A TDD with V-phases but no '#' column therefore never shows 'batch N of M', even when the TaskList has ids — plan's 'Task ids' step adds the column first."
  worktree:  "<FeatureName>-<task_id>"
  branch:    "feature/<FeatureName>/<task_id>"
  base:      "the branch checked out in the engineer's main checkout when the task starts (their user branch), recorded once per task"
  pr_title:  "[<FeatureName>] <task_id> batch <k>/<N>: <one-line summary>"

batch_size:
  - "One coherent concern per batch — the reviewer reads every line instead of skimming."
  - "Aim for ≤ 500 changed lines; group files that are related to one another rather than capping by file count — a single larger file may be its own batch."
  - "Follow Phase 4 order: interfaces → concrete classes → integration glue. A test file goes in the batch of the class it covers."
  - "Generated files (parsers, [GEN]) go in their own batch, marked generated in the table."

subcommands:
  plan:    "Start a task: worktree, branch, batch plan."
  publish: "Commit, push and open the PR for the current batch (or push fixes to its open PR)."
  status:  "Check the open PR; on merge, sync the branch and move to the next batch."
  finish:  "Record completion after the final batch merges, then remove the task worktree."
  default: "No subcommand → status if the task has an open_pr, else publish if it has a plan, else plan."
```

## Steps

```yaml
plan:
  - "Expects Phase 4's Task Table Proposal to have already run for this task (the engineer has seen the full, unbatched file table and asked to divide it): the batch split below must cover exactly that table's file set, not a different one."
  - "Feature and task: arguments; else the feature whose progress file lists this session's id8 under `sessions`, and the Checkpoint `next`. Unclear → list candidates, ask and stop."
  - "Base: git -C <main checkout> branch --show-current. It must exist on origin (git ls-remote --heads origin <base>); if not, ask the engineer to push it and stop."
  - "Fresh base: git -C <main checkout> fetch origin <base>, then git rev-list --count HEAD..origin/<base>. Non-zero → ask the engineer to pull in their main checkout and stop — the worktree branches from local HEAD, so a stale checkout re-shows merged batches."
  - "Reverse base freshness check: also run git rev-list --count origin/<base>..<base> in the main checkout to verify no unpushed local commits on the base exist. Non-zero → stop and ask the engineer to push the base first; unpushed commits will leak into the new PR."
  - "Task ids: the TDD has '### V<n>' headings under '## Development plan' but its task tables have no '#' column → before anything else, propose adding it as the first column of every V-phase table. Ids: the TaskList {id:} of the same task (match by title) when the TaskList has ids, so both files agree; else T1, T2 … across the whole plan. Show the id per row and wait for the engineer's OK, then edit the TDD (the feature folder is not in any repo). A TDD source of truth elsewhere (sources_of_truth, e.g. Confluence) → say the column must be added there too."
  - "Worktree: EnterWorktree(name: <worktree>) — the project settings branch it from HEAD and symlink the ignored folders. Then git branch -m <branch> so the branch name is stable."
  - "Verify worktree placement: compare the new worktree's git rev-parse HEAD against the main checkout's git rev-parse <base>. They must match; if they don't, the worktree branched from the wrong commit (e.g., develop's tip instead of the intended base). Stop and re-create the worktree."
  - "Batch plan: split the task's files from the TDD design into batches by batch_size. Show it as the batch plan table (format below) — never as a bulleted or numbered list — and wait for the engineer's OK; they may merge, split or reorder."
  - "Record (progress header, batches block): <task_id>: branch, base, plan (the batch titles), merged: 0, open_pr: null, prs: []. Set updated_at."

publish:
  - "Preconditions: one /audit run over the batch's files (Skill tool — a fresh subagent, not a self-review) with every violation fixed or reported, each file's cslint violations fixed or explained, and typecheck.py passes in the worktree. Any fails → fix or report, do not publish. Exception: a batch that adds a member to a StateV3 IPlayerData interface fails with CS0535 on the generated implementation until RunGenerationSequence runs, which only the Unity Editor can do on the engineer's main checkout. Ask: publish now with PR body flagging 'does not compile until regen; run it on <base> right after merge', or regenerate first. CS0535 on GeneratedImplementations/ must be the only error."
  - "Recheck base freshness before publishing: git fetch, then git rev-list --count HEAD..origin/<base>. Non-zero (task branch behind origin) → merge origin/<base> into the task branch before calling the publisher. A stale base causes the publisher to reject with 'files outside reviewed request.'"
  - "Read Skills/publish-work/SKILL.md. Prepare its request with only this batch's files; never include unrelated changes."
  - "New C# files have no .meta until Unity imports them: say so in the PR body; the engineer commits the generated .meta files after pulling."
  - "Commit message: the pr_title, then the attribution lines the session requires."
  - "Feature.phase selection: for a task under a TDD stage with no V-number (e.g. 'Final touches' or 'Post-launch'), select the nearest numbered stage or use the last numbered phase. Document this choice in the phase value's comment. Example: task T2 under 'Final touches' (not V0/V1/V2) → use V2 with note 'nearest final numbered stage.'"
  - "Prepare the publisher body_file. Body: 'Batch <k> of <N> — <FeatureName> <task_id> (<TDD V-phase>)', the change table, then the remaining batch titles, then the attribution line."
  - "Output the change table in the reply too (format below), followed by the PR URL."
  - "Run the publisher once with the feature section so it commits, pushes, creates/finds the PR, and records batch open_pr/prs, V-phase PR linkage and session membership through feature-state. On partial failure, resume the unchanged request; never repeat completed Git operations manually."
  - "Review fixes on an open PR: address notes through /feature-pr <PR>; prepare a new publishing request on the same branch, which reuses the open PR — no new PR. Output a change table for the fix commit as well."

status:
  - "gh pr view <open_pr> --json state,mergedAt,url."
  - "OPEN → say batch <k> of <N> is in review and stop."
  - "CLOSED without merge → ask whether to re-plan, reopen or abandon the batch; stop."
  - "MERGED → git fetch origin <base> && git merge --no-edit origin/<base> on the task branch (a merge: never rebase or force-push). This works for squash and merge-commit PRs alike."
  - "Record: merged += 1, open_pr: null; Checkpoint done gets '<task_id> batch <k>/<N> (PR #<PR>, merged): <files>'; next = the following batch, or '/publish-batch finish' when merged == len(plan)."
  - "Then continue with the next batch's files (Phase 4 per-file checklist) and publish it."

finish:
  - "Only when merged == len(plan) and open_pr is null."
  - "Record: Checkpoint done gets '<task_id> published (<N> batches, PRs #…)'; next = the next task."
  - "When feature state is tracked and all integration goes through PRs, use /publish-work from the task worktree to open a docs-only PR against the recorded base. Include the final merged-batch record, completed task status, next-task checkpoint, regenerated Progress Markdown, and any matching task-status documentation. Omit the publisher's feature batch fields because this PR follows the final implementation batch."
  - "Keep the task worktree and branch until the closeout PR is verified merged and the final checkpoint is on the base."
  - "ExitWorktree(action: remove) — or, if this session did not enter it, git worktree remove .claude/worktrees/<worktree>. Delete the local branch. Ask before git push origin --delete <branch> (GitHub may already have deleted it)."
  - "Tell the engineer to pull <base> in their main checkout before the next task."
```

## Change table

One row per file added, modified or removed; types named so the reviewer can find them.
`Change` uses the same 🟢 **NEW** · 🟡 **MOD** · 🔴 **DELETE** tags as the batch plan table.

```markdown
| Change | File · Type | What changed | Why |
|---|---|---|---|
| 🟢 **NEW** | `Scripts/Foo/IFooService.cs` · `IFooService` | New interface: `Load()`, `IsReady` | Lets HUD code depend on the service, not the manager (TDD §3.2) |
| 🟡 **MOD** | `Scripts/Foo/FooManager.cs` · `FooManager` | Implements `IFooService`; `Load` now awaits config | Design step 2; was blocking the main thread |
| 🔴 **DELETE** | `Scripts/Foo/FooHelper.cs` · `FooHelper` | Deleted | Logic folded into `FooManager.Load` |
```

`Why` cites the TDD section, the design decision or the review note — never "requested".

## Batch plan table

The `plan` step's proposal. One bold line per batch (`**Batch <k>/<N> — <title>** · <total> lines`),
then one table row per file it adds, modifies or removes, then one summary table for the whole
plan. Tables only: no bullets, numbered lists or listing prose anywhere in the proposal.

**Batch 1/2 — Foo service contract** · ~55 lines

| Type/File changing | Type of change | Why (TLDR) | How (TLDR) | Line count |
|---|---|---|---|---|
| `IFooService` · `Scripts/Foo/IFooService.cs` | 🟢 **NEW** | HUD depends on the service, not the manager (TDD §3.2) | New interface: `Load()`, `IsReady` | ~20 |
| `FooManager` · `Scripts/Foo/FooManager.cs` | 🟡 **MOD** | Design step 2 | Implements `IFooService` | ~25 |
| `FooHelper` · `Scripts/Foo/FooHelper.cs` | 🔴 **DELETE** | Logic folded into `FooManager` | File removed | −10 |

| Batch | Files | Lines | Within batch_size |
|---|---|---|---|
| 1/2 Foo service contract | 3 | ~55 | yes |
| 2/2 HUD wiring | 2 | ~120 | yes |

```yaml
batch_plan_table:
  type_file:      "The type first, then the path. A generated file adds (generated) after the path."
  type_of_change: "🟢 **NEW** · 🟡 **MOD** · 🔴 **DELETE** — the change-tag emoji colors of Rules/ChangeClassification.md, so the plan matches the TDD's file list and diagrams."
  why_how:        "One short clause each. Why cites the TDD section or design decision; How names the concrete change."
  line_count:     "Added + removed lines. Files already written in the worktree: the exact count from git diff --numstat <base> (or wc -l for a new untracked file). Not yet written: an estimate from the TDD design, prefixed ~."
  summary:        "One row per batch: files, line total, and whether it is within batch_size (≤ 500 lines, one coherent concern); 'no — <reason>' when it exceeds it."
```

## Rules

```yaml
rules:
  - "One open PR per task at a time: batch k+1 is not published until batch k is merged."
  - "A merged PR is the engineer's acknowledgment for every file in it (Phase 4 per-file acknowledgment)."
  - "Never push to <base> directly, never force-push, never merge a PR yourself — the engineer merges on GitHub."
  - "Write only to the progress file of the chosen feature; never edit a block under 'Gates Passed'."
  - "Feature-state write refused → report publication as incomplete and retain the publisher resume command; never suggest pasting YAML into generated Progress Markdown."
  - "Publisher prerequisite or authentication failure → report its concise setup guidance and stop; do not fall back to connectors or browser automation."
```


## Phase 3 task plan artifact

Register the Markdown proposal with feature-state under `task_Tn_plan`. Add a `Use cases: UC-1, UC-2` line, then the task-wide file table. Under `## Batch Plan`, use one `### Batch 1 — Title` heading per batch, numbered in the same order as the batch titles in feature state. Repeat the table under each heading with that batch's scope and estimates. Reuse row IDs when referencing the task-wide files.

| ID# | File/Type Name | Why it changes (TLDR) | How it changes (TLDR) | Change complexity (rough lines of code) |
|---|---|---|---|---:|
| 1 | `Example.cs` | Connect the new editor view. | Register the view factory. | ~8 |
