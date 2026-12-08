# Governance

A `PreToolUse(Bash)` hook that actually blocks or prompts on a dangerous command, instead of only
logging it — see `Backlog/0001_blocking-governance-hook.md` for why. Every other hook in
`Tools/session-lifecycle/session_lifecycle.py` deliberately fails *open* on its own exception;
this one deliberately fails *closed*. It is standalone on purpose (no import from
`session_lifecycle.py`) so that convention can't leak in by copy-paste.

## Files

- `policy.json` — the rule set: a list of `{id, decision: deny|ask, pattern, reason, examples:
  {hit, miss}}`. This is the single source of truth; `Rules/GovernancePolicy.md` documents the
  semantics without duplicating the rule list, and `Tools/dashboard/`'s Governance tab and this
  tool's own tests both replay `examples.hit`/`.miss` against the live engine.
- `policy_engine.py` — pure evaluation: `load_policy(path)` compiles the rules (deny tier before
  ask tier, regardless of file order) and `evaluate(command, rules)` returns the first match or
  `None`. No I/O beyond reading the policy file. Shared by `policy_hook.py` and the dashboard tab.
- `policy_hook.py` — the actual `PreToolUse` entry point. Reads the hook's stdin JSON itself,
  evaluates the command, and either:
  - prints nothing and exits 0 (no rule matched — normal permission flow applies), or
  - prints a `permissionDecision: "deny"` / `"ask"` JSON payload and exits 0, or
  - on any exception (bad input, corrupt `policy.json`, a crashed regex): prints a message to
    stderr and **exits 2**, which Claude Code blocks on unconditionally. A hook *timeout* needs
    `"onFailure": "block"` on the hook's registration (in `Tools/setup/settings.core.json`) to
    fail closed too. The registration requires Claude Code 2.1.295 or later.
- `audit.py` — a redacted, permission-locked log of every evaluation (`write_audit`), plus
  `read_recent` for the dashboard tab. The `0600` log lives in a `0700` directory and
  records timestamps, a truncated SHA-256 session hash, and decision metadata.
  Each entry excludes command text, working directory, file contents, and exception details.
  Defaults to
  `<main checkout>/GitIgnoreReports/Governance/audit.log`; override with
  `$GOVERNANCE_AUDIT_LOG_PATH` (tests always pass an explicit `path=` instead of touching that
  default).
- `capabilities.json` (Backlog 0002) — one row per current `Skills/*/SKILL.md`, top-level
  `Tools/*` script, and top-level `Processes/*.md`, each tagged with a `kind` (deterministic /
  skill / explicit-write / advisory / client-adapter / external-cli /
  deterministic-optional-dependency) and the specific human judgment it leaves unautomated. Kept
  from drifting by `Tools/setup/validate_capabilities.py`, which `tests/test_capabilities_registry.py`
  runs against the live repo.

## Running the tests

```bash
python3 -m unittest discover -s Tools/governance/tests -p 'test_*.py'
```

Tests never touch the real `GitIgnoreReports/Governance/audit.log` — `audit.write_audit` is
either mocked out or given an explicit temp-dir `path=`.

## Extending the policy

Add a rule to `policy.json` with at least one `examples.hit` and one `examples.miss` —
`test_policy_engine.py`'s `RealPolicyFixtureTests` replays every rule's examples against the live
engine and fails if any example doesn't behave as declared, and separately asserts every rule has
both kinds of example. The Governance dashboard tab renders the same replay live, so a new rule
shows up there automatically once `policy.json` is saved — no code change needed for that part.
