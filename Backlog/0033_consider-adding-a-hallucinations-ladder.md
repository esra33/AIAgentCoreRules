# Consider adding a hallucinations ladder

- **Priority:** Medium
- **Effort:** Small
- **Lane:** investigation
- **Depends on:** none
- **Status:** Open

## Problem

As part of our governance, we should consider adding a hallucinations ladder and researching how
to make use of the minimum viable model approach to resolve issues and implement tasks. Not all
tasks in a feature need to be resolved using a frontier model and not all can be solved using the
smallest model.

Confirmed against the live tooling: model sizing already exists, but only piecemeal, and there is
no escalation/"ladder" concept anywhere in the repo (zero hits for "ladder", "escalat", "tier", or
"hallucination" outside this item's own title).

- `Tools/session-lifecycle/launch_config.py:8-9` defines one global per-user default
  (`DEFAULT = {"agent_source": "auto", "default_model": None}`,
  `MODEL_CHOICES = {"claude": ["haiku", "sonnet", "opus"], "codex": []}`), edited via the
  dashboard. `Tools/session-lifecycle/resume_launch.py:29,141-154` resolves a launch as
  `config["default_model"] or phase_model or MODELS[agent]` — a single global default,
  overridable per call by a `phase_model` argument, with no "smallest" or "frontier" slot.
- `Tools/session-lifecycle/session_lifecycle.py:102` already hard-codes a lane→model map,
  `LANE_AGENT_MODEL = {"small_task": "haiku", "bug_fix": "haiku", "large_task": "sonnet"}`,
  enforced by a PreToolUse hook on `Agent` spawns (`cmd_hook_agent`, `:1568-1598`) that denies a
  subagent call whose model doesn't match the session's lane (fork subagents exempted).
- Every `CreateFeature` phase already carries its own `recommended_model:` key (e.g.
  `Processes/CreateFeature/legacy-index.md:112`, `recommended_model: haiku # pure search, no
  generation`, vs. `sonnet` for generation-heavy phases), parsed by
  `session_lifecycle.py:868-886` (`phase_models()`) and passed through `resume_command()` as
  `--model` on `/resume-work`.
- **Backlog 0015** (`Backlog/0015_add-smallest-model-to-the-aiagentcorerules-config.md`) is a
  near-exact subset of this ask: "add a mechanism to specify the smallest model or min model...
  also consider adding a frontier model to the config." 0015 is the config-schema half (new
  `smallest_model`/`frontier_model` slots alongside `default_model`); this item is the broader
  "ladder" half — whether and how a task actually escalates between tiers, not just whether the
  tiers are nameable in config. The two should land together, not as duplicate, divergent
  implementations.
- `Rules/MetaRouter.md`'s `mode_fork` classification (`:42-74`) and
  `Tools/governance/capabilities.json` are purely about process/workflow shape and tool
  authorization respectively — neither carries a model-tier or effort field today, so lane
  selection and model sizing are two separate, currently-unlinked mechanisms.

## References

- [Iterate the prompt before you upgrade the model](https://academy.claude.com/courses/introduction-to-evals/iterate-the-prompt-before-you-upgrade-the-model)
  (Claude Academy, "Introduction to Evals") — directly relevant prior art: before adding a
  bigger-model escalation step, check whether the failures this item is meant to catch are
  actually prompt/instruction gaps fixable without changing model tier at all. The investigation
  below should treat "iterate the prompt" as a cheaper rung on the ladder than "escalate the
  model," not skip straight to the latter.
- Add further sources found during the investigation (docs, blog posts, papers on tiered/
  cascade model routing, minimum-viable-model selection, or eval-driven prompt iteration) to this
  list as they're found, rather than only citing them inline in the output document.

## Build

- Produce an Investigation Mode recommendation document (per `Rules/InvestigationMode.md`, under
  the `design_documents` root resolved via `Tools/setup/project_config.py --project <project-root>
  get design_documents`) — not code — answering:
  - Is a formal escalation ladder (start on the smallest model, retry/escalate to a bigger one on
    a defined failure signal) worth building at all, given `LANE_AGENT_MODEL` and per-phase
    `recommended_model` already provide static, pre-assigned sizing? Or does "minimum viable
    model" here just mean finishing Backlog 0015's config slots and leaving selection manual
    (the engineer/router picks a lane or phase, which already implies a model)?
  - Per the [References](#references) above, check whether a cheaper, non-model-swapping rung
    belongs below "escalate to a bigger model" on the ladder — e.g. a retry with a tightened or
    clarified prompt/instructions at the same tier — before the recommendation proposes model
    escalation as the only lever.
  - If escalation logic is worth adding: what is the trigger? (e.g. a subagent reports it could
    not complete the task at its assigned tier, a governance hook denial, a repeated
    [[StopAndVerify]] Stop Output, a test failure loop) Define it concretely — "the model seemed
    wrong" is not a trigger a hook can act on.
  - Where would the ladder live mechanically: an extension of `cmd_hook_agent`'s existing
    lane→model enforcement (`session_lifecycle.py:1568`), a new field alongside
    `recommended_model` in process files, or a standalone config/tool? State which, with the
    concrete file(s) it would touch.
  - How does this interact with 0015: does 0015 become this item's first implementation step
    (config schema), with the ladder/escalation logic as a follow-on, or are they the same piece
    of work split for no reason and should be merged into one backlog item?
- Explicitly scope out of this item: implementing the chosen mechanism. That belongs to whichever
  lane (`small_task` or `large_task`) the recommendation names as the follow-up, started fresh
  against the recommendation document — consistent with how Backlog 0009's investigation preceded
  its own separate implementation.

## Acceptance criteria

- The output document gives a clear adopt-now / defer verdict on building actual escalation logic
  (not just config naming), grounded in the `LANE_AGENT_MODEL` and `recommended_model` mechanisms
  already in place — it does not propose a ladder that ignores or duplicates what already exists.
- The document states explicitly how this item's scope relates to Backlog 0015 (merge, sequence,
  or supersede) so the two items do not ship as separate, conflicting config schemas.
- If escalation logic is recommended, the document names a concrete, hook-actionable trigger
  condition and the exact file(s)/mechanism it would extend (e.g.
  `session_lifecycle.py:cmd_hook_agent`) rather than a general description.
- If deferred, a concrete trigger condition is named for revisiting it later (e.g. "if a lane's
  fixed model assignment causes repeated observed failures/escalations in session retrospectives"),
  consistent with how Backlog 0031 and 0009 closed out their own "not yet" recommendations.
- The output document cites every source in [References](#references) plus any new ones found
  during the investigation (each source added to that section, not only footnoted in the output
  document), and states explicitly whether "iterate the prompt" is recommended as a rung on the
  ladder below "escalate the model."
