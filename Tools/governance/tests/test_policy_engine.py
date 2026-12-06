"""Backlog 0001: every rule's examples.hit/.miss must behave as declared, and deny rules must be
checked before ask rules regardless of the order they're written in policy.json."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import policy_engine  # noqa: E402


class RealPolicyFixtureTests(unittest.TestCase):
    """Replays the actual Tools/governance/policy.json hit/miss examples -- the same fixture
    table the dashboard's Governance tab replays to render its click-through detail panel."""

    def test_every_example_behaves_as_declared(self):
        rules = policy_engine.load_policy()
        results = policy_engine.replay_examples(rules)
        self.assertTrue(results, "policy.json has no hit/miss examples to replay")
        failures = [r for r in results if not r["passed"]]
        self.assertEqual(failures, [], "misbehaving examples: %r" % failures)

    def test_every_rule_has_at_least_one_hit_and_one_miss(self):
        rules = policy_engine.load_policy()
        for rule, _regex in rules:
            examples = rule.get("examples", {})
            with self.subTest(rule=rule["id"]):
                self.assertTrue(examples.get("hit"), "%s has no hit examples" % rule["id"])
                self.assertTrue(examples.get("miss"), "%s has no miss examples" % rule["id"])


class DecisionOrderTests(unittest.TestCase):
    """A command matching both an ask rule and a deny rule must resolve to deny, regardless of
    which rule appears first in the policy file."""

    def _write_policy(self, rules):
        handle = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        self.addCleanup(os.unlink, handle.name)
        import json
        json.dump({"schema_version": 1, "rules": rules}, handle)
        handle.close()
        return handle.name

    def test_deny_wins_even_when_listed_after_ask_in_the_file(self):
        path = self._write_policy([
            {"id": "A_ask_first", "decision": "ask", "pattern": "danger",
             "reason": "r", "examples": {"hit": ["danger"], "miss": ["safe"]}},
            {"id": "D_deny_second", "decision": "deny", "pattern": "danger",
             "reason": "r", "examples": {"hit": ["danger"], "miss": ["safe"]}},
        ])
        rules = policy_engine.load_policy(path)
        matched = policy_engine.evaluate("danger", rules)
        self.assertEqual(matched["id"], "D_deny_second")

    def test_no_match_returns_none(self):
        path = self._write_policy([
            {"id": "D1", "decision": "deny", "pattern": "danger",
             "reason": "r", "examples": {"hit": ["danger"], "miss": ["safe"]}},
        ])
        rules = policy_engine.load_policy(path)
        self.assertIsNone(policy_engine.evaluate("totally fine command", rules))


class MalformedPolicyTests(unittest.TestCase):
    def test_missing_file_raises_policy_error(self):
        with self.assertRaises(policy_engine.PolicyError):
            policy_engine.load_policy("/nonexistent/path/policy.json")

    def test_bad_regex_raises_policy_error(self):
        handle = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        self.addCleanup(os.unlink, handle.name)
        import json
        json.dump({"rules": [{"id": "bad", "decision": "deny", "pattern": "(unclosed",
                               "reason": "r", "examples": {"hit": [], "miss": []}}]}, handle)
        handle.close()
        with self.assertRaises(policy_engine.PolicyError):
            policy_engine.load_policy(handle.name)

    def test_invalid_decision_raises_policy_error(self):
        handle = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        self.addCleanup(os.unlink, handle.name)
        import json
        json.dump({"rules": [{"id": "bad", "decision": "allow", "pattern": "x",
                               "reason": "r", "examples": {"hit": [], "miss": []}}]}, handle)
        handle.close()
        with self.assertRaises(policy_engine.PolicyError):
            policy_engine.load_policy(handle.name)

    def test_empty_rules_raises_policy_error(self):
        handle = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        self.addCleanup(os.unlink, handle.name)
        import json
        json.dump({"rules": []}, handle)
        handle.close()
        with self.assertRaises(policy_engine.PolicyError):
            policy_engine.load_policy(handle.name)


if __name__ == "__main__":
    unittest.main()
