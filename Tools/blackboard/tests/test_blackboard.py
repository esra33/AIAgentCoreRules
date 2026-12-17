"""Tests always pass an explicit project= pointing at a tempdir — never touch a real checkout's
GitIgnoreReports/Blackboards."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blackboard  # noqa: E402


class BlackboardTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="blackboard-")
        self.addCleanup(self._rmtree)
        self.project = self.tmp

    def _rmtree(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)


class CreateBlackboardTests(BlackboardTestCase):
    def test_creates_meta_and_empty_log(self):
        meta = blackboard.create_blackboard("DT-1", "repro + fix", "chunk-a", project=self.project)
        self.assertEqual(meta["id"], "DT-1")
        self.assertEqual(meta["created_by"], "chunk-a")
        self.assertEqual(meta["status"], "open")
        directory = blackboard.blackboard_dir("DT-1", project=self.project)
        self.assertTrue((directory / "meta.json").is_file())
        self.assertTrue((directory / "log.jsonl").is_file())

    def test_refuses_duplicate_id_without_allow_existing(self):
        blackboard.create_blackboard("DT-1", "d", "chunk-a", project=self.project)
        with self.assertRaises(blackboard.BlackboardError):
            blackboard.create_blackboard("DT-1", "d2", "chunk-b", project=self.project)

    def test_allow_existing_joins_without_overwriting(self):
        first = blackboard.create_blackboard("DT-1", "original", "chunk-a", project=self.project)
        joined = blackboard.create_blackboard(
            "DT-1", "ignored", "chunk-b", project=self.project, allow_existing=True
        )
        self.assertEqual(joined["description"], "original")
        self.assertEqual(joined["created_by"], first["created_by"])

    def test_invalid_id_is_rejected(self):
        for bad_id in ("", "..", "a/b", "a b", "x" * 65):
            with self.assertRaises(blackboard.BlackboardError):
                blackboard.create_blackboard(bad_id, "d", "chunk-a", project=self.project)


class PostEntryTests(BlackboardTestCase):
    def setUp(self):
        super().setUp()
        blackboard.create_blackboard("DT-1", "d", "chunk-a", project=self.project)

    def test_post_requires_existing_blackboard(self):
        with self.assertRaises(blackboard.BlackboardError):
            blackboard.post_entry("DT-999", "chunk-a", "finding", "text", project=self.project)

    def test_post_rejects_unknown_kind(self):
        with self.assertRaises(blackboard.BlackboardError):
            blackboard.post_entry("DT-1", "chunk-a", "rumor", "text", project=self.project)

    def test_appends_without_truncating_prior_entries(self):
        blackboard.post_entry("DT-1", "chunk-a", "finding", "first", project=self.project)
        blackboard.post_entry("DT-1", "chunk-b", "blocker", "second", project=self.project)
        entries = blackboard.read_entries("DT-1", project=self.project)
        self.assertEqual([e["text"] for e in entries], ["first", "second"])

    def test_entry_shape(self):
        entry = blackboard.post_entry(
            "DT-1", "chunk-a", "commit", "msg", ref="workspace@abc123", project=self.project
        )
        self.assertEqual(set(entry), {"time", "chunk", "kind", "text", "ref"})
        self.assertEqual(entry["ref"], "workspace@abc123")


class ReadEntriesTests(BlackboardTestCase):
    def setUp(self):
        super().setUp()
        blackboard.create_blackboard("DT-1", "d", "chunk-a", project=self.project)
        blackboard.post_entry("DT-1", "chunk-a", "finding", "a-finding", project=self.project)
        blackboard.post_entry("DT-1", "chunk-b", "blocker", "b-blocker", project=self.project)
        blackboard.post_entry("DT-1", "chunk-a", "status", "a-status", project=self.project)

    def test_filters_by_chunk(self):
        entries = blackboard.read_entries("DT-1", chunk="chunk-a", project=self.project)
        self.assertEqual([e["text"] for e in entries], ["a-finding", "a-status"])

    def test_filters_by_kind(self):
        entries = blackboard.read_entries("DT-1", kind="blocker", project=self.project)
        self.assertEqual([e["text"] for e in entries], ["b-blocker"])

    def test_corrupt_line_is_skipped_not_raised(self):
        log_path = blackboard.blackboard_dir("DT-1", project=self.project) / "log.jsonl"
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("not json\n")
        entries = blackboard.read_entries("DT-1", project=self.project)
        self.assertEqual(len(entries), 3)

    def test_limit_applies_after_filtering_not_before(self):
        # chunk-a has 2 entries; a raw-line tail of 1 would miss the first one entirely.
        entries = blackboard.read_entries("DT-1", chunk="chunk-a", limit=1, project=self.project)
        self.assertEqual([e["text"] for e in entries], ["a-status"])

    def test_missing_blackboard_raises(self):
        with self.assertRaises(blackboard.BlackboardError):
            blackboard.read_entries("DT-999", project=self.project)


class ListBlackboardsTests(BlackboardTestCase):
    def test_missing_root_returns_empty_list(self):
        self.assertEqual(blackboard.list_blackboards(project=self.project), [])

    def test_lists_entry_count_and_last_activity(self):
        blackboard.create_blackboard("DT-1", "d", "chunk-a", project=self.project)
        blackboard.post_entry("DT-1", "chunk-a", "finding", "f1", project=self.project)
        blackboard.post_entry("DT-1", "chunk-a", "finding", "f2", project=self.project)
        boards = blackboard.list_blackboards(project=self.project)
        self.assertEqual(len(boards), 1)
        self.assertEqual(boards[0]["id"], "DT-1")
        self.assertEqual(boards[0]["entry_count"], 2)


class CloseBlackboardTests(BlackboardTestCase):
    def test_close_sets_status_and_timestamp(self):
        blackboard.create_blackboard("DT-1", "d", "chunk-a", project=self.project)
        meta = blackboard.close_blackboard("DT-1", project=self.project)
        self.assertEqual(meta["status"], "closed")
        self.assertIn("closed_at", meta)


class ValidateIdTests(unittest.TestCase):
    def test_rejects_path_traversal_and_empty(self):
        for bad_id in ("", "..", "../x", "a/b", "a\\b"):
            with self.assertRaises(blackboard.BlackboardError):
                blackboard.validate_id(bad_id)

    def test_accepts_ticket_like_ids(self):
        for ok_id in ("DT-20793", "small_task.1", "abc"):
            blackboard.validate_id(ok_id)  # must not raise


class CliSmokeTests(BlackboardTestCase):
    def _run(self, *args):
        script = Path(blackboard.__file__)
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True, text=True,
        )

    def test_create_post_read_round_trip_via_cli(self):
        result = self._run("create", "--id", "DT-1", "--chunk", "chunk-a", "--project", self.project)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self._run(
            "post", "--id", "DT-1", "--chunk", "chunk-a", "--kind", "finding",
            "--text", "cli entry", "--project", self.project,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self._run("read", "--id", "DT-1", "--project", self.project)
        self.assertEqual(result.returncode, 0, result.stderr)
        entries = json.loads(result.stdout)
        self.assertEqual(entries[0]["text"], "cli entry")

    def test_unknown_blackboard_exits_nonzero(self):
        result = self._run("read", "--id", "DT-999", "--project", self.project)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("error:", result.stderr)


if __name__ == "__main__":
    unittest.main()
