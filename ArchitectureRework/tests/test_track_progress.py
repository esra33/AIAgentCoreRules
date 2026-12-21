from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from track_progress import append_event, catalog, current_state, load_progress  # noqa: E402


class ProgressTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        for name in ("backlog.json", "a-la-carte-backlog.json"):
            shutil.copy2(ROOT / name, self.root / name)
        (self.root / "progress.json").write_text('{"schema_version": 1, "revision": 0, "events": []}\n', encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_status_history_and_current_projection(self) -> None:
        first = append_event(self.root, {"kind": "status", "item_id": "AR-01", "status": "in_progress", "actor": "Engineer", "note": "Started", "evidence": []})
        second = append_event(self.root, {"kind": "status", "item_id": "AR-01", "status": "done", "actor": "Engineer", "note": "Verified", "evidence": ["test-result.md"]})
        data = load_progress(self.root)
        state = current_state(catalog(self.root), data["events"])
        self.assertEqual((first["event_id"], second["event_id"]), ("T-0001", "T-0002"))
        self.assertEqual(data["revision"], 2)
        self.assertEqual(state["statuses"]["AR-01"], "done")
        self.assertEqual(len(data["events"]), 2)

    def test_done_requires_evidence_without_mutating_file(self) -> None:
        with self.assertRaisesRegex(ValueError, "requires at least one evidence"):
            append_event(self.root, {"kind": "status", "item_id": "AR-01", "status": "done", "actor": "Engineer", "note": "", "evidence": []})
        self.assertEqual(load_progress(self.root)["revision"], 0)

    def test_decision_supersession_preserves_history(self) -> None:
        base = {"kind": "decision", "item_id": "AR-01", "actor": "Engineer", "question": "Which language?", "rationale": "Spike", "evidence": []}
        first = append_event(self.root, {**base, "outcome": "Java", "supersedes": None})
        with self.assertRaisesRegex(ValueError, "active decision"):
            append_event(self.root, {**base, "outcome": "C#", "supersedes": None})
        second = append_event(self.root, {**base, "outcome": "C#", "supersedes": first["event_id"]})
        state = current_state(catalog(self.root), load_progress(self.root)["events"])
        self.assertIn(first["event_id"], state["superseded"])
        self.assertNotIn(second["event_id"], state["superseded"])
        self.assertEqual(len(state["decisions"]), 2)

    def test_unknown_item_and_revision_conflict(self) -> None:
        event = {"kind": "status", "item_id": "AR-99", "status": "in_progress", "actor": "Engineer", "note": "", "evidence": []}
        with self.assertRaisesRegex(ValueError, "Unknown backlog item"):
            append_event(self.root, event)
        event["item_id"] = "AR-01"
        with self.assertRaisesRegex(ValueError, "Revision conflict"):
            append_event(self.root, event, expected_revision=1)
        self.assertEqual(load_progress(self.root)["revision"], 0)


if __name__ == "__main__":
    unittest.main()
