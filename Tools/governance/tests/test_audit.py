"""Backlog 0001 acceptance criteria: the audit log must be 0600/0700, redact the session id, and
omit all tool input, including file contents embedded in commands."""
import json
import os
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import audit  # noqa: E402


class WriteAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="governance-audit-")
        self.addCleanup(self._rmtree)
        self.log_path = os.path.join(self.tmp, "Governance", "audit.log")

    def _rmtree(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _read_entries(self):
        with open(self.log_path) as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def test_file_and_parent_dir_permissions(self):
        audit.write_audit({"session_id": "abc"}, decision="deny", rule_id="D1", outcome="denied",
                           path=self.log_path)
        file_mode = stat.S_IMODE(os.stat(self.log_path).st_mode)
        dir_mode = stat.S_IMODE(os.stat(os.path.dirname(self.log_path)).st_mode)
        self.assertEqual(file_mode, 0o600)
        self.assertEqual(dir_mode, 0o700)

    def test_session_id_is_hashed_not_raw(self):
        audit.write_audit({"session_id": "a-very-real-session-id"}, decision="ask", rule_id="A2",
                           outcome="prompted", path=self.log_path)
        entry = self._read_entries()[0]
        self.assertNotIn("a-very-real-session-id", json.dumps(entry))
        self.assertIsNotNone(entry["session"])
        self.assertEqual(len(entry["session"]), 12)

    def test_missing_session_id_is_none_not_an_error(self):
        audit.write_audit({}, decision=None, rule_id=None, outcome="passed", path=self.log_path)
        entry = self._read_entries()[0]
        self.assertIsNone(entry["session"])

    def test_audit_excludes_caller_supplied_text(self):
        hook = {
            "cwd": "/synthetic-private-path",
            "tool_name": "synthetic-private-tool",
            "tool_input": {"command": "printf 'synthetic-file-body' > fixture.txt"},
        }
        audit.write_audit(hook, decision="deny",
                           rule_id="D3", outcome="denied", path=self.log_path)
        entry = self._read_entries()[0]
        self.assertEqual(set(entry), {"time", "session", "tool", "decision", "rule_id", "outcome"})
        self.assertNotIn("synthetic-", json.dumps(entry))

    def test_appends_without_truncating_prior_entries(self):
        audit.write_audit({"session_id": "s1"}, decision=None, rule_id=None, outcome="passed",
                           path=self.log_path)
        audit.write_audit({"session_id": "s2"}, decision="deny", rule_id="D1", outcome="denied",
                           path=self.log_path)
        self.assertEqual(len(self._read_entries()), 2)


class ReadRecentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="governance-audit-")
        self.addCleanup(self._rmtree)
        self.log_path = os.path.join(self.tmp, "audit.log")

    def _rmtree(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_file_returns_empty_list(self):
        self.assertEqual(audit.read_recent(path=self.log_path), [])

    def test_corrupt_line_is_skipped_not_raised(self):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "w") as handle:
            handle.write("not json\n")
            handle.write(json.dumps({"rule_id": "D1"}) + "\n")
        entries = audit.read_recent(path=self.log_path)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["rule_id"], "D1")

    def test_limit_returns_only_the_newest_entries(self):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "w") as handle:
            for i in range(5):
                handle.write(json.dumps({"rule_id": "D%d" % i}) + "\n")
        entries = audit.read_recent(path=self.log_path, limit=2)
        self.assertEqual([e["rule_id"] for e in entries], ["D3", "D4"])


if __name__ == "__main__":
    unittest.main()
