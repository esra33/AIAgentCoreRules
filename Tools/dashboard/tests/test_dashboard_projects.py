"""dashboard_projects.py: registry read/write/dedupe/prune, fully isolated from the real
~/.dashboard_config via the DASHBOARD_CONFIG_DIR override -- never touch the developer's own file.

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import dashboard_projects  # noqa: E402


class IsolatedConfigTestCase(unittest.TestCase):
    def setUp(self):
        self.config_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.config_dir)
        patcher = mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': str(self.config_dir)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def config_file(self):
        return self.config_dir / dashboard_projects.CONFIG_FILE_NAME


class LoadRootsTests(IsolatedConfigTestCase):
    def test_missing_file_is_empty(self):
        self.assertEqual(dashboard_projects.load_roots(), [])

    def test_malformed_json_is_empty(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_file().write_text('not json')
        self.assertEqual(dashboard_projects.load_roots(), [])

    def test_non_dict_is_empty(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_file().write_text('[1, 2, 3]')
        self.assertEqual(dashboard_projects.load_roots(), [])

    def test_non_list_roots_is_empty(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_file().write_text(json.dumps({'schema_version': 1, 'roots': 'nope'}))
        self.assertEqual(dashboard_projects.load_roots(), [])

    def test_non_string_entries_are_dropped(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_file().write_text(json.dumps({'schema_version': 1, 'roots': ['/a', 3, None, '/b']}))
        self.assertEqual(dashboard_projects.load_roots(), ['/a', '/b'])


class WriteRootsTests(IsolatedConfigTestCase):
    def test_roundtrip(self):
        dashboard_projects.write_roots(['/one', '/two'])
        self.assertEqual(dashboard_projects.load_roots(), ['/one', '/two'])

    def test_write_creates_parent_directory(self):
        nested = self.config_dir / 'nested'
        with mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': str(nested)}):
            self.assertFalse(nested.exists())
            dashboard_projects.write_roots(['/one'])
            self.assertTrue((nested / dashboard_projects.CONFIG_FILE_NAME).is_file())

    def test_written_schema_version(self):
        dashboard_projects.write_roots(['/one'])
        data = json.loads(self.config_file().read_text())
        self.assertEqual(data['schema_version'], 1)

    def test_no_leftover_temp_file(self):
        dashboard_projects.write_roots(['/one'])
        self.assertEqual(sorted(p.name for p in self.config_dir.iterdir()), ['projects.json'])


class KnownRootsTests(IsolatedConfigTestCase):
    def test_repo_root_alone_when_nothing_registered(self):
        self.assertEqual(dashboard_projects.known_roots('/framework'), ['/framework'])

    def test_registered_roots_appended(self):
        dashboard_projects.write_roots(['/host/one', '/host/two'])
        self.assertEqual(
            dashboard_projects.known_roots('/framework'),
            ['/framework', '/host/one', '/host/two'])

    def test_repo_root_dedupes_against_a_registered_entry(self):
        dashboard_projects.write_roots(['/framework', '/host/one'])
        self.assertEqual(dashboard_projects.known_roots('/framework'), ['/framework', '/host/one'])

    def test_duplicate_registered_entries_dedupe(self):
        dashboard_projects.write_roots(['/host/one', '/host/one'])
        self.assertEqual(dashboard_projects.known_roots('/framework'), ['/framework', '/host/one'])


class PruneMissingTests(IsolatedConfigTestCase):
    def test_keeps_existing_directories(self):
        existing = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, existing)
        dashboard_projects.write_roots([str(existing)])
        self.assertEqual(dashboard_projects.prune_missing(), [])
        self.assertEqual(dashboard_projects.load_roots(), [str(existing)])

    def test_removes_missing_directories_and_persists(self):
        existing = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, existing)
        missing = str(existing / 'gone')
        dashboard_projects.write_roots([str(existing), missing])
        removed = dashboard_projects.prune_missing()
        self.assertEqual(removed, [missing])
        self.assertEqual(dashboard_projects.load_roots(), [str(existing)])

    def test_nothing_to_prune_leaves_file_untouched(self):
        existing = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, existing)
        dashboard_projects.write_roots([str(existing)])
        before = self.config_file().read_text()
        dashboard_projects.prune_missing()
        self.assertEqual(self.config_file().read_text(), before)


class ConfigPathTests(unittest.TestCase):
    def test_override_env_var_is_honored(self):
        with mock.patch.dict('os.environ', {'DASHBOARD_CONFIG_DIR': '/tmp/custom-dir'}):
            self.assertEqual(dashboard_projects.config_path(), Path('/tmp/custom-dir/projects.json'))

    def test_default_location_is_under_home(self):
        with mock.patch.dict('os.environ', {}, clear=False):
            os.environ.pop('DASHBOARD_CONFIG_DIR', None)
            with mock.patch('dashboard_projects.Path.home', return_value=Path('/home/fakeuser')):
                self.assertEqual(dashboard_projects.config_path(), Path('/home/fakeuser/.dashboard_config/projects.json'))


if __name__ == '__main__':
    unittest.main()
