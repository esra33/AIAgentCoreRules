"""One-shot launchers and desktop dispatch for new-session.

    python3 -m unittest discover -s Tools/new-session/tests -p 'test_*.py'
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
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

    def test_launchers_created_together_have_private_distinct_paths(self):
        first = Path(new_session.write_launcher("/some/project", ["claude", "first"]))
        second = Path(new_session.write_launcher("/some/project", ["claude", "second"]))
        self.assertNotEqual(first, second)
        self.assertIn("first", first.read_text())
        self.assertIn("second", second.read_text())
        self.assertEqual(first.stat().st_mode & 0o777, 0o700)

    def test_linux_cli_runs_the_agent_with_exact_arguments(self):
        project = self.launch_dir / "project with spaces"
        project.mkdir()
        launchers = self.launch_dir / "launchers 'with spaces'"
        record = self.launch_dir / "record"
        for name, script in {
            "x-terminal-emulator": '[ "$1" = -e ] || exit 2\nshift\nexec "$@"\n',
            "claude": 'printf "%s\\0" "$PWD" "$@" > "$LAUNCH_RECORD"\n',
        }.items():
            executable = self.launch_dir / name
            executable.write_text("#!/bin/bash\n" + script)
            executable.chmod(0o700)
        prompt = "Quote ' and \" and $(literal)\nDeuxième ligne"
        args = ["new_session.py", "--in", "terminal", "--project", str(project),
                "--model", "sonnet", prompt]
        environment = {"DISPLAY": ":test", "PATH": f"{self.launch_dir}:/usr/bin:/bin",
                       "LAUNCH_RECORD": str(record)}
        with mock.patch.object(new_session, "LAUNCH_DIR", str(launchers)), \
             mock.patch.object(sys, "platform", "linux"), mock.patch.object(sys, "argv", args), \
             mock.patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(io.StringIO()):
            new_session.main()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if record.exists() and record.read_bytes().count(b"\0") == 4:
                break
            time.sleep(0.01)
        cwd, *agent_args = record.read_bytes().decode().split("\0")
        self.assertTrue(Path(cwd).samefile(project))
        self.assertEqual(agent_args, ["--model", "sonnet", prompt, ""])
        self.assertEqual(list(launchers.iterdir()), [])

    def test_linux_dry_run_needs_no_desktop_or_terminal(self):
        output = io.StringIO()
        args = ["new_session.py", "--in", "terminal", "--project", "/tmp/example", "--dry-run", "hello"]
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(sys, "argv", args), \
             mock.patch.object(new_session.subprocess, "Popen") as spawn, contextlib.redirect_stdout(output):
            new_session.main()
        spawn.assert_not_called()
        self.assertIn("x-terminal-emulator -e bash", output.getvalue())
        self.assertEqual(list(self.launch_dir.iterdir()), [])

    def test_linux_launch_errors_include_a_manual_command(self):
        launcher = new_session.write_launcher("/some/project", ["claude", "hello"])
        with mock.patch.object(sys, "platform", "linux"), \
             mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(new_session.subprocess, "Popen", side_effect=FileNotFoundError) as spawn:
            with self.assertRaisesRegex(RuntimeError, "desktop session.*\nRun it by hand"):
                new_session.open_terminal(launcher)
            spawn.assert_not_called()
            with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0"}):
                with self.assertRaisesRegex(RuntimeError, "No x-terminal-emulator.*\nRun it by hand"):
                    new_session.open_terminal(launcher)
        self.assertTrue(Path(launcher).is_file())

    def test_macos_opens_terminal_via_applescript_and_keeps_permission_hint(self):
        launcher = new_session.write_launcher("/some/project", ["claude", "hello"])
        with mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.object(new_session.subprocess, "run",
                               return_value=subprocess.CompletedProcess([], 1, "", "denied (-1743)")) as run:
            with self.assertRaisesRegex(RuntimeError, "Automation is not allowed"):
                new_session.open_terminal(launcher)
        self.assertEqual(run.call_args.args[0][:2], ["osascript", "-e"])
        self.assertIn('tell application "Terminal"', run.call_args.args[0][2])


if __name__ == "__main__":
    unittest.main()
