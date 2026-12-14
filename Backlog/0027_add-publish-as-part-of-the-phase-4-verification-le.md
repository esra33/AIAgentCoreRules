# Add publish as part of the Phase 4 — Verification Learning

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** 0013
- **Status:** Open

## Problem
This should republish the TDD, GDD (if generated), List of use cases, and a `QA Checklist` based on the use cases and edge cases discovered and describing what tools are available for QA to use on device

Confirmed against the live process: `Processes/CreateFeature/Phase4_VerificationLearning.md`'s
Step 4 ("Report and final gate," `:17-19`) today only registers the `4_verification_learning`
report, presents it to the engineer, and records Gate 4 — it never touches
`Processes/ExternalDocPass.md`'s publish mechanism. External publication is explicitly opt-in
today: `Phase2_DesignPlanning.md:80` states "External publication is optional and follows
ExternalDocPass when requested," and no CreateFeature phase file triggers a publish
automatically. (`index-v3.md:10-22` lists only `Phase1_IntakeDiscovery`, `Phase2_DesignPlanning`,
`Phase3_Implementation`, `Phase4_VerificationLearning` as the real phase chain — the sibling
`Phase4_Implementation.md` file is orphaned/unreferenced there, so "Phase 4" in this item
unambiguously means `Phase4_VerificationLearning.md`.)

The four documents named split into two already-real artifacts and one net-new one:

- **TDD** and **GDD (if generated)** — real, existing per-feature documents. The GDD is
  genuinely optional: `Phase1_Intake.md:9,17,38-63` only produces `[FeatureName]_GDD.md` when the
  engineer supplies a GDD or the agent writes a pseudo-GDD from notes; "if generated" in the
  Problem is accurate, not a mistake to fix.
- **List of use cases** — this is `[FeatureName]_UseCases.md`, the canonical use-case/edge-case
  document (`Phase1_Intake.md:16,372`, `Phase1_IntakeDiscovery.md:60`), already carrying stable
  IDs, categories, inputs, and expected outcomes (`Processes/Templates/TDD_Template.md:109`). No
  new template is needed for this one.
- **`QA Checklist`** — confirmed net-new: a repo-wide search found no existing template, process
  step, or prior mention of a "QA Checklist" anywhere outside this backlog item. The closest
  existing material is `Phase1_Intake.md:221`'s discovery prompt ("What tools or mechanisms will
  this feature need long term? Consider: ... debug menus"), which surfaces QA/debug tooling
  candidates during intake but produces no deliverable document. That prompt is workflow-v2-only,
  though: `Phase1_Intake.md` is routed from `index.md` (`index.md:10`), not from the live
  `index-v3.md` chain, and `Phase1_IntakeDiscovery.md` — the v3 file new features actually run —
  has no equivalent prompt anywhere in it. There is no existing "QA tools available on device"
  reference to compile from in either workflow version. This item has to define both a new
  template and where its "available on-device QA tools" content comes from (a new intake capture
  point added to the live v3 flow, a separate project-level QA-tools reference doc, or both)
  before it can be generated.

`Backlog/0013` (Open) already designs the actual republish mechanism this item needs: a
"Republish" control that spawns a scoped agent session to run `ExternalDocPass.md`'s Publish pass
against a feature's current local TDD/GDD/diagrams, because the preview server process itself has
no MCP/Confluence/Miro access (`0013`'s Build section). It does not cover `UseCases.md` or a QA
Checklist as republish targets. `Backlog/0021` is a one-line duplicate of the same general
"republish step" idea anchored at a different point ("final step in the feature review
server/process") and should be treated as covered by 0013 + this item rather than tracked
separately.

## Build

- Treat this as "wire Phase 4 Step 4 into 0013's republish mechanism, plus extend it with two new
  document types" — do not build a second, parallel publish path directly from
  `Phase4_VerificationLearning.md`. The gate stays the only trigger point; the actual write still
  happens through the gated agent session 0013 introduces (`project_server.py`'s new
  `/api/republish` route per 0013's Build section), preserving `ExternalDocPass.md`'s manual
  size/placeholder/verify checklist (`ExternalDocPass.md:23-38`) as the only safeguard on the
  outbound write.
- Add a sub-step to `Phase4_VerificationLearning.md`'s Step 4 (or a new Step 5) that, once Gate 4
  is recorded, offers to republish: TDD, GDD if `sources_of_truth`/`artifacts` shows one exists,
  `[FeatureName]_UseCases.md`, and the new QA Checklist. Skip silently (not an error) when a given
  document doesn't exist for this feature (no GDD, or no `sources_of_truth` entry yet for the
  UseCases doc) — mirror `ExternalDocPass.md`'s existing "record the page in `sources_of_truth`"
  pattern (`:36`) for first-publish handling.
- Decide and document where "what tools are available for QA to use on device" content comes
  from, since nothing in the live v3 workflow describes this today. Two options to choose
  between (or combine): (a) add a new discovery prompt to `Phase1_IntakeDiscovery.md` (the file
  v3 features actually run) modeled on workflow-v2's `Phase1_Intake.md:221` ("What tools or
  mechanisms will this feature need long term? Consider: ... debug menus"), recorded as a field
  rather than free conversation; or (b) add a project-level "QA tools" reference doc (via
  `SystemIndex.md` or a new `Rules/`-adjacent file) that the checklist generator links to or
  pulls from. Record the decision in the TDD/process file, not just in code.
- Add `Processes/Templates/QAChecklist_Template.md` defining the generated document's shape: one
  row per edge case pulled from `[FeatureName]_UseCases.md` (reusing its existing category/ID
  columns, `TDD_Template.md:103-109`, so the checklist can cite use-case IDs instead of restating
  scenarios), plus a section listing the on-device QA tools resolved per the point above. The
  generator must not hand-author checklist prose — every row traces to a use-case/edge-case ID,
  consistent with `Phase5_UnitTests.md:5`'s "every test must correspond to a documented use case,
  edge case... no speculative tests" principle applied to this new artifact.
- Add generation logic (likely in `Tools/feature-state/` alongside the existing
  `migrate_workflow_v2.py`'s `UseCases.md`-parsing precedent, `Tools/feature-state/migrate_workflow_v2.py:56-98`)
  that reads `[FeatureName]_UseCases.md`'s edge-case rows and emits
  `[FeatureName]_QAChecklist.md` before the republish call, rather than asking the agent to
  freehand it inline during the gate.
- Extend `Tools/governance/capabilities.json` with a row for the Phase-4-triggered publish action
  (or amend the existing `external-doc-pass-process` row, `capabilities.json:20`, to note this new
  call site), `kind: "explicit-write"` — the gate adds a new place this write can be reached from,
  not a new unattended path around it.
- Cross-reference `Backlog/0021` in this item (done above) and close 0021 as superseded once 0013
  and this item are scoped, rather than carrying three overlapping "add a republish step" tickets.

## Acceptance criteria

- Approving Gate 4 for a feature with a TDD, a GDD, a populated `UseCases.md`, and a generated QA
  Checklist republishes all four through 0013's spawned-session mechanism, without the preview
  server process itself making an outbound Confluence/Miro call.
- Approving Gate 4 for a feature with no GDD (no pseudo-GDD or supplied GDD ever created)
  completes the gate and republishes the other three documents without erroring on the missing
  one.
- A generated `[FeatureName]_QAChecklist.md` contains only rows traceable to
  `[FeatureName]_UseCases.md` edge-case IDs plus the resolved on-device QA tools list — no
  freehand checklist content not sourced from either.
- `Processes/Templates/QAChecklist_Template.md` exists and is referenced by the generation logic;
  the decision on where "available on-device QA tools" content is captured (intake field vs.
  reference doc vs. both) is documented in the relevant process file, not left implicit in code.
- `sources_of_truth` entries exist (first publish) or have their version bumped (republish) for
  all four documents after the gate completes, per `ExternalDocPass.md:36`'s existing convention.
- `Tools/governance/capabilities.json` reflects the new Phase-4 call site with an accurate `kind`
  and `human_judgment` description.
- `Backlog/0021` is marked closed/superseded, pointing at 0013 and this item, instead of remaining
  a separate open duplicate.
