---
name: active-features
description: List every CreateFeature feature that is not complete - its phase, status, last update, where work stopped and the command that resumes it in a fresh session. Use when the engineer runs /active-features or asks which features are in progress, what to pick up next, or where a feature stands.
---

# Active Features

## Authoritative feature state

Read `Processes/FeatureState.md` for the shared tool contract. `state.json` is authoritative;
Progress Markdown is generated. All legacy references below to editing progress mean tool
operations, never direct Markdown/JSON edits. Use focused `get`, revision-checked mutations,
and explicit migration for legacy features. Preserve engineer approval gates.


The lifecycle features command reads authoritative JSON; legacy entries are explicitly marked migration_required. Do not silently migrate while listing.


Lifecycle script (path from the Session tracking block, else):
`<core>/Tools/session-lifecycle/session_lifecycle.py`. Resolve `<core>` from the host's
rule-router path, or use the checkout containing this skill's source `Skills/` directory.

```yaml
steps:
  - "Run from the project root: python3 <script> features"
  - "Show the result as a table: Feature · Phase · Status · Updated · Next. In Codex, list $resume-work <FeatureName> with the feature identifier from the listing and tell the engineer to send it in a fresh Codex conversation in this checkout. In Claude Code, show the printed resume command with its recommended model."
  - "If a feature's status is at_gate, say the gate is waiting on the engineer's confirmation."
  - "If the list is empty, say no features are in progress and offer /feature <Name>."
  - "Do not open progress files or resume anything. Resuming is the engineer's call. Use the handoff for their agent above."
```

The same list, shortened, appears in the Session tracking block at the start of every session
that does not already belong to a feature.
