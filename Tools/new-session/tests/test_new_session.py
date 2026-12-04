"""write_launcher()'s generalized argv-list signature.

    python3 -m unittest discover -s Tools/new-session/tests -p 'test_*.py'
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import new_session  # noqa: E402


class WriteLauncherTests(unittest.TestCase):
    def setUp(self):
        self.launch_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.launch_dir, ignore_errors=True)
        patcher = mock.patch.object(new_session, "LAUNCH_DIR", str(self.launch_dir))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_claude_command_with_model(self):
        command = ["claude", "--model", "haiku", "/resume-work Foo"]
        path = new_session.write_launcher("/some/project", command)
        text = Path(path).read_text()
        self.assertIn("cd /some/project", text)
        self.assertIn("exec claude --model haiku '/resume-work Foo'", text)

    def test_codex_command_no_model_flag_assumptions(self):
        command = ["codex", "exec", "--model", "luna", "implement proposal #1"]
        path = new_session.write_launcher("/some/project", command)
        text = Path(path).read_text()
        self.assertIn("exec codex exec --model luna 'implement proposal #1'", text)

    def test_launcher_is_self_deleting_and_executable(self):
        path = new_session.write_launcher("/some/project", ["claude", "hello"])
        text = Path(path).read_text()
        self.assertIn('rm -f "$0"', text)
        self.assertTrue(Path(path).stat().st_mode & 0o100)


if __name__ == "__main__":
    unittest.main()
