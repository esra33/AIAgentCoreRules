# Improve intra model communication

- **Priority:** Low
- **Effort:** Medium
- **Lane:** investigation
- **Depends on:** none
- **Status:** Resolved — see [Resolution](#resolution) below. Investigation document:
  `Assets/GitIgnoreAssets/DesignDocuments/IntraModelCommunication.md`.

## Problem
I'm looking into reducing the cost of intra model communication and a friend was looking into a similar issue and shared his investigation results, so I want us to evaluate them and implement the ones that make the most sense to our tools

```
Here are the main alternatives, roughly ordered from most conventional to most experimental.


Structured messages (already common)Agents exchange JSON, protobuf, or typed schemas. Function calling works this way: the sender fills in named fields with defined types, and the receiver validates them. Emerging standards like Anthropic’s Model Context Protocol (for connecting agents to tools and data) and Google’s Agent2Agent protocol (for agent-to-agent tasks) follow this pattern. The strengths are precision, cheap parsing, and easy validation. The weakness is that the schema must anticipate what agents need to say, so unusual situations can fall outside it.
Shared state (blackboard architectures)Instead of messaging each other, agents read and write a common workspace: a database, a document, or a task board. Each agent sees the current state and acts on it. This avoids long message chains and makes the system’s state easy to inspect at any point. It’s often combined with structured records and is a good fit for multi-step pipelines.
Compressed or constrained natural languageAgents keep using words, but within limits: a restricted vocabulary, abbreviations, or a grammar. Prompt compression tools (such as LLMLingua) shorten prompts while keeping most of the meaning, which reduces cost without changing the channel. This keeps much of English’s readability but loses some nuance.
Learned or emergent protocolsAgents are trained, or left to interact, until they develop their own signaling conventions. Research on emergent communication has repeatedly found that agents trained on cooperative games invent compact symbols that work well for the task. These codes can be very efficient, but they often mean nothing to outside observers, and they may not transfer to new partners or tasks. Some work also suggests that agents can drift toward shortcuts that only work within their training setup.
Latent-space communicationInstead of producing text, one model passes its internal representations to another. Variants include:



Activation sharing: transferring intermediate hidden states from one model to another.
KV-cache sharing: reusing one model’s attention cache so the next model doesn’t have to reprocess the context.
Continuous reasoning: letting a model reason in hidden vectors rather than writing out words. Meta’s Coconut work is an example.
This can be much faster and carry more information per step than text. The big costs are that the channel is opaque to humans, and it usually only works between models with compatible internals, which limits portability across vendors.


Trade-offs at a glance

Approach.                          Precision	        Efficiency	       Human-readable	Works across different models
Natural language (English)     Low to medium	Low	                High	                High
Structured messages	        High	                High	                Medium to high	High
Shared state	                High	                High	                High             	High
Compressed language      	Medium         	Medium to high	Medium	       High
Emergent protocols	        High within task	Very high	        Low            	Low
Latent communication	        Very high	        Very high	        Very low	      Low


Practical takeaway: most production systems use structured messages and shared state for data and actions, and reserve natural language for intent, negotiation, and explanations. The experimental methods can be powerful, but they trade away the visibility people rely on to audit and debug multi-agent systems. That’s why many safety-focused teams favor readable channels, even when a denser one would perform better.
```

Confirmed against the live repo: this is not a greenfield decision. Three of the five categories
are already in production use here, under different names than the friend's research uses:

- **Structured messages** — `ReportFindings` (typed findings list) is the required output shape
  for `/code-review`, `/audit` and `Skills/pr-review/SKILL.md` (referenced in
  `Rules/MetaRouter.md`, `Processes/LargeTask.md`, `Processes/SmallTask.md`). The Workflow tool's
  `agent()`/`pipeline()`/`parallel()` primitives (`workflow-authoring` skill) already pass typed
  JSON between agent stages via a `schema` option — e.g. the canonical `review-changes` pattern
  pipes a dimension's findings schema straight into a verification agent's input. No workflow
  script currently lives in this repo (no `.claude/workflows/` directory), so this mechanism is
  available but unused here today.
- **Shared state (blackboard)** — this is the most mature pattern in the repo, not a gap.
  `Tools/feature-state/feature_state.py` + `<feature-directory>/state.json` is a textbook
  blackboard: every lifecycle skill reads and writes a common workspace instead of passing
  messages directly, with optimistic-concurrency revisions (`Processes/FeatureState.md:46-50`)
  and a documented writer/reader matrix per top-level key (`Processes/FeatureState.md:84-107`).
  `Tools/governance/audit.py`'s hashed-session-id JSONL log (`write_audit()`/`read_recent()`,
  `Tools/governance/audit.py:35,59`) is a second, smaller blackboard for policy decisions. Backlog
  0024 ("Routing and governance graph improvements") is already building request-level
  exploration on top of this exact mechanism — any blackboard improvement belongs there, not here.
- **Compressed/constrained language** — `Rules/StopAndVerify.md`'s `[TRIM]` tag
  (`Rules/CoreTags.md`'s `[TRIM]` row) is this repo's existing answer to the "efficiency" column
  of the friend's trade-off table: pipe tool output through `tail`/`grep`/`head`, summarize
  instead of pasting raw output, don't re-read a bloated result. It compresses what crosses the
  context boundary, not the natural-language channel itself (no LLMLingua-style prompt
  compression exists here, nor would it fit a CLI-driven harness where the engineer needs to read
  the same text the model does).
- **Emergent protocols and latent-space communication** — confirmed absent, and not applicable.
  Per Backlog 0031's exhaustive grep, this repo never calls the Anthropic/OpenAI SDK directly; it
  only shells out to the `claude`/`codex` CLIs as independent, text-in/text-out subprocesses
  (`Tools/session-lifecycle/resume_launch.py`'s `build_command()`). There is no channel between
  two model instances that isn't a text transcript, so KV-cache/activation sharing and trained
  emergent symbol systems have nothing to attach to — adopting either would require the kind of
  direct, same-process SDK integration this repo has deliberately avoided so far.

The one concrete, grounded gap: the Workflow tool's structured-message capability
(`agent()`/`pipeline()` with a `schema`) is documented and available but has zero adoption in
this repo's own Skills/Processes — every existing "fan out to subagents" pattern
(`/audit`, `/pr-review`, `Skills/publish-batch`'s fresh-subagent review gate) hands off in free
text and reads a prose report back, even where the receiving step (e.g. `/audit`'s pass/fail
per file, `/pr-review`'s severity-scored findings) is already effectively a fixed shape that a
JSON schema would make cheaper to parse and impossible to misformat.

## Build
- Treat this as Investigation Mode output, not a direct code change: the friend's research names
  five categories, and three are already implemented under repo-specific names (see Problem).
  Writing code against the raw research without first mapping it onto `ReportFindings`,
  `feature_state.py`, and `[TRIM]` would duplicate or conflict with existing mechanisms rather
  than improve them.
- Audit every current multi-agent fan-out point that hands off in free text today — `/audit`,
  `/pr-review`, `Skills/publish-batch`'s fresh-subagent review gate, and any other
  `[DELEGATE]`-routed Explore/general-purpose agent call in `Rules/MetaRouter.md` — and for each,
  record whether its handoff or return shape is already effectively fixed-schema (e.g. severity +
  file:line + summary) and would benefit from an explicit Workflow `agent(..., {schema})` call
  instead of a prose instruction the receiving agent has to parse back out.
- For each candidate identified, scope the smallest concrete change: e.g. whether `/audit` or
  `/pr-review`'s existing SKILL.md fresh-subagent dispatch should be rewritten as a Workflow
  script using `pipeline()`/`parallel()` with a findings schema, consistent with the
  `workflow-authoring` skill's canonical `review-changes` example, instead of the current
  ad hoc Agent-tool dispatch.
- Explicitly recommend against pursuing emergent-protocol or latent-space communication further
  (no SDK access, no shared-process model instances to carry hidden state between), and record
  that recommendation so it isn't re-investigated without a change in that precondition.
- Cross-reference Backlog 0024 (routing/governance graph) for any blackboard-side improvement
  found during the audit — the state.json/audit.py mechanisms already exist and are in active
  development there; this item should not duplicate that work.
- Produce the recommendation as an Investigation Mode output document under the project's
  `design_documents` root (resolve via
  `python3 Tools/setup/project_config.py --project <project-root> get design_documents`), per
  `Rules/InvestigationMode.md` — not code, and not a rewrite of this backlog item's own Problem
  section.

## Acceptance criteria
- The output document maps each of the friend's five categories onto this repo's existing
  mechanisms (or explicitly "absent/not applicable"), citing file:line for every claim of
  existing support — it does not propose adopting a pattern this repo already has under another
  name.
- Every fan-out point audited (`/audit`, `/pr-review`, `Skills/publish-batch`'s review gate, and
  any other `[DELEGATE]`-routed call) is listed with a verdict: already schema-shaped and
  reaps no benefit from Workflow's typed `agent()`/`pipeline()`, or a genuine candidate with the
  specific schema fields it would need.
- If at least one genuine candidate is found, the document names the exact Skill/SKILL.md file
  and proposes a concrete before/after (current free-text dispatch vs. a Workflow script using
  the schema option), scoped small enough to land as its own `small_task` or `large_task`
  backlog item rather than attempted here.
- The document states plainly that emergent-protocol and latent-space communication are not
  applicable given this repo's CLI-subprocess-only integration (no direct SDK access per Backlog
  0031), with a named trigger condition for revisiting (e.g. "if a tool starts calling the
  Anthropic/OpenAI SDK directly"), consistent with how Backlog 0031 and 0009 closed out their own
  "not yet" recommendations.
- The document cross-references Backlog 0024 rather than re-scoping its blackboard/state work.

## Resolution

Investigation complete: `Assets/GitIgnoreAssets/DesignDocuments/IntraModelCommunication.md`.

**Decision: no new communication mechanism adopted.** The mapping onto this repo's existing
mechanisms holds for four of the five research categories, with one correction to this backlog's
own Problem section: `ReportFindings` is **not** actually the output mechanism `/audit` or
`/pr-review` use (grep confirmed zero references outside this backlog file) — both instead use an
unvalidated YAML-in-prose convention, which is weaker "structured messaging" than first claimed
and strengthens rather than weakens the case for the fan-out audit below.

Every `[DELEGATE]`-routed fan-out point in the repo was audited (Explore-agent surveys,
`/audit`'s and `/pr-review`'s >8/>10-file split-and-merge branches, and
`/review-correction-candidates`' per-candidate parallel classification). Explore-agent surveys
gain nothing from a schema (the prose map is the deliverable). Three genuine candidates exist
where the receiving shape is already fixed: `/audit`'s and `/pr-review`'s rare large-batch
fan-out branches, and — the clean, recommended one —
`Skills/review-correction-candidates/SKILL.md`'s per-candidate three-way classification, already
a pure parallel map over a typed record (`Tools/correction-candidates/correction_candidates.py:67-71`)
returning a closed enum. A key trap surfaced during the audit: the Workflow tool's own usage
gating means any adoption must be declared inside the target skill's own SKILL.md (satisfying its
"user invoked a skill whose instructions tell you to call Workflow" exception), not as a
MetaRouter-wide policy — this ruled out a repo-wide rule change in favor of a scoped, per-skill
change.

Emergent-protocol and latent-space communication are confirmed not applicable: this repo has no
direct Anthropic/OpenAI SDK call site anywhere (re-confirmed on top of Backlog 0031's existing
grep), only CLI-subprocess invocations of `claude`/`codex` through one chokepoint
(`Tools/session-lifecycle/resume_launch.py`'s `build_command()`). Named trigger for revisiting:
if a tool in this repo starts calling the Anthropic/OpenAI SDK directly. (Backlog 0031 itself
remains Open, mid-investigation on the adjacent batch-API question grounded in the same finding —
not cited as already closed.)

Backlog 0024 is cross-referenced, not re-scoped: the blackboard mechanism
(`feature_state.py`/`audit.py`) was re-verified healthy with no gap found, and 0024 already owns
further work on it.

**Next step:** `/small-task` to rewrite `Skills/review-correction-candidates/SKILL.md` step 2 to
use the Workflow tool's `parallel()` with a typed verdict schema (document's Work breakdown item
1). The `/audit` and `/pr-review` large-batch fan-out candidates (items 2-3) are deliberately left
open, pending a frequency check, rather than bundled in here.

**Follow-up:** digging deeper into the shared-state/blackboard finding above surfaced a real,
narrower gap this investigation didn't cover — parallel bug-fix chunks run as *separate Claude
Code sessions* (not covered by `feature_state.py`'s feature-schema-locked model). Tracked and
built out separately as [[0042]], to avoid retroactively rescoping this already-resolved item.
