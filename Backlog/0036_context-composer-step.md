# Context composer step

- **Priority:** Medium
- **Effort:** Small
- **Lane:** investigation
- **Depends on:** none
- **Status:** Open

## Problem

Investigate and implement if valid a step to create the base context for an agent after input.

The idea is to consider using a lightweight agent (like haiku or luna) to prepopulate the context with the required routing, tags, rules, governance and other specifics that are needed after an user input, then compress and cache it for reuse instead of having to compile it every time.

The goal is to reduce the cost of `Session startup overhead` and `Conversation growth`

We should confirm if this is:
1. Possible/feasible to do.
2. Useful to do, basically, will this actually help improve the metric for our target areas?
3. How cost effective this would be?

If all gates pass then we could move on to implementing it.

Confirmed against the live tooling and against Claude Code's own documented hook model (checked
2026-12-15, not from memory): the literal mechanism described above does not fit how either this
repo or Claude Code actually work, for two independent reasons.

- **Hooks cannot rewrite or filter what CLAUDE.md's `@path` imports resolve into context — only
  append to it.** Per Claude Code's hooks documentation
  (`https://code.claude.com/docs/en/hooks-guide.md`): "Command hooks communicate through stdout,
  stderr, and exit codes only. They can't trigger `/` commands or tool calls," and for
  `SessionStart`/`UserPromptSubmit`/`UserPromptExpansion`/`PostModelSwitch` hooks, "Claude Code
  adds stdout it treats as plain text to Claude's context" as a system reminder. The import chain
  (`@GitIgnoreExternals/AIAgentCoreRules/Rules/MetaRouter.md` etc., resolved from this project's
  own `CLAUDE.md`) is loaded before any hook runs; a `SessionStart` hook — this repo already has
  one, `Tools/session-lifecycle/session_lifecycle.py`'s `hook-start`, which injects the "Session
  tracking" block — can only add a separate block after that resolution, not replace, compress,
  or filter what was already injected. There is no documented `InstructionsLoaded`-style hook (or
  any other) that runs *before* import resolution and could substitute a precomputed/condensed
  version.
- **Neither Claude Code nor the Claude API has a smaller-model preprocessing pass for the system
  prompt.** Context compaction (`https://code.claude.com/docs/en/context-window.md`) summarizes
  with the same model handling the conversation, not a cheaper one. The Claude API's documented
  context-cost mechanisms (prompt caching, compaction, extended thinking, context editing — see
  `https://platform.claude.com/llms.txt`) are all single-model strategies; none hands a cheaper
  model the job of condensing another model's context before it sees it. "Fast mode" (mentioned
  elsewhere in this project's own tooling) is Opus with faster output, not a smaller model, and is
  the only documented "lightweight" context-related feature Claude Code ships today.

Separately, what the idea calls "compile context every time" is not quite what happens today.
This project's own `CLAUDE.md` marks exactly four files `## apply: always`
(`MetaRouter.md`, `StopAndVerify.md`, `CoreTags.md`, plus the host project's `ProjectRules.md`/
`SystemIndex.md`) — a fixed, unconditional block, ~33.5KB raw text (~8.4K tokens at 4
chars/token) loaded on every session regardless of the user's input. Everything else
(`CodingStandards.md`, `ArchitecturalPrinciples.md`, `BugFix.md`, etc.) is already loaded lazily:
`MetaRouter.md`'s own routing table is the classification step, performed inline by the session's
own model via `Read`, and only the files its `mode_fork`/`routing` tables name for the classified
task are ever opened. So the "required routing, tags, rules, governance... needed after an user
input" framing already has a cheap, working answer for the *variable* part of context — the main
model classifies and self-selects via `Read`, nothing is eagerly loaded. The only genuinely fixed,
every-session cost is the four always-on files themselves, which no per-input routing step (agent
or otherwise) can shrink, because they are loaded before the user's first message is even seen.

That fixed cost is real and sizable: `Tools/session-lifecycle/token_breakdown.py` buckets it as
`STARTUP` ("system prompt + CLAUDE.md + memory, essentially fixed per session"), and real
compiled session metrics under `GitIgnoreReports/Sessions/*/metrics.md` show `Session startup
overhead` at 30-70%+ of a session's total tokens across multiple recent sessions (e.g. 70.8%,
63.0%, 57.3%, 52.1%, 51.5%, 46.9%, 44.8%, 37.6%, 31.8%, 30.7%). So the underlying cost concern
behind this item is grounded and worth addressing — the specific mechanism proposed (an agent
pre-pass that composes/compresses/caches context before or during a session) just isn't how to
get there, given the two findings above.

## Build

- Treat this as Investigation Mode output, not a direct code change — the three numbered gates in
  the Problem section (feasible? useful? cost-effective?) are exactly Investigation Mode's shape
  (`Rules/InvestigationMode.md`), and the feasibility gate already fails for the literal mechanism
  as described (see Problem). Writing a composer tool against it would build infrastructure a hook
  cannot actually wire into this harness.
- Write up the two grounded findings above (hooks append-only; no smaller-model preprocessing
  pass exists) as the feasibility verdict, each claim cited to its source
  (`code.claude.com`/`platform.claude.com` docs, or this repo's own `hook-start` behavior) per
  `Rules/StopAndVerify.md`'s `[BEHAV]` rule — do not restate them as settled fact without
  re-confirming the cited docs are still current at investigation time.
- Separately evaluate the one part of the idea that *is* locally actionable: whether the four
  always-on files' own prose density can be reduced, since that is the only remaining lever on
  `STARTUP` (everything else already loads lazily via `MetaRouter.md`'s routing). Scope this as
  its own candidate, not as something to attempt inline here — it is a documentation-editing pass
  on `Rules/MetaRouter.md`, `Rules/StopAndVerify.md`, `Rules/CoreTags.md` (and the host project's
  `ProjectRules.md`/`SystemIndex.md` where applicable), in the same spirit as the `[TRIM]` tag
  already applies to tool output, not a new tool or runtime mechanism.
- Quantify what a density pass could plausibly save (rough token delta per always-on file) against
  the ~8.4K-token fixed baseline measured here, so the follow-up candidate (if any) can be sized
  as `small_task` or `large_task` rather than left vague.
- Confirm whether `Conversation growth` (the other metric named in the Problem) has any lever this
  item's mechanism could have touched — per `token_breakdown.py`, growth is "everything the
  remainder adds afterward," i.e. this session's own conversation, which a startup-time composer
  step cannot affect either way; state this plainly so the recommendation doesn't imply a benefit
  to `Conversation growth` that the mechanism was never going to produce.
- Produce the recommendation as an Investigation Mode output document under the project's
  `design_documents` root (resolve via
  `python3 Tools/setup/project_config.py --project <project-root> get design_documents`), per
  `Rules/InvestigationMode.md` — not code, and not a rewrite of this backlog item's own Problem
  section.

## Acceptance criteria

- The output document states plainly that the proposed mechanism (an agent pre-pass that
  prepopulates, compresses, and caches context before the main session reads it) is infeasible
  given Claude Code's hook model and the absence of any smaller-model context-preprocessing
  feature, with each claim cited to its source — it does not recommend building this as specified.
- The document distinguishes the fixed always-on cost (the four `## apply: always` files, no
  further routing-based savings possible since they load before the user's input exists) from the
  variable cost (everything else, already lazily routed by `MetaRouter.md` today) — it does not
  propose re-building the lazy-loading behavior that already exists.
- The document states the measured scale of the fixed cost (raw size of the always-on files vs.
  the `STARTUP` bucket's share of real session totals in `GitIgnoreReports/Sessions/*/metrics.md`),
  grounding why the underlying concern is worth tracking even though this mechanism isn't the fix.
- If a density-editing pass on the always-on rule files is identified as a viable follow-up, the
  document names the specific files and a rough token-savings target, scoped small enough to land
  as its own `small_task` (or `large_task`, if it turns out large) backlog item rather than
  attempted here.
- A trigger condition is named for revisiting the original idea (e.g. "if Claude Code ships a
  documented hook or feature that can filter/replace resolved CLAUDE.md content before injection,
  or a smaller-model context-preprocessing pass"), consistent with how Backlog 0009, 0031 and 0035
  closed out their own "not yet" recommendations.
