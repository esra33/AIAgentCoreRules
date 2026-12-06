"""Dashboard launcher tests: a healthy server counts as stale once dashboard code is newer than
its recorded start time, and a second 'start' against a fresh running instance refuses instead
of reusing or restarting it.

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock
from urllib.request import urlopen

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import dashboard_control  # noqa: E402


class StaleTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.tools = self.root / 'tools'
        self.tools.mkdir()
        self.module = self.tools / 'view.py'
        self.module.write_text('')
        self.state_path = self.root / 'server.json'
        self.state_path.write_text('{}')

    def set_mtime(self, path, value):
        os.utime(path, (value, value))

    def test_fresh_when_code_older_than_start(self):
        self.set_mtime(self.module, 1000)
        self.assertFalse(dashboard_control.stale({'started': 2000}, self.state_path, (self.tools,)))

    def test_stale_when_code_newer_than_start(self):
        self.set_mtime(self.module, 3000)
        self.assertTrue(dashboard_control.stale({'started': 2000}, self.state_path, (self.tools,)))

    def test_legacy_state_falls_back_to_server_json_mtime(self):
        self.set_mtime(self.state_path, 2000)
        self.set_mtime(self.module, 3000)
        self.assertTrue(dashboard_control.stale({}, self.state_path, (self.tools,)))
        self.set_mtime(self.module, 1000)
        self.assertFalse(dashboard_control.stale({}, self.state_path, (self.tools,)))

    def test_missing_tool_dir_is_ignored(self):
        self.assertFalse(dashboard_control.stale({'started': 2000}, self.state_path, (self.root / 'absent',)))


class RunningUrlTests(unittest.TestCase):
    def setUp(self):
        self.runtime = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.runtime)

    def test_no_state_file_is_not_running(self):
        self.assertIsNone(dashboard_control.running_url(self.runtime))

    def test_malformed_state_file_is_not_running(self):
        (self.runtime / 'server.json').write_text('not json')
        self.assertIsNone(dashboard_control.running_url(self.runtime))

    def test_healthy_state_returns_its_url(self):
        (self.runtime / 'server.json').write_text(json.dumps({'pid': 123, 'url': 'http://127.0.0.1:9/'}))
        with mock.patch.object(dashboard_control, 'healthy', return_value=True):
            self.assertEqual(dashboard_control.running_url(self.runtime), 'http://127.0.0.1:9/')

    def test_unhealthy_state_is_not_running(self):
        (self.runtime / 'server.json').write_text(json.dumps({'pid': 123, 'url': 'http://127.0.0.1:9/'}))
        with mock.patch.object(dashboard_control, 'healthy', return_value=False):
            self.assertIsNone(dashboard_control.running_url(self.runtime))


class RefuseAndRestartTests(unittest.TestCase):
    def setUp(self):
        self.runtime = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.runtime)
        self.addCleanup(self.run_control, 'stop')

    def run_control(self, action):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            dashboard_control.control(action, runtime_dir=self.runtime)
        self.last_stderr = stderr.getvalue()
        return stdout.getvalue().splitlines()

    def test_second_start_refuses_and_names_the_running_instance(self):
        first_url = self.run_control('start')[0]
        state_before = json.loads((self.runtime / 'server.json').read_text())
        with self.assertRaises(RuntimeError) as failure:
            self.run_control('start')
        self.assertIn(first_url, str(failure.exception))
        self.assertIn(str(state_before['pid']), str(failure.exception))
        state_after = json.loads((self.runtime / 'server.json').read_text())
        self.assertEqual(state_before, state_after)  # no second process spawned, state untouched

    def test_start_restarts_after_tool_code_changes(self):
        tools_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tools_dir)
        module = tools_dir / 'dashboard_control.py'
        module.write_text('')
        os.utime(module, (1000, 1000))
        with mock.patch.object(dashboard_control, 'TOOL_DIRS', (tools_dir,)):
            first = self.run_control('start')
            os.utime(module, (time.time() + 5, time.time() + 5))
            restarted = self.run_control('start')
        self.assertIn('Previous instance stopped', self.last_stderr)
        state = json.loads((self.runtime / 'server.json').read_text())
        self.assertNotEqual(first[0], state['url'])
        self.assertEqual(restarted[0], state['url'])

    def test_stop_cleans_up_state(self):
        self.run_control('start')
        self.assertEqual(self.run_control('stop'), ['Stopped'])
        self.assertFalse((self.runtime / 'server.json').exists())
        self.assertEqual(self.run_control('stop'), ['No managed dashboard running'])


class RealProcessTests(unittest.TestCase):
    """End-to-end: real subprocess, real socket, via the actual CLI wrapper."""

    def test_start_health_refuse_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', DASHBOARD_RUNTIME_DIR=str(runtime))

            def run(action):
                return subprocess.run(
                    ['bash', str(TOOL_DIR / 'dashboard-control.sh'), action],
                    env=environment, capture_output=True, text=True, timeout=20)

            try:
                started = run('start')
                self.assertEqual(started.returncode, 0, started.stderr)
                url = started.stdout.strip()
                with urlopen(url + 'api/health', timeout=3) as response:
                    identity = json.load(response)
                self.assertIn('pid', identity)
                self.assertIn('repo_root', identity)

                refused = run('start')
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn(url, refused.stderr)
                self.assertIn(str(identity['pid']), refused.stderr)

                self.assertEqual(run('status').stdout.strip(), 'Running: ' + url)
            finally:
                run('stop')


if __name__ == '__main__':
    unittest.main()
