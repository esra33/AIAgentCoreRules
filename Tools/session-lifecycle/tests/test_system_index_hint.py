"""Backlog 0003 acceptance criterion #3: a SystemIndex.md gap surfaces in cmd_hook_start's
printed "Session tracking" block automatically, without a manual invocation; a clean project
stays silent (mirrors feature_hint's own precedent).

    python3 -m unittest discover -s Tools/session-lifecycle/tests -p 'test_*.py'
"""
import argparse
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))
import session_lifecycle  # noqa: E402


class SystemIndexHintTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def write_system_index(self, text):
        index_dir = self.root / "AIMetaData"
        index_dir.mkdir(parents=True, exist_ok=True)
        (index_dir / "SystemIndex.md").write_text(text, encoding="utf-8")

    def write_asmdef(self, relative_path):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")

    def test_hint_is_silent_when_there_is_nothing_to_report(self):
        self.assertEqual(session_lifecycle.system_index_hint(self.root), [])

    def test_hint_names_the_gap(self):
        self.write_system_index("# System index\n\n- [Prizes](Systems/Prizes.md)\n")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.asmdef")
        self.write_asmdef("Assets/Scripts/Boards/Boards.asmdef")
        hint = "\n".join(session_lifecycle.system_index_hint(self.root))
        self.assertIn("MISSING: system Boards has no SystemIndex.md entry", hint)

    def test_hint_appears_in_cmd_hook_start_output(self):
        self.write_system_index("# System index\n\n- [Prizes](Systems/Prizes.md)\n")
        self.write_asmdef("Assets/Scripts/Prizes/Prizes.asmdef")
        self.write_asmdef("Assets/Scripts/Boards/Boards.asmdef")
        args = argparse.Namespace(reports_root=str(self.root / "GitIgnoreReports" / "Sessions"))
        payload = {"session_id": "synthetic-thread", "transcript_path": None}
        with mock.patch.object(session_lifecycle, "read_hook_input", return_value=payload), \
             mock.patch.object(session_lifecycle, "hook_project_dir", return_value=str(self.root)), \
             mock.patch.object(session_lifecycle, "current_project_dir", return_value=str(self.root)), \
             mock.patch.object(session_lifecycle, "current_transcript", return_value=(None, None)):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                session_lifecycle.cmd_hook_start(args)
        self.assertIn("MISSING: system Boards has no SystemIndex.md entry", output.getvalue())

    def test_a_clean_project_stays_silent_in_cmd_hook_start_output(self):
        args = argparse.Namespace(reports_root=str(self.root / "GitIgnoreReports" / "Sessions"))
        payload = {"session_id": "synthetic-thread-clean", "transcript_path": None}
        with mock.patch.object(session_lifecycle, "read_hook_input", return_value=payload), \
             mock.patch.object(session_lifecycle, "hook_project_dir", return_value=str(self.root)), \
             mock.patch.object(session_lifecycle, "current_project_dir", return_value=str(self.root)), \
             mock.patch.object(session_lifecycle, "current_transcript", return_value=(None, None)):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                session_lifecycle.cmd_hook_start(args)
        self.assertNotIn("SystemIndex.md", output.getvalue())


if __name__ == "__main__":
    unittest.main()
