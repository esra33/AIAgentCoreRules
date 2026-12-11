import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import correction_candidates as cc  # noqa: E402


class CorrectionCandidatesTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmpdir.name)

    def tearDown(self):
        self._tmpdir.cleanup()

    def _write_transcript(self, name: str, entries: list) -> Path:
        path = self.tmp / name
        path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
        return path

    @staticmethod
    def _user(text, is_meta=False):
        entry = {"type": "user", "message": {"content": text}}
        if is_meta:
            entry["isMeta"] = True
        return entry

    @staticmethod
    def _assistant(text):
        return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}

    def test_engineer_rejection_is_inaccuracy_candidate(self):
        transcript = self._write_transcript("t.jsonl", [
            self._assistant("I'll refactor the whole module."),
            self._user("no, that's wrong, don't do that"),
        ])
        candidates = cc.build_candidates([transcript])
        self.assertEqual(len(candidates), 1)
        hit = candidates[0]
        self.assertEqual(hit.kind, "inaccuracy")
        self.assertEqual(hit.party, "engineer")
        self.assertEqual(hit.role, "user")
        self.assertEqual(hit.context_before, "I'll refactor the whole module.")

    def test_agent_self_retraction_is_inaccuracy_candidate(self):
        transcript = self._write_transcript("t.jsonl", [
            self._assistant("I was wrong about that earlier claim, let me correct myself."),
        ])
        candidates = cc.build_candidates([transcript])
        self.assertEqual(len(candidates), 1)
        hit = candidates[0]
        self.assertEqual(hit.kind, "inaccuracy")
        self.assertEqual(hit.party, "agent")
        self.assertEqual(hit.role, "assistant")

    def test_unrelated_use_of_wrong_is_not_a_false_positive(self):
        transcript = self._write_transcript("t.jsonl", [
            self._user("it wrote to the wrong directory, but that's an easy fix"),
        ])
        candidates = cc.build_candidates([transcript])
        self.assertEqual(candidates, [])

    def test_iteration_pattern_detected(self):
        transcript = self._write_transcript("t.jsonl", [
            self._user("actually, let's pivot and build it differently"),
        ])
        candidates = cc.build_candidates([transcript])
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0].kind, "iteration")

    def test_meta_entry_skipped(self):
        transcript = self._write_transcript("t.jsonl", [
            self._user("no, that's wrong, don't do that", is_meta=True),
        ])
        candidates = cc.build_candidates([transcript])
        self.assertEqual(candidates, [])

    def test_tool_use_only_entry_has_no_text_and_is_skipped(self):
        transcript = self._write_transcript("t.jsonl", [
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": "Read", "input": {"file_path": "x.md"}}
            ]}},
        ])
        turns = cc.gather_turns(transcript)
        self.assertEqual(turns, [])

    def test_render_markdown_no_candidates(self):
        markdown = cc.render_markdown([])
        self.assertIn("No correction/iteration-shaped language", markdown)

    def test_render_markdown_lists_file_and_line(self):
        transcript = self._write_transcript("t.jsonl", [
            self._user("no, that's wrong, don't do that"),
        ])
        candidates = cc.build_candidates([transcript])
        markdown = cc.render_markdown(candidates)
        self.assertIn(f"{transcript}:1", markdown)

    def test_tool_never_writes_to_scanned_transcript(self):
        transcript = self._write_transcript("t.jsonl", [
            self._user("no, that's wrong, don't do that"),
        ])
        before = transcript.read_text()
        cc.build_candidates([transcript])
        self.assertEqual(transcript.read_text(), before)


if __name__ == "__main__":
    unittest.main()
