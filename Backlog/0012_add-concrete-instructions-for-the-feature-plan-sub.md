# 0012 — Add concrete subagent-delegation instructions to the CreateFeature phases

- **Priority:** Medium
- **Effort:** Medium
- **Lane:** large_task
- **Depends on:** none
- **Status:** Open

## Problem

Some of the phases in the feature plan have items that are investigative in nature; however,
the instructions are not clear on how to divide the effort amongst sub agents, we should
consider doing an audit phase by phase to get an idea of how we can more effectively leverage
sub agents and different models.

Confirmed against the live `CreateFeature` workflow v3
(`Processes/CreateFeature/index-v3.md` → `Phase1_IntakeDiscovery.md`,
`Phase2_DesignPlanning.md`, `Phase3_Implementation.md`, `Phase4_VerificationLearning.md`):
the four phases are inconsistent about delegation, not uniformly silent about it.

- **Phase 1** (`Phase1_IntakeDiscovery.md` Steps 1–3) is the concrete example: three
  independent read-only subagent jobs launched together, a named cheap model per host
  (Haiku in Claude Code, Luna in Codex), an explicit "lowest-cost available" fallback, and an
  explicit sequential fallback with a checkpoint note if delegation is unavailable at all.
- **Phase 4** (`Phase4_VerificationLearning.md` Step 3) partially follows the pattern — five
  named independent read-only reviews, "in parallel when available" — but names no model tier
  or fallback chain the way Phase 1 does.
- **Phase 2** (`Phase2_DesignPlanning.md` Step 1) has no delegation instructions at all. Its
  TDD-section review reads the confirmed GDD, the Phase 1 discovery report, the registered
  use-case list, the Gate 1 handoff, and applicable rules, then works through 15 TDD sections
  (Architecture, Development Plan stage levels, Risks, CMS Data Pipeline, etc.) — comparable
  investigative breadth to Phase 1's three reviews, but the file gives the lead no guidance on
  whether or how to split that work.
- **Phase 3** (`Phase3_Implementation.md`) has investigative sub-items of its own — comparing
  the Mermaid scaffold preview's generated paths against the approved File Plan (Step 1), and
  gathering evidence per `integration-checklist` item across the repo (Step 3) — with no
  delegation guidance either. Its only subagent reference is the required `/audit` pass before
  publishing a batch, which is a fixed review gate, not a way to divide the investigative work
  itself.

This leaves engineers to either copy Phase 1's pattern by analogy into Phase 2/3, skip
delegation there, or guess at a model tier — exactly the ambiguity the problem statement flags.

## Build

- Treat this as the phase-by-phase audit the problem statement asks for: for each of the four
  v3 phase files, identify every step with multi-source or multi-file investigative breadth
  (not sequential code-writing or single-document edits), and decide whether it should be
  divided across read-only subagents.
- For Phase 2 Step 1, add an explicit subagent split for the TDD-section review — e.g. grouping
  the 15 sections into independent read-only reviews (Architecture/contracts/File Plan;
  Development Plan stage levels and Final Touches; Risks/Future Work/Other Notes; the
  conditionally-optional sections) that report evidence and open questions back to the lead,
  who still owns all document edits and the engineer-facing section-by-section review —
  consistent with this file's existing "main agent owns all document edits" convention
  elsewhere in the workflow.
- For Phase 3, add delegation instructions for its investigative sub-items specifically (the
  scaffold-vs-File-Plan comparison in Step 1, and integration-checklist evidence gathering in
  Step 3), without changing the sequential, main-agent-owned nature of task implementation
  itself in Step 2.
- Reconcile the model/fallback language so every phase that delegates states the same shape of
  guidance Phase 1 already gives: a named cheap-model tier per host, a "lowest-cost available"
  fallback, and an explicit sequential fallback (with a checkpoint note) if delegation is
  unavailable at all — add the missing model tier to Phase 4 Step 3 rather than leaving it as
  the only phase that names reviews but not a model.
- Point each phase's new delegation language at `[[MetaRouter]]`'s `[DELEGATE]` guidance
  (`delegate_aggressively` / `keep_inline`) instead of restating it, so the phase files add only
  what is specific to that step (which sources split which way, what each subagent returns).
- Do not add delegation guidance to steps that are inherently sequential and stateful (Phase 3
  Step 2's task-by-task implementation, Phase 2 Step 2's document registration, any Gate step)
  — the audit should conclude "no change" for those explicitly rather than leaving them
  unexamined.

## Acceptance criteria

- Each of the four v3 phase files states, for every step with investigative/multi-source
  breadth, whether it is divided across subagents, how many, what each one returns, and which
  model tier applies — no step is left to be inferred from Phase 1's example by analogy.
- Phase 2 Step 1's TDD-section review and Phase 3's scaffold/File-Plan and
  integration-checklist evidence gathering have delegation instructions as concrete as Phase 1
  Steps 1–3 (named split, return shape, model tier, fallback chain).
- Phase 4 Step 3 names a model tier and fallback chain, so Phase 1 is no longer the only phase
  with that level of detail.
- Steps judged not to need delegation (Phase 2 Step 2, Phase 3 Step 2, all Gate steps) say so
  explicitly in the audit's findings, rather than being silently left unchanged.
- A resume or dry run of at least one in-flight or sample feature through Phase 2 (and Phase 3
  if one reaches it) can follow the new delegation instructions without additional engineer
  clarification.
