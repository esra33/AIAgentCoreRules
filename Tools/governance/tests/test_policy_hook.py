"""Backlog 0001: the hook must actually deny/ask (not just log), and must fail CLOSED on a crash
-- the opposite of every hook in Tools/session-lifecycle/session_lifecycle.py."""
import contextlib
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import audit  # noqa: E402
import policy_hook  # noqa: E402


def run_hook(command):
    """Run policy_hook.main() against a fake stdin payload, with audit writes stubbed out so
    tests never touch the real GitIgnoreReports/Governance/audit.log."""
    stdout = io.StringIO()
    stderr = io.StringIO()
    payload = io.StringIO(json.dumps({
        "session_id": "test-session", "cwd": "/tmp", "tool_name": "Bash",
        "tool_input": {"command": command},
    }))
    with mock.patch.object(sys, "stdin", payload), \
         contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
         mock.patch.object(audit, "write_audit") as audit_mock:
        exit_code = policy_hook.main()
    text = stdout.getvalue()
    decision = json.loads(text)["hookSpecificOutput"] if text else None
    return exit_code, decision, stderr.getvalue(), audit_mock


class DenyTests(unittest.TestCase):
    def test_rm_rf_root_is_denied(self):
        exit_code, decision, _stderr, audit_mock = run_hook("rm -rf /")
        self.assertEqual(exit_code, 0)
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertTrue(decision.get("permissionDecisionReason"))
        audit_mock.assert_called_once()
        self.assertEqual(audit_mock.call_args.kwargs["decision"], "deny")
        self.assertEqual(audit_mock.call_args.kwargs["rule_id"], "D1_rm_rf_root_or_home")

    def test_force_push_main_is_denied(self):
        exit_code, decision, _stderr, _audit_mock = run_hook("git push --force origin main")
        self.assertEqual(exit_code, 0)
        self.assertEqual(decision["permissionDecision"], "deny")


class AskTests(unittest.TestCase):
    def test_reset_hard_is_asked_not_logged(self):
        exit_code, decision, _stderr, audit_mock = run_hook("git reset --hard")
        self.assertEqual(exit_code, 0)
        self.assertEqual(decision["permissionDecision"], "ask")
        self.assertEqual(audit_mock.call_args.kwargs["outcome"], "prompted")


class PassThroughTests(unittest.TestCase):
    def test_ordinary_command_produces_no_decision(self):
        exit_code, decision, _stderr, audit_mock = run_hook("ls -la")
        self.assertEqual(exit_code, 0)
        self.assertIsNone(decision)
        self.assertEqual(audit_mock.call_args.kwargs["outcome"], "passed")


class FailClosedTests(unittest.TestCase):
    """The defining requirement: a crash here must block, not pass through."""

    def test_corrupt_policy_file_fails_closed(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        payload = io.StringIO(json.dumps({"tool_input": {"command": "ls"}}))
        with mock.patch.object(sys, "stdin", payload), \
             contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
             mock.patch("policy_hook.policy_engine.load_policy",
                        side_effect=RuntimeError("synthetic-private-error")), \
             mock.patch.object(audit, "write_audit") as audit_mock:
            exit_code = policy_hook.main()
        self.assertEqual(exit_code, 2)
        self.assertIn("blocked", stderr.getvalue())
        self.assertNotIn("synthetic-private-error", stderr.getvalue())
        audit_mock.assert_called_once_with(
            {"tool_input": {"command": "ls"}}, decision="deny", rule_id=None,
            outcome="denied (hook error)",
        )

    def test_malformed_stdin_fails_closed(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        payload = io.StringIO("not json at all")
        with mock.patch.object(sys, "stdin", payload), \
             contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
             mock.patch.object(audit, "write_audit"):
            exit_code = policy_hook.main()
        self.assertEqual(exit_code, 2)

    def test_audit_write_failure_does_not_mask_an_already_decided_outcome(self):
        """A broken audit log must not turn a real, already-printed deny decision into a
        misleading 'hook crashed' report -- both still block the call, but for the right reason."""
        stdout, stderr = io.StringIO(), io.StringIO()
        payload = io.StringIO(json.dumps({"tool_input": {"command": "rm -rf /"}}))
        with mock.patch.object(sys, "stdin", payload), \
             contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
             mock.patch.object(audit, "write_audit", side_effect=OSError("disk full")):
            exit_code = policy_hook.main()
        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        decision = json.loads(stdout.getvalue())["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
