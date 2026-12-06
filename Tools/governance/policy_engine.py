"""Pure evaluation logic for the governance policy.

Given a Bash command string, decide whether a deny/ask rule in policy.json matches it. No I/O
beyond reading the policy file itself -- shared, unmodified, by policy_hook.py (the live
PreToolUse hook) and Tools/dashboard/governance_view.py (the Governance tab), so neither
re-implements rule matching or the hit/miss replay used to populate the dashboard and the tests.
"""
import json
import re
from pathlib import Path

DEFAULT_POLICY_PATH = Path(__file__).resolve().parent / "policy.json"
DECISION_ORDER = {"deny": 0, "ask": 1}


class PolicyError(Exception):
    """policy.json is missing, malformed, or a rule's pattern/decision is invalid."""


def load_policy(path=DEFAULT_POLICY_PATH):
    """Return a list of (rule_dict, compiled_pattern) tuples, deny rules before ask rules."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise PolicyError("could not read policy file %s: %s" % (path, error)) from error

    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        raise PolicyError("policy file %s has no rules" % path)

    compiled = []
    for rule in rules:
        rule_id = rule.get("id")
        if rule.get("decision") not in DECISION_ORDER:
            raise PolicyError("rule %r has an invalid decision (must be deny or ask)" % rule_id)
        try:
            regex = re.compile(rule["pattern"])
        except (KeyError, re.error) as error:
            raise PolicyError("rule %r has a bad pattern: %s" % (rule_id, error)) from error
        compiled.append((rule, regex))

    compiled.sort(key=lambda item: DECISION_ORDER[item[0]["decision"]])
    return compiled


def evaluate(command, rules):
    """The first rule (deny tier before ask tier) whose pattern matches command, or None."""
    for rule, regex in rules:
        if regex.search(command or ""):
            return rule
    return None


def replay_examples(rules):
    """Run every rule's examples.hit/.miss through evaluate() and report whether each behaved.

    A 'hit' example is expected to match its own rule; a 'miss' example is expected not to (it
    may still match a different, earlier-tiered rule -- that is not a failure of this rule's own
    example, only of that other rule's miss list, if misclassified there instead).
    """
    results = []
    for rule, _regex in rules:
        examples = rule.get("examples", {})
        for kind in ("hit", "miss"):
            for command in examples.get(kind, []):
                matched = evaluate(command, rules)
                matched_id = matched["id"] if matched else None
                if kind == "hit":
                    passed = matched_id == rule["id"]
                else:
                    passed = matched_id != rule["id"]
                results.append({
                    "rule_id": rule["id"],
                    "decision": rule["decision"],
                    "kind": kind,
                    "command": command,
                    "matched_rule_id": matched_id,
                    "passed": passed,
                })
    return results
