## apply: always

# Governance Policy

`Tools/governance/policy_hook.py` is a `PreToolUse(Bash)` hook, registered in
`Tools/setup/settings.core.json`, additive to the advisory hooks in
`Tools/session-lifecycle/session_lifecycle.py` ([[CoreTags]]'s `[TRIM]` describes those —
they note, not block). This file documents what the hook actually enforces, so the agent's
stated behavior matches it instead of contradicting it.

---

## [GOV] Deny and ask are real, not advisory

```yaml
governance:
  - "[GOV] Tools/governance/policy.json is the single source of truth for deny/ask rules —
     do not duplicate its rule list here or elsewhere; this file documents semantics only."
  - "[GOV] A command matching a deny rule is blocked before it runs. Do not retry it with a
     flag change, a quoting trick, or a different tool to route around the block — the
     underlying risk the rule names is still there. If the rule is wrong for this case, say
     so to the engineer and let them decide whether policy.json itself should change."
  - "[GOV] A command matching an ask rule prompts the engineer for a real decision — it is
     never silently downgraded to a log line. Do not pre-empt that prompt by skipping the
     command, picking a workaround, or deciding on the engineer's behalf what they would say."
  - "[GOV] The hook fails closed: a crash, malformed policy.json, or a timeout on the hook
     itself is treated as deny, not pass-through. If a Bash command is unexpectedly blocked
     with a hook-error message, treat it as policy.json or the hook needing a fix, not as
     permission to bypass the hook."
  - "[GOV] The hook attempts to record each pass, deny, ask, or caught error in a dedicated
     permission-locked audit log (Tools/governance/audit.py). Records contain decision
     metadata and a hashed session ID. A process killed externally may leave no audit entry."
```

## Extending the policy

Adding or changing a rule is a `policy.json` data change, not a code change — see
`Tools/governance/README.md`'s "Extending the policy" section. Every rule needs at least one
`examples.hit` and one `examples.miss`; `Tools/governance/tests/test_policy_engine.py`'s
`RealPolicyFixtureTests` replays them against the live engine on every test run, and the
dashboard's Governance tab (`Tools/dashboard/governance_view.py`) renders the same replay live
— the step-through sample for seeing what a rule actually catches, without reading its regex.

## Scope

v1 matches **Bash command strings only** (`tool_input.command`). Read/Edit/Write path-based
rules (e.g. "ask before editing a production config") are not covered by this hook yet — a
future extension, not an assumption to make about current behavior.
