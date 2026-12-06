# 0001 — Blocking deny/ask governance hook

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0002, 0003)
- **Status:** Resolved

## Problem

`Rules/CoreTags.md`'s own `[TRIM]` tag definition states the existing
`PreToolUse(Bash)` hook (`hook-bash`, wired via `Tools/setup/settings.core.json`
into `Tools/session_lifecycle.py`) is "advisory only — it injects a note but
never blocks the command." There is no hook anywhere in this repo that
actually denies a dangerous tool call before it runs; the only real blocking
hook today is `Stop`/`cmd_hook_stop_check`, which blocks finishing a session,
not a specific action.

Two sibling projects both have this and AIAgentCoreRules doesn't:
- JF (`~/Documents/Projects/JF`) has a schema-driven policy
  (`governance_policy.json`, 16 deny/ask rules with hit/miss examples) rendered
  per-client from one source.
- `engineering-support-kit` (`~/Documents/Projects/engineering-support-kit`)
  has a fail-closed, standard-library-only `governance/` hook with a redacted
  audit log (mode 0600, no file contents, no raw session id) — this is the
  stronger of the two patterns and the one to model this on, since JF's own
  policy file documents a "full access" trust posture
  (`ask_enforcement: log`) that the JF audit itself questions.

## Build

- `Tools/governance/policy.json` — canonical deny/ask rules as data. Rules
  can only `deny` or `ask`, never `allow`. Include a handful of starter rules
  covering the riskiest existing categories already named in
  `StopAndVerify.md`/`CoreTags.md` (destructive git ops, `rm -rf`, credential
  exfiltration via `[SECRET]`).
- `Tools/governance/policy_hook.py` — a `PreToolUse` hook that actually
  blocks on `deny` and prompts the user on `ask` (not just log-and-continue).
  Fail **closed** on crash/timeout (deny by default), unlike JF's Codex twin
  which is documented as failing open.
- `Tools/governance/audit.py` — writes a redacted audit log: mode 0600, no
  file contents, no raw session id — matching ESK's pattern.
- Register `policy_hook.py` in `Tools/setup/settings.core.json` as a new
  `PreToolUse` hook, additive to (not replacing) the existing advisory
  `hook-bash`/`hook-edit`/`hook-read`/`hook-agent` hooks.
- New `Rules/GovernancePolicy.md` (apply: always) documenting the deny/ask
  semantics so the agent's own stated behavior matches what the hook enforces.
  Add it to `Rules/MetaRouter.md`'s always-loaded core-files list, next to
  `Rules/StopAndVerify.md`.
- Add a `[GOV]` tag to `Rules/CoreTags.md` referencing `GovernancePolicy.md`.

## Acceptance criteria

- A tool call matching a `deny` rule in `policy.json` is actually blocked,
  not just logged — verify with a deliberately deny-listed command.
- A tool call matching an `ask` rule prompts the user before proceeding.
- Killing/timing out `policy_hook.py` mid-check results in a deny (fail
  closed) — verify by simulating a hook crash.
- The audit log never contains file contents or a raw session id — verify by
  inspecting a generated log entry.
- `Rules/MetaRouter.md` lists `Rules/GovernancePolicy.md` as always-loaded.

## Resolution

The Bash governance hook introduced in `15cee0b` uses the canonical deny/ask
policy and runs alongside the advisory hooks. Closure removed raw commands,
working directories, and exception text from new audit entries. The dashboard
shows decision outcomes and timestamps, including for older records.

Verified in Claude Code 2.1.308 using temporary host fixtures, synthetic data,
and a localhost mock model endpoint.

- The deny rule blocked a read of a synthetic `.env` fixture.
- The ask rule generated a permission request before a recursive delete of
  disposable fixture data. Rejecting preserved the data. Approving ran the command.
- Killing the policy process mid-check and inducing a timeout each blocked
  the pending Bash call through the registered fail-closed setting.
- A generated audit log had mode `0600` and excluded synthetic file contents
  and the raw session ID.
- MetaRouter lists GovernancePolicy as always-loaded, CoreTags links it via
  `[GOV]`, and the four advisory hook registrations remain present.

All 23 governance tests and 80 dashboard tests passed. The dashboard rendering
check also confirmed that it omits command summaries from legacy records.
