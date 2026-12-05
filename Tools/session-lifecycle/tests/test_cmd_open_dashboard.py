"""cmd_open/cmd_retro redirect to the dashboard when it's running, instead of opening the bare
retro.html file (session_lifecycle.py's retro_open_target()).

    python3 -m unittest discover -s Tools/session-lifecycle/tests -p 'test_*.py'
"""
import argparse
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import session_lifecycle  # noqa: E402


class FixtureTestCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)


class RetroOpenTargetTests(FixtureTestCase):
    def test_bare_file_when_dashboard_not_running(self):
        html_path = os.path.join(self.folder, "retro.html")
        with mock.patch.object(session_lifecycle.dashboard_control, "running_url", return_value=None):
            self.assertEqual(session_lifecycle.retro_open_target(self.folder, html_path), html_path)

    def test_dashboard_url_when_running(self):
        html_path = os.path.join(self.folder, "retro.html")
        name = os.path.basename(self.folder)
        with mock.patch.object(session_lifecycle.dashboard_control, "running_url",
                                return_value="http://127.0.0.1:12345/"):
            target = session_lifecycle.retro_open_target(self.folder, html_path)
        self.assertEqual(target, "http://127.0.0.1:12345/?tab=Retros&folder=" + name)

    def test_folder_name_is_url_quoted(self):
        parent = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, parent, ignore_errors=True)
        folder = os.path.join(parent, "needs quoting")
        os.makedirs(folder)
        with mock.patch.object(session_lifecycle.dashboard_control, "running_url",
                                return_value="http://127.0.0.1:1/"):
            target = session_lifecycle.retro_open_target(folder, os.path.join(folder, "retro.html"))
        self.assertIn("folder=needs%20quoting", target)


class CmdOpenTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        Path(self.folder, "retro.md").write_text("# Retro\n")
        Path(self.folder, "metrics.md").write_text("# Metrics\n")
        self.args = argparse.Namespace()

    def run_cmd_open(self, running_url):
        metrics_path = os.path.join(self.folder, "metrics.md")
        html_path = os.path.join(self.folder, "retro.html")
        Path(html_path).write_text("<html></html>")
        with mock.patch.object(session_lifecycle, "resolve", return_value=(self.folder, {})), \
             mock.patch.object(session_lifecycle.retro_page, "render", return_value=html_path), \
             mock.patch.object(session_lifecycle.dashboard_control, "running_url", return_value=running_url), \
             mock.patch.object(session_lifecycle.subprocess, "run") as run:
            session_lifecycle.cmd_open(self.args)
        return metrics_path, html_path, run

    def test_opens_dashboard_url_when_running(self):
        metrics_path, html_path, run = self.run_cmd_open("http://127.0.0.1:9/")
        name = os.path.basename(self.folder)
        calls = [call.args[0][1] for call in run.call_args_list]
        self.assertIn(metrics_path, calls)  # metrics.md is always opened as a file
        self.assertIn("http://127.0.0.1:9/?tab=Retros&folder=" + name, calls)
        self.assertNotIn(html_path, calls)

    def test_opens_bare_file_when_dashboard_not_running(self):
        metrics_path, html_path, run = self.run_cmd_open(None)
        calls = [call.args[0][1] for call in run.call_args_list]
        self.assertIn(metrics_path, calls)
        self.assertIn(html_path, calls)


if __name__ == "__main__":
    unittest.main()
