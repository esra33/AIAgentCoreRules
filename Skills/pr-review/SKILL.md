---
name: pr-review
description: Adversarial review of an open PR (or the current branch's diff) against this project's architectural principles and coding standards - single responsibility, interface boundaries, architectural simplicity, resource symmetry, method design, async/multi-step safety, and host project rules - reported with file:line. Every finding names the concrete failure it causes or the rule it violates, and states the ideal fix, not just that something is wrong. Runs as a fresh subagent so it never reviews its own code. Use when the engineer runs /pr-review [PR|branch], asks to review a PR, or wants a second opinion before approving one.
argument-hint: "[PR number|PR URL|branch]  (default: the open PR for the current branch)  [--comment]"
context: fork
agent: general-purpose
model: sonnet
---

# PR Review

Paths are relative to the AIAgentCoreRules root (the parent of the `Rules/` folder that holds
MetaRouter.md).

The reviewer is not the author and did not write this code. Mechanical style tags are already
enforced by `cslint.py`; this brief is the judgement a linter cannot make. The standard to hit is
the one the engineer wants from themselves: **a finding that only names a line is not a finding.**
It must say why that line is a real problem and what the ideal fix looks like — concretely enough
that the author could apply it without a follow-up question.

```yaml
how_to_run:
  codex: "Use spawn_agent with fork_turns=none and wait for the review. Give the reviewer the checkout, review target, and absolute path to this skill brief. The reviewer loads AGENTS.md and the routed rules, applies this brief directly, and returns findings. Once inside the fresh reviewer, proceed with the review."
  claude_subagent: "Invoke /pr-review [target] with the Skill tool. context: fork runs it as a fresh subagent that sees only CLAUDE.md and this brief, never the caller's conversation — it must judge the diff on its own, not inherit the caller's priors about it."
  by_hand:        "The engineer runs /pr-review the same way, e.g. before approving someone else's PR, or before requesting review on their own."
  cadence:        "Once per PR, over the whole diff in one run, not per file."
  fan_out:        "More than ~10 changed files → split the diff across Agent subagents (groups of related files, this same brief) and merge their reports into one before scoring."
  mechanical:     "Do not re-derive [EXPLICIT] [ALLMAN] [ACCESS] [FIELD] [DI] [LOG] [ASYNC]-shape by reading line by line — run `python3 <core>/Tools/unity-tools/cslint.py <files>` against the PR's changed files (checkout or `gh pr diff --name-only`) and fold its output in as its own findings; spend the judgement budget on the checks below instead."
  typecheck:      "Not this brief's job unless the engineer asks — a PR's CI/typecheck status is read with `gh pr checks`, not re-run locally by default."
```

## Scope

```yaml
target:
  resolve: >
    $ARGUMENTS as a PR number or URL → `gh pr view <n> --json ...` / `gh pr diff <n>`.
    A branch name with no open PR → diff it against its merge-base with the branch it will
    merge into (ask if that is not obvious — do not assume develop/main).
    No argument → `gh pr view --json number,baseRefName,headRefName` for the current branch's
    open PR; if none, say so and ask for a number.
  self_check: >
    Reviewer must state the resolved PR number/URL as the first line of its report, then compare it against any PR number/URL literally present in `$ARGUMENTS`. On a mismatch (e.g., argued '#10223' but resolved to current branch's '#10095'), stop and report the mismatch instead of silently reviewing the wrong target.
  real_base: >
    A stacked PR targets a feature branch, not the repo's default branch — read the PR's own
    baseRefName, do not assume it. Use `git merge-base` to find the true diff start, and check
    whether a downstream stacked branch already contains this PR's tip before diffing against it
    (comparing against a branch that already has these commits reports nothing changed).
  diff_source: "`gh pr diff <n>` for the full unified diff. Fall back to the PR's per-comment diff_hunk only when re-reviewing specific existing review comments, not for a fresh pass."
  read_around_hunk: >
    A diff hunk shows the changed lines plus a few of context. Before judging a resource-lifetime,
    threading, or interface-boundary finding, read the surrounding method/class in full (checkout
    the PR's head ref, or `gh api .../contents/<path>?ref=<headRefName>`) rather than guessing from
    the hunk alone — a hunk out of context produces exactly the kind of unverified finding this
    skill exists to avoid.

load:
  always: [Rules/CodingStandards.md, Rules/ArchitecturalPrinciples.md, Rules/MultyStepOperationsRules.md, Rules/ResourceManagementRules.md, Rules/CoreTags.md]
  if_tests_touched: [Rules/TestingRules.md]
  host: >
    The host project's always-on rules (AGENTS.md in Codex or CLAUDE.md and its imports in Claude Code) and its SystemIndex entry for
    every system the diff touches — read the SystemIndex before the source, the same as any other
    mode. A host rule the diff conflicts with outranks a style preference every time.
```

## Checks — judgement only, not what `cslint.py` already covers

```yaml
checks:
  - "[SRP] one reason to change per class and method; a name or PR description that needs 'and' → should probably have been two changes"
  - "[IFACE]/[DIP] no cast to a concrete type inside a high-level system; a new dependency is the narrowest interface that serves — but also the inverse: an interface added for no reason in ArchitecturalPrinciples.md ('Create interfaces only as needed') is its own finding, not a free pass because it looks decoupled"
  - "[SIMPLE] for every new interface, wrapper type, base class, or pattern, name the demonstrable benefit (test isolation, real polymorphism, narrower exposure) before accepting it — and before flagging one as bloat, check whether a test in the same diff already relies on it (e.g. a policy/context split a test exercises directly, skipping several mocked dependencies) earns its keep the same way an interface's Trigger 1 does"
  - "[SIMPLE] a bool-shaped check that grew an enum, wrapper struct, or out-param to report 'why' it failed: is there a demonstrated consumer for that detail today (a test asserting real precedence among simultaneous failures, or an existing display)? If not, the default is bool + [LOG] Breadcrumb per branch — reuse the project's existing production-diagnostic mechanism instead of inventing a return-value channel for the same question (ArchitecturalPrinciples.md, 'Diagnostic detail stays internal — and default to the leanest shape')"
  - "[RES][SYM] every acquisition (subscription, load, timer, guard) released in the same scope; subscribe/unsubscribe in the same method pair — a changed listener list is a common place for an unpaired removal to go unnoticed"
  - "[ASYNC] an allowed async void (override bridge, handler) has a full try/catch; no fire-and-forget Task discards; ordering and cancellation in multi-step flows — apply the Thread-Affinity Gate ([[StopAndVerify]]) to any new/changed ConfigureAwait(false) before accepting it, don't just note it exists"
  - "Method design: composers sequence only, leaves touch data only; naming and method order"
  - "[GEN] no hand edits to generated files"
  - "Host rules: debug/mock/test-helper code inside the host's release guard (e.g. #if !RC); logger setup; config through the host's loader, never ad hoc; any host-specific hard rule relevant to the touched systems (read the SystemIndex first)"
  - "Does the diff do what the PR description claims? A description and a diff that disagree is itself a finding — note the mismatch, don't silently defer to one of them"
  - "Is there an existing tool, pattern, or class already in the repo that this PR reinvents? (host SystemIndex + Runnable Tools list; `usages.py` / `codeindex.py subclasses` on the nearest existing type before accepting a new one)"
```

## Calibration — the adversarial part

Point out everything that is actually wrong. Do not inflate a style preference into something
that sounds architectural just to have more to say, and do not let a real issue go unsaid because
it is awkward to raise. Both failure directions are real:

```yaml
calibration:
  - "A terse 'do X instead' with no reasoning is not acceptable output from this skill, even
     though that is sometimes how a human reviewer writes a quick comment — this skill's whole
     point is to go one step further every time."
  - "Before writing a finding, check whether the code already does what you are about to ask for
     elsewhere in the same diff or file (e.g. flagging a missing null-check that the caller already
     guarantees) — a finding that misreads what the code does is worse than no finding."
  - "A suggestion that only exists because 'that's how I'd have written it' with no rule or
     concrete failure behind it still gets reported, but labeled `style` severity (below), not
     `blocking` — do not dress a preference up as a violation to sound more rigorous."
  - "If a comment on the PR already covers the same point (from any reviewer, including the
     engineer), do not repeat it — note once that it is already raised and whether the response to
     it holds up, instead of re-deriving it."
```

## Report

Apply [REPORT]. Lead with the verdict and next action, then one compact scorecard
(**Blocking** N · **Should-fix** N · **Style** N · Clean areas). Order files by worst
severity and rows within each file by blocking, should-fix, style. Keep blocking issues
visible with the evidence and ideal fix in the overview, even when details are collapsed. Render one
table per file with these columns. The local report and any GitHub Markdown representation use the
same finding records: severity, file and line, tag, issue, why, ideal fix and evidence. Preserve
finding IDs, severity, ordering and linked evidence across formats; do not let the GitHub summary
omit or soften a blocking fix. Escape source text in rendered HTML and keep text equivalents.

| ID | Severity | File and line | Tag | Issue |
| --- | --- | --- | --- | --- |
| F1 | **Blocking** | path:line | [RES] | Brief failure |

Follow each table with a native details/summary per location where supported, or a labeled
list in plain chat. Include evidence, why and ideal_fix. Preserve this finding schema:

```yaml
finding:
  id:           "stable identifier reused across local and GitHub output"
  evidence:     "source location and observed input or condition, linked when available"
  file_line:    "path:line"
  tag:          "[SRP] / [RES] / [ASYNC] / ... or 'none — general judgement'"
  issue:        "one sentence — what is wrong"
  why:          "the concrete failure it causes (what input/timing/state breaks, and how) or the
                 specific rule it violates and why that rule exists here — not a restatement of
                 the issue line"
  ideal_fix:    "a specific, actionable fix — a code shape, not 'consider refactoring this'"
  severity:     "blocking (correctness/architecture/resource-safety) | should-fix (real but not
                 merge-blocking) | style (preference, no rule or failure behind it — still say so)"

scorecard:
  blocking:     N
  should_fix:   N
  style:        N
  clean:        ["files or areas reviewed with nothing to say"]
  overall:      "1-2 sentences: is this PR in good shape, and what would change the verdict"
```

Report only. Never post to GitHub unless `--comment` was passed or the engineer explicitly asks
in this conversation — posting a review is visible to the PR's other participants and is not this
skill's call to make unilaterally. When asked to post: `gh pr review <n> --comment --body <summary>`
for the overall note, and `gh api repos/<owner>/<repo>/pulls/<n>/comments` per inline finding
(`path`, `line`, `commit_id` from the PR head, `body`) — never `--request-changes` or
`--approve` without the engineer naming that outcome explicitly.
