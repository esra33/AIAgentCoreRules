"""Ollama readiness check and install flow, with the `ollama`/`brew` CLIs stubbed out — never a
real install or network call."""

import io
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOL_DIR))
import ollama_setup  # noqa: E402


def write_stub(path, body):
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class CheckStatusTests(unittest.TestCase):
    def test_cli_missing(self):
        with mock.patch.object(ollama_setup, "OLLAMA_BIN", "definitely-not-a-real-binary"):
            status = ollama_setup.check_status(model="m")
        self.assertFalse(status["ok"])
        self.assertFalse(status["cli_found"])

    def test_service_unreachable(self):
        with tempfile.TemporaryDirectory() as bindir:
            stub = Path(bindir) / "ollama"
            write_stub(stub, "exit 1")
            with mock.patch.object(ollama_setup, "OLLAMA_BIN", str(stub)):
                status = ollama_setup.check_status(model="m")
        self.assertFalse(status["ok"])
        self.assertTrue(status["cli_found"])
        self.assertFalse(status["service_reachable"])

    def test_model_missing(self):
        with tempfile.TemporaryDirectory() as bindir:
            stub = Path(bindir) / "ollama"
            write_stub(stub, "echo 'NAME'\necho 'other-model:latest'")
            with mock.patch.object(ollama_setup, "OLLAMA_BIN", str(stub)):
                status = ollama_setup.check_status(model="wanted-model")
        self.assertFalse(status["ok"])
        self.assertEqual(status["installed_models"], ["other-model:latest"])

    def test_ready(self):
        with tempfile.TemporaryDirectory() as bindir:
            stub = Path(bindir) / "ollama"
            write_stub(stub, "echo 'NAME'\necho 'wanted-model:latest'")
            with mock.patch.object(ollama_setup, "OLLAMA_BIN", str(stub)):
                status = ollama_setup.check_status(model="wanted-model:latest")
        self.assertTrue(status["ok"])
        self.assertIsNone(status["error"])


class InstallTests(unittest.TestCase):
    def test_already_ready_is_a_no_op(self):
        with mock.patch.object(ollama_setup, "check_status", return_value={"ok": True, "error": None}):
            self.assertTrue(ollama_setup.install(model="m", assume_yes=None, log=lambda *a: None))

    def test_non_interactive_declines_without_yes(self):
        not_ready = {"ok": False, "cli_found": False, "error": "not found"}
        with mock.patch.object(ollama_setup, "check_status", return_value=not_ready):
            self.assertFalse(ollama_setup.install(model="m", assume_yes=False, log=lambda *a: None))

    def test_prompt_declined_on_tty_does_not_install(self):
        not_ready = {"ok": False, "cli_found": False, "error": "not found"}
        calls = []
        with mock.patch.object(ollama_setup, "check_status", return_value=not_ready), \
             mock.patch.object(sys.stdin, "isatty", return_value=True), \
             mock.patch("builtins.input", return_value="n"), \
             mock.patch.object(ollama_setup, "_run") as run_mock:
            result = ollama_setup.install(model="m", assume_yes=None, log=calls.append)
        self.assertFalse(result)
        run_mock.assert_not_called()

    def test_no_tty_and_no_flag_never_installs(self):
        not_ready = {"ok": False, "cli_found": False, "error": "not found"}
        with mock.patch.object(ollama_setup, "check_status", return_value=not_ready), \
             mock.patch.object(sys.stdin, "isatty", return_value=False), \
             mock.patch.object(ollama_setup, "_run") as run_mock:
            result = ollama_setup.install(model="m", assume_yes=None, log=lambda *a: None)
        self.assertFalse(result)
        run_mock.assert_not_called()

    def test_yes_without_brew_fails_cleanly(self):
        not_ready = {"ok": False, "cli_found": False, "error": "not found"}
        with mock.patch.object(ollama_setup, "check_status", return_value=not_ready), \
             mock.patch("shutil.which", return_value=None):
            result = ollama_setup.install(model="m", assume_yes=True, log=lambda *a: None)
        self.assertFalse(result)

    def test_yes_installs_then_pulls_and_rechecks(self):
        states = iter([
            {"ok": False, "cli_found": False, "error": "not found"},  # initial check
            {"ok": True, "error": None},  # final recheck after pull
        ])
        with mock.patch.object(ollama_setup, "check_status", side_effect=lambda **_: next(states)), \
             mock.patch("shutil.which", return_value="/opt/homebrew/bin/brew"), \
             mock.patch.object(ollama_setup, "_run", return_value=mock.Mock(returncode=0, stderr="")) as run_mock:
            result = ollama_setup.install(model="m", assume_yes=True, log=lambda *a: None)
        self.assertTrue(result)
        commands = [call.args[0][0] for call in run_mock.call_args_list]
        self.assertIn("brew", commands)

    def test_pull_failure_is_reported(self):
        with mock.patch.object(ollama_setup, "check_status", return_value={"ok": False, "cli_found": True, "error": "model missing"}), \
             mock.patch.object(ollama_setup, "_run", return_value=mock.Mock(returncode=1, stderr="boom")):
            result = ollama_setup.install(model="m", assume_yes=True, log=lambda *a: None)
        self.assertFalse(result)


class CliTests(unittest.TestCase):
    def test_check_json_output_on_missing_cli(self):
        with mock.patch.object(ollama_setup, "OLLAMA_BIN", "definitely-not-a-real-binary"):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                exit_code = ollama_setup.main(["check", "--model", "m", "--json"])
        self.assertEqual(exit_code, 1)
        self.assertIn('"ok": false', buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
