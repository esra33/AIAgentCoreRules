#!/usr/bin/env python3
"""PreToolUse(Bash) governance hook -- the one hook in this repo that actually blocks a call.

Every hook in Tools/session-lifecycle/session_lifecycle.py explicitly fails OPEN on its own
exception ("a hook must never block..."). This script does the opposite on purpose: it fails
CLOSED. Exit code 2 blocks the tool call unconditionally in Claude Code, regardless of any
"onFailure" setting on the hook's registration -- that setting only governs a timeout or any
OTHER non-zero exit code, which is why settings.core.json's entry for this hook also carries
"onFailure": "block" (the exit-2 contract and the onFailure setting cover different failure
shapes; both are required for a timeout to fail closed too).

Standalone by design: this file does not import session_lifecycle.py, so a crash here can never
inherit that module's fail-open try/except idiom by copy-paste.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit  # noqa: E402
import policy_engine  # noqa: E402


def _audit(hook, **fields):
    """Best-effort: an audit-log failure must never turn an already-decided outcome into a
    (still-safe, but misleading) fail-closed crash report. See FailClosedTests in
    tests/test_policy_hook.py for why this is its own try/except, not folded into main()'s."""
    try:
        audit.write_audit(hook, **fields)
    except Exception:
        pass


def main():
    hook = {}
    try:
        hook = json.load(sys.stdin)
        command = (hook.get("tool_input") or {}).get("command", "")
        rules = policy_engine.load_policy()
        rule = policy_engine.evaluate(command, rules)

        if rule is None:
            _audit(hook, decision=None, rule_id=None, outcome="passed")
            return 0

        decision = rule["decision"]   # "deny" or "ask"
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": rule["reason"],
            }
        }))
        _audit(hook, decision=decision, rule_id=rule["id"],
               outcome="denied" if decision == "deny" else "prompted")
        return 0
    except Exception as error:   # fail CLOSED -- the opposite of every other hook in this repo
        print("Governance hook could not evaluate this call, so it is blocked: %s" % error,
              file=sys.stderr)
        _audit(hook, decision="deny", rule_id=None, outcome="denied (hook error: %s)" % error)
        return 2


if __name__ == "__main__":
    sys.exit(main())
